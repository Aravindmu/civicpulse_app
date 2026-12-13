from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.municipal.models import Department, Ward


class BffLayerTests(APITestCase):
    def setUp(self):
        self.ward = Ward.objects.create(name="BFF Ward", code="BW-01")
        self.dept = Department.objects.create(name="BFF Dept", code="BD-01")
        self.citizen = User.objects.create_user(
            username="bff_citizen",
            email="bffcit@example.com",
            password="StrongPassword!123",
            user_category=User.CATEGORY_CITIZEN,
            ward=self.ward,
        )
        self.admin = User.objects.create_user(
            username="bff_admin",
            email="bffadmin@municipal.local",
            password="StrongPassword!123",
            user_category=User.CATEGORY_MUNICIPAL,
            municipal_role=User.ROLE_MUNICIPAL_ADMIN,
        )

    def test_bff_cookie_login_and_bootstrap_aggregation(self):
        login_res = self.client.post(
            reverse("bff-login"),
            {"username": "bff_citizen", "password": "StrongPassword!123", "portal": "CITIZEN"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn("civicpulse_access", login_res.cookies)
        self.assertIn("civicpulse_refresh", login_res.cookies)
        self.assertTrue(login_res.cookies["civicpulse_access"]["httponly"])
        self.assertNotIn("tokens", login_res.data)

        # Subsequent BFF requests authenticate via httpOnly cookie automatically
        boot_res = self.client.get(reverse("bff-citizen-bootstrap"))
        self.assertEqual(boot_res.status_code, status.HTTP_200_OK)
        self.assertIn("summary", boot_res.data)
        self.assertIn("wards", boot_res.data)
        self.assertIn("categories", boot_res.data)

        hub_res = self.client.get(reverse("bff-rewards-hub"))
        self.assertEqual(hub_res.status_code, status.HTTP_200_OK)
        self.assertIn("scratchCards", hub_res.data)
        self.assertIn("leaderboard", hub_res.data)

        ws_ticket_res = self.client.post(reverse("bff-ws-ticket"))
        self.assertEqual(ws_ticket_res.status_code, status.HTTP_200_OK)
        self.assertIn("ticket", ws_ticket_res.data)

        # Citizen cannot access Admin BFF bootstrap
        admin_denied = self.client.get(reverse("bff-admin-bootstrap"))
        self.assertEqual(admin_denied.status_code, status.HTTP_403_FORBIDDEN)

    def test_bff_admin_bootstrap_and_cookie_logout(self):
        login_res = self.client.post(
            reverse("bff-login"),
            {"username": "bff_admin", "password": "StrongPassword!123", "portal": "MUNICIPAL"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)

        admin_boot = self.client.get(reverse("bff-admin-bootstrap"))
        self.assertEqual(admin_boot.status_code, status.HTTP_200_OK)
        self.assertIn("kpis", admin_boot.data)
        self.assertIn("operationalAlerts", admin_boot.data)

        logout_res = self.client.post(reverse("bff-logout"))
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)
