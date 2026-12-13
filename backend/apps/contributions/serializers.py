from rest_framework import serializers

from .models import ContributionCategory, ContributionSnap, MasterIssuePin


class ContributionCategorySerializer(serializers.ModelSerializer):
    eligibleWardIds = serializers.PrimaryKeyRelatedField(
        source="eligible_wards", many=True, read_only=True
    )

    class Meta:
        model = ContributionCategory
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "default_points",
            "default_severity",
            "daily_limit_per_user",
            "monthly_limit_per_user",
            "requires_gps",
            "requires_evidence_note",
            "eligibleWardIds",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class MasterIssuePinSerializer(serializers.ModelSerializer):
    categoryName = serializers.CharField(source="category.name", read_only=True)
    categorySlug = serializers.CharField(source="category.slug", read_only=True)
    wardName = serializers.CharField(source="ward.name", read_only=True)
    wardCode = serializers.CharField(source="ward.code", read_only=True)
    assignedToName = serializers.CharField(source="assigned_to.username", read_only=True, default=None)
    subscriberCount = serializers.SerializerMethodField()

    class Meta:
        model = MasterIssuePin
        fields = [
            "id",
            "pin_code",
            "category",
            "categoryName",
            "categorySlug",
            "ward",
            "wardName",
            "wardCode",
            "landmark",
            "latitude",
            "longitude",
            "severity",
            "priority_score",
            "report_count",
            "status",
            "assigned_van",
            "assigned_to",
            "assignedToName",
            "before_photo",
            "after_photo",
            "resolution_note",
            "citizen_confirmed",
            "subscriberCount",
            "created_at",
            "updated_at",
            "resolved_at",
        ]

    def get_subscriberCount(self, obj) -> int:
        return obj.subscribers.count()


class ContributionSnapSerializer(serializers.ModelSerializer):
    citizenName = serializers.CharField(source="citizen.public_name", read_only=True)
    categoryName = serializers.CharField(source="category.name", read_only=True)
    wardName = serializers.CharField(source="ward.name", read_only=True)
    reviewedByName = serializers.CharField(source="reviewed_by.username", read_only=True, default=None)
    pinCode = serializers.CharField(source="master_pin.pin_code", read_only=True, default=None)

    class Meta:
        model = ContributionSnap
        fields = [
            "id",
            "reference_code",
            "citizen",
            "citizenName",
            "category",
            "categoryName",
            "ward",
            "wardName",
            "master_pin",
            "pinCode",
            "title",
            "description",
            "location_text",
            "image",
            "gps_consent",
            "latitude",
            "longitude",
            "status",
            "is_flagged_suspicious",
            "suspicious_reason",
            "reviewed_by",
            "reviewedByName",
            "review_notes",
            "reviewed_at",
            "points_awarded",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "reference_code",
            "citizen",
            "master_pin",
            "status",
            "is_flagged_suspicious",
            "suspicious_reason",
            "reviewed_by",
            "review_notes",
            "reviewed_at",
            "points_awarded",
            "created_at",
            "updated_at",
        ]
