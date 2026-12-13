from django.db import models


class Notification(models.Model):
    CAT_ACCOUNT = "ACCOUNT"
    CAT_COMPLAINT = "COMPLAINT"
    CAT_SNAP = "SNAP"
    CAT_REWARD = "REWARD"
    CAT_ANNOUNCEMENT = "ANNOUNCEMENT"
    CATEGORY_CHOICES = [
        (CAT_ACCOUNT, "Account"),
        (CAT_COMPLAINT, "Complaint"),
        (CAT_SNAP, "Snap Contribution"),
        (CAT_REWARD, "Rewards"),
        (CAT_ANNOUNCEMENT, "Municipal Announcement"),
    ]

    recipient = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="notifications")
    category = models.CharField(max_length=24, choices=CATEGORY_CHOICES, default=CAT_ACCOUNT, db_index=True)
    title = models.CharField(max_length=160)
    message = models.TextField()
    payload = models.JSONField(default=dict)
    idempotency_key = models.CharField(max_length=128, unique=True, null=True, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "notifications_notifications"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.recipient_id}: {self.title}"
