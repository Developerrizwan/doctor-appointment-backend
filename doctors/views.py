"""Views for specialities and doctors."""

from rest_framework import mixins, permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from accounts.permissions import IsAdminRole, IsDoctorRole
from tenants.permissions import IsInCurrentTenant

from .filters import DoctorFilter
from .models import Doctor, Speciality
from .serializers import (
    AvailabilitySerializer,
    DoctorSerializer,
    DoctorWriteSerializer,
    SpecialitySerializer,
)


class SpecialityViewSet(mixins.ListModelMixin,
                        mixins.RetrieveModelMixin,
                        viewsets.GenericViewSet):
    """Public, read-only list of specialities."""

    queryset = Speciality.objects.all()
    serializer_class = SpecialitySerializer
    permission_classes = [permissions.AllowAny]
    pagination_class = None  # the menu is a short fixed list


class DoctorViewSet(viewsets.ModelViewSet):
    """
    Public list/detail with filtering; admin-only create/update/delete.
    Doctors toggle their own availability via `me/availability`.
    """

    filterset_class = DoctorFilter
    search_fields = ["user__name"]
    ordering_fields = ["fees", "created_at"]
    ordering = ["id"]

    def get_queryset(self):
        # Fresh per request so the tenant scope always applies (the manager can't
        # be evaluated once at import time and cached unscoped).
        return Doctor.objects.select_related("user", "speciality").all()

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.AllowAny()]
        if self.action == "my_availability":
            return [IsDoctorRole(), IsInCurrentTenant()]
        # create / update / partial_update / destroy
        return [IsAdminRole(), IsInCurrentTenant()]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return DoctorWriteSerializer
        return DoctorSerializer

    def perform_create(self, serializer):
        # The tenant owns the new doctor — never trust a client-supplied hospital.
        serializer.save(hospital=self.request.tenant)

    @action(detail=False, methods=["patch"], url_path="me/availability")
    def my_availability(self, request, *args, **kwargs):
        """PATCH /api/doctors/me/availability/ — the logged-in doctor toggles it."""
        doctor = request.user.doctor_profile
        serializer = AvailabilitySerializer(doctor, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(DoctorSerializer(doctor, context={"request": request}).data)
