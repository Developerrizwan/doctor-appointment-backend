"""Filters for the doctors list."""

from django_filters import rest_framework as filters

from .models import Doctor


class DoctorFilter(filters.FilterSet):
    # ?speciality=<slug> matches the frontend speciality menu links.
    speciality = filters.CharFilter(
        field_name="speciality__slug", lookup_expr="iexact"
    )
    available = filters.BooleanFilter(field_name="available")

    class Meta:
        model = Doctor
        fields = ["speciality", "available"]
