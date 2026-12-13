import uuid
from datetime import timedelta

from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsCitizen, IsSuperOrMunicipalAdmin
from apps.complaints.models import Complaint
from apps.contributions.models import ContributionSnap
from apps.core.mongo import log_audit
from apps.municipal.models import Ward

from .models import (
    Badge,
    CitizenBadge,
    GiftItem,
    GiftRedemption,
    PointLedgerEntry,
    ScratchCard,
    ScratchCardRewardTier,
)
from .serializers import (
    BadgeSerializer,
    CitizenBadgeSerializer,
    GiftItemSerializer,
    GiftRedemptionSerializer,
    PointLedgerEntrySerializer,
    RewardPolicyConfigSerializer,
    ScratchCardRewardTierSerializer,
    ScratchCardSerializer,
)
from .services import (
    claim_scratch_card,
    get_active_policy,
    get_citizen_level,
    redeem_gift,
    reveal_scratch_card,
)


class RewardSummaryView(APIView):
    def get(self, request):
        user = request.user
        level = get_citizen_level(user.lifetime_points)
        unscratched = ScratchCard.objects.filter(citizen=user, status=ScratchCard.STATUS_UNSCRATCHED).count()
        total_snaps = ContributionSnap.objects.filter(citizen=user).count()
        verified_snaps = ContributionSnap.objects.filter(
            citizen=user, status__in=[ContributionSnap.STATUS_APPROVED, ContributionSnap.STATUS_REWARDED]
        ).count()
        gifts_redeemed = GiftRedemption.objects.filter(citizen=user).exclude(status=GiftRedemption.STATUS_REJECTED).count()
        badges = CitizenBadgeSerializer(CitizenBadge.objects.filter(citizen=user).select_related("badge"), many=True).data

        return Response(
            {
                "totalPoints": user.total_points,
                "lifetimePoints": user.lifetime_points,
                "streakDays": user.current_streak_days,
                "level": level,
                "unscratchedCards": unscratched,
                "totalSnaps": total_snaps,
                "verifiedSnaps": verified_snaps,
                "giftsRedeemed": gifts_redeemed,
                "badges": badges,
            }
        )


class PointLedgerListView(generics.ListAPIView):
    serializer_class = PointLedgerEntrySerializer

    def get_queryset(self):
        return PointLedgerEntry.objects.filter(citizen=self.request.user)


class ScratchCardListView(generics.ListAPIView):
    serializer_class = ScratchCardSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        return ScratchCard.objects.filter(citizen=self.request.user)


class ScratchCardRevealView(APIView):
    permission_classes = [IsCitizen]

    def post(self, request, pk):
        try:
            card = reveal_scratch_card(pk, request.user)
        except ScratchCard.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Scratch card not found."}}, status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({"error": {"code": "CONFLICT", "message": str(exc)}}, status=status.HTTP_409_CONFLICT)
        return Response(ScratchCardSerializer(card).data)


class ScratchCardClaimView(APIView):
    permission_classes = [IsCitizen]

    def post(self, request, pk):
        try:
            card = claim_scratch_card(pk, request.user)
        except ScratchCard.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Scratch card not found."}}, status=status.HTTP_404_NOT_FOUND)
        except ValueError as exc:
            return Response({"error": {"code": "CONFLICT", "message": str(exc)}}, status=status.HTTP_409_CONFLICT)
        return Response(ScratchCardSerializer(card).data)


class GiftItemPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return request.user and request.user.is_authenticated
        return IsSuperOrMunicipalAdmin().has_permission(request, view)


class GiftItemViewSet(viewsets.ModelViewSet):
    serializer_class = GiftItemSerializer
    permission_classes = [GiftItemPermission]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["category", "is_active"]
    search_fields = ["name", "description", "category"]

    def get_queryset(self):
        if self.request.user.is_municipal:
            return GiftItem.objects.all()
        return GiftItem.objects.filter(is_active=True)


