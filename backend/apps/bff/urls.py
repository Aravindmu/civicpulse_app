from django.urls import path

from .views import (
    BffAdminBootstrapView,
    BffCitizenBootstrapView,
    BffLoginView,
    BffLogoutView,
    BffRefreshView,
    BffRegisterView,
    BffRewardsHubView,
    BffSessionView,
    BffStaffRegisterView,
    BffWsTicketView,
)

urlpatterns = [
    path("auth/login/", BffLoginView.as_view(), name="bff-login"),
    path("auth/register/", BffRegisterView.as_view(), name="bff-register"),
    path("auth/staff-register/", BffStaffRegisterView.as_view(), name="bff-staff-register"),
    path("auth/refresh/", BffRefreshView.as_view(), name="bff-refresh"),
    path("auth/logout/", BffLogoutView.as_view(), name="bff-logout"),
    path("auth/session/", BffSessionView.as_view(), name="bff-session"),
    path("auth/ws-ticket/", BffWsTicketView.as_view(), name="bff-ws-ticket"),
    path("citizen/bootstrap/", BffCitizenBootstrapView.as_view(), name="bff-citizen-bootstrap"),
    path("rewards/hub/", BffRewardsHubView.as_view(), name="bff-rewards-hub"),
    path("admin/bootstrap/", BffAdminBootstrapView.as_view(), name="bff-admin-bootstrap"),
]
