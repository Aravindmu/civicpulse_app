from django.urls import path

from .views import (
    AlertmanagerWebhookView,
    HealthCheckView,
    OperationalAlertListView,
    SystemConfigView,
)

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("monitoring/alertmanager-webhook/", AlertmanagerWebhookView.as_view(), name="alertmanager-webhook"),
    path("monitoring/alerts/", OperationalAlertListView.as_view(), name="operational-alerts"),
    path("config/", SystemConfigView.as_view(), name="system-config"),
]
