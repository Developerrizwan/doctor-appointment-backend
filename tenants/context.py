"""
Per-request tenant context, stored in contextvars (async-safe, no cross-request
leakage). The middleware sets this at the start of each request and resets it in
a finally block. Managers/serializers read it via get_current_tenant().
"""

from contextvars import ContextVar

_current_tenant = ContextVar("current_tenant", default=None)
# True while handling a request that REQUIRES a tenant (a /api/<slug>/… path).
# Lets scoped managers fail closed instead of silently returning all rows.
_scope_required = ContextVar("scope_required", default=False)


def set_current_tenant(tenant, scope_required=False):
    """Set the current tenant + scope flag. Returns tokens for reset()."""
    return (
        _current_tenant.set(tenant),
        _scope_required.set(scope_required),
    )


def reset_current_tenant(tokens):
    tenant_token, scope_token = tokens
    _current_tenant.reset(tenant_token)
    _scope_required.reset(scope_token)


def get_current_tenant():
    return _current_tenant.get()


def is_scope_required():
    return _scope_required.get()
