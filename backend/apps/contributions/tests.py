import io
from datetime import timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image, ImageDraw
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.contributions.models import ContributionCategory, ContributionSnap
from apps.municipal.models import Ward
from apps.rewards.models import Badge, PointLedgerEntry, ScratchCardRewardTier


def _make_test_image(color=(34, 139, 34), draw_box=False, filename="snap.jpg"):
    img = Image.new("RGB", (200, 200), color=color)
    if draw_box:
        draw = ImageDraw.Draw(img)
        draw.rectangle([20, 20, 160, 160], fill=(220, 220, 40))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    return SimpleUploadedFile(filename, buf.getvalue(), content_type="image/jpeg")


class SnapContributionTests(APITestCase):
    def setUp(self):
        self.ward = Ward.objects.create(name="Green Ward", code="GW-01")
        self.category = ContributionCategory.objects.create(
            name="Clean Park", slug="clean-park", default_points=50, daily_limit_per_user=5
        )
        self.citizen = User.objects.create_user(
            username="snapper", email="snapper@ex.com", password="StrongPassword!123", ward=self.ward
        )
        self.officer = User.objects.create_user(
            username="officer",
            email="officer@mun.local",
            password="StrongPassword!123",
            user_category=User.CATEGORY_MUNICIPAL,
            municipal_role=User.ROLE_WARD_OFFICER,
            ward=self.ward,
        )
        Badge.objects.create(
            code="first-snap",
            name="First Contribution",
            description="First verified snap",
            criteria_type=Badge.CRITERIA_CONTRIBUTIONS,
            threshold=1,
        )
        ScratchCardRewardTier.objects.create(
            name="10 Bonus",
            reward_type=ScratchCardRewardTier.REWARD_BONUS_POINTS,
            bonus_points=10,
            reward_label="10 Bonus Points",
            weight=100,
        )

    def test_snap_upload_duplicate_rejection_and_officer_verification(self):
        self.client.force_authenticate(user=self.citizen)
        img1 = _make_test_image(draw_box=True, filename="park1.jpg")
        res = self.client.post(
            reverse("snap-list-create"),
            {
                "category": self.category.id,
                "ward": self.ward.id,
                "title": "Cleaned Central Park",
                "description": "Picked up plastic bottles",
                "location_text": "Central Park Gate",
                "image": img1,
            },
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        snap_id = res.data["id"]
        self.assertEqual(res.data["status"], ContributionSnap.STATUS_PENDING)
        self.assertEqual(res.data["points_awarded"], 0)

        # Exact duplicate upload rejected with 409
        img_dup = SimpleUploadedFile("park1_dup.jpg", img1.file.getvalue() if hasattr(img1, "file") else b"", content_type="image/jpeg")
        img1.seek(0)
        dup_file = SimpleUploadedFile("park_dup.jpg", img1.read(), content_type="image/jpeg")
        dup_res = self.client.post(
            reverse("snap-list-create"),
            {
                "category": self.category.id,
                "ward": self.ward.id,
                "title": "Duplicate",
                "description": "Trying duplicate",
                "location_text": "Central Park Gate",
                "image": dup_file,
            },
            format="multipart",
        )
        self.assertEqual(dup_res.status_code, status.HTTP_409_CONFLICT)
        _ = img_dup

        # Citizen cannot approve own snap
        forbidden = self.client.post(
            reverse("snap-review", kwargs={"pk": snap_id}),
            {"action": "APPROVE"},
            format="json",
        )
        self.assertEqual(forbidden.status_code, status.HTTP_403_FORBIDDEN)

        # Officer approves snap -> points + scratch card + badge awarded atomically
        self.client.force_authenticate(user=self.officer)
        approve_res = self.client.post(
            reverse("snap-review", kwargs={"pk": snap_id}),
            {"action": "APPROVE", "review_notes": "Verified cleanup"},
            format="json",
        )
        self.assertEqual(approve_res.status_code, status.HTTP_200_OK)
        self.assertEqual(approve_res.data["status"], ContributionSnap.STATUS_REWARDED)
        self.assertEqual(approve_res.data["points_awarded"], 50)

        self.citizen.refresh_from_db()
        self.assertEqual(self.citizen.total_points, 50)
        self.assertEqual(self.citizen.scratch_cards.count(), 1)
        self.assertEqual(self.citizen.earned_badges.count(), 1)

        # Re-approving finalized snap returns 409 and never duplicates ledger
        reapprove = self.client.post(
            reverse("snap-review", kwargs={"pk": snap_id}),
            {"action": "APPROVE"},
            format="json",
        )
        self.assertEqual(reapprove.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(PointLedgerEntry.objects.filter(citizen=self.citizen).count(), 1)

    def test_fifty_meter_geo_clustering_dispatch_and_before_after_resolution(self):
        c2 = User.objects.create_user(
            username="snapper2", email="snapper2@ex.com", password="StrongPassword!123", ward=self.ward
        )
        cat_pothole = ContributionCategory.objects.create(
            name="Pothole", slug="pothole-t", default_points=25, default_severity="HIGH", daily_limit_per_user=5
        )
        self.client.force_authenticate(user=self.citizen)
        res1 = self.client.post(
            reverse("snap-list-create"),
            {
                "category": cat_pothole.id,
                "ward": self.ward.id,
                "title": "Deep Pothole",
                "description": "Traffic hazard",
                "location_text": "Gate 1",
                "gps_consent": "true",
                "latitude": "8.558250",
                "longitude": "76.881600",
                "image": _make_test_image(color=(120, 60, 20), draw_box=True, filename="pothole1.jpg"),
            },
            format="multipart",
        )
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)
        pin_id = res1.data["master_pin"]
        self.assertIsNotNone(pin_id)

        # Live proximity check 18m away matches existing pin
        prox = self.client.get(
            reverse("proximity-check"),
            {"lat": "8.55812", "lng": "76.88154", "category": cat_pothole.id},
        )
        self.assertEqual(prox.status_code, status.HTTP_200_OK)
        self.assertTrue(prox.data["match"])
        self.assertLessEqual(prox.data["distanceMeters"], 50)

        # Second citizen snaps same pothole 18m away -> merges into Master Pin
        self.client.force_authenticate(user=c2)
        res2 = self.client.post(
            reverse("snap-list-create"),
            {
                "category": cat_pothole.id,
                "ward": self.ward.id,
                "title": "Same Pothole",
                "description": "Still broken",
                "location_text": "Gate 1 Bus Stop",
                "gps_consent": "true",
                "latitude": "8.558120",
                "longitude": "76.881540",
                "image": _make_test_image(color=(40, 40, 140), draw_box=False, filename="pothole2.jpg"),
            },
            format="multipart",
        )
        self.assertEqual(res2.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res2.data["master_pin"], pin_id)

        # Officer dispatches van and uploads After-repair photo
        self.client.force_authenticate(user=self.officer)
        disp = self.client.post(
            reverse("pin-dispatch", kwargs={"pk": pin_id}),
            {"assigned_van": "Van-03 (Road Patch)"},
            format="json",
        )
        self.assertEqual(disp.status_code, status.HTTP_200_OK)
        self.assertEqual(disp.data["report_count"], 2)

        resolved = self.client.post(
            reverse("pin-resolve", kwargs={"pk": pin_id}),
            {"resolution_note": "Patched asphalt", "after_photo": _make_test_image(color=(10, 130, 70), filename="after.jpg")},
            format="multipart",
        )
        self.assertEqual(resolved.status_code, status.HTTP_200_OK)
        self.assertEqual(resolved.data["status"], "RESOLVED")

        # Subscribed citizen confirms closure -> +5 bonus civic points
        self.client.force_authenticate(user=self.citizen)
        conf = self.client.post(reverse("pin-confirm", kwargs={"pk": pin_id}))
        self.assertEqual(conf.status_code, status.HTTP_200_OK)
        self.assertTrue(conf.data["citizen_confirmed"])
        self.citizen.refresh_from_db()
        self.assertEqual(self.citizen.total_points, 5)

    def test_citizen_can_delete_pending_snap_within_one_hour(self):
        snap = ContributionSnap.objects.create(
            citizen=self.citizen,
            category=self.category,
            ward=self.ward,
            title="Pending snap",
            description="Test",
            location_text="Central Park",
            image_sha256="pending-delete-hash",
            image_phash="pending-delete-phash",
        )
        self.client.force_authenticate(user=self.citizen)

        response = self.client.delete(reverse("snap-detail", kwargs={"pk": snap.id}))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(ContributionSnap.objects.filter(pk=snap.id).exists())

    def test_snap_delete_is_limited_to_owner_pending_status_and_one_hour(self):
        snap = ContributionSnap.objects.create(
            citizen=self.citizen,
            category=self.category,
            ward=self.ward,
            title="Pending snap",
            description="Test",
            location_text="Central Park",
            image_sha256="expired-delete-hash",
            image_phash="expired-delete-phash",
        )
        self.client.force_authenticate(user=self.officer)
        self.assertEqual(
            self.client.delete(reverse("snap-detail", kwargs={"pk": snap.id})).status_code,
            status.HTTP_403_FORBIDDEN,
        )

        self.client.force_authenticate(user=self.citizen)
        ContributionSnap.objects.filter(pk=snap.pk).update(created_at=timezone.now() - timedelta(hours=1, seconds=1))
        expired = self.client.delete(reverse("snap-detail", kwargs={"pk": snap.id}))
        self.assertEqual(expired.status_code, status.HTTP_410_GONE)

        ContributionSnap.objects.filter(pk=snap.pk).update(
            created_at=timezone.now(),
            status=ContributionSnap.STATUS_UNDER_REVIEW,
        )
        processing = self.client.delete(reverse("snap-detail", kwargs={"pk": snap.id}))
        self.assertEqual(processing.status_code, status.HTTP_409_CONFLICT)
