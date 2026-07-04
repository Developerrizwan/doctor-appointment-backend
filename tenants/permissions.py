"""Tenant-aware permission: a user may only act within their own hospital."""

from rest_framework.permissions import BasePermission

from accounts.models import User


class IsPlatformOwner(BasePermission):
    """Only the tenant-less platform owner (cross-tenant control plane)."""

    message = "Platform owner access required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.role == User.Role.PLATFORM_OWNER
        )


class IsInCurrentTenant(BasePermission):
    """
    Authenticated + belongs to the resolved tenant. The platform owner
    (tenant-less, cross-tenant) is exempt. This is what stops a Hospital A token
    from being used against Hospital B's URL.
    """

    message = "You do not belong to this hospital."

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if user.role == User.Role.PLATFORM_OWNER:
            return True
        tenant = getattr(request, "tenant", None)
        return tenant is not None and user.hospital_id == tenant.id
