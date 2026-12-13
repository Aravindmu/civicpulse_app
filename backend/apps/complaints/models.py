import secrets
from django.db import models
from django.utils import timezone


def _generate_complaint_ref() -> str:
    today = timezone.now().strftime("%Y%m%d")
    suffix = secrets.token_hex(3).upper()
    return f"CMP-{today}-{suffix}"


class Complaint(models.Model):
    PRIORITY_LOW = "LOW"
    PRIORITY_MEDIUM = "MEDIUM"
    PRIORITY_HIGH = "HIGH"
    PRIORITY_URGENT = "URGENT"
    PRIORITY_CHOICES = [
        (PRIORITY_LOW, "Low"),
        (PRIORITY_MEDIUM, "Medium"),
        (PRIORITY_HIGH, "High"),
        (PRIORITY_URGENT, "Urgent"),
    ]

    STATUS_SUBMITTED = "SUBMITTED"
    STATUS_ASSIGNED = "ASSIGNED"
    STATUS_IN_PROGRESS = "IN_PROGRESS"
    STATUS_RESOLVED = "RESOLVED"
    STATUS_REJECTED = "REJECTED"
    STATUS_CHOICES = [
        (STATUS_SUBMITTED, "Submitted"),
        (STATUS_ASSIGNED, "Assigned"),
        (STATUS_IN_PROGRESS, "In Progress"),
        (STATUS_RESOLVED, "Resolved"),
        (STATUS_REJECTED, "Rejected"),
    ]

    reference_code = models.CharField(max_length=32, unique=True, default=_generate_complaint_ref)
    citizen = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="complaints")
    ward = models.ForeignKey("municipal.Ward", on_delete=models.PROTECT, related_name="complaints")
    department = models.ForeignKey("municipal.Department", on_delete=models.PROTECT, null=True, blank=True, related_name="complaints")
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_complaints",
    )

    title = models.CharField(max_length=160)
    description = models.TextField()
    category = models.CharField(max_length=80)
    location_text = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    priority = models.CharField(max_length=16, choices=PRIORITY_CHOICES, default=PRIORITY_MEDIUM)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_SUBMITTED, db_index=True)
    photo = models.ImageField(upload_to="complaints/", null=True, blank=True)
    resolution_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "complaints_complaints"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.reference_code} - {self.title}"


class ComplaintUpdate(models.Model):
    complaint = models.ForeignKey(Complaint, on_delete=models.CASCADE, related_name="updates")
    actor = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "complaints_updates"
        ordering = ["created_at"]
