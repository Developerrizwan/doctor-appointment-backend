"""Dashboard routes, mounted under /api/dashboard/."""

from django.urls import path

from .views import AdminDashboardView, DoctorDashboardView

urlpatterns = [
    path("admin/", AdminDashboardView.as_view(), name="dashboard-admin"),
    path("doctor/", DoctorDashboardView.as_view(), name="dashboard-doctor"),
]
