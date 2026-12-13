from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AuditLogListView,
    CitizenListView,
    CitizenRegisterView,
    CitizenStatusUpdateView,
    EmployeeDetailView,
    EmployeeApprovalView,
    EmployeeInvitationCreateView,
    EmployeeListCreateView,
    LoginHistoryListView,
    LoginView,
    LogoutView,
    MeView,
    PasswordResetConfirmView,
    ResendOtpView,
    RolePermissionPolicyListUpdateView,
    VerifyOtpView,
)

urlpatterns = [
    path("register/", CitizenRegisterView.as_view(), name="citizen-register"),
    path("verify-otp/", VerifyOtpView.as_view(), name="verify-otp"),
    path("resend-otp/", ResendOtpView.as_view(), name="resend-otp"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("token/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("password-reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
    path("me/", MeView.as_view(), name="me"),
    path("employees/", EmployeeListCreateView.as_view(), name="employee-list-create"),
    path("employee-invitations/", EmployeeInvitationCreateView.as_view(), name="employee-invitation-create"),
    path("employees/<int:pk>/approval/", EmployeeApprovalView.as_view(), name="employee-approval"),
    path("employees/<int:pk>/", EmployeeDetailView.as_view(), name="employee-detail"),
    path("citizens/", CitizenListView.as_view(), name="citizen-list"),
    path("citizens/<int:pk>/status/", CitizenStatusUpdateView.as_view(), name="citizen-status"),
    path("login-history/", LoginHistoryListView.as_view(), name="login-history"),
    path("audit-logs/", AuditLogListView.as_view(), name="audit-logs"),
    path("role-permissions/", RolePermissionPolicyListUpdateView.as_view(), name="role-permissions"),
]
