"""Appointment views: booking, role-scoped listing, cancel / pay / complete."""

from django.db import IntegrityError
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from accounts.models import User
from accounts.permissions import IsPatientRole
from tenants.permissions import IsInCurrentTenant

from .models import Appointment
from .serializers import AppointmentSerializer, BookingSerializer


class AppointmentViewSet(mixins.CreateModelMixin,
                         mixins.ListModelMixin,
                         mixins.RetrieveModelMixin,
                         viewsets.GenericViewSet):
    """
    Book, list, and manage appointments.

    Listing is role-scoped: patients see their own, doctors see appointments
    assigned to them, admins see everything.
    """

    permission_classes = [permissions.IsAuthenticated, IsInCurrentTenant]
    filterset_fields = ["cancelled", "payment", "is_completed"]
    ordering_fields = ["slot_date", "created_at"]

    def get_serializer_class(self):
        if self.action == "create":
            return BookingSerializer
        return AppointmentSerializer

    def get_permissions(self):
        if self.action == "create":
            return [IsPatientRole(), IsInCurrentTenant()]
        return super().get_permissions()

    def get_queryset(self):
        user = self.request.user
        qs = Appointment.objects.select_related(
            "doctor", "doctor__user", "doctor__speciality", "patient"
        )
        if user.role == User.Role.ADMIN:
            return qs
        if user.role == User.Role.DOCTOR:
            return qs.filter(doctor__user=user)
        return qs.filter(patient=user)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            serializer.save()
        except IntegrityError:
            # Race: the unique constraint caught a concurrent double-booking.
            return Response(
                {"slot_time": "This slot was just booked. Please choose another time."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    # --- state-changing actions ---

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None, *args, **kwargs):
        """Patient owner (or admin) cancels an appointment."""
        appt = self.get_object()
        user = request.user
        if not (user.role == User.Role.ADMIN or appt.patient_id == user.id):
            raise PermissionDenied("You can only cancel your own appointments.")
        if appt.cancelled:
            return Response({"detail": "Already cancelled."},
                            status=status.HTTP_400_BAD_REQUEST)
        appt.cancelled = True
        appt.save(update_fields=["cancelled"])
        return Response(AppointmentSerializer(appt, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def pay(self, request, pk=None, *args, **kwargs):
        """Patient owner marks the appointment paid (mock payment — flag flip)."""
        appt = self.get_object()
        if appt.patient_id != request.user.id:
            raise PermissionDenied("You can only pay for your own appointments.")
        if appt.cancelled:
            return Response({"detail": "Cannot pay for a cancelled appointment."},
                            status=status.HTTP_400_BAD_REQUEST)
        appt.payment = True
        appt.save(update_fields=["payment"])
        return Response(AppointmentSerializer(appt, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None, *args, **kwargs):
        """The assigned doctor marks the appointment completed."""
        appt = self.get_object()
        if not (request.user.role == User.Role.DOCTOR
                and appt.doctor.user_id == request.user.id):
            raise PermissionDenied("Only the assigned doctor can complete this appointment.")
        if appt.cancelled:
            return Response({"detail": "Cannot complete a cancelled appointment."},
                            status=status.HTTP_400_BAD_REQUEST)
        appt.is_completed = True
        appt.save(update_fields=["is_completed"])
        return Response(AppointmentSerializer(appt, context={"request": request}).data)