class GiftRedemptionListCreateView(generics.ListCreateAPIView):
    serializer_class = GiftRedemptionSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        if self.request.user.is_municipal:
            return GiftRedemption.objects.select_related("citizen", "gift")
        return GiftRedemption.objects.filter(citizen=self.request.user).select_related("citizen", "gift")

    def create(self, request, *args, **kwargs):
        if not request.user.is_citizen:
            return Response({"error": {"code": "FORBIDDEN", "message": "Only citizens can redeem gifts."}}, status=status.HTTP_403_FORBIDDEN)

        gift_id = request.data.get("gift_id") or request.data.get("gift")
        quantity = int(request.data.get("quantity", 1))
        idem_key = request.headers.get("Idempotency-Key") or str(uuid.uuid4())

        try:
            redemption = redeem_gift(request.user.id, int(gift_id), quantity, idem_key)
        except GiftItem.DoesNotExist:
            return Response({"error": {"code": "NOT_FOUND", "message": "Gift not found."}}, status=status.HTTP_404_NOT_FOUND)
        except (ValueError, TypeError) as exc:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": str(exc)}}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        return Response(GiftRedemptionSerializer(redemption).data, status=status.HTTP_201_CREATED)


class GiftRedemptionDecisionView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def post(self, request, pk):
        decision = (request.data.get("decision") or "").upper()
        note = request.data.get("delivery_note", "")
        if decision not in {"APPROVE", "DISTRIBUTE", "REJECT"}:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "decision must be APPROVE, DISTRIBUTE, or REJECT."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        with transaction.atomic():
            redemption = GiftRedemption.objects.select_for_update().select_related("citizen", "gift").filter(pk=pk).first()
            if not redemption:
                return Response({"error": {"code": "NOT_FOUND", "message": "Redemption not found."}}, status=status.HTTP_404_NOT_FOUND)

            if redemption.status in {GiftRedemption.STATUS_DISTRIBUTED, GiftRedemption.STATUS_REJECTED}:
                return Response({"error": {"code": "CONFLICT", "message": "Redemption already finalized."}}, status=status.HTTP_409_CONFLICT)

            if decision == "APPROVE":
                redemption.status = GiftRedemption.STATUS_CONFIRMED
            elif decision == "DISTRIBUTE":
                redemption.status = GiftRedemption.STATUS_DISTRIBUTED
            elif decision == "REJECT":
                redemption.status = GiftRedemption.STATUS_REJECTED
                # Refund points and restore gift stock atomically
                GiftItem.objects.filter(pk=redemption.gift_id).update(stock_quantity=F("stock_quantity") + redemption.quantity)
                citizen = User.objects.select_for_update().get(pk=redemption.citizen_id)
                citizen.total_points += redemption.points_spent
                citizen.save(update_fields=["total_points", "updated_at"])
                PointLedgerEntry.objects.create(
                    citizen=citizen,
                    entry_type=PointLedgerEntry.TYPE_ADJUST,
                    points_delta=redemption.points_spent,
                    balance_after=citizen.total_points,
                    source_type="GIFT_REFUND",
                    source_id=str(redemption.id),
                    idempotency_key=f"redeem-refund:{redemption.id}",
                    description=f"Refund for rejected redemption {redemption.reference_code}",
                )

            redemption.delivery_note = note
            redemption.processed_by = request.user
            redemption.save()

        log_audit(request.user.id, request.user.municipal_role, f"REDEMPTION_{decision}", str(redemption.id))
        return Response(GiftRedemptionSerializer(redemption).data)


class LeaderboardView(APIView):
    """Privacy-safe ward and municipal leaderboards (never exposes PII)."""

    def get(self, request):
        period = request.query_params.get("period", "monthly")
        ward_id = request.query_params.get("ward")

        now = timezone.now()
        since = now - timedelta(days=30) if period == "monthly" else now - timedelta(days=365)

        citizens_qs = User.objects.filter(user_category=User.CATEGORY_CITIZEN, is_suspended=False).select_related("ward")
        if ward_id:
            citizens_qs = citizens_qs.filter(ward_id=ward_id)

        top_citizens = []
        rows = (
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
            .order_by("-period_points", "-lifetime_points")[:20]
        )

        for idx, c in enumerate(rows, start=1):
            lvl = get_citizen_level(c.lifetime_points)
            top_citizens.append(
                {
                    "rank": idx,
                    "citizenId": c.id,
                    "displayName": c.public_name,
                    "wardName": c.ward.name if c.ward else "Unassigned",
                    "periodPoints": c.period_points or 0,
                    "lifetimePoints": c.lifetime_points,
                    "verifiedSnaps": c.verified_snaps,
                    "level": lvl["name"],
                }
            )

        ward_rankings = []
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
                points_earned=Sum(
                    "snaps__points_awarded",
                    filter=Q(snaps__created_at__gte=since),
                ),
            )
            .order_by("-points_earned", "-verified_snaps")[:15]
        )
        for idx, w in enumerate(ward_rows, start=1):
            ward_rankings.append(
                {
                    "rank": idx,
                    "wardId": w.id,
                    "wardName": w.name,
                    "wardCode": w.code,
                    "verifiedSnaps": w.verified_snaps,
                    "pointsEarned": w.points_earned or 0,
                }
            )

        return Response({"period": period, "topCitizens": top_citizens, "wardRankings": ward_rankings})


