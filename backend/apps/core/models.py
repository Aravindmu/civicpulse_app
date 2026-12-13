from django.db import models


class ProcessedEvent(models.Model):
    """Tracks consumed Kafka event IDs for idempotent processing."""

    event_id = models.CharField(max_length=64, unique=True)
    topic = models.CharField(max_length=100, db_index=True)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "core_processed_events"
        ordering = ["-processed_at"]

    def __str__(self) -> str:
        return f"{self.topic}:{self.event_id}"


class SystemConfig(models.Model):
    """Configurable application parameters managed by administrators."""

    key = models.CharField(max_length=100, unique=True)
    value = models.JSONField(default=dict)
    description = models.CharField(max_length=255, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "core_system_configs"

    def __str__(self) -> str:
        return self.key


class OperationalAlert(models.Model):
    """Technical alerts received from Prometheus Alertmanager (separate from citizen notifications)."""

    STATUS_FIRING = "firing"
    STATUS_RESOLVED = "resolved"
    STATUS_CHOICES = [
        (STATUS_FIRING, "Firing"),
        (STATUS_RESOLVED, "Resolved"),
    ]

    alert_name = models.CharField(max_length=120, db_index=True)
    severity = models.CharField(max_length=32, default="warning", db_index=True)
    service = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_FIRING)
    summary = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    labels = models.JSONField(default=dict)
    annotations = models.JSONField(default=dict)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "core_operational_alerts"
        ordering = ["-received_at"]

    def __str__(self) -> str:
        return f"[{self.severity}] {self.alert_name} ({self.status})"
