from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminAnalyticsView,
    BadgeListView,
    GiftItemViewSet,
    GiftRedemptionDecisionView,
    GiftRedemptionListCreateView,
    LeaderboardView,
    PointLedgerListView,
    RewardPolicyView,
    RewardSummaryView,
    ScratchCardClaimView,
    ScratchCardListView,
    ScratchCardRevealView,
    ScratchTierViewSet,
)

router = DefaultRouter()
router.register("gifts", GiftItemViewSet, basename="gift-item")
router.register("scratch-tiers", ScratchTierViewSet, basename="scratch-tier")

urlpatterns = [
    path("", include(router.urls)),
    path("summary/", RewardSummaryView.as_view(), name="reward-summary"),
    path("ledger/", PointLedgerListView.as_view(), name="point-ledger"),
    path("scratch-cards/", ScratchCardListView.as_view(), name="scratch-card-list"),
    path("scratch-cards/<int:pk>/reveal/", ScratchCardRevealView.as_view(), name="scratch-card-reveal"),
    path("scratch-cards/<int:pk>/claim/", ScratchCardClaimView.as_view(), name="scratch-card-claim"),
    path("redemptions/", GiftRedemptionListCreateView.as_view(), name="redemption-list-create"),
    path("redemptions/<int:pk>/decision/", GiftRedemptionDecisionView.as_view(), name="redemption-decision"),
    path("leaderboard/", LeaderboardView.as_view(), name="leaderboard"),
    path("policy/", RewardPolicyView.as_view(), name="reward-policy"),
    path("badges/", BadgeListView.as_view(), name="badge-list"),
    path("admin-analytics/", AdminAnalyticsView.as_view(), name="admin-analytics"),
]
