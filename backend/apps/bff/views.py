import logging
import secrets
import sys
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.core.cache import cache
from django.db.models import Count, Q, Sum
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import LoginHistory, User
from apps.accounts.otp import issue_otp
from apps.accounts.permissions import (
    ADMIN_ROLES,
    IsCitizen,
    IsMunicipalPersonnel,
    scope_queryset_for_user,
)
from apps.accounts.serializers import (
    CitizenRegisterSerializer,
    EmployeeAdminSerializer,
    MunicipalStaffRegisterSerializer,
    UserPublicSerializer,
)
from apps.complaints.models import Complaint
from apps.complaints.serializers import ComplaintSerializer
from apps.contributions.models import ContributionCategory, ContributionSnap, MasterIssuePin
from apps.contributions.serializers import (
    ContributionCategorySerializer,
    ContributionSnapSerializer,
    MasterIssuePinSerializer,
)
from apps.core.kafka import publish_event
from apps.core.metrics import AUTH_FAILURES_TOTAL
from apps.core.models import OperationalAlert
from apps.core.mongo import log_activity
from apps.municipal.models import Department, Ward
from apps.municipal.serializers import DepartmentSerializer, WardSerializer
from apps.notifications.models import Notification
from apps.notifications.serializers import NotificationSerializer
from apps.rewards.models import (
    CitizenBadge,
    GiftItem,
    GiftRedemption,
    PointLedgerEntry,
    ScratchCard,
    ScratchCardRewardTier,
)
from apps.rewards.serializers import (
    CitizenBadgeSerializer,
    GiftItemSerializer,
    GiftRedemptionSerializer,
    PointLedgerEntrySerializer,
    RewardPolicyConfigSerializer,
    ScratchCardRewardTierSerializer,
    ScratchCardSerializer,
)
from apps.rewards.services import get_active_policy, get_citizen_level

ACCESS_COOKIE = "civicpulse_access"
REFRESH_COOKIE = "civicpulse_refresh"


def _get_cached_reference_data(active_only: bool = True) -> tuple[list, list, list]:
    """Cache infrequently changing wards, categories, and departments in Redis (bypassed in tests)."""
    is_test = "test" in sys.argv
    cache_key = f"bff:ref_data:{'active' if active_only else 'all'}"
    if not is_test:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached["wards"], cached["categories"], cached["departments"]

    wards_qs = Ward.objects.filter(is_active=True) if active_only else Ward.objects.all()
    cats_qs = (
        ContributionCategory.objects.filter(is_active=True).prefetch_related("eligible_wards")
        if active_only
        else ContributionCategory.objects.prefetch_related("eligible_wards").all()
    )
    depts_qs = Department.objects.filter(is_active=True) if active_only else Department.objects.all()

    wards = WardSerializer(wards_qs, many=True).data
    categories = ContributionCategorySerializer(cats_qs, many=True).data
    departments = DepartmentSerializer(depts_qs, many=True).data

    if not is_test:
        cache.set(cache_key, {"wards": wards, "categories": categories, "departments": departments}, timeout=120)
    return wards, categories, departments


def _set_auth_cookies(response: Response, access: str, refresh: str | None = None) -> None:
    secure_cookie = not settings.DEBUG
    response.set_cookie(
        ACCESS_COOKIE,
        access,
        max_age=30 * 60,
        httponly=True,
        secure=secure_cookie,
        samesite="Lax",
        path="/",
    )
    if refresh:
        response.set_cookie(
            REFRESH_COOKIE,
            refresh,
            max_age=7 * 24 * 60 * 60,
            httponly=True,
            secure=secure_cookie,
            samesite="Lax",
            path="/api/v1/bff/auth/",
        )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE, path="/")
    response.delete_cookie(REFRESH_COOKIE, path="/api/v1/bff/auth/")


