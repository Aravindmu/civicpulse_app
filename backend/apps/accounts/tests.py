from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import MunicipalStaffInvitation, User
from apps.accounts.otp import issue_otp
from apps.municipal.models import Department, Ward


class AccountsAuthTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.ward = Ward.objects.create(name="Test Ward", code="TW-01")
        self.dept = Department.objects.create(name="Sanitation", code="SAN-T")
        self.admin = User.objects.create_user(
            username="staff_admin",
            email="staff_admin@example.com",
            password="StrongPassword!123",
            user_category=User.CATEGORY_MUNICIPAL,
            municipal_role=User.ROLE_MUNICIPAL_ADMIN,
        )

    @patch("apps.accounts.views.publish_event")
    @patch("apps.accounts.views.log_activity")
    def test_citizen_registration_ignores_privilege_escalation(self, _log_activity, _publish_event):
        res = self.client.post(
            reverse("citizen-register"),
            {
                "username": "alice_citizen",
                "email": "alice@example.com",
                "password": "StrongPassword!123",
                "first_name": "Alice",
                "ward": self.ward.id,
                "municipal_role": "SUPER_ADMIN",
                "user_category": "MUNICIPAL",
                "is_staff": True,
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username="alice_citizen")
        self.assertEqual(user.user_category, User.CATEGORY_CITIZEN)
        self.assertEqual(user.municipal_role, "")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_verified)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    @patch("apps.accounts.views.log_activity")
    def test_otp_verification_flow_and_lockout(self, _log_activity):
        user = User.objects.create_user(
            username="bob",
            email="bob@example.com",
            password="StrongPassword!123",
            user_category=User.CATEGORY_CITIZEN,
        )
        mail.outbox.clear()
        ok, _ = issue_otp(user, purpose="verify")
        self.assertTrue(ok)
        self.assertEqual(len(mail.outbox), 1)
        code = mail.outbox[0].body.split("Your verification code is: ")[1].splitlines()[0].strip()

        bad = self.client.post(reverse("verify-otp"), {"email": "bob@example.com", "otp": "000000"}, format="json")
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)

        good = self.client.post(reverse("verify-otp"), {"email": "bob@example.com", "otp": code}, format="json")
        self.assertEqual(good.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertTrue(user.is_verified)

    def test_citizen_cannot_access_employee_management(self):
        citizen = User.objects.create_user(
            username="cit1",
            email="cit1@example.com",
            password="StrongPassword!123",
            user_category=User.CATEGORY_CITIZEN,
        )
        self.client.force_authenticate(user=citizen)
        res = self.client.get(reverse("employee-list-create"))
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    @patch("apps.accounts.views.log_audit")
    @patch("apps.bff.views.publish_event")
    @patch("apps.bff.views.log_activity")
    def test_invited_staff_must_verify_email_and_be_approved_before_login(
        self, _log_activity, _publish_event, _log_audit
    ):
        self.client.force_authenticate(user=self.admin)
        invite = self.client.post(
            reverse("employee-invitation-create"),
            {
                "email": "new.officer@example.com",
                "municipal_role": User.ROLE_WARD_OFFICER,
                "ward": self.ward.id,
                "department": self.dept.id,
            },
            format="json",
        )
        self.assertEqual(invite.status_code, status.HTTP_201_CREATED)
        self.assertIn("invitation_code", invite.data)

        self.client.force_authenticate(user=None)
        registration = self.client.post(
            reverse("bff-staff-register"),
            {
                "invitation_code": invite.data["invitation_code"],
                "username": "new_officer",
                "email": "new.officer@example.com",
                "password": "StrongPassword!456",
                "first_name": "New",
                "last_name": "Officer",
                "municipal_role": User.ROLE_SUPER_ADMIN,
                "user_category": User.CATEGORY_CITIZEN,
                "is_staff": True,
            },
            format="json",
        )
        self.assertEqual(registration.status_code, status.HTTP_201_CREATED)
        self.assertNotIn("civicpulse_access", registration.cookies)
        employee = User.objects.get(username="new_officer")
        self.assertEqual(employee.user_category, User.CATEGORY_MUNICIPAL)
        self.assertEqual(employee.municipal_role, User.ROLE_WARD_OFFICER)
        self.assertEqual(employee.ward, self.ward)
        self.assertEqual(employee.department, self.dept)
        self.assertFalse(employee.is_staff)
        self.assertFalse(employee.is_active)
        self.assertFalse(employee.is_verified)
        self.assertEqual(employee.staff_approval_status, User.STAFF_APPROVAL_PENDING)
        self.assertTrue(
            MunicipalStaffInvitation.objects.get(email=employee.email).redeemed_at
        )

        pending_login = self.client.post(
            reverse("bff-login"),
            {"username": "new_officer", "password": "StrongPassword!456", "portal": User.CATEGORY_MUNICIPAL},
            format="json",
        )
        self.assertEqual(pending_login.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(pending_login.data["error"]["code"], "STAFF_PENDING_APPROVAL")

        self.client.force_authenticate(user=self.admin)
        unverified_approval = self.client.post(
            reverse("employee-approval", kwargs={"pk": employee.pk}),
            {"action": "approve"},
            format="json",
        )
        self.assertEqual(unverified_approval.status_code, status.HTTP_400_BAD_REQUEST)
        self.client.force_authenticate(user=None)

        otp = mail.outbox[-1].body.split("Your verification code is: ")[1].splitlines()[0].strip()
        verification = self.client.post(
            reverse("verify-otp"),
            {"email": employee.email, "otp": otp},
            format="json",
        )
        self.assertEqual(verification.status_code, status.HTTP_200_OK)

        self.client.force_authenticate(user=self.admin)
        approval = self.client.post(
            reverse("employee-approval", kwargs={"pk": employee.pk}),
            {"action": "approve"},
            format="json",
        )
        self.assertEqual(approval.status_code, status.HTTP_200_OK)
        self.client.force_authenticate(user=None)

        employee.refresh_from_db()
        self.assertTrue(employee.is_active)
        self.assertEqual(employee.staff_approval_status, User.STAFF_APPROVAL_APPROVED)
        accepted_login = self.client.post(
            reverse("bff-login"),
            {"username": "new_officer", "password": "StrongPassword!456", "portal": User.CATEGORY_MUNICIPAL},
            format="json",
        )
        self.assertEqual(accepted_login.status_code, status.HTTP_200_OK)

    @patch("apps.accounts.views.log_audit")
    def test_staff_invitation_is_restricted_to_admin_and_bound_to_email(self, _log_audit):
        citizen = User.objects.create_user(
            username="invitation_citizen",
            email="invitation_citizen@example.com",
            password="StrongPassword!123",
            user_category=User.CATEGORY_CITIZEN,
        )
        self.client.force_authenticate(user=citizen)
        denied = self.client.post(
            reverse("employee-invitation-create"),
            {"email": "someone@example.com", "municipal_role": User.ROLE_WARD_OFFICER},
            format="json",
        )
        self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.admin)
        super_admin_invite = self.client.post(
            reverse("employee-invitation-create"),
            {"email": "superadmin-invite@example.com", "municipal_role": User.ROLE_SUPER_ADMIN},
            format="json",
        )
        self.assertEqual(super_admin_invite.status_code, status.HTTP_400_BAD_REQUEST)
        invitation = self.client.post(
            reverse("employee-invitation-create"),
            {"email": "invited@example.com", "municipal_role": User.ROLE_FIELD_WORKER},
            format="json",
        )
        self.assertEqual(invitation.status_code, status.HTTP_201_CREATED)
        self.client.force_authenticate(user=None)
        mismatched_email = self.client.post(
            reverse("bff-staff-register"),
            {
                "invitation_code": invitation.data["invitation_code"],
                "username": "wrong_email",
                "email": "other@example.com",
                "password": "StrongPassword!456",
                "first_name": "Wrong",
                "last_name": "Email",
            },
            format="json",
        )
        self.assertEqual(mismatched_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(User.objects.filter(username="wrong_email").exists())
