from rest_framework import permissions, viewsets

from apps.core.mongo import log_audit

from .models import Department, Ward
from .serializers import DepartmentSerializer, WardSerializer


class IsAdminOrReadOnly(permissions.BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.user_category == "MUNICIPAL"
            and user.municipal_role in {"SUPER_ADMIN", "MUNICIPAL_ADMIN"}
        )


class DepartmentViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["is_active"]
    search_fields = ["name", "code"]

    def perform_create(self, serializer):
        obj = serializer.save()
        log_audit(self.request.user.id, self.request.user.municipal_role, "CREATE_DEPARTMENT", str(obj.id), {"code": obj.code})

    def perform_update(self, serializer):
        obj = serializer.save()
        log_audit(self.request.user.id, self.request.user.municipal_role, "UPDATE_DEPARTMENT", str(obj.id), {"code": obj.code})


class WardViewSet(viewsets.ModelViewSet):
    queryset = Ward.objects.all()
    serializer_class = WardSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["is_active", "is_snap_eligible", "zone"]
    search_fields = ["name", "code", "zone"]

    def perform_create(self, serializer):
        obj = serializer.save()
        log_audit(self.request.user.id, self.request.user.municipal_role, "CREATE_WARD", str(obj.id), {"code": obj.code})

    def perform_update(self, serializer):
        obj = serializer.save()
        log_audit(self.request.user.id, self.request.user.municipal_role, "UPDATE_WARD", str(obj.id), {"code": obj.code})
