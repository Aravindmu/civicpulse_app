import secrets
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.utils import timezone

from apps.accounts.models import User
from apps.contributions.models import ContributionSnap
from apps.core.kafka import publish_event
from apps.core.metrics import REWARD_POINTS_AWARDED_TOTAL
from apps.core.mongo import log_activity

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

_CSPRNG = secrets.SystemRandom()

LEVEL_THRESHOLDS = [
    (1000, "Environmental Hero"),
    (500, "Community Champion"),
    (200, "Active Citizen"),
    (50, "Green Contributor"),
    (0, "Community Beginner"),
]


def get_citizen_level(lifetime_points: int) -> dict:
    for idx, (threshold, name) in enumerate(LEVEL_THRESHOLDS):
        if lifetime_points >= threshold:
            next_threshold = LEVEL_THRESHOLDS[idx - 1][0] if idx > 0 else None
            next_name = LEVEL_THRESHOLDS[idx - 1][1] if idx > 0 else None
            return {
                "name": name,
                "currentPoints": lifetime_points,
                "minPoints": threshold,
                "nextLevelName": next_name,
                "nextLevelPoints": next_threshold,
            }
    return {"name": "Community Beginner", "currentPoints": 0, "minPoints": 0, "nextLevelName": "Green Contributor", "nextLevelPoints": 50}


def get_active_policy() -> RewardPolicyConfig:
    policy, _ = RewardPolicyConfig.objects.get_or_create(name="default")
    return policy


def _pick_scratch_tier() -> ScratchCardRewardTier | None:
    tiers = list(ScratchCardRewardTier.objects.filter(is_active=True))
    if not tiers:
        return None
    weights = [max(1, t.weight) for t in tiers]
    return _CSPRNG.choices(tiers, weights=weights, k=1)[0]


def _evaluate_and_award_badges(user: User) -> list[Badge]:
    verified_count = ContributionSnap.objects.filter(
        citizen=user, status__in=[ContributionSnap.STATUS_APPROVED, ContributionSnap.STATUS_REWARDED]
    ).count()

    awarded = []
    for badge in Badge.objects.all():
        qualifies = False
        if badge.criteria_type == Badge.CRITERIA_CONTRIBUTIONS and verified_count >= badge.threshold:
            qualifies = True
        elif badge.criteria_type == Badge.CRITERIA_LIFETIME_POINTS and user.lifetime_points >= badge.threshold:
            qualifies = True
        elif badge.criteria_type == Badge.CRITERIA_STREAK and user.current_streak_days >= badge.threshold:
            qualifies = True

        if qualifies:
            _, created = CitizenBadge.objects.get_or_create(citizen=user, badge=badge)
            if created:
                awarded.append(badge)
    return awarded


