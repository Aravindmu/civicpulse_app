from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, permissions, status, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.permissions import (
    IsCitizen,
    IsMunicipalPersonnel,
    IsSnapVerifier,
    IsSuperOrMunicipalAdmin,
    scope_queryset_for_user,
)
from apps.accounts.models import User
from apps.core.kafka import publish_event
from apps.core.metrics import SNAPS_SUBMITTED_TOTAL
from apps.core.mongo import log_activity, log_audit, store_contribution_metadata
from apps.notifications.models import Notification
from apps.notifications.tasks import create_and_push_notification

from .geo import find_nearby_open_pin, index_pin_in_redis
from .image_utils import compute_phash_distance, validate_and_compress_snap
from .models import ContributionCategory, ContributionSnap, MasterIssuePin
from .serializers import (
    ContributionCategorySerializer,
    ContributionSnapSerializer,
    MasterIssuePinSerializer,
)

SEVERITY_BASE_SCORE = {
    ContributionCategory.SEVERITY_CRITICAL: 95,
    ContributionCategory.SEVERITY_HIGH: 78,
    ContributionCategory.SEVERITY_MEDIUM: 62,
    ContributionCategory.SEVERITY_LOW: 45,
}


class CategoryPermission(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return request.user and request.user.is_authenticated
        return IsSuperOrMunicipalAdmin().has_permission(request, view)


class ContributionCategoryViewSet(viewsets.ModelViewSet):
    queryset = ContributionCategory.objects.prefetch_related("eligible_wards").all()
    serializer_class = ContributionCategorySerializer
    permission_classes = [CategoryPermission]
    filterset_fields = ["is_active"]

    def perform_create(self, serializer):
        obj = serializer.save()
        ward_ids = self.request.data.get("eligible_ward_ids")
        if isinstance(ward_ids, list):
            obj.eligible_wards.set(ward_ids)
        log_audit(self.request.user.id, self.request.user.municipal_role, "CREATE_SNAP_CATEGORY", str(obj.id))

    def perform_update(self, serializer):
        obj = serializer.save()
        ward_ids = self.request.data.get("eligible_ward_ids")
        if isinstance(ward_ids, list):
            obj.eligible_wards.set(ward_ids)
        log_audit(self.request.user.id, self.request.user.municipal_role, "UPDATE_SNAP_CATEGORY", str(obj.id))


class ProximityCheckView(APIView):
    """Real-time 50-meter geo-deduplication check before citizen snap submission."""

    def get(self, request):
        try:
            lat = float(request.query_params.get("lat"))
            lng = float(request.query_params.get("lng"))
            category_id = int(request.query_params.get("category"))
        except (TypeError, ValueError):
            return Response({"match": False, "distanceMeters": None, "masterPin": None})

        pin, dist = find_nearby_open_pin(lat, lng, category_id)
        if not pin:
            return Response({"match": False, "distanceMeters": None, "masterPin": None})
        return Response(
            {
                "match": True,
                "distanceMeters": dist,
                "masterPin": MasterIssuePinSerializer(pin).data,
            }
        )


class ContributionSnapListCreateView(generics.ListCreateAPIView):
    serializer_class = ContributionSnapSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["status", "category", "ward", "is_flagged_suspicious"]
    search_fields = ["reference_code", "title", "description", "location_text"]

    def get_throttles(self):
        if self.request.method == "POST":
            self.throttle_scope = "snap_upload"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        qs = ContributionSnap.objects.select_related("citizen", "category", "ward", "reviewed_by", "master_pin")
        return scope_queryset_for_user(qs, self.request.user, dept_field="ward", assignee_field="")

    def create(self, request, *args, **kwargs):
        user = request.user
        if user.is_suspended:
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Suspended accounts cannot submit snaps."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        category = serializer.validated_data["category"]
        ward = serializer.validated_data["ward"]

        if not category.is_active:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Selected category is inactive."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        if not ward.is_active or not ward.is_snap_eligible:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Selected ward is not eligible for snap contributions."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        eligible_wards = category.eligible_wards.all()
        if eligible_wards.exists() and not eligible_wards.filter(pk=ward.pk).exists():
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Category is not enabled for this ward."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        gps_consent = bool(serializer.validated_data.get("gps_consent", False))
        lat = serializer.validated_data.get("latitude")
        lng = serializer.validated_data.get("longitude")
        if category.requires_gps and (not gps_consent or lat is None or lng is None):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "GPS coordinates with consent are required for this category."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        if not gps_consent:
            lat = None
            lng = None

        now = timezone.now()
        daily_count = ContributionSnap.objects.filter(
            citizen=user, category=category, created_at__date=now.date()
        ).exclude(status=ContributionSnap.STATUS_REJECTED).count()
        if daily_count >= category.daily_limit_per_user:
            return Response(
                {"error": {"code": "RATE_LIMIT_EXCEEDED", "message": "Daily contribution limit reached for this category."}},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        monthly_count = ContributionSnap.objects.filter(
            citizen=user,
            category=category,
            created_at__year=now.year,
            created_at__month=now.month,
        ).exclude(status=ContributionSnap.STATUS_REJECTED).count()
        if monthly_count >= category.monthly_limit_per_user:
            return Response(
                {"error": {"code": "RATE_LIMIT_EXCEEDED", "message": "Monthly contribution limit reached for this category."}},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        uploaded_image = request.FILES.get("image")
        if not uploaded_image:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Image file is required."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        try:
            compressed_file, img_meta = validate_and_compress_snap(uploaded_image)
        except ValueError as exc:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": str(exc)}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        sha256 = img_meta["sha256"]
        phash = img_meta["phash"]

        if ContributionSnap.objects.filter(image_sha256=sha256).exclude(status=ContributionSnap.STATUS_REJECTED).exists():
            SNAPS_SUBMITTED_TOTAL.labels(status="duplicate_rejected").inc()
            return Response(
                {"error": {"code": "CONFLICT", "message": "Duplicate image detected. This photo has already been submitted."}},
                status=status.HTTP_409_CONFLICT,
            )

        is_suspicious = False
        suspicious_reason = ""
        recent_hashes = ContributionSnap.objects.exclude(status=ContributionSnap.STATUS_REJECTED).values_list("id", "image_phash")[:250]
        for existing_id, existing_phash in recent_hashes:
            if compute_phash_distance(phash, existing_phash) <= 4:
                is_suspicious = True
                suspicious_reason = f"Visually similar to snap #{existing_id}"
                break

        # 50-meter geo-cluster matching when coordinates are attached
        master_pin = None
        cluster_distance = None
        if lat is not None and lng is not None:
            nearby_pin, dist_m = find_nearby_open_pin(float(lat), float(lng), category.id)
            if nearby_pin:
                with transaction.atomic():
                    master_pin = MasterIssuePin.objects.select_for_update().get(pk=nearby_pin.pk)
                    master_pin.report_count += 1
                    master_pin.priority_score = min(100, master_pin.priority_score + 2)
                    master_pin.save(update_fields=["report_count", "priority_score", "updated_at"])
                    master_pin.subscribers.add(user)
                cluster_distance = dist_m
            else:
                master_pin = MasterIssuePin.objects.create(
                    category=category,
                    ward=ward,
                    landmark=serializer.validated_data["location_text"],
                    latitude=lat,
                    longitude=lng,
                    severity=category.default_severity,
                    priority_score=SEVERITY_BASE_SCORE.get(category.default_severity, 70),
                    before_photo=compressed_file,
                )
                master_pin.subscribers.add(user)
                index_pin_in_redis(master_pin)

        snap = ContributionSnap.objects.create(
            citizen=user,
            category=category,
            ward=ward,
            master_pin=master_pin,
            title=serializer.validated_data["title"],
            description=serializer.validated_data["description"],
            location_text=serializer.validated_data["location_text"],
            image=compressed_file,
            image_sha256=sha256,
            image_phash=phash,
            gps_consent=gps_consent,
            latitude=lat,
            longitude=lng,
            status=ContributionSnap.STATUS_PENDING,
            is_flagged_suspicious=is_suspicious,
            suspicious_reason=suspicious_reason,
        )

        store_contribution_metadata(
            snap.id,
            {
                **img_meta,
                "gps_consent": gps_consent,
                "flagged_suspicious": is_suspicious,
                "suspicious_reason": suspicious_reason,
                "master_pin_id": master_pin.id if master_pin else None,
                "cluster_distance_m": cluster_distance,
            },
        )
        SNAPS_SUBMITTED_TOTAL.labels(status="pending").inc()
        publish_event(
            "snap.submitted",
            {
                "snap_id": snap.id,
                "reference_code": snap.reference_code,
                "citizen_id": user.id,
                "category_id": category.id,
                "ward_id": ward.id,
                "master_pin_code": master_pin.pin_code if master_pin else None,
                "is_flagged_suspicious": is_suspicious,
            },
            key=str(snap.id),
        )
        log_activity(user.id, "SNAP_SUBMITTED", "snap", str(snap.id), {"reference": snap.reference_code})

        return Response(self.get_serializer(snap).data, status=status.HTTP_201_CREATED)


class ContributionSnapDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = ContributionSnapSerializer

    def get_queryset(self):
        qs = ContributionSnap.objects.select_related("citizen", "category", "ward", "reviewed_by", "master_pin")
        return scope_queryset_for_user(qs, self.request.user, dept_field="ward", assignee_field="")

    def destroy(self, request, *args, **kwargs):
        user = request.user
        if user.user_category != User.CATEGORY_CITIZEN:
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "Only residents can delete their own snaps."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        snap = self.get_queryset().filter(pk=kwargs["pk"], citizen=user).first()
        if not snap:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Snap not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if snap.status != ContributionSnap.STATUS_PENDING:
            return Response(
                {"error": {"code": "CONFLICT", "message": "A snap can only be deleted before it enters review."}},
                status=status.HTTP_409_CONFLICT,
            )
        if timezone.now() > snap.created_at + timedelta(hours=1):
            return Response(
                {"error": {"code": "DELETION_WINDOW_EXPIRED", "message": "Snaps can only be deleted within one hour of submission."}},
                status=status.HTTP_410_GONE,
            )

        image = snap.image
        with transaction.atomic():
            snap.delete()
            if image:
                transaction.on_commit(lambda: image.delete(save=False))

        log_activity(user.id, "SNAP_DELETED", "snap", str(kwargs["pk"]))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ContributionSnapReviewView(APIView):
    permission_classes = [IsSnapVerifier]

    def post(self, request, pk):
        user = request.user
        snap = scope_queryset_for_user(
            ContributionSnap.objects.select_related("citizen", "category", "ward"),
            user,
            dept_field="ward",
            assignee_field="",
        ).filter(pk=pk).first()

        if not snap:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Snap contribution not found in your scope."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        action = (request.data.get("action") or "").upper()
        notes = request.data.get("review_notes", "")

        if action not in {"START_REVIEW", "APPROVE", "REJECT"}:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "action must be START_REVIEW, APPROVE, or REJECT."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        if snap.status in {ContributionSnap.STATUS_REJECTED, ContributionSnap.STATUS_REWARDED}:
            return Response(
                {"error": {"code": "CONFLICT", "message": f"Snap is already finalized ({snap.status})."}},
                status=status.HTTP_409_CONFLICT,
            )

        if action == "START_REVIEW":
            snap.status = ContributionSnap.STATUS_UNDER_REVIEW
            snap.reviewed_by = user
            snap.review_notes = notes
            snap.save(update_fields=["status", "reviewed_by", "review_notes", "updated_at"])
            return Response(ContributionSnapSerializer(snap).data)

        if action == "REJECT":
            snap.status = ContributionSnap.STATUS_REJECTED
            snap.reviewed_by = user
            snap.review_notes = notes or "Contribution did not meet verification criteria."
            snap.reviewed_at = timezone.now()
            snap.save(update_fields=["status", "reviewed_by", "review_notes", "reviewed_at", "updated_at"])
            SNAPS_SUBMITTED_TOTAL.labels(status="rejected").inc()
            publish_event(
                "snap.verified",
                {
                    "snap_id": snap.id,
                    "reference_code": snap.reference_code,
                    "citizen_id": snap.citizen_id,
                    "status": snap.status,
                    "points_awarded": 0,
                    "review_notes": snap.review_notes,
                },
                key=str(snap.id),
            )
            log_audit(user.id, user.municipal_role, "REJECT_SNAP", str(snap.id), {"notes": snap.review_notes})
            return Response(ContributionSnapSerializer(snap).data)

        from apps.rewards.services import award_points_for_snap

        with transaction.atomic():
            locked_snap = ContributionSnap.objects.select_for_update().select_related("citizen", "category").get(pk=snap.pk)
            if locked_snap.status == ContributionSnap.STATUS_REWARDED:
                return Response(ContributionSnapSerializer(locked_snap).data)

            locked_snap.status = ContributionSnap.STATUS_APPROVED
            locked_snap.reviewed_by = user
            locked_snap.review_notes = notes or "Verified and approved."
            locked_snap.reviewed_at = timezone.now()
            locked_snap.save(update_fields=["status", "reviewed_by", "review_notes", "reviewed_at", "updated_at"])

            points = award_points_for_snap(locked_snap)
            locked_snap.points_awarded = points
            locked_snap.status = ContributionSnap.STATUS_REWARDED
            locked_snap.save(update_fields=["points_awarded", "status", "updated_at"])

        SNAPS_SUBMITTED_TOTAL.labels(status="rewarded").inc()
        publish_event(
            "snap.verified",
            {
                "snap_id": locked_snap.id,
                "reference_code": locked_snap.reference_code,
                "citizen_id": locked_snap.citizen_id,
                "status": locked_snap.status,
                "points_awarded": points,
                "review_notes": locked_snap.review_notes,
            },
            key=str(locked_snap.id),
        )
        log_audit(user.id, user.municipal_role, "APPROVE_SNAP", str(locked_snap.id), {"points": points})
        return Response(ContributionSnapSerializer(locked_snap).data)


class MasterIssuePinListView(generics.ListAPIView):
    serializer_class = MasterIssuePinSerializer
    filterset_fields = ["status", "severity", "ward", "category"]

    def get_queryset(self):
        user = self.request.user
        qs = MasterIssuePin.objects.select_related("category", "ward", "assigned_to").prefetch_related("subscribers")
        if user.is_municipal:
            return scope_queryset_for_user(qs, user, citizen_field="subscribers", dept_field="ward", assignee_field="")
        if user.ward_id:
            return qs.filter(Q(subscribers=user) | Q(ward_id=user.ward_id)).distinct()
        return qs.filter(subscribers=user).distinct()


class MasterIssuePinDispatchView(APIView):
    permission_classes = [IsMunicipalPersonnel]

    def post(self, request, pk):
        pin = MasterIssuePin.objects.filter(pk=pk).first()
        if not pin:
            return Response({"error": {"code": "NOT_FOUND", "message": "Master pin not found."}}, status=status.HTTP_404_NOT_FOUND)

        van = (request.data.get("assigned_van") or "").strip()
        if not van:
            return Response({"error": {"code": "VALIDATION_ERROR", "message": "assigned_van is required."}}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        pin.assigned_van = van
        pin.status = MasterIssuePin.STATUS_DISPATCHED
        pin.save(update_fields=["assigned_van", "status", "updated_at"])

        for uid in pin.subscribers.values_list("id", flat=True):
            create_and_push_notification(
                recipient_id=uid,
                category=Notification.CAT_SNAP,
                title=f"Crew Dispatched ({pin.pin_code})",
                message=f"{van} dispatched to {pin.category.name} at {pin.landmark}.",
                payload={"pin_id": pin.id, "pin_code": pin.pin_code},
            )
        log_audit(request.user.id, request.user.municipal_role, "DISPATCH_PIN", str(pin.id), {"van": van})
        return Response(MasterIssuePinSerializer(pin).data)


class MasterIssuePinResolveView(APIView):
    permission_classes = [IsMunicipalPersonnel]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request, pk):
        pin = MasterIssuePin.objects.filter(pk=pk).select_related("category").first()
        if not pin:
            return Response({"error": {"code": "NOT_FOUND", "message": "Master pin not found."}}, status=status.HTTP_404_NOT_FOUND)

        note = (request.data.get("resolution_note") or "Field repair completed and verified.").strip()
        after_img = request.FILES.get("after_photo")
        if after_img:
            try:
                compressed, _ = validate_and_compress_snap(after_img)
                pin.after_photo = compressed
            except ValueError as exc:
                return Response({"error": {"code": "VALIDATION_ERROR", "message": str(exc)}}, status=status.HTTP_422_UNPROCESSABLE_ENTITY)

        pin.resolution_note = note
        pin.status = MasterIssuePin.STATUS_RESOLVED
        pin.resolved_at = timezone.now()
        pin.save()
        index_pin_in_redis(pin)

        for uid in pin.subscribers.values_list("id", flat=True):
            create_and_push_notification(
                recipient_id=uid,
                category=Notification.CAT_SNAP,
                title=f"Issue Resolved — Before/After Ready ({pin.pin_code})",
                message=f"{pin.category.name} at {pin.landmark} is fixed. Open Before/After Proof to confirm.",
                payload={"pin_id": pin.id, "pin_code": pin.pin_code},
            )
        log_audit(request.user.id, request.user.municipal_role, "RESOLVE_PIN", str(pin.id), {"note": note})
        return Response(MasterIssuePinSerializer(pin).data)


class MasterIssuePinConfirmView(APIView):
    """Citizen confirms Before/After repair proof and earns +5 bonus civic verification points."""

    permission_classes = [IsCitizen]

    def post(self, request, pk):
        pin = MasterIssuePin.objects.filter(pk=pk, status=MasterIssuePin.STATUS_RESOLVED).first()
        if not pin:
            return Response({"error": {"code": "NOT_FOUND", "message": "Resolved master pin not found."}}, status=status.HTTP_404_NOT_FOUND)

        if not pin.subscribers.filter(pk=request.user.pk).exists() and pin.ward_id != request.user.ward_id:
            return Response({"error": {"code": "FORBIDDEN", "message": "Only subscribed or ward citizens can confirm closure."}}, status=status.HTTP_403_FORBIDDEN)

        pin.citizen_confirmed = True
        pin.confirmed_by = request.user
        pin.save(update_fields=["citizen_confirmed", "confirmed_by", "updated_at"])

        from apps.rewards.models import PointLedgerEntry
        from apps.rewards.services import credit_points

        credit_points(
            citizen_id=request.user.id,
            points=5,
            entry_type=PointLedgerEntry.TYPE_BONUS,
            source_type="PIN_CONFIRMATION",
            source_id=str(pin.id),
            idempotency_key=f"pin-confirm:{pin.id}:{request.user.id}",
            description=f"Verified closure sign-off for {pin.pin_code}",
        )
        return Response(MasterIssuePinSerializer(pin).data)
