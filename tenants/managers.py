"""
Tenant-scoping manager. The default `objects` manager on every tenant-scoped
model auto-filters to the current tenant, so a forgotten `.filter(hospital=…)`
cannot leak another tenant's data. Crossing tenants requires the explicit,
greppable `all_tenants` manager (used only by the platform layer / migrations).
"""

from django.db import models

from .context import get_current_tenant, is_scope_required


class TenantScopeError(Exception):
    """Raised when a tenant-scoped query runs inside a request with no tenant."""


class TenantManager(models.Manager):
    def get_queryset(self):
        qs = super().get_queryset()
        tenant = get_current_tenant()
        if tenant is not None:
            return qs.filter(hospital=tenant)
        if is_scope_required():
            # Fail closed: inside a tenant request but no tenant resolved.
            raise TenantScopeError(
                f"{self.model.__name__}: tenant-scoped query with no tenant "
                "in context. Refusing to return unscoped data."
            )
        # No tenant context (migrations, shell, admin, mgmt commands): unscoped.
        return qs
