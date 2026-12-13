from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.municipal.models import Ward
from apps.rewards.models import GiftItem, PointLedgerEntry, ScratchCard, ScratchCardRewardTier
from apps.rewards.services import credit_points


class RewardsAndScratchCardTests(APITestCase):
    def setUp(self):
        self.ward = Ward.objects.create(name="Lake Ward", code="LW-01")
        self.citizen = User.objects.create_user(
            username="reward_user",
            email="ruser@ex.com",
            password="StrongPassword!123",
            display_name="Eco Hero",
            ward=self.ward,
            is_public_on_leaderboard=False,
            address_line="42 Private Lane",
        )
        self.admin = User.objects.create_user(
            username="munadmin",
            email="admin@mun.local",
            password="StrongPassword!123",
            user_category=User.CATEGORY_MUNICIPAL,
            municipal_role=User.ROLE_MUNICIPAL_ADMIN,
        )
        self.tier = ScratchCardRewardTier.objects.create(
            name="25 Bonus",
            reward_type=ScratchCardRewardTier.REWARD_BONUS_POINTS,
            bonus_points=25,
            reward_label="25 Bonus Civic Points",
            weight=100,
        )
        self.gift = GiftItem.objects.create(
            name="Eco Tote",
            slug="eco-tote-test",
            description="Reusable bag",
            points_required=60,
            stock_quantity=1,
        )

    def test_scratch_card_hidden_until_revealed_and_idempotent_claim(self):
        card = ScratchCard.objects.create(
            citizen=self.citizen,
            tier=self.tier,
            reward_type=self.tier.reward_type,
            reward_label=self.tier.reward_label,
            bonus_points=25,
            trigger_ref="test-card-1",
            expires_at=timezone.now() + timedelta(days=7),
        )
        self.client.force_authenticate(user=self.citizen)

        list_res = self.client.get(reverse("scratch-card-list"))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertIsNone(list_res.data["data"][0]["bonus_points"])

        reveal_res = self.client.post(reverse("scratch-card-reveal", kwargs={"pk": card.id}))
        self.assertEqual(reveal_res.status_code, status.HTTP_200_OK)
        self.assertEqual(reveal_res.data["bonus_points"], 25)

        claim1 = self.client.post(reverse("scratch-card-claim", kwargs={"pk": card.id}))
        claim2 = self.client.post(reverse("scratch-card-claim", kwargs={"pk": card.id}))
        self.assertEqual(claim1.status_code, status.HTTP_200_OK)
        self.assertEqual(claim2.status_code, status.HTTP_200_OK)

        self.citizen.refresh_from_db()
        self.assertEqual(self.citizen.total_points, 25)
        self.assertEqual(PointLedgerEntry.objects.filter(citizen=self.citizen).count(), 1)

    def test_gift_inventory_locking_and_refund_on_reject(self):
        credit_points(
            citizen_id=self.citizen.id,
            points=100,
            entry_type=PointLedgerEntry.TYPE_EARN,
            source_type="ADMIN",
            source_id="seed",
            idempotency_key="seed-100",
            description="Initial seed points",
        )
        self.client.force_authenticate(user=self.citizen)

        res = self.client.post(
            reverse("redemption-list-create"),
            {"gift_id": self.gift.id, "quantity": 1},
            HTTP_IDEMPOTENCY_KEY="idem-redeem-1",
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        redemption_id = res.data["id"]

        # Stock is now 0 -> second distinct redemption fails
        res2 = self.client.post(
            reverse("redemption-list-create"),
            {"gift_id": self.gift.id, "quantity": 1},
            HTTP_IDEMPOTENCY_KEY="idem-redeem-2",
            format="json",
        )
        self.assertEqual(res2.status_code, status.HTTP_422_UNPROCESSABLE_ENTITY)

        # Admin rejects -> refunds points and restores stock
        self.client.force_authenticate(user=self.admin)
        rej = self.client.post(
            reverse("redemption-decision", kwargs={"pk": redemption_id}),
            {"decision": "REJECT", "delivery_note": "Out of service area"},
            format="json",
        )
        self.assertEqual(rej.status_code, status.HTTP_200_OK)
        self.gift.refresh_from_db()
        self.citizen.refresh_from_db()
        self.assertEqual(self.gift.stock_quantity, 1)
        self.assertEqual(self.citizen.total_points, 100)

    def test_leaderboard_privacy_hides_private_citizen_pii(self):
        self.client.force_authenticate(user=self.citizen)
        res = self.client.get(reverse("leaderboard"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        entry = res.data["topCitizens"][0]
        self.assertEqual(entry["displayName"], f"Citizen #{self.citizen.id}")
        self.assertNotIn("email", entry)
        self.assertNotIn("address_line", entry)
