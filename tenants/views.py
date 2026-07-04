"""Platform-owner control plane: create/approve hospitals, onboard admins."""

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import Hospital
from .permissions import IsPlatformOwner
from .serializers import (
    HospitalAdminCreateSerializer,
    HospitalCreateSerializer,
    HospitalSerializer,
    PlatformLoginSerializer,
)

User = get_user_model()


class PlatformLoginView(TokenObtainPairView):
    """POST /api/platform/auth/login/ — tenant-less platform-owner login."""

    serializer_class = PlatformLoginSerializer
    permission_classes = [permissions.AllowAny]


class HospitalViewSet(viewsets.ModelViewSet):
    """Manage hospital tenants (platform owner only, cross-tenant)."""

    queryset = Hospital.objects.all()
    permission_classes = [IsPlatformOwner]

    def get_serializer_class(self):
        if self.action == "create":
            return HospitalCreateSerializer
        return HospitalSerializer

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """Approve a pending hospital → it becomes active/resolvable."""
        hospital = self.get_object()
        hospital.status = Hospital.Status.APPROVED
        hospital.is_active = True
        hospital.approved_at = timezone.now()
        hospital.approved_by = request.user
        hospital.save()
        return Response(
            HospitalSerializer(hospital, context={"request": request}).data
        )

    @action(detail=True, methods=["post"])
    def suspend(self, request, pk=None):
        """Suspend a hospital → it stops resolving (existing sessions aside)."""
        hospital = self.get_object()
        hospital.status = Hospital.Status.SUSPENDED
        hospital.is_active = False
        hospital.save()
        return Response(
            HospitalSerializer(hospital, context={"request": request}).data
        )

    @action(detail=True, methods=["post"], url_path="admins")
    def create_admin(self, request, pk=None):
        """Onboard this hospital's first (or another) admin account."""
        hospital = self.get_object()
        serializer = HospitalAdminCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        if User.objects.filter(hospital=hospital, email=data["email"]).exists():
            return Response(
                {"email": "An account with this email already exists at this hospital."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        admin = User.objects.create_user(
            email=data["email"],
            password=data["password"],
            name=data["name"],
            role=User.Role.ADMIN,
            hospital=hospital,
        )
        return Response(
            {
                "id": admin.id,
                "email": admin.email,
                "name": admin.name,
                "role": admin.role,
                "hospital": hospital.slug,
            },
            status=status.HTTP_201_CREATED,
        )
