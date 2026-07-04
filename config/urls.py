"""
Root URL configuration.

All API routes are namespaced under /api/. Interactive API docs (Swagger UI)
are served at /api/docs/ and the raw OpenAPI schema at /api/schema/.
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    # API docs
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    # Public self-signup (tenant-less)
    path("api/public/", include("tenants.urls_public")),
    # Platform-owner control plane (tenant-less)
    path("api/platform/", include("tenants.urls_platform")),
    # Global (non-tenant) routes
    path("api/", include("doctors.urls")),                # specialities (global catalog)
    # Tenant-scoped routes — everything under a hospital slug
    path("api/<slug:hospital_slug>/", include("config.tenant_urls")),
]

# Serve uploaded media during development.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
