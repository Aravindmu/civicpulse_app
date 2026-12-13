from rest_framework import serializers

from .models import (
    Badge,
    CitizenBadge,
    GiftItem,
    GiftRedemption,
    PointLedgerEntry,
    RewardPolicyConfig,
    ScratchCard,
    ScratchCardRewardTier,
)


class RewardPolicyConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = RewardPolicyConfig
        fields = [
            "id",
            "name",
            "points_per_scratch_card",
            "bonus_threshold_points",
            "scratch_card_expiry_days",
            "points_expiry_days",
            "max_daily_points_per_citizen",
            "is_active",
            "updated_at",
        ]
        read_only_fields = ["id", "name", "updated_at"]


class PointLedgerEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = PointLedgerEntry
        fields = [
            "id",
            "entry_type",
            "points_delta",
            "balance_after",
            "source_type",
            "source_id",
            "description",
            "expires_at",
            "created_at",
        ]


class ScratchCardRewardTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScratchCardRewardTier
        fields = ["id", "name", "reward_type", "bonus_points", "reward_label", "weight", "is_active"]


class ScratchCardSerializer(serializers.ModelSerializer):
    class Meta:
        model = ScratchCard
        fields = [
            "id",
            "card_code",
            "status",
            "reward_type",
            "reward_label",
            "bonus_points",
            "voucher_code",
            "revealed_at",
            "claimed_at",
            "expires_at",
            "created_at",
        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        # Never leak the hidden reward payload before the user actually scratches the card!
        if instance.status == ScratchCard.STATUS_UNSCRATCHED:
            data["reward_type"] = None
            data["reward_label"] = "Scratch to reveal your reward"
            data["bonus_points"] = None
            data["voucher_code"] = ""
        return data


class GiftItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = GiftItem
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "category",
            "image",
            "image_url",
            "points_required",
            "stock_quantity",
            "requires_manual_approval",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class GiftRedemptionSerializer(serializers.ModelSerializer):
    giftName = serializers.CharField(source="gift.name", read_only=True)
    citizenName = serializers.CharField(source="citizen.public_name", read_only=True)

    class Meta:
        model = GiftRedemption
        fields = [
            "id",
            "reference_code",
            "citizen",
            "citizenName",
            "gift",
            "giftName",
            "points_spent",
            "quantity",
            "status",
            "delivery_note",
            "created_at",
            "updated_at",
        ]


class BadgeSerializer(serializers.ModelSerializer):
    class Meta:
        model = Badge
        fields = ["id", "code", "name", "description", "icon_name", "criteria_type", "threshold"]


class CitizenBadgeSerializer(serializers.ModelSerializer):
    badge = BadgeSerializer(read_only=True)

    class Meta:
        model = CitizenBadge
        fields = ["id", "badge", "awarded_at"]
