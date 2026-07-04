"""
Pluggable tenant resolver. Today a tenant is identified by the URL slug; later
the SAME interface can also match a request's host against a verified
custom_domain — WITHOUT changing anything downstream. The resolver chain is the
one and only place that knows *how* a tenant is identified.
"""

import re

from django.conf import settings
from django.utils.module_loading import import_string

from .models import Hospital

# Top-level /api/<x>/ prefixes that are NOT hospital slugs.
RESERVED = {
    "api", "auth", "platform", "admin", "static", "media",
    "docs", "schema", "specialities", "login", "register", "public",
}

_SLUG_RE = re.compile(r"^/api/(?P<slug>[^/]+)/")


class PathSlugResolver:
    """Resolve the tenant from the first path segment: /api/<slug>/… (ACTIVE)."""

    def resolve(self, request):
        match = _SLUG_RE.match(request.path_info)
        if not match:
            return None
        slug = match.group("slug")
        if slug in RESERVED:
            return None
        return Hospital.objects.filter(slug=slug, is_active=True).first()


class HostDomainResolver:
    """Resolve by matching the request host to a verified custom_domain (DORMANT).

    Returns None until hospitals set a custom_domain — so it's a no-op today but
    already wired into the chain, enabling custom domains later with no rewrite.
    """

    def resolve(self, request):
        host = request.get_host().split(":")[0]
        return Hospital.objects.filter(
            custom_domain__iexact=host, is_active=True
        ).first()


class ChainResolver:
    """Try each resolver in order; first non-None wins."""

    def __init__(self, resolvers):
        self.resolvers = resolvers

    def resolve(self, request):
        for resolver in self.resolvers:
            tenant = resolver.resolve(request)
            if tenant is not None:
                return tenant
        return None


def get_resolver():
    # Host first so a future custom domain overrides the slug automatically.
    dotted = getattr(
        settings,
        "TENANT_RESOLVER_CHAIN",
        [
            "tenants.resolver.HostDomainResolver",
            "tenants.resolver.PathSlugResolver",
        ],
    )
    return ChainResolver([import_string(path)() for path in dotted])