def _issue_eligible_scratch_cards(user: User, prev_lifetime: int, new_lifetime: int, policy: RewardPolicyConfig) -> list[ScratchCard]:
    created_cards = []
    step = max(1, policy.points_per_scratch_card)
    prev_milestones = prev_lifetime // step
    new_milestones = new_lifetime // step

    def _create_one(trigger_ref: str, bonus_label_prefix: str = "") -> ScratchCard | None:
        tier = _pick_scratch_tier()
        if tier:
            reward_type = tier.reward_type
            reward_label = f"{bonus_label_prefix}{tier.reward_label}"
            bonus_points = tier.bonus_points
            voucher_code = f"VCH-{secrets.token_hex(4).upper()}" if reward_type in {ScratchCardRewardTier.REWARD_VOUCHER, ScratchCardRewardTier.REWARD_COUPON, ScratchCardRewardTier.REWARD_ECO_GIFT} else ""
        else:
            reward_type = ScratchCardRewardTier.REWARD_BONUS_POINTS
            reward_label = f"{bonus_label_prefix}15 Bonus Civic Points"
            bonus_points = 15
            voucher_code = ""

        try:
            card = ScratchCard.objects.create(
                citizen=user,
                tier=tier,
                reward_type=reward_type,
                reward_label=reward_label[:160],
                bonus_points=bonus_points,
                voucher_code=voucher_code,
                trigger_ref=trigger_ref,
                expires_at=timezone.now() + timedelta(days=policy.scratch_card_expiry_days),
            )
            return card
        except IntegrityError:
            return None

    for milestone in range(prev_milestones + 1, new_milestones + 1):
        card = _create_one(trigger_ref=f"pts-milestone:{user.id}:{milestone}")
        if card:
            created_cards.append(card)

    bonus_step = max(1, policy.bonus_threshold_points)
    if (new_lifetime // bonus_step) > (prev_lifetime // bonus_step):
        bonus_idx = new_lifetime // bonus_step
        card = _create_one(trigger_ref=f"bonus-milestone:{user.id}:{bonus_idx}", bonus_label_prefix="[Bonus] ")
        if card:
            created_cards.append(card)

    return created_cards


def credit_points(
    citizen_id: int,
    points: int,
    entry_type: str,
    source_type: str,
    source_id: str,
    idempotency_key: str,
    description: str,
    update_streak: bool = False,
) -> tuple[PointLedgerEntry, list[ScratchCard]]:
    """Atomically credit points to a citizen, issue milestone scratch cards, and evaluate badges."""
    if points <= 0:
        raise ValueError("Points credit must be positive.")

    existing = PointLedgerEntry.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        return existing, []

    policy = get_active_policy()

    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=citizen_id)
        existing = PointLedgerEntry.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing, []

        if source_type == "SNAP" and policy.max_daily_points_per_citizen > 0:
            today_earned = (
                PointLedgerEntry.objects.filter(
                    citizen=user,
                    source_type="SNAP",
                    created_at__date=timezone.localdate(),
                    points_delta__gt=0,
                ).aggregate(total=Sum("points_delta"))["total"]
                or 0
            )
            if today_earned + points > policy.max_daily_points_per_citizen:
                allowed = max(0, policy.max_daily_points_per_citizen - today_earned)
                if allowed == 0:
                    raise ValueError("Daily maximum reward points limit reached for this citizen.")
                points = allowed

        prev_lifetime = user.lifetime_points
        new_balance = user.total_points + points
        new_lifetime = user.lifetime_points + points

        expires_at = (
            timezone.now() + timedelta(days=policy.points_expiry_days)
            if policy.points_expiry_days
            else None
        )

        entry = PointLedgerEntry.objects.create(
            citizen=user,
            entry_type=entry_type,
            points_delta=points,
            balance_after=new_balance,
            source_type=source_type,
            source_id=str(source_id),
            idempotency_key=idempotency_key,
            description=description[:255],
            expires_at=expires_at,
        )

        user.total_points = new_balance
        user.lifetime_points = new_lifetime
        if update_streak:
            today = timezone.localdate()
            if user.last_contribution_date == today - timedelta(days=1):
                user.current_streak_days += 1
            elif user.last_contribution_date != today:
                user.current_streak_days = 1
            user.last_contribution_date = today

        user.save(
            update_fields=[
                "total_points",
                "lifetime_points",
                "current_streak_days",
                "last_contribution_date",
                "updated_at",
            ]
        )

        new_cards = _issue_eligible_scratch_cards(user, prev_lifetime, new_lifetime, policy)
        _evaluate_and_award_badges(user)

    REWARD_POINTS_AWARDED_TOTAL.labels(source=source_type).inc(points)
    publish_event(
        "reward.earned",
        {
            "citizen_id": citizen_id,
            "points": points,
            "balance_after": new_balance,
            "source_type": source_type,
            "source_id": str(source_id),
            "description": description,
        },
        key=str(citizen_id),
    )
    for card in new_cards:
        publish_event(
            "scratchcard.generated",
            {
                "citizen_id": citizen_id,
                "card_id": card.id,
                "card_code": card.card_code,
                "expires_at": card.expires_at.isoformat(),
            },
            key=str(citizen_id),
        )
    return entry, new_cards


def award_points_for_snap(snap: ContributionSnap) -> int:
    points = snap.category.default_points
    entry, _ = credit_points(
        citizen_id=snap.citizen_id,
        points=points,
        entry_type=PointLedgerEntry.TYPE_EARN,
        source_type="SNAP",
        source_id=str(snap.id),
        idempotency_key=f"snap-reward:{snap.id}",
        description=f"Approved snap: {snap.title}",
        update_streak=True,
    )
    return entry.points_delta