class BffLoginView(APIView):
    """BFF login issuing httpOnly cookies + user profile for web MFEs."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        identifier = (request.data.get("username") or request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        portal = (request.data.get("portal") or "").upper()

        candidate = User.objects.filter(Q(username__iexact=identifier) | Q(email__iexact=identifier)).first()
        user = authenticate(request, username=candidate.username, password=password) if candidate else None

        ip = request.META.get("REMOTE_ADDR")
        ua = request.META.get("HTTP_USER_AGENT", "")[:255]

        if not user:
            if (
                candidate
                and candidate.user_category == User.CATEGORY_MUNICIPAL
                and candidate.staff_approval_status == User.STAFF_APPROVAL_PENDING
                and candidate.check_password(password)
                and portal in {"", User.CATEGORY_MUNICIPAL}
            ):
                AUTH_FAILURES_TOTAL.labels(reason="staff_pending", user_category=candidate.user_category).inc()
                LoginHistory.objects.create(
                    user=candidate,
                    portal=portal or candidate.user_category,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="Municipal staff registration awaiting approval",
                )
                message = (
                    "Verify your email address to continue with staff access review."
                    if not candidate.is_verified
                    else "Your municipal staff registration is awaiting administrator approval."
                )
                return Response(
                    {"error": {"code": "STAFF_PENDING_APPROVAL", "message": message}},
                    status=status.HTTP_403_FORBIDDEN,
                )

            category = candidate.user_category if candidate else "UNKNOWN"
            AUTH_FAILURES_TOTAL.labels(reason="bad_credentials", user_category=category).inc()
            if candidate:
                LoginHistory.objects.create(
                    user=candidate,
                    portal=portal or candidate.user_category,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="Invalid credentials (BFF)",
                )
            return Response(
                {"error": {"code": "UNAUTHORIZED", "message": "Invalid username/email or password."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if user.is_suspended or not user.is_active:
            AUTH_FAILURES_TOTAL.labels(reason="suspended", user_category=user.user_category).inc()
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "This account is suspended or inactive."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        if portal in {User.CATEGORY_CITIZEN, User.CATEGORY_MUNICIPAL} and user.user_category != portal:
            AUTH_FAILURES_TOTAL.labels(reason="portal_mismatch", user_category=user.user_category).inc()
            return Response(
                {"error": {"code": "FORBIDDEN", "message": f"Account is not authorized for {portal} portal."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        LoginHistory.objects.create(
            user=user,
            portal=portal or user.user_category,
            ip_address=ip,
            user_agent=ua,
            succeeded=True,
        )
        log_activity(user.id, "BFF_LOGIN_SUCCESS", "user", str(user.id), {"portal": portal or user.user_category})

        refresh = RefreshToken.for_user(user)
        resp = Response({"user": UserPublicSerializer(user).data})
        _set_auth_cookies(resp, str(refresh.access_token), str(refresh))
        return resp


class BffRegisterView(APIView):
    """BFF citizen registration issuing httpOnly cookies cleanly."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = CitizenRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        issue_otp(user, purpose="verify")
        publish_event(
            "citizen.registered",
            {"user_id": user.id, "username": user.username, "ward_id": user.ward_id},
            key=str(user.id),
        )
        log_activity(user.id, "CITIZEN_REGISTERED_BFF", "user", str(user.id))

        refresh = RefreshToken.for_user(user)
        resp = Response(
            {
                "user": UserPublicSerializer(user).data,
                "message": "Registration successful. Check your email for the verification OTP.",
            },
            status=status.HTTP_201_CREATED,
        )
        _set_auth_cookies(resp, str(refresh.access_token), str(refresh))
        return resp


class BffStaffRegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = MunicipalStaffRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        issue_otp(user, purpose="verify")
        publish_event(
            "municipal.staff.registration_submitted",
            {"user_id": user.id, "municipal_role": user.municipal_role},
            key=str(user.id),
        )
        log_activity(
            user.id,
            "MUNICIPAL_STAFF_REGISTRATION_SUBMITTED",
            "user",
            str(user.id),
            {"approval_status": user.staff_approval_status},
        )
        return Response(
            {
                "message": "Registration submitted. Verify your email, then wait for administrator approval.",
                "staff_approval_status": user.staff_approval_status,
            },
            status=status.HTTP_201_CREATED,
        )


