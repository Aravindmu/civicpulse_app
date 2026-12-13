import secrets
from django.db import models
from django.utils import timezone


def _generate_snap_ref() -> str:
    return f"SNP-{timezone.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


def _generate_pin_code() -> str:
    return f"CP-{timezone.now().strftime('%m%d')}-{secrets.token_hex(2).upper()}"


class ContributionCategory(models.Model):
    SEVERITY_CRITICAL = "CRITICAL"
    SEVERITY_HIGH = "HIGH"
    SEVERITY_MEDIUM = "MEDIUM"
    SEVERITY_LOW = "LOW"
    SEVERITY_CHOICES = [
        (SEVERITY_CRITICAL, "Critical"),
        (SEVERITY_HIGH, "High"),
        (SEVERITY_MEDIUM, "Medium"),
        (SEVERITY_LOW, "Low"),
    ]

    name = models.CharField(max_length=120, unique=True)
    slug = models.SlugField(max_length=80, unique=True)
    description = models.TextField(blank=True)
    default_points = models.PositiveIntegerField(default=20)
    default_severity = models.CharField(max_length=16, choices=SEVERITY_CHOICES, default=SEVERITY_MEDIUM)
    daily_limit_per_user = models.PositiveIntegerField(default=5)
    monthly_limit_per_user = models.PositiveIntegerField(default=50)
    requires_gps = models.BooleanField(default=False)
    requires_evidence_note = models.BooleanField(default=True)
    eligible_wards = models.ManyToManyField("municipal.Ward", blank=True, related_name="eligible_categories")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "contributions_categories"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.default_points} pts)"


class MasterIssuePin(models.Model):
    """Geo-clustered master civic issue pin grouping duplicate snaps within 50 meters."""

    STATUS_OPEN = "OPEN"
    STATUS_DISPATCHED = "DISPATCHED"
    STATUS_RESOLVED = "RESOLVED"
    STATUS_CHOICES = [
        (STATUS_OPEN, "Open / Queued"),
        (STATUS_DISPATCHED, "Crew Dispatched"),
        (STATUS_RESOLVED, "Resolved"),
    ]

    pin_code = models.CharField(max_length=24, unique=True, default=_generate_pin_code)
    category = models.ForeignKey(ContributionCategory, on_delete=models.PROTECT, related_name="master_pins")
    ward = models.ForeignKey("municipal.Ward", on_delete=models.PROTECT, related_name="master_pins")
    landmark = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)

    severity = models.CharField(
        max_length=16,
        choices=ContributionCategory.SEVERITY_CHOICES,
        default=ContributionCategory.SEVERITY_MEDIUM,
    )
    priority_score = models.PositiveIntegerField(default=70, db_index=True)
    report_count = models.PositiveIntegerField(default=1)

    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_OPEN, db_index=True)
    assigned_van = models.CharField(max_length=120, blank=True)
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_pins",
    )

    before_photo = models.ImageField(upload_to="pins/before/", null=True, blank=True)
    after_photo = models.ImageField(upload_to="pins/after/", null=True, blank=True)
    resolution_note = models.TextField(blank=True)

    citizen_confirmed = models.BooleanField(default=False)
    confirmed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="confirmed_pins",
    )
    subscribers = models.ManyToManyField("accounts.User", blank=True, related_name="subscribed_pins")

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "contributions_master_pins"
        ordering = ["-priority_score", "-created_at"]

    def __str__(self) -> str:
        return f"{self.pin_code} ({self.category.name} - {self.status})"


class ContributionSnap(models.Model):
    STATUS_PENDING = "PENDING"
    STATUS_UNDER_REVIEW = "UNDER_REVIEW"
    STATUS_APPROVED = "APPROVED"
    STATUS_REJECTED = "REJECTED"
    STATUS_REWARDED = "REWARDED"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_UNDER_REVIEW, "Under Review"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_REWARDED, "Rewarded"),
    ]

    reference_code = models.CharField(max_length=32, unique=True, default=_generate_snap_ref)
    citizen = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="snaps")
    category = models.ForeignKey(ContributionCategory, on_delete=models.PROTECT, related_name="snaps")
    ward = models.ForeignKey("municipal.Ward", on_delete=models.PROTECT, related_name="snaps")
    master_pin = models.ForeignKey(
        MasterIssuePin,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="snaps",
    )

    title = models.CharField(max_length=160)
    description = models.TextField()
    location_text = models.CharField(max_length=255)

    image = models.ImageField(upload_to="contributions/")
    image_sha256 = models.CharField(max_length=64, db_index=True)
    image_phash = models.CharField(max_length=32, db_index=True)

    gps_consent = models.BooleanField(default=False)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    is_flagged_suspicious = models.BooleanField(default=False)
    suspicious_reason = models.CharField(max_length=255, blank=True)

    reviewed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_snaps",
    )
    review_notes = models.TextField(blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    points_awarded = models.PositiveIntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "contributions_snaps"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.reference_code} ({self.status})"