def reveal_scratch_card(card_id: int, citizen: User) -> ScratchCard:
    with transaction.atomic():
        card = ScratchCard.objects.select_for_update().get(pk=card_id, citizen=citizen)
        if card.expires_at < timezone.now() and card.status == ScratchCard.STATUS_UNSCRATCHED:
            card.status = ScratchCard.STATUS_EXPIRED
            card.save(update_fields=["status"])
            raise ValueError("Scratch card has expired.")
        if card.status == ScratchCard.STATUS_UNSCRATCHED:
            card.status = ScratchCard.STATUS_REVEALED
            card.revealed_at = timezone.now()
            card.save(update_fields=["status", "revealed_at"])
        return card


def claim_scratch_card(card_id: int, citizen: User) -> ScratchCard:
    with transaction.atomic():
        card = ScratchCard.objects.select_for_update().get(pk=card_id, citizen=citizen)
        if card.status == ScratchCard.STATUS_CLAIMED:
            return card
        if card.expires_at < timezone.now() and card.status != ScratchCard.STATUS_REVEALED:
            card.status = ScratchCard.STATUS_EXPIRED
            card.save(update_fields=["status"])
            raise ValueError("Scratch card has expired.")
        if card.status == ScratchCard.STATUS_UNSCRATCHED:
            card.revealed_at = timezone.now()
        card.status = ScratchCard.STATUS_CLAIMED
        card.claimed_at = timezone.now()
        card.save(update_fields=["status", "revealed_at", "claimed_at"])

    if card.bonus_points > 0:
        credit_points(
            citizen_id=citizen.id,
            points=card.bonus_points,
            entry_type=PointLedgerEntry.TYPE_BONUS,
            source_type="SCRATCH_CARD",
            source_id=str(card.id),
            idempotency_key=f"scratch-claim:{card.id}",
            description=f"Scratch card reward ({card.card_code}): {card.reward_label}",
        )

    log_activity(citizen.id, "SCRATCH_CARD_CLAIMED", "scratch_card", str(card.id), {"reward": card.reward_label})
    return card


def redeem_gift(citizen_id: int, gift_id: int, quantity: int, idempotency_key: str) -> GiftRedemption:
    if quantity < 1:
        raise ValueError("Quantity must be at least 1.")

    existing = GiftRedemption.objects.filter(idempotency_key=idempotency_key).first()
    if existing:
        return existing

    with transaction.atomic():
        existing = GiftRedemption.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            return existing

        user = User.objects.select_for_update().get(pk=citizen_id)
        gift = GiftItem.objects.select_for_update().get(pk=gift_id)

        if not gift.is_active:
            raise ValueError("Gift is no longer active.")
        if gift.stock_quantity < quantity:
            raise ValueError("Insufficient gift inventory.")

        total_cost = gift.points_required * quantity
        if user.total_points < total_cost:
            raise ValueError("Insufficient reward points balance.")

        gift.stock_quantity -= quantity
        gift.save(update_fields=["stock_quantity", "updated_at"])

        user.total_points -= total_cost
        user.save(update_fields=["total_points", "updated_at"])

        PointLedgerEntry.objects.create(
            citizen=user,
            entry_type=PointLedgerEntry.TYPE_REDEEM,
            points_delta=-total_cost,
            balance_after=user.total_points,
            source_type="GIFT_REDEMPTION",
            source_id=str(gift.id),
            idempotency_key=f"redeem:{idempotency_key}",
            description=f"Redeemed {quantity}x {gift.name}",
        )

        initial_status = (
            GiftRedemption.STATUS_PENDING
            if gift.requires_manual_approval
            else GiftRedemption.STATUS_CONFIRMED
        )
        redemption = GiftRedemption.objects.create(
            citizen=user,
            gift=gift,
            points_spent=total_cost,
            quantity=quantity,
            status=initial_status,
            idempotency_key=idempotency_key,
        )

    publish_event(
        "reward.redeemed",
        {
            "redemption_id": redemption.id,
            "reference_code": redemption.reference_code,
            "citizen_id": citizen_id,
            "gift_id": gift_id,
            "gift_name": redemption.gift.name,
            "points_spent": total_cost,
            "status": redemption.status,
        },
        key=str(citizen_id),
    )
    log_activity(citizen_id, "GIFT_REDEEMED", "redemption", str(redemption.id), {"gift_id": gift_id})
    return redemption
