from rest_framework import permissions

from .models import User

ADMIN_ROLES = {User.ROLE_SUPER_ADMIN, User.ROLE_MUNICIPAL_ADMIN}
SUPERVISOR_ROLES = {
    User.ROLE_SUPER_ADMIN,
    User.ROLE_MUNICIPAL_ADMIN,
    User.ROLE_DEPARTMENT_OFFICER,
    User.ROLE_WARD_OFFICER,
}
ALL_MUNICIPAL_ROLES = {
    User.ROLE_SUPER_ADMIN,
    User.ROLE_MUNICIPAL_ADMIN,
    User.ROLE_DEPARTMENT_OFFICER,
    User.ROLE_WARD_OFFICER,
    User.ROLE_FIELD_WORKER,
    User.ROLE_DATA_ENTRY,
}


class IsCitizen(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and not user.is_suspended and user.user_category == User.CATEGORY_CITIZEN)


class IsMunicipalPersonnel(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and not user.is_suspended
            and user.user_category == User.CATEGORY_MUNICIPAL
            and user.municipal_role in ALL_MUNICIPAL_ROLES
        )


class IsSuperOrMunicipalAdmin(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and not user.is_suspended
            and user.user_category == User.CATEGORY_MUNICIPAL
            and user.municipal_role in ADMIN_ROLES
        )


class IsSnapVerifier(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and not user.is_suspended
            and user.user_category == User.CATEGORY_MUNICIPAL
            and user.municipal_role in SUPERVISOR_ROLES
        )


def scope_queryset_for_user(queryset, user: User, citizen_field: str = "citizen", ward_field: str = "ward", dept_field: str = "department", assignee_field: str = "assigned_to"):
    """Enforce strict tenant/role/ward/department scoping for every query."""
    if not user or not user.is_authenticated or user.is_suspended:
        return queryset.none()

    if user.user_category == User.CATEGORY_CITIZEN:
        return queryset.filter(**{citizen_field: user})

    role = user.municipal_role
    if role in ADMIN_ROLES:
        return queryset
    if role == User.ROLE_DEPARTMENT_OFFICER:
        if user.department_id:
            return queryset.filter(**{f"{dept_field}_id": user.department_id})
        return queryset.none()
    if role == User.ROLE_WARD_OFFICER:
        if user.ward_id:
            return queryset.filter(**{f"{ward_field}_id": user.ward_id})
        return queryset.none()
    if role == User.ROLE_FIELD_WORKER:
        if assignee_field:
            return queryset.filter(**{assignee_field: user})
        if user.ward_id:
            return queryset.filter(**{f"{ward_field}_id": user.ward_id})
        return queryset.none()
    if role == User.ROLE_DATA_ENTRY:
        if user.ward_id:
            return queryset.filter(**{f"{ward_field}_id": user.ward_id})
        return queryset

    return queryset.none()
