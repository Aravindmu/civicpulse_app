import hashlib

from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from apps.municipal.models import Department, Ward

from .models import LoginHistory, MunicipalStaffInvitation, RolePermissionPolicy, User


class UserPublicSerializer(serializers.ModelSerializer):
    wardName = serializers.CharField(source="ward.name", read_only=True, default=None)
    departmentName = serializers.CharField(source="department.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "phone",
            "display_name",
            "user_category",
            "municipal_role",
            "ward",
            "wardName",
            "department",
            "departmentName",
            "employee_code",
            "address_line",
            "is_verified",
            "is_suspended",
            "is_public_on_leaderboard",
            "show_avatar_publicly",
            "total_points",
            "lifetime_points",
            "current_streak_days",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "user_category",
            "municipal_role",
            "employee_code",
            "is_verified",
            "is_suspended",
            "total_points",
            "lifetime_points",
            "current_streak_days",
            "created_at",
        ]


class CitizenRegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    ward = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.filter(is_active=True), required=False, allow_null=True)

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "password",
            "first_name",
            "last_name",
            "phone",
            "display_name",
            "ward",
            "address_line",
        ]

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        # Security boundary: public registration NEVER assigns municipal roles or staff privileges.
        user = User(
            **validated_data,
            user_category=User.CATEGORY_CITIZEN,
            municipal_role="",
            is_staff=False,
            is_superuser=False,
            is_verified=False,
        )
        user.set_password(password)
        user.save()
        return user


class EmployeeCreateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    municipal_role = serializers.ChoiceField(choices=[c for c in User.MUNICIPAL_ROLE_CHOICES if c[0]])
    ward = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.all(), required=False, allow_null=True)
    department = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all(), required=False, allow_null=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "password",
            "first_name",
            "last_name",
            "phone",
            "municipal_role",
            "ward",
            "department",
            "employee_code",
        ]
        read_only_fields = ["id"]

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User(
            **validated_data,
            user_category=User.CATEGORY_MUNICIPAL,
            staff_approval_status=User.STAFF_APPROVAL_APPROVED,
            is_verified=True,
            is_staff=validated_data.get("municipal_role") in {User.ROLE_SUPER_ADMIN, User.ROLE_MUNICIPAL_ADMIN},
        )
        user.set_password(password)
        user.save()
        return user


class EmployeeAdminSerializer(UserPublicSerializer):
    class Meta(UserPublicSerializer.Meta):
        fields = UserPublicSerializer.Meta.fields + ["is_active", "staff_approval_status"]
        read_only_fields = UserPublicSerializer.Meta.read_only_fields + ["is_active", "staff_approval_status"]


class MunicipalStaffInvitationCreateSerializer(serializers.ModelSerializer):
    municipal_role = serializers.ChoiceField(
        choices=[choice for choice in User.MUNICIPAL_ROLE_CHOICES if choice[0] not in {"", User.ROLE_SUPER_ADMIN}]
    )
    ward = serializers.PrimaryKeyRelatedField(queryset=Ward.objects.all(), required=False, allow_null=True)
    department = serializers.PrimaryKeyRelatedField(queryset=Department.objects.all(), required=False, allow_null=True)

    class Meta:
        model = MunicipalStaffInvitation
        fields = ["email", "municipal_role", "ward", "department"]

    def validate_email(self, value):
        normalized_email = value.strip().lower()
        if User.objects.filter(email__iexact=normalized_email).exists():
            raise serializers.ValidationError("An account already uses this email address.")
        return normalized_email


class MunicipalStaffRegisterSerializer(serializers.Serializer):
    invitation_code = serializers.CharField(write_only=True, max_length=100)
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    phone = serializers.CharField(max_length=20, required=False, allow_blank=True)

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate(self, attrs):
        email = attrs["email"].strip().lower()
        username = attrs["username"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError({"email": "An account already uses this email address."})
        if User.objects.filter(username__iexact=username).exists():
            raise serializers.ValidationError({"username": "This username is already taken."})

        code_hash = hashlib.sha256(attrs["invitation_code"].encode("utf-8")).hexdigest()
        invitation = MunicipalStaffInvitation.objects.filter(code_hash=code_hash).first()
        if not invitation or invitation.redeemed_at or invitation.expires_at <= timezone.now():
            raise serializers.ValidationError({"invitation_code": "This invitation is invalid, expired, or already used."})
        if invitation.email.lower() != email:
            raise serializers.ValidationError({"email": "Use the email address this invitation was issued to."})

        attrs["email"] = email
        attrs["username"] = username
        attrs["invitation"] = invitation
        return attrs

    def create(self, validated_data):
        invitation = validated_data.pop("invitation")
        validated_data.pop("invitation_code")
        password = validated_data.pop("password")

        with transaction.atomic():
            invitation = MunicipalStaffInvitation.objects.select_for_update().get(pk=invitation.pk)
            if invitation.redeemed_at or invitation.expires_at <= timezone.now():
                raise serializers.ValidationError(
                    {"invitation_code": "This invitation is invalid, expired, or already used."}
                )

            user = User(
                **validated_data,
                user_category=User.CATEGORY_MUNICIPAL,
                municipal_role=invitation.municipal_role,
                ward=invitation.ward,
                department=invitation.department,
                staff_approval_status=User.STAFF_APPROVAL_PENDING,
                is_active=False,
                is_verified=False,
                is_staff=False,
                is_superuser=False,
            )
            user.set_password(password)
            user.save()

            invitation.redeemed_at = timezone.now()
            invitation.used_by = user
            invitation.save(update_fields=["redeemed_at", "used_by"])
        return user


class EmployeeUpdateSerializer(serializers.ModelSerializer):
    municipal_role = serializers.ChoiceField(choices=[c for c in User.MUNICIPAL_ROLE_CHOICES if c[0]], required=False)

    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "phone",
            "municipal_role",
            "ward",
            "department",
            "is_suspended",
            "is_active",
        ]

    def validate_is_active(self, value):
        if value and self.instance and self.instance.staff_approval_status == User.STAFF_APPROVAL_PENDING:
            raise serializers.ValidationError("Use the staff approval action after the applicant verifies their email.")
        if value and self.instance and self.instance.staff_approval_status == User.STAFF_APPROVAL_REJECTED:
            raise serializers.ValidationError("Rejected staff registrations cannot be activated.")
        return value


class LoginHistorySerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    user_category = serializers.CharField(source="user.user_category", read_only=True)

    class Meta:
        model = LoginHistory
        fields = ["id", "username", "user_category", "portal", "ip_address", "succeeded", "failure_reason", "created_at"]


class RolePermissionPolicySerializer(serializers.ModelSerializer):
    class Meta:
        model = RolePermissionPolicy
        fields = ["id", "role", "permissions", "updated_at"]
        read_only_fields = ["id", "updated_at"]
