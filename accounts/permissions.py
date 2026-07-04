"""Reusable per-role DRF permissions."""

from rest_framework import permissions

from .models import User


class IsAdminRole(permissions.BasePermission):
    """Allow only users with the `admin` role."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )


class IsDoctorRole(permissions.BasePermission):
    """Allow only users with the `doctor` role."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.DOCTOR
        )


class IsPatientRole(permissions.BasePermission):
    """Allow only users with the `patient` role."""

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.PATIENT
        )


class IsAdminOrReadOnly(permissions.BasePermission):
    """Read for anyone; write only for admins."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMIN
        )
