"""Public (tenant-less) endpoints: slug availability + hospital self-signup."""

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .serializers import PublicHospitalSignupSerializer, slug_status


class SlugCheckView(APIView):
    """GET /api/public/slug-check/?slug=<x> — live availability for the form."""

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "slug_check"

    def get(self, request):
        slug = request.query_params.get("slug", "")
        available, message = slug_status(slug)
        return Response(
            {"slug": slug.lower().strip(), "available": available, "message": message}
        )


class HospitalSignupView(APIView):
    """
    POST /api/public/signup/ — create a PENDING hospital + its first admin.

    Rate-limited. Does NOT log the admin in or activate the hospital; the
    platform owner approves it (Django admin / Swagger) before it goes live.
    """

    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "signup"

    def post(self, request):
        serializer = PublicHospitalSignupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        hospital = result["hospital"]
        return Response(
            {
                "message": "Your hospital has been created and is pending approval.",
                "hospital": {
                    "name": hospital.name,
                    "slug": hospital.slug,
                    "plan": hospital.plan,
                    "status": hospital.status,
                },
            },
            status=status.HTTP_201_CREATED,
        )
