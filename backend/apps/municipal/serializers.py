from rest_framework import serializers

from .models import Department, Ward


class DepartmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Department
        fields = ["id", "name", "code", "description", "is_active", "created_at"]
        read_only_fields = ["id", "created_at"]


class WardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ward
        fields = ["id", "name", "code", "zone", "city", "is_active", "is_snap_eligible", "created_at"]
        read_only_fields = ["id", "created_at"]
