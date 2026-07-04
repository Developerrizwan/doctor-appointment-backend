"""
Tenant middleware: resolves the tenant once per request and makes it available
everywhere as `request.tenant` (views/permissions) and via contextvars
(managers/serializers). Unknown/inactive tenant on a tenant-required path → 404.
"""

import re

from django.http import JsonResponse

from .context import reset_current_tenant, set_current_tenant
from .resolver import RESERVED, get_resolver

_TENANT_PATH_RE = re.compile(r"^/api/(?P<slug>[^/]+)/")


class TenantMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.resolver = get_resolver()

    def __call__(self, request):
        path = request.path_info
        requires_tenant = False
        tenant = None

        if path.startswith("/api/"):
            match = _TENANT_PATH_RE.match(path)
            if match and match.group("slug") not in RESERVED:
                # A /api/<slug>/… path — a tenant is mandatory here.
                requires_tenant = True
            # Run the resolver for any /api/ path (host resolver may match even
            # a reserved-prefix path once custom domains exist).
            tenant = self.resolver.resolve(request)

        request.tenant = tenant
        tokens = set_current_tenant(tenant, scope_required=requires_tenant)
        try:
            if requires_tenant and tenant is None:
                # Indistinguishable from "no such hospital" — avoids enumeration.
                return JsonResponse({"detail": "Hospital not found."}, status=404)
            return self.get_response(request)
        finally:
            reset_current_tenant(tokens)
