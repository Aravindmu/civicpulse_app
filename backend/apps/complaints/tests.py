from datetime import timedelta

from django.utils import timezone
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.complaints.models import Complaint
from apps.municipal.models import Department, Ward


class ComplaintScopingTests(APITestCase):
    def setUp(self):
        self.w1 = Ward.objects.create(name="Ward 1", code="W1")
        self.w2 = Ward.objects.create(name="Ward 2", code="W2")
        self.dept = Department.objects.create(name="Roads", code="PWD")

        self.c1 = User.objects.create_user(username="c1", email="c1@ex.com", password="StrongPassword!123", ward=self.w1)
        self.c2 = User.objects.create_user(username="c2", email="c2@ex.com", password="StrongPassword!123", ward=self.w2)
        self.ward_officer = User.objects.create_user(
            username="wo1",
            email="wo1@mun.local",
            password="StrongPassword!123",
            user_category=User.CATEGORY_MUNICIPAL,
            municipal_role=User.ROLE_WARD_OFFICER,
            ward=self.w1,
        )
        self.field_worker = User.objects.create_user(
            username="fw1",
            email="fw1@mun.local",
            password="StrongPassword!123",
            user_category=User.CATEGORY_MUNICIPAL,
            municipal_role=User.ROLE_FIELD_WORKER,
            ward=self.w1,
            department=self.dept,
        )

        self.cmp1 = Complaint.objects.create(
            citizen=self.c1, ward=self.w1, title="Pothole", description="Big pothole", category="Roads", location_text="Main St"
        )
        self.cmp2 = Complaint.objects.create(
            citizen=self.c2, ward=self.w2, title="Broken Lamp", description="Dark street", category="Lighting", location_text="2nd Ave"
        )

    def test_citizen_only_sees_own_complaints(self):
        self.client.force_authenticate(user=self.c1)
        res = self.client.get(reverse("complaint-list-create"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        ids = [item["id"] for item in res.data["data"]]
        self.assertEqual(ids, [self.cmp1.id])

        detail_other = self.client.get(reverse("complaint-detail", kwargs={"pk": self.cmp2.id}))
        self.assertEqual(detail_other.status_code, status.HTTP_404_NOT_FOUND)

    def test_ward_officer_scoped_to_ward_and_can_assign(self):
        self.client.force_authenticate(user=self.ward_officer)
        res = self.client.get(reverse("complaint-list-create"))
        self.assertEqual([item["id"] for item in res.data["data"]], [self.cmp1.id])

        assign_res = self.client.post(
            reverse("complaint-assign", kwargs={"pk": self.cmp1.id}),
            {"assigned_to": self.field_worker.id, "department": self.dept.id},
            format="json",
        )
        self.assertEqual(assign_res.status_code, status.HTTP_200_OK)
        self.assertEqual(assign_res.data["status"], Complaint.STATUS_ASSIGNED)

        self.client.force_authenticate(user=self.field_worker)
        status_res = self.client.post(
            reverse("complaint-status", kwargs={"pk": self.cmp1.id}),
            {"status": Complaint.STATUS_RESOLVED, "note": "Patched road"},
            format="json",
        )
        self.assertEqual(status_res.status_code, status.HTTP_200_OK)
        self.assertEqual(status_res.data["status"], Complaint.STATUS_RESOLVED)

    def test_citizen_can_delete_own_submitted_complaint_within_one_hour(self):
        self.client.force_authenticate(user=self.c1)

        response = self.client.delete(reverse("complaint-detail", kwargs={"pk": self.cmp1.id}))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Complaint.objects.filter(pk=self.cmp1.id).exists())

    def test_citizen_cannot_delete_another_residents_complaint(self):
        self.client.force_authenticate(user=self.c1)

        response = self.client.delete(reverse("complaint-detail", kwargs={"pk": self.cmp2.id}))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_complaint_delete_window_and_processing_status_are_enforced(self):
        self.client.force_authenticate(user=self.c1)
        Complaint.objects.filter(pk=self.cmp1.pk).update(created_at=timezone.now() - timedelta(hours=1, seconds=1))

        expired = self.client.delete(reverse("complaint-detail", kwargs={"pk": self.cmp1.id}))
        self.assertEqual(expired.status_code, status.HTTP_410_GONE)

        Complaint.objects.filter(pk=self.cmp1.pk).update(
            created_at=timezone.now(),
            status=Complaint.STATUS_ASSIGNED,
        )
        processing = self.client.delete(reverse("complaint-detail", kwargs={"pk": self.cmp1.id}))
        self.assertEqual(processing.status_code, status.HTTP_409_CONFLICT)

    def test_complaint_accepts_valid_map_coordinates_and_rejects_incomplete_pair(self):
        self.client.force_authenticate(user=self.c1)
        payload = {
            "ward": self.w1.id,
            "title": "Streetlight outage",
            "description": "Light is out",
            "category": "Lighting",
            "location_text": "Main Street",
            "latitude": 8.55812,
            "longitude": 76.88154,
        }

        created = self.client.post(reverse("complaint-list-create"), payload, format="json")
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        self.assertEqual(created.data["latitude"], "8.558120")
        self.assertEqual(created.data["longitude"], "76.881540")

        invalid = self.client.post(
            reverse("complaint-list-create"),
            {**payload, "latitude": 8.55812, "longitude": None},
            format="json",
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
