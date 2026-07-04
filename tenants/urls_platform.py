"""Platform-owner routes, mounted at /api/platform/ (tenant-less)."""

from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import HospitalViewSet, PlatformLoginView

router = DefaultRouter()
router.register("hospitals", HospitalViewSet, basename="hospital")

urlpatterns = [
    path("auth/login/", PlatformLoginView.as_view(), name="platform-login"),
] + router.urls
