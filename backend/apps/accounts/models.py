from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    CATEGORY_CITIZEN = "CITIZEN"
    CATEGORY_MUNICIPAL = "MUNICIPAL"
    CATEGORY_CHOICES = [
        (CATEGORY_CITIZEN, "Citizen"),
        (CATEGORY_MUNICIPAL, "Municipal Personnel"),
    ]

    ROLE_SUPER_ADMIN = "SUPER_ADMIN"
    ROLE_MUNICIPAL_ADMIN = "MUNICIPAL_ADMIN"
    ROLE_DEPARTMENT_OFFICER = "DEPARTMENT_OFFICER"
    ROLE_WARD_OFFICER = "WARD_OFFICER"
    ROLE_FIELD_WORKER = "FIELD_WORKER"
    ROLE_DATA_ENTRY = "DATA_ENTRY_OPERATOR"
    STAFF_APPROVAL_PENDING = "PENDING"
    STAFF_APPROVAL_APPROVED = "APPROVED"
    STAFF_APPROVAL_REJECTED = "REJECTED"

    MUNICIPAL_ROLE_CHOICES = [
        ("", "None (Citizen)"),
        (ROLE_SUPER_ADMIN, "Super Administrator"),
        (ROLE_MUNICIPAL_ADMIN, "Municipal Administrator"),
        (ROLE_DEPARTMENT_OFFICER, "Department Officer"),
        (ROLE_WARD_OFFICER, "Ward Officer"),
        (ROLE_FIELD_WORKER, "Field Worker"),
        (ROLE_DATA_ENTRY, "Data Entry Operator"),
    ]

    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20, blank=True, db_index=True)
    user_category = models.CharField(max_length=16, choices=CATEGORY_CHOICES, default=CATEGORY_CITIZEN, db_index=True)
    municipal_role = models.CharField(max_length=32, choices=MUNICIPAL_ROLE_CHOICES, blank=True, default="", db_index=True)
    staff_approval_status = models.CharField(
        max_length=16,
        choices=[
            ("", "Not Required"),
            (STAFF_APPROVAL_PENDING, "Pending Approval"),
            (STAFF_APPROVAL_APPROVED, "Approved"),
            (STAFF_APPROVAL_REJECTED, "Rejected"),
        ],
        blank=True,
        default="",
        db_index=True,
    )

    ward = models.ForeignKey(
        "municipal.Ward",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
    )
    department = models.ForeignKey(
        "municipal.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="employees",
    )
    employee_code = models.CharField(max_length=40, unique=True, null=True, blank=True)

    display_name = models.CharField(max_length=80, blank=True)
    address_line = models.CharField(max_length=255, blank=True)
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)

    is_verified = models.BooleanField(default=False)
    is_suspended = models.BooleanField(default=False)
    is_public_on_leaderboard = models.BooleanField(default=True)
    show_avatar_publicly = models.BooleanField(default=False)

    # Gamification summary fields (mutated ONLY inside rewards services via atomic ledger)
    total_points = models.PositiveIntegerField(default=0)
    lifetime_points = models.PositiveIntegerField(default=0)
    current_streak_days = models.PositiveIntegerField(default=0)
    last_contribution_date = models.DateField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    REQUIRED_FIELDS = ["email"]

    class Meta:
        db_table = "accounts_users"
        ordering = ["-created_at"]

    @property
    def is_municipal(self) -> bool:
        return self.user_category == self.CATEGORY_MUNICIPAL

    @property
    def is_citizen(self) -> bool:
        return self.user_category == self.CATEGORY_CITIZEN

    @property
    def public_name(self) -> str:
        if not self.is_public_on_leaderboard:
            return f"Citizen #{self.id}"
        return self.display_name.strip() or self.first_name.strip() or self.username

    def __str__(self) -> str:
        return f"{self.username} ({self.user_category})"


class MunicipalStaffInvitation(models.Model):
    email = models.EmailField()
    code_hash = models.CharField(max_length=64, unique=True)
    municipal_role = models.CharField(max_length=32, choices=User.MUNICIPAL_ROLE_CHOICES)
    ward = models.ForeignKey("municipal.Ward", on_delete=models.SET_NULL, null=True, blank=True)
    department = models.ForeignKey("municipal.Department", on_delete=models.SET_NULL, null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="municipal_staff_invitations",
    )
    used_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="used_municipal_staff_invitations",
    )
    expires_at = models.DateTimeField()
    redeemed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_municipal_staff_invitations"
        ordering = ["-created_at"]


class LoginHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="login_history")
    portal = models.CharField(max_length=16, default="CITIZEN")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    succeeded = models.BooleanField(default=True)
    failure_reason = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_login_history"
        ordering = ["-created_at"]


class RolePermissionPolicy(models.Model):
    """Configurable permission policy matrix per municipal role."""

    role = models.CharField(max_length=32, unique=True)
    permissions = models.JSONField(default=dict)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_role_permissions"

    def __str__(self) -> str:
        return self.role
