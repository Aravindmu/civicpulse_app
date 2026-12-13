from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.core.kafka import build_event, consume_event_idempotently
from apps.core.models import OperationalAlert
from apps.notifications.event_handlers import handle_domain_event
from apps.notifications.models import Notification


class NotificationAndObservabilityTests(APITestCase):
    def setUp(self):
        self.citizen = User.objects.create_user(
            username="notif_cit", email="ncit@ex.com", password="StrongPassword!123"
        )
        self.admin = User.objects.create_user(
            username="notif_admin",
            email="nadmin@mun.local",
            password="StrongPassword!123",
            user_category=User.CATEGORY_MUNICIPAL,
            municipal_role=User.ROLE_SUPER_ADMIN,
        )

    def test_idempotent_kafka_event_consumption(self):
        evt = build_event(
            "complaint.created",
            {
                "complaint_id": 1,
                "reference_code": "CMP-2026-001",
                "citizen_id": self.citizen.id,
                "title": "Water Leak",
            },
            event_id="fixed-evt-uuid-123",
        )
        first = consume_event_idempotently("complaint.created", evt, lambda e: handle_domain_event("complaint.created", e))
        second = consume_event_idempotently("complaint.created", evt, lambda e: handle_domain_event("complaint.created", e))
        self.assertTrue(first)
        self.assertFalse(second)
        self.assertEqual(Notification.objects.filter(recipient=self.citizen).count(), 1)

    def test_alertmanager_alerts_separated_from_citizens(self):
        wh_res = self.client.post(
            reverse("alertmanager-webhook"),
            {
                "alerts": [
                    {
                        "status": "firing",
                        "labels": {"alertname": "HighDjangoLatencyP95", "severity": "warning", "service": "django"},
                        "annotations": {"summary": "p95 > 1.5s"},
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(wh_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(OperationalAlert.objects.count(), 1)

        self.client.force_authenticate(user=self.citizen)
        forbidden = self.client.get(reverse("operational-alerts"))
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin)
        allowed = self.client.get(reverse("operational-alerts"))
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)
        self.assertEqual(len(allowed.data["data"]), 1)
