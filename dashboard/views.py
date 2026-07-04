"""Admin and doctor dashboard endpoints (read-only aggregates)."""

from django.db.models import Count, F, Sum
from django.db.models.functions import TruncDate
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User
from accounts.permissions import IsAdminRole, IsDoctorRole
from tenants.permissions import IsInCurrentTenant
from appointments.models import Appointment
from appointments.serializers import AppointmentSerializer
from doctors.models import Doctor

LATEST_LIMIT = 5


def _paid_revenue(qs):
    """Sum of amounts for paid, non-cancelled appointments."""
    total = qs.filter(payment=True, cancelled=False).aggregate(total=Sum("amount"))
    return total["total"] or 0


class AdminDashboardView(APIView):
    """GET /api/dashboard/admin/ — totals, revenue, latest, and chart data."""

    permission_classes = [IsInCurrentTenant, IsAdminRole]

    def get(self, request, *args, **kwargs):
        # Doctor/Appointment are auto-scoped to request.tenant by their manager.
        appts = Appointment.objects.all()

        totals = {
            "doctors": Doctor.objects.count(),
            # Users are not auto-scoped, so filter patients by tenant explicitly.
            "patients": User.objects.filter(
                role=User.Role.PATIENT, hospital=request.tenant
            ).count(),
            "appointments": appts.count(),
        }

        latest = (
            appts.select_related(
                "doctor", "doctor__user", "doctor__speciality", "patient"
            ).order_by("-created_at")[:LATEST_LIMIT]
        )

        over_time = list(
            appts.annotate(date=TruncDate("created_at"))
            .values("date")
            .annotate(count=Count("id"))
            .order_by("date")
        )
        by_speciality = list(
            appts.values(speciality=F("doctor__speciality__name"))
            .annotate(count=Count("id"))
            .order_by("-count")
        )

        return Response({
            "totals": totals,
            "revenue": _paid_revenue(appts),
            "latest_appointments": AppointmentSerializer(
                latest, many=True, context={"request": request}
            ).data,
            "charts": {
                "appointments_over_time": over_time,
                "by_speciality": by_speciality,
            },
        })


class DoctorDashboardView(APIView):
    """GET /api/<slug>/dashboard/doctor/ — the logged-in doctor's own stats."""

    permission_classes = [IsInCurrentTenant, IsDoctorRole]

    def get(self, request, *args, **kwargs):
        doctor = request.user.doctor_profile
        appts = Appointment.objects.filter(doctor=doctor)

        latest = (
            appts.select_related(
                "doctor", "doctor__user", "doctor__speciality", "patient"
            ).order_by("-created_at")[:LATEST_LIMIT]
        )

        return Response({
            "earnings": _paid_revenue(appts),
            "appointments": appts.count(),
            "patients": appts.values("patient").distinct().count(),
            "latest_appointments": AppointmentSerializer(
                latest, many=True, context={"request": request}
            ).data,
        })
