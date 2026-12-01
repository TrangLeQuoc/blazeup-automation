"""SA Tenants API client (service: sa-tenants-api).

Only the reads the partner suite needs. A tenant is not a partner-module resource, but
"My Clients" is keyed on one: a client row is a tenant attributed to a partner, so a test
that needs a client has to discover a tenant first. Authentication is the same SA bearer
token as the rest of the admin domain.
"""

from typing import Any

import httpx

from api_clients.base_client import (
    SETUP_HTTP_TIMEOUT_S,
    SETUP_RESPONSE_TIME_MS,
    BaseClient,
)

# Full gateway path (service prefix + route) — BaseClient appends it to api_base_url.
_TENANTS_PATH = "/sa-tenants-api/tenants"


class SaTenantsClient(BaseClient):
    """Reads over the SA tenants service."""

    async def list_tenants(
        self,
        *,
        params: dict[str, Any] | None = None,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """GET the tenant list.

        A row's ``id`` is the zero-padded tenant id (e.g. ``000363``) — that is the value
        "My Clients" calls ``clientTenantId`` and the value ``assign-tenant`` expects. The
        numeric ``_id`` is NOT interchangeable with it.

        This list is slow on staging (seconds, hundreds of rows), so it carries the setup
        SLA rather than the per-call default: it is a precondition, never the assertion.
        """
        return await self.get(
            _TENANTS_PATH,
            params=params,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def list_tenant_invoices(
        self, tenant_id: str, *, expected_status: int | tuple[int, ...] | None = 200
    ) -> httpx.Response:
        """GET one tenant's billing invoices (``tenant_id`` is the zero-padded id, ``000363``).

        Envelope ``{data[], total}``; each invoice carries ``status`` UNPAID / PAID / EXPIRED.
        """
        return await self.get(
            f"{_TENANTS_PATH}/{tenant_id}/invoices", expected_status=expected_status
        )

    async def get_billing_tenant(
        self, tenant_id: str, *, expected_status: int | tuple[int, ...] | None = 200
    ) -> httpx.Response:
        """GET the tenant's latest BILLING_TENANT record (plan, billingCycle, ``status``)."""
        return await self.get(
            f"{_TENANTS_PATH}/{tenant_id}/billing-tenant", expected_status=expected_status
        )
