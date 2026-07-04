"""
Tenant-scoped routes, mounted under /api/<slug>/. The slug is resolved to a
tenant by TenantMiddleware before these views run; the views themselves rely on
request.tenant / the auto-scoping managers, not on the slug kwarg.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from appointments.views import AppointmentViewSet
from doctors.views import DoctorViewSet

router = DefaultRouter()
router.register("doctors", DoctorViewSet, basename="doctor")
router.register("appointments", AppointmentViewSet, basename="appointment")

urlpatterns = router.urls + [
    path("auth/", include("accounts.urls")),        # hospital-scoped auth (T4)
    path("dashboard/", include("dashboard.urls")),
]
