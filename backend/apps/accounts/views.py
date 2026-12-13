import hashlib
import logging
import secrets
from datetime import timedelta

from django.contrib.auth import authenticate
from django.db.models import Q
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.kafka import publish_event
from apps.core.metrics import AUTH_FAILURES_TOTAL
from apps.core.mongo import get_mongo_db, log_activity, log_audit

from .models import LoginHistory, RolePermissionPolicy, User
from .otp import issue_otp, verify_otp
from .permissions import IsSuperOrMunicipalAdmin
from .serializers import (
    CitizenRegisterSerializer,
    EmployeeAdminSerializer,
    EmployeeCreateSerializer,
    MunicipalStaffInvitationCreateSerializer,
    EmployeeUpdateSerializer,
    LoginHistorySerializer,
    RolePermissionPolicySerializer,
    UserPublicSerializer,
)


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class CitizenRegisterView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        serializer = CitizenRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        issue_otp(user, purpose="verify")
        publish_event(
            "citizen.registered",
            {
                "user_id": user.id,
                "username": user.username,
                "ward_id": user.ward_id,
            },
            key=str(user.id),
        )
        log_activity(user.id, "CITIZEN_REGISTERED", "user", str(user.id), {"ward_id": user.ward_id})

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": UserPublicSerializer(user).data,
                "tokens": {"access": str(refresh.access_token), "refresh": str(refresh)},
                "message": "Registration successful. Please verify your account with the OTP sent to your email.",
            },
            status=status.HTTP_201_CREATED,
        )