class RewardPolicyView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def get(self, request):
        return Response(RewardPolicyConfigSerializer(get_active_policy()).data)

    def put(self, request):
        policy = get_active_policy()
        serializer = RewardPolicyConfigSerializer(policy, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_audit(request.user.id, request.user.municipal_role, "UPDATE_REWARD_POLICY", str(policy.id), serializer.data)
        return Response(serializer.data)


class ScratchTierViewSet(viewsets.ModelViewSet):
    queryset = ScratchCardRewardTier.objects.all()
    serializer_class = ScratchCardRewardTierSerializer
    permission_classes = [IsSuperOrMunicipalAdmin]


class BadgeListView(generics.ListAPIView):
    queryset = Badge.objects.all()
    serializer_class = BadgeSerializer


class AdminAnalyticsView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def get(self, request):
        total_citizens = User.objects.filter(user_category=User.CATEGORY_CITIZEN).count()
        active_employees = User.objects.filter(user_category=User.CATEGORY_MUNICIPAL, is_suspended=False).count()

        complaints_total = Complaint.objects.count()
        complaints_pending = Complaint.objects.filter(
            status__in=[Complaint.STATUS_SUBMITTED, Complaint.STATUS_ASSIGNED, Complaint.STATUS_IN_PROGRESS]
        ).count()
        complaints_resolved = Complaint.objects.filter(status=Complaint.STATUS_RESOLVED).count()

        snaps_total = ContributionSnap.objects.count()
        snaps_pending = ContributionSnap.objects.filter(
            status__in=[ContributionSnap.STATUS_PENDING, ContributionSnap.STATUS_UNDER_REVIEW]
        ).count()
        snaps_approved = ContributionSnap.objects.filter(
            status__in=[ContributionSnap.STATUS_APPROVED, ContributionSnap.STATUS_REWARDED]
        ).count()

        points_distributed = (
            PointLedgerEntry.objects.filter(points_delta__gt=0).aggregate(total=Sum("points_delta"))["total"] or 0
        )
        scratch_cards_generated = ScratchCard.objects.count()
        rewards_redeemed = GiftRedemption.objects.exclude(status=GiftRedemption.STATUS_REJECTED).count()
        gift_stock_total = GiftItem.objects.filter(is_active=True).aggregate(total=Sum("stock_quantity"))["total"] or 0

        ward_analytics = list(
            Ward.objects.annotate(
                complaints_count=Count("complaints", distinct=True),
                snaps_count=Count("snaps", distinct=True),
                approved_snaps_count=Count("snaps", filter=Q(snaps__status=ContributionSnap.STATUS_REWARDED), distinct=True),
            ).values("id", "name", "code", "complaints_count", "snaps_count", "approved_snaps_count")
        )

        return Response(
            {
                "totalCitizens": total_citizens,
                "activeEmployees": active_employees,
                "complaintsReceived": complaints_total,
                "pendingComplaints": complaints_pending,
                "resolvedComplaints": complaints_resolved,
                "citizenContributions": snaps_total,
                "pendingSnapVerification": snaps_pending,
                "approvedContributions": snaps_approved,
                "totalRewardPointsDistributed": points_distributed,
                "scratchCardsGenerated": scratch_cards_generated,
                "rewardsRedeemed": rewards_redeemed,
                "availableGiftInventory": gift_stock_total,
                "wardAnalytics": ward_analytics,
            }
        )
