from rest_framework import serializers

from .models import Complaint, ComplaintUpdate


class ComplaintUpdateSerializer(serializers.ModelSerializer):
    actorName = serializers.CharField(source="actor.username", read_only=True, default="system")

    class Meta:
        model = ComplaintUpdate
        fields = ["id", "actorName", "from_status", "to_status", "note", "created_at"]


class ComplaintSerializer(serializers.ModelSerializer):
    citizenName = serializers.CharField(source="citizen.public_name", read_only=True)
    wardName = serializers.CharField(source="ward.name", read_only=True)
    departmentName = serializers.CharField(source="department.name", read_only=True, default=None)
    assignedToName = serializers.CharField(source="assigned_to.username", read_only=True, default=None)
    updates = ComplaintUpdateSerializer(many=True, read_only=True)

    class Meta:
        model = Complaint
        fields = [
            "id",
            "reference_code",
            "citizen",
            "citizenName",
            "ward",
            "wardName",
            "department",
            "departmentName",
            "assigned_to",
            "assignedToName",
            "title",
            "description",
            "category",
            "location_text",
            "latitude",
            "longitude",
            "priority",
            "status",
            "photo",
            "resolution_notes",
            "updates",
            "created_at",
            "updated_at",
            "resolved_at",
        ]
        read_only_fields = [
            "id",
            "reference_code",
            "citizen",
            "assigned_to",
            "status",
            "resolution_notes",
            "created_at",
            "updated_at",
            "resolved_at",
        ]

    def validate(self, attrs):
        latitude = attrs.get("latitude", getattr(self.instance, "latitude", None))
        longitude = attrs.get("longitude", getattr(self.instance, "longitude", None))
        if (latitude is None) != (longitude is None):
            raise serializers.ValidationError("Latitude and longitude must be provided together.")
        if latitude is not None and not -90 <= latitude <= 90:
            raise serializers.ValidationError({"latitude": "Latitude must be between -90 and 90."})
        if longitude is not None and not -180 <= longitude <= 180:
            raise serializers.ValidationError({"longitude": "Longitude must be between -180 and 180."})
        return attrs
