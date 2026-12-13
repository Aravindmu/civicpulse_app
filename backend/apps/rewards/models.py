import secrets
from django.db import models
from django.utils import timezone


def _generate_card_code() -> str:
    return f"SCR-{secrets.token_hex(4).upper()}"


def _generate_redemption_ref() -> str:
    return f"RDM-{timezone.now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"


class RewardPolicyConfig(models.Model):
    name = models.CharField(max_length=80, default="default", unique=True)
    points_per_scratch_card = models.PositiveIntegerField(default=50)
    bonus_threshold_points = models.PositiveIntegerField(default=200)
    scratch_card_expiry_days = models.PositiveIntegerField(default=30)
    points_expiry_days = models.PositiveIntegerField(null=True, blank=True)
    max_daily_points_per_citizen = models.PositiveIntegerField(default=200)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "rewards_policy_config"


class PointLedgerEntry(models.Model):
    TYPE_EARN = "EARN"
    TYPE_BONUS = "BONUS"
    TYPE_REDEEM = "REDEEM"
    TYPE_EXPIRE = "EXPIRE"
    TYPE_ADJUST = "ADJUST"
    TYPE_CHOICES = [
        (TYPE_EARN, "Earned"),
        (TYPE_BONUS, "Bonus"),
        (TYPE_REDEEM, "Redeemed"),
        (TYPE_EXPIRE, "Expired"),
        (TYPE_ADJUST, "Admin Adjustment"),
    ]

    citizen = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="point_ledger")
    entry_type = models.CharField(max_length=16, choices=TYPE_CHOICES)
    points_delta = models.IntegerField()
    balance_after = models.PositiveIntegerField()
    source_type = models.CharField(max_length=32)
    source_id = models.CharField(max_length=64, blank=True)
    idempotency_key = models.CharField(max_length=128, unique=True)
    description = models.CharField(max_length=255)
    expires_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rewards_point_ledger"
        ordering = ["-created_at"]


class ScratchCardRewardTier(models.Model):
    REWARD_BONUS_POINTS = "BONUS_POINTS"
    REWARD_VOUCHER = "VOUCHER"
    REWARD_ECO_GIFT = "ECO_GIFT"
    REWARD_COUPON = "COUPON"
    REWARD_BADGE = "BADGE"
    REWARD_CHOICES = [
        (REWARD_BONUS_POINTS, "Bonus Reward Points"),
        (REWARD_VOUCHER, "Gift Voucher"),
        (REWARD_ECO_GIFT, "Eco-Friendly Product"),
        (REWARD_COUPON, "Local Business Coupon"),
        (REWARD_BADGE, "Municipal Recognition Badge"),
    ]

    name = models.CharField(max_length=120, unique=True)
    reward_type = models.CharField(max_length=24, choices=REWARD_CHOICES)
    bonus_points = models.PositiveIntegerField(default=0)
    reward_label = models.CharField(max_length=160)
    weight = models.PositiveIntegerField(default=10)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "rewards_scratch_tiers"
        ordering = ["-weight", "name"]


class ScratchCard(models.Model):
    STATUS_UNSCRATCHED = "UNSCRATCHED"
    STATUS_REVEALED = "REVEALED"
    STATUS_CLAIMED = "CLAIMED"
    STATUS_EXPIRED = "EXPIRED"
    STATUS_CHOICES = [
        (STATUS_UNSCRATCHED, "Unscratched"),
        (STATUS_REVEALED, "Revealed"),
        (STATUS_CLAIMED, "Claimed"),
        (STATUS_EXPIRED, "Expired"),
    ]

    card_code = models.CharField(max_length=32, unique=True, default=_generate_card_code)
    citizen = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="scratch_cards")
    tier = models.ForeignKey(ScratchCardRewardTier, on_delete=models.PROTECT, null=True, blank=True)

    # Pre-assigned securely by CSPRNG on the backend before reveal
    reward_type = models.CharField(max_length=24)
    reward_label = models.CharField(max_length=160)
    bonus_points = models.PositiveIntegerField(default=0)
    voucher_code = models.CharField(max_length=40, blank=True)

    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=STATUS_UNSCRATCHED, db_index=True)
    trigger_ref = models.CharField(max_length=128, unique=True)
    revealed_at = models.DateTimeField(null=True, blank=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rewards_scratch_cards"
        ordering = ["-created_at"]


class GiftItem(models.Model):
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField()
    category = models.CharField(max_length=60, default="Eco Goods")
    image = models.ImageField(upload_to="gifts/", null=True, blank=True)
    image_url = models.CharField(max_length=255, blank=True)
    points_required = models.PositiveIntegerField()
    stock_quantity = models.PositiveIntegerField(default=0)
    requires_manual_approval = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "rewards_gifts"
        ordering = ["points_required", "name"]


class GiftRedemption(models.Model):
    STATUS_PENDING = "PENDING_APPROVAL"
    STATUS_CONFIRMED = "CONFIRMED"
    STATUS_DISTRIBUTED = "DISTRIBUTED"
    STATUS_REJECTED = "REJECTED"
    STATUS_CANCELLED = "CANCELLED"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending Approval"),
        (STATUS_CONFIRMED, "Confirmed"),
        (STATUS_DISTRIBUTED, "Distributed"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_CANCELLED, "Cancelled"),
    ]

    reference_code = models.CharField(max_length=32, unique=True, default=_generate_redemption_ref)
    citizen = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="redemptions")
    gift = models.ForeignKey(GiftItem, on_delete=models.PROTECT, related_name="redemptions")
    points_spent = models.PositiveIntegerField()
    quantity = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_CONFIRMED, db_index=True)
    delivery_note = models.CharField(max_length=255, blank=True)
    processed_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="processed_redemptions"
    )
    idempotency_key = models.CharField(max_length=128, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "rewards_redemptions"
        ordering = ["-created_at"]


class Badge(models.Model):
    CRITERIA_CONTRIBUTIONS = "CONTRIBUTION_COUNT"
    CRITERIA_LIFETIME_POINTS = "LIFETIME_POINTS"
    CRITERIA_STREAK = "STREAK_DAYS"
    CRITERIA_CHOICES = [
        (CRITERIA_CONTRIBUTIONS, "Verified Contributions Count"),
        (CRITERIA_LIFETIME_POINTS, "Lifetime Points"),
        (CRITERIA_STREAK, "Participation Streak Days"),
    ]

    code = models.CharField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=255)
    icon_name = models.CharField(max_length=40, default="award")
    criteria_type = models.CharField(max_length=32, choices=CRITERIA_CHOICES)
    threshold = models.PositiveIntegerField(default=1)

    class Meta:
        db_table = "rewards_badges"
        ordering = ["threshold", "name"]


class CitizenBadge(models.Model):
    citizen = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="earned_badges")
    badge = models.ForeignKey(Badge, on_delete=models.PROTECT, related_name="holders")
    awarded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "rewards_citizen_badges"
        unique_together = ("citizen", "badge")
        ordering = ["-awarded_at"]
