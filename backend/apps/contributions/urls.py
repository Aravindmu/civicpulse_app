from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ContributionCategoryViewSet,
    ContributionSnapDetailView,
    ContributionSnapListCreateView,
    ContributionSnapReviewView,
    MasterIssuePinConfirmView,
    MasterIssuePinDispatchView,
    MasterIssuePinListView,
    MasterIssuePinResolveView,
    ProximityCheckView,
)

router = DefaultRouter()
router.register("categories", ContributionCategoryViewSet, basename="snap-category")

urlpatterns = [
    path("", include(router.urls)),
    path("proximity-check/", ProximityCheckView.as_view(), name="proximity-check"),
    path("snaps/", ContributionSnapListCreateView.as_view(), name="snap-list-create"),
    path("snaps/<int:pk>/", ContributionSnapDetailView.as_view(), name="snap-detail"),
    path("snaps/<int:pk>/review/", ContributionSnapReviewView.as_view(), name="snap-review"),
    path("pins/", MasterIssuePinListView.as_view(), name="pin-list"),
    path("pins/<int:pk>/dispatch/", MasterIssuePinDispatchView.as_view(), name="pin-dispatch"),
    path("pins/<int:pk>/resolve/", MasterIssuePinResolveView.as_view(), name="pin-resolve"),
    path("pins/<int:pk>/confirm/", MasterIssuePinConfirmView.as_view(), name="pin-confirm"),
]