class BffRefreshView(APIView):
    """Rotate httpOnly refresh cookie and issue fresh access cookie."""

    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        raw_refresh = request.COOKIES.get(REFRESH_COOKIE) or request.data.get("refresh")
        if not raw_refresh:
            return Response(
                {"error": {"code": "UNAUTHORIZED", "message": "Refresh session missing."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        try:
            old_refresh = RefreshToken(raw_refresh)
            user_id = old_refresh.get("user_id")
            user = User.objects.filter(pk=user_id, is_active=True, is_suspended=False).first()
            if not user:
                raise ValueError("Invalid user")
            old_refresh.blacklist()
            new_refresh = RefreshToken.for_user(user)
        except Exception:
            resp = Response(
                {"error": {"code": "UNAUTHORIZED", "message": "Session expired. Please sign in again."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            _clear_auth_cookies(resp)
            return resp

        resp = Response({"refreshed": True, "user": UserPublicSerializer(user).data})
        _set_auth_cookies(resp, str(new_refresh.access_token), str(new_refresh))
        return resp


class BffLogoutView(APIView):
    def post(self, request):
        raw_refresh = request.COOKIES.get(REFRESH_COOKIE) or request.data.get("refresh")
        if raw_refresh:
            try:
                RefreshToken(raw_refresh).blacklist()
            except Exception as exc:
                logging.getLogger(__name__).debug("BFF token blacklist skipped: %s", exc)
        log_activity(request.user.id, "BFF_LOGOUT", "user", str(request.user.id))
        resp = Response({"loggedOut": True})
        _clear_auth_cookies(resp)
        return resp


class BffSessionView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        if not request.user or not request.user.is_authenticated:
            return Response({"authenticated": False, "user": None})
        return Response({"authenticated": True, "user": UserPublicSerializer(request.user).data})


class BffWsTicketView(APIView):
    """Issue a single-use 30-second Redis WebSocket ticket so JWT never appears in WS URLs."""

    def post(self, request):
        ticket = secrets.token_urlsafe(32)
        cache.set(f"ws_ticket:{ticket}", request.user.id, timeout=30)
        return Response({"ticket": ticket, "expiresInSeconds": 30})


class BffCitizenBootstrapView(APIView):
    """Single-round-trip BFF payload for Citizen MFE."""

    permission_classes = [IsCitizen]

    def get(self, request):
        user = request.user
        level = get_citizen_level(user.lifetime_points)
        wards, categories, _ = _get_cached_reference_data(active_only=True)
        snaps = ContributionSnapSerializer(
            ContributionSnap.objects.filter(citizen=user).select_related("category", "ward", "reviewed_by")[:25], many=True
        ).data
        complaints = ComplaintSerializer(
            Complaint.objects.filter(citizen=user)
            .select_related("citizen", "ward", "department", "assigned_to")
            .prefetch_related("updates")[:25],
            many=True,
        ).data
        badges = CitizenBadgeSerializer(
            CitizenBadge.objects.filter(citizen=user).select_related("badge"), many=True
        ).data
        notifications = NotificationSerializer(
            Notification.objects.filter(recipient=user)[:30], many=True
        ).data
        pins_qs = MasterIssuePin.objects.select_related("category", "ward", "assigned_to").prefetch_related("subscribers")
        if user.ward_id:
            pins_qs = pins_qs.filter(Q(subscribers=user) | Q(ward_id=user.ward_id)).distinct()
        else:
            pins_qs = pins_qs.filter(subscribers=user).distinct()
        master_pins = MasterIssuePinSerializer(pins_qs[:30], many=True).data
        unscratched_count = ScratchCard.objects.filter(
            citizen=user, status=ScratchCard.STATUS_UNSCRATCHED
        ).count()
        verified_snaps = ContributionSnap.objects.filter(
            citizen=user, status__in=[ContributionSnap.STATUS_APPROVED, ContributionSnap.STATUS_REWARDED]
        ).count()
        gifts_redeemed = (
            GiftRedemption.objects.filter(citizen=user).exclude(status=GiftRedemption.STATUS_REJECTED).count()
        )

        return Response(
            {
                "profile": UserPublicSerializer(user).data,
                "summary": {
                    "totalPoints": user.total_points,
                    "lifetimePoints": user.lifetime_points,
                    "streakDays": user.current_streak_days,
                    "level": level,
                    "unscratchedCards": unscratched_count,
                    "totalSnaps": ContributionSnap.objects.filter(citizen=user).count(),
                    "verifiedSnaps": verified_snaps,
                    "giftsRedeemed": gifts_redeemed,
                    "badges": badges,
                },
                "wards": wards,
                "categories": categories,
                "snaps": snaps,
                "masterPins": master_pins,
                "complaints": complaints,
                "notifications": notifications,
            }
        )


class BffRewardsHubView(APIView):
    """Single-round-trip BFF payload for Rewards & Engagement MFE."""

    permission_classes = [IsCitizen]

    def get(self, request):
        user = request.user
        period = request.query_params.get("period", "monthly")
        ward_id = request.query_params.get("ward")
        since = timezone.now() - timedelta(days=30 if period == "monthly" else 365)

        cards = ScratchCardSerializer(ScratchCard.objects.filter(citizen=user)[:30], many=True).data
        gifts = GiftItemSerializer(GiftItem.objects.filter(is_active=True), many=True).data
        redemptions = GiftRedemptionSerializer(
            GiftRedemption.objects.filter(citizen=user).select_related("citizen", "gift")[:25], many=True
        ).data
        ledger = PointLedgerEntrySerializer(PointLedgerEntry.objects.filter(citizen=user)[:30], many=True).data

        citizens_qs = User.objects.filter(user_category=User.CATEGORY_CITIZEN, is_suspended=False).select_related("ward")
        if ward_id:
            citizens_qs = citizens_qs.filter(ward_id=ward_id)

        top_rows = (
            citizens_qs.annotate(
                period_points=Sum(
                    "point_ledger__points_delta",
                    filter=Q(point_ledger__points_delta__gt=0, point_ledger__created_at__gte=since),
                ),
                verified_snaps=Count(
                    "snaps",
                    filter=Q(
                        snaps__status__in=[ContributionSnap.STATUS_APPROVED, ContributionSnap.STATUS_REWARDED],
                        snaps__created_at__gte=since,
                    ),
                    distinct=True,
                ),
            )
            .order_by("-period_points", "-lifetime_points")[:15]
        )
        top_citizens = [
            {
                "rank": idx,
                "citizenId": c.id,
                "displayName": c.public_name,
                "wardName": c.ward.name if c.ward else "Unassigned",
                "periodPoints": c.period_points or 0,
                "lifetimePoints": c.lifetime_points,
                "verifiedSnaps": c.verified_snaps,
                "level": get_citizen_level(c.lifetime_points)["name"],
            }
            for idx, c in enumerate(top_rows, start=1)
        ]

        ward_rows = (
            Ward.objects.filter(is_active=True)
            .annotate(
                verified_snaps=Count(
                    "snaps",
                    filter=Q(
                        snaps__status__in=[ContributionSnap.STATUS_APPROVED, ContributionSnap.STATUS_REWARDED],
                        snaps__created_at__gte=since,
                    ),
                    distinct=True,
                ),
                points_earned=Sum("snaps__points_awarded", filter=Q(snaps__created_at__gte=since)),
            )
            .order_by("-points_earned", "-verified_snaps")[:10]
        )
        ward_rankings = [
            {
                "rank": idx,
                "wardId": w.id,
                "wardName": w.name,
                "wardCode": w.code,
                "verifiedSnaps": w.verified_snaps,
                "pointsEarned": w.points_earned or 0,
            }
            for idx, w in enumerate(ward_rows, start=1)
        ]

        return Response(
            {
                "balance": user.total_points,
                "lifetimePoints": user.lifetime_points,
                "scratchCards": cards,
                "gifts": gifts,
                "redemptions": redemptions,
                "ledger": ledger,
                "leaderboard": {"period": period, "topCitizens": top_citizens, "wardRankings": ward_rankings},
            }
        )


class BffAdminBootstrapView(APIView):
    """Single-round-trip BFF payload for Municipal Admin MFE, strictly scoped to role/dept/ward."""

    permission_classes = [IsMunicipalPersonnel]

    def get(self, request):
        user = request.user
        is_admin = user.municipal_role in ADMIN_ROLES

        complaints_qs = scope_queryset_for_user(
            Complaint.objects.select_related("citizen", "ward", "department", "assigned_to").prefetch_related("updates"),
            user,
        )
        snaps_qs = scope_queryset_for_user(
            ContributionSnap.objects.select_related("citizen", "category", "ward", "reviewed_by"),
            user,
            dept_field="ward",
            assignee_field="",
        )

        wards, categories, departments = _get_cached_reference_data(active_only=False)
        pins_qs = scope_queryset_for_user(
            MasterIssuePin.objects.select_related("category", "ward", "assigned_to").prefetch_related("subscribers"),
            user,
            citizen_field="subscribers",
            dept_field="ward",
            assignee_field="",
        )

        kpis = {
            "totalCitizens": User.objects.filter(user_category=User.CATEGORY_CITIZEN).count(),
            "activeEmployees": User.objects.filter(
                user_category=User.CATEGORY_MUNICIPAL,
                is_active=True,
                is_suspended=False,
            ).count(),
            "complaintsReceived": complaints_qs.count(),
            "pendingComplaints": complaints_qs.filter(
                status__in=[Complaint.STATUS_SUBMITTED, Complaint.STATUS_ASSIGNED, Complaint.STATUS_IN_PROGRESS]
            ).count(),
            "resolvedComplaints": complaints_qs.filter(status=Complaint.STATUS_RESOLVED).count(),
            "citizenContributions": snaps_qs.count(),
            "pendingSnapVerification": snaps_qs.filter(
                status__in=[ContributionSnap.STATUS_PENDING, ContributionSnap.STATUS_UNDER_REVIEW]
            ).count(),
            "approvedContributions": snaps_qs.filter(
                status__in=[ContributionSnap.STATUS_APPROVED, ContributionSnap.STATUS_REWARDED]
            ).count(),
            "totalRewardPointsDistributed": (
                PointLedgerEntry.objects.filter(points_delta__gt=0).aggregate(total=Sum("points_delta"))["total"] or 0
            ),
            "scratchCardsGenerated": ScratchCard.objects.count(),
            "rewardsRedeemed": GiftRedemption.objects.exclude(status=GiftRedemption.STATUS_REJECTED).count(),
            "availableGiftInventory": (
                GiftItem.objects.filter(is_active=True).aggregate(total=Sum("stock_quantity"))["total"] or 0
            ),
            "wardAnalytics": list(
                Ward.objects.annotate(
                    complaints_count=Count("complaints", distinct=True),
                    snaps_count=Count("snaps", distinct=True),
                    approved_snaps_count=Count("snaps", filter=Q(snaps__status=ContributionSnap.STATUS_REWARDED), distinct=True),
                ).values("id", "name", "code", "complaints_count", "snaps_count", "approved_snaps_count")
            ),
        }

        payload = {
            "profile": UserPublicSerializer(user).data,
            "kpis": kpis,
            "complaints": ComplaintSerializer(complaints_qs[:40], many=True).data,
            "snaps": ContributionSnapSerializer(snaps_qs[:40], many=True).data,
            "masterPins": MasterIssuePinSerializer(pins_qs[:40], many=True).data,
            "wards": wards,
            "departments": departments,
            "categories": categories,
            "gifts": GiftItemSerializer(GiftItem.objects.all(), many=True).data,
            "redemptions": GiftRedemptionSerializer(
                GiftRedemption.objects.select_related("citizen", "gift")[:30], many=True
            ).data,
            "policy": RewardPolicyConfigSerializer(get_active_policy()).data,
            "scratchTiers": ScratchCardRewardTierSerializer(ScratchCardRewardTier.objects.all(), many=True).data,
            "employees": (
                EmployeeAdminSerializer(
                    User.objects.filter(user_category=User.CATEGORY_MUNICIPAL).select_related("ward", "department")[:50],
                    many=True,
                ).data
                if is_admin
                else []
            ),
            "citizens": (
                UserPublicSerializer(
                    User.objects.filter(user_category=User.CATEGORY_CITIZEN).select_related("ward")[:50],
                    many=True,
                ).data
                if is_admin
                else []
            ),
            "operationalAlerts": (
                [
                    {
                        "id": a.id,
                        "alertName": a.alert_name,
                        "severity": a.severity,
                        "service": a.service,
                        "status": a.status,
                        "summary": a.summary,
                        "receivedAt": a.received_at,
                    }
                    for a in OperationalAlert.objects.all()[:25]
                ]
                if is_admin
                else []
            ),
        }
        return Response(payload)