class VerifyOtpView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        identifier = (request.data.get("email") or request.data.get("username") or "").strip()
        code = request.data.get("otp") or ""
        user = User.objects.filter(Q(email__iexact=identifier) | Q(username__iexact=identifier)).first()
        if not user:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Account not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        ok, msg = verify_otp(user, code, purpose="verify")
        if not ok:
            AUTH_FAILURES_TOTAL.labels(reason="invalid_otp", user_category=user.user_category).inc()
            return Response(
                {"error": {"code": "INVALID_OTP", "message": msg}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.is_verified = True
        user.save(update_fields=["is_verified", "updated_at"])
        log_activity(user.id, "ACCOUNT_VERIFIED", "user", str(user.id))
        return Response({"verified": True, "message": msg})


class ResendOtpView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        identifier = (request.data.get("email") or request.data.get("username") or "").strip()
        purpose = request.data.get("purpose", "verify")
        if purpose not in {"verify", "reset"}:
            purpose = "verify"
        user = User.objects.filter(Q(email__iexact=identifier) | Q(username__iexact=identifier)).first()
        if not user:
            return Response({"message": "If an account exists, an OTP has been sent."})
        ok, msg = issue_otp(user, purpose=purpose)
        if not ok:
            return Response(
                {"error": {"code": "RATE_LIMIT_EXCEEDED", "message": msg}},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )
        return Response({"message": msg})


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def post(self, request):
        identifier = (request.data.get("username") or request.data.get("email") or "").strip()
        password = request.data.get("password") or ""
        portal = (request.data.get("portal") or "").upper()

        candidate = User.objects.filter(Q(username__iexact=identifier) | Q(email__iexact=identifier)).first()
        user = authenticate(request, username=candidate.username, password=password) if candidate else None

        ip = _client_ip(request)
        ua = request.META.get("HTTP_USER_AGENT", "")[:255]

        if not user:
            category = candidate.user_category if candidate else "UNKNOWN"
            AUTH_FAILURES_TOTAL.labels(reason="bad_credentials", user_category=category).inc()
            if candidate:
                LoginHistory.objects.create(
                    user=candidate,
                    portal=portal or candidate.user_category,
                    ip_address=ip,
                    user_agent=ua,
                    succeeded=False,
                    failure_reason="Invalid credentials",
                )
            return Response(
                {"error": {"code": "UNAUTHORIZED", "message": "Invalid username/email or password."}},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if user.is_suspended or not user.is_active:
            AUTH_FAILURES_TOTAL.labels(reason="suspended", user_category=user.user_category).inc()
            LoginHistory.objects.create(
                user=user,
                portal=portal or user.user_category,
                ip_address=ip,
                user_agent=ua,
                succeeded=False,
                failure_reason="Account suspended or inactive",
            )
            return Response(
                {"error": {"code": "FORBIDDEN", "message": "This account is suspended or inactive."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        if portal in {User.CATEGORY_CITIZEN, User.CATEGORY_MUNICIPAL} and user.user_category != portal:
            AUTH_FAILURES_TOTAL.labels(reason="portal_mismatch", user_category=user.user_category).inc()
            return Response(
                {"error": {"code": "FORBIDDEN", "message": f"Account is not authorized for {portal} portal."}},
                status=status.HTTP_403_FORBIDDEN,
            )

        LoginHistory.objects.create(
            user=user,
            portal=portal or user.user_category,
            ip_address=ip,
            user_agent=ua,
            succeeded=True,
        )
        log_activity(user.id, "LOGIN_SUCCESS", "user", str(user.id), {"portal": portal or user.user_category})

        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "user": UserPublicSerializer(user).data,
                "tokens": {"access": str(refresh.access_token), "refresh": str(refresh)},
            }
        )


class LogoutView(APIView):
    def post(self, request):
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                token = RefreshToken(refresh_token)
                token.blacklist()
            except Exception as exc:
                logging.getLogger(__name__).debug("Token blacklist skipped: %s", exc)
        log_activity(request.user.id, "LOGOUT", "user", str(request.user.id))
        return Response({"message": "Logged out."})


class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        identifier = (request.data.get("email") or request.data.get("username") or "").strip()
        code = request.data.get("otp") or ""
        new_password = request.data.get("new_password") or ""

        user = User.objects.filter(Q(email__iexact=identifier) | Q(username__iexact=identifier)).first()
        if not user:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Account not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        ok, msg = verify_otp(user, code, purpose="reset")
        if not ok:
            return Response(
                {"error": {"code": "INVALID_OTP", "message": msg}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if len(new_password) < 8:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "Password must be at least 8 characters."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])
        log_activity(user.id, "PASSWORD_RESET", "user", str(user.id))
        return Response({"message": "Password updated successfully."})


class MeView(APIView):
    def get(self, request):
        return Response(UserPublicSerializer(request.user).data)

    def patch(self, request):
        serializer = UserPublicSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_activity(request.user.id, "PROFILE_UPDATED", "user", str(request.user.id))
        return Response(serializer.data)


class EmployeeListCreateView(generics.ListCreateAPIView):
    permission_classes = [IsSuperOrMunicipalAdmin]
    filterset_fields = ["municipal_role", "department", "ward", "is_suspended"]
    search_fields = ["username", "email", "first_name", "last_name", "employee_code"]

    def get_queryset(self):
        return User.objects.filter(user_category=User.CATEGORY_MUNICIPAL).select_related("ward", "department")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return EmployeeCreateSerializer
        return EmployeeAdminSerializer

    def perform_create(self, serializer):
        emp = serializer.save()
        log_audit(
            self.request.user.id,
            self.request.user.municipal_role,
            "CREATE_EMPLOYEE",
            str(emp.id),
            {"role": emp.municipal_role, "ward_id": emp.ward_id, "department_id": emp.department_id},
        )


class EmployeeInvitationCreateView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def post(self, request):
        serializer = MunicipalStaffInvitationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        invitation_code = secrets.token_urlsafe(32)
        invitation = serializer.save(
            code_hash=hashlib.sha256(invitation_code.encode("utf-8")).hexdigest(),
            created_by=request.user,
            expires_at=timezone.now() + timedelta(days=7),
        )
        log_audit(
            request.user.id,
            request.user.municipal_role,
            "CREATE_MUNICIPAL_STAFF_INVITATION",
            str(invitation.id),
            {"email": invitation.email, "role": invitation.municipal_role},
        )
        return Response(
            {
                "invitation_code": invitation_code,
                "email": invitation.email,
                "expires_at": invitation.expires_at,
            },
            status=status.HTTP_201_CREATED,
        )


class EmployeeApprovalView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def post(self, request, pk):
        employee = User.objects.filter(pk=pk, user_category=User.CATEGORY_MUNICIPAL).first()
        if not employee:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Municipal staff account not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if employee.staff_approval_status != User.STAFF_APPROVAL_PENDING:
            return Response(
                {"error": {"code": "INVALID_STATE", "message": "This staff registration is not awaiting approval."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        action = request.data.get("action")
        if action == "approve":
            if not employee.is_verified:
                return Response(
                    {"error": {"code": "EMAIL_NOT_VERIFIED", "message": "The applicant must verify their email first."}},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            employee.staff_approval_status = User.STAFF_APPROVAL_APPROVED
            employee.is_active = True
        elif action == "reject":
            employee.staff_approval_status = User.STAFF_APPROVAL_REJECTED
            employee.is_active = False
        else:
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "action must be approve or reject."}},
                status=status.HTTP_400_BAD_REQUEST,
            )

        employee.save(update_fields=["staff_approval_status", "is_active", "updated_at"])
        log_audit(
            request.user.id,
            request.user.municipal_role,
            f"{action.upper()}_MUNICIPAL_STAFF_REGISTRATION",
            str(employee.id),
            {"email": employee.email, "role": employee.municipal_role},
        )
        return Response(EmployeeAdminSerializer(employee).data)


class EmployeeDetailView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsSuperOrMunicipalAdmin]
    queryset = User.objects.filter(user_category=User.CATEGORY_MUNICIPAL)

    def get_serializer_class(self):
        if self.request.method in {"PUT", "PATCH"}:
            return EmployeeUpdateSerializer
        return UserPublicSerializer

    def perform_update(self, serializer):
        emp = serializer.save()
        log_audit(
            self.request.user.id,
            self.request.user.municipal_role,
            "UPDATE_EMPLOYEE",
            str(emp.id),
            {"role": emp.municipal_role, "is_suspended": emp.is_suspended},
        )


class CitizenListView(generics.ListAPIView):
    permission_classes = [IsSuperOrMunicipalAdmin]
    serializer_class = UserPublicSerializer
    filterset_fields = ["ward", "is_verified", "is_suspended"]
    search_fields = ["username", "email", "first_name", "last_name", "display_name"]

    def get_queryset(self):
        return User.objects.filter(user_category=User.CATEGORY_CITIZEN).select_related("ward")


class CitizenStatusUpdateView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def patch(self, request, pk):
        citizen = User.objects.filter(pk=pk, user_category=User.CATEGORY_CITIZEN).first()
        if not citizen:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Citizen not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        is_suspended = bool(request.data.get("is_suspended", citizen.is_suspended))
        citizen.is_suspended = is_suspended
        citizen.save(update_fields=["is_suspended", "updated_at"])
        log_audit(
            request.user.id,
            request.user.municipal_role,
            "UPDATE_CITIZEN_STATUS",
            str(citizen.id),
            {"is_suspended": is_suspended},
        )
        return Response(UserPublicSerializer(citizen).data)


class LoginHistoryListView(generics.ListAPIView):
    permission_classes = [IsSuperOrMunicipalAdmin]
    serializer_class = LoginHistorySerializer
    queryset = LoginHistory.objects.select_related("user").all()
    filterset_fields = ["succeeded", "portal"]


class AuditLogListView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def get(self, request):
        try:
            db = get_mongo_db()
            docs = list(db.audit_logs.find({}, {"_id": 0}).sort("created_at", -1).limit(100))
        except Exception:
            docs = []
        return Response({"data": docs})


class RolePermissionPolicyListUpdateView(APIView):
    permission_classes = [IsSuperOrMunicipalAdmin]

    def get(self, request):
        policies = RolePermissionPolicy.objects.all()
        return Response({"data": RolePermissionPolicySerializer(policies, many=True).data})

    def put(self, request):
        role = request.data.get("role")
        perms = request.data.get("permissions")
        if not role or not isinstance(perms, dict):
            return Response(
                {"error": {"code": "VALIDATION_ERROR", "message": "role and permissions dict are required."}},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        obj, _ = RolePermissionPolicy.objects.update_or_create(role=role, defaults={"permissions": perms})
        log_audit(request.user.id, request.user.municipal_role, "UPDATE_ROLE_PERMISSIONS", role, {"permissions": perms})
        return Response(RolePermissionPolicySerializer(obj).data)
