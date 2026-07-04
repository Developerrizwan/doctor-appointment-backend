"""Public (tenant-less) routes, mounted at /api/public/."""

from django.urls import path

from .public_views import HospitalSignupView, SlugCheckView

urlpatterns = [
    path("slug-check/", SlugCheckView.as_view(), name="public-slug-check"),
    path("signup/", HospitalSignupView.as_view(), name="public-signup"),
]
