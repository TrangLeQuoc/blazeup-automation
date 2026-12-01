"""SA Partners API client + response schemas (service: sa-partners-api).

Endpoints here are the SA-side partner management APIs documented in the
``sa-partners-api`` Swagger (e.g. ``GET /v1/sa/partners``). Authentication uses
the same SA bearer token as the rest of the admin domain.
"""

import contextlib
from typing import Any

import httpx
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from api_clients.base_client import (
    SETUP_HTTP_TIMEOUT_S,
    SETUP_RESPONSE_TIME_MS,
    BaseClient,
)

# Full gateway path (service prefix + route). BaseClient strips the leading "/"
# and appends to api_base_url, so the final URL is
# <api_base_url>/sa-partners-api/v1/sa/partners.
_PARTNERS_PATH = "/sa-partners-api/v1/sa/partners"
_PARTNER_USERS_PATH = "/sa-partners-api/v1/sa/partner-users"
_CERTIFICATIONS_PATH = "/sa-partners-api/v1/sa/certifications"  # SA-wide cert list
_TERRITORIES_PATH = "/sa-partners-api/v1/sa/territories"
_ATTRIBUTIONS_PATH = "/sa-partners-api/v1/sa/partner-attributions"  # SA-wide, every partner
# Platform-wide approval-chain defaults (partner / deal / commission) — one document.
_APPROVAL_SETTINGS_PATH = "/sa-partners-api/v1/sa/approval-settings"
# Who works with which client tenant, by relationship type (reseller / implementation / referral).
_CLIENT_RELATIONSHIPS_PATH = "/sa-partners-api/v1/sa/partner-client-relationships"


class PartnerListResponse(BaseModel):
    """Envelope returned by ``GET /v1/sa/partners``.

    Shape (observed): ``{"statusCode": 200, "data": [...], "total": N, "message": "..."}``.
    ``extra="allow"`` keeps the model forward-compatible if the API adds fields.
    """

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    status_code: int | None = Field(
        default=None, validation_alias=AliasChoices("statusCode", "status_code")
    )
    data: list[dict[str, Any]] = Field(default_factory=list)
    total: int | None = None
    message: str | None = None


class PartnerWriteResponse(BaseModel):
    """Envelope returned by write endpoints (POST/PATCH/DELETE on partners).

    Shape (observed on create): ``{"statusCode": 200, "data": {...partner...},
    "message": "Partner created successfully"}``. Note the HTTP status is 201 on
    create while the *body* ``statusCode`` is 200 — assert the two separately.
    ``data`` carries the persisted record (``_id``, ``code`` e.g. "PAR-243212",
    ``status`` e.g. "pending", ``tier`` e.g. "registered", ...).
    """

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    status_code: int | None = Field(
        default=None, validation_alias=AliasChoices("statusCode", "status_code")
    )
    data: dict[str, Any] = Field(default_factory=dict)
    message: str | None = None

    @property
    def partner_id(self) -> "str | None":
        """The created/updated partner's id (the API uses ``_id``)."""
        return self.data.get("_id") or self.data.get("id")


class SaPartnersClient(BaseClient):
    """Client for SA-side partner management endpoints (sa-partners-api)."""

    # Exposed so an access-control TC can aim a NON-SA token at this SA route (the same
    # pattern as PartnerPortalClient.AUTH_ME_PATH) without spelling the path in a test.
    PARTNER_ANALYTICS_PATH = "/sa-partners-api/v1/sa/partner-analytics"

    # The approval chain forbids the REQUESTER from approving its own partner, and this is
    # the client that creates them. The fixture layer attaches the QA approver (a second SA)
    # plus its user id; `approve_partner` then assigns the chain to that account and lets IT
    # make the call. Left unset, it behaves as before — valid only while the chain is off.
    approver_client: "SaPartnersClient | None" = None
    approver_user_id: str = ""

    async def _pin_single_approver(self, partner_id: str) -> None:
        """Assign this partner exactly one approver — the QA account — before approving.

        Never 0: a count of 0 turns the chain off and would let the creator approve its own
        partner, the very control the chain enforces. Best-effort; the approve that follows
        is what the caller asserts on.
        """
        if not self.approver_user_id:
            return
        with contextlib.suppress(Exception):
            await self.set_partner_approval_config(
                partner_id, required_approvers=1, approvers=[self.approver_user_id]
            )

    async def list_partners(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        expected_status: int | tuple[int, ...] = 200,
        **filters: Any,
    ) -> PartnerListResponse:
        """GET the SA partner list and return the validated envelope.

        Note: we do NOT pass ``schema=`` to ``get()`` because BaseClient would
        unwrap the ``data`` key and validate the inner list instead of the
        envelope — here we want the whole envelope, so we validate it ourselves.
        """
        params: dict[str, Any] = {"page": page, "limit": limit}
        params.update({k: v for k, v in filters.items() if v is not None})
        response = await self.get(_PARTNERS_PATH, params=params, expected_status=expected_status)
        return PartnerListResponse.model_validate(response.json())

    async def raw_list_partners(
        self, expected_status: int | tuple[int, ...] | None = None, **params: Any
    ) -> httpx.Response:
        """Raw GET for negative tests — arbitrary params, no schema validation."""
        clean = {k: v for k, v in params.items() if v is not None}
        return await self.get(_PARTNERS_PATH, params=clean, expected_status=expected_status)

    async def create_partner(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] = 201,
    ) -> PartnerWriteResponse:
        """POST a new partner and return the validated write envelope.

        Defaults to asserting HTTP 201 (the create success code). As with the
        list endpoint we validate the envelope ourselves (no ``schema=``) so the
        wrapper keys (statusCode/data/message) are preserved.
        """
        response = await self.post(
            _PARTNERS_PATH,
            json=payload,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_create_partner(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST for negative tests — arbitrary payload, no schema validation.

        On 400 the body is ``{"statusCode":400, "message":[...], "error":...}``
        (``message`` is a list of field errors), which doesn't fit the success
        envelope — callers inspect the raw response themselves.
        """
        return await self.post(_PARTNERS_PATH, json=payload, expected_status=expected_status)

    async def approve_partner(
        self,
        partner_id: str,
        *,
        expected_status: int | tuple[int, ...] = 201,
    ) -> PartnerWriteResponse:
        """POST approve a pending partner application (no request body).

        On success the partner transitions ``pending`` → ``active`` and the
        record gains ``approvedAt`` + ``approvedBy``. HTTP is 201 while the body
        ``statusCode`` is 200 (same pattern as create).
        """
        await self._pin_single_approver(partner_id)
        response = await (self.approver_client or self).post(
            f"{_PARTNERS_PATH}/{partner_id}/approve",
            json={},
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def set_partner_approval_config(
        self,
        partner_id: str,
        *,
        required_approvers: int,
        approvers: list[str] | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """PUT the approval chain of ONE pending partner (count + approvers).

        The UI's "Configure approval" dialog; ``requiredApprovers: 0`` turns the chain off
        for that record only — "any SA user can approve with one click" — leaving the
        global Approval Settings untouched.

        Seeding uses it to pin the records IT creates, so a test never depends on the
        tenant-wide "Required approvers" value (0, 1 or N) nor on who is assigned as
        approver. Returns the raw response: callers treat a refusal as non-fatal (the
        chain may already be off).
        """
        return await self.put(
            f"{_PARTNERS_PATH}/{partner_id}/approval-config",
            json={"requiredApprovers": required_approvers, "approvers": approvers or []},
            expected_status=expected_status,
        )

    async def raw_approve_partner(
        self,
        partner_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST approve for negative tests — returns the response unvalidated."""
        return await self.post(
            f"{_PARTNERS_PATH}/{partner_id}/approve", json={}, expected_status=expected_status
        )

    async def delete_partner(
        self,
        partner_id: str,
        *,
        expected_status: int | tuple[int, ...] = (200, 204),
    ) -> httpx.Response:
        """DELETE a partner by id — used for test cleanup."""
        return await self.delete(
            f"{_PARTNERS_PATH}/{partner_id}",
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def get_partner(
        self,
        partner_id: str,
        *,
        expected_status: int | tuple[int, ...] = 200,
    ) -> PartnerWriteResponse:
        """GET a single partner by id (same envelope shape as create)."""
        response = await self.get(f"{_PARTNERS_PATH}/{partner_id}", expected_status=expected_status)
        return PartnerWriteResponse.model_validate(response.json())

    async def update_partner(
        self,
        partner_id: str,
        payload: dict,
        *,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """PATCH a partner (``UpdatePartnerDto``).

        Returns the raw response rather than the parsed model so one method serves the
        positive case and the negative one (``expected_status=None`` → assert the code in the
        test). Every field in the DTO is optional, so an empty body is a legitimate no-op.
        """
        return await self.patch(
            f"{_PARTNERS_PATH}/{partner_id}", json=payload, expected_status=expected_status
        )

    async def raw_get_partner(
        self,
        partner_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """GET a partner without parsing — for negatives and for reading raw stored fields."""
        return await self.get(f"{_PARTNERS_PATH}/{partner_id}", expected_status=expected_status)

    async def deactivate_partner(
        self,
        partner_id: str,
        *,
        reason: str | None = None,
        expected_status: int | tuple[int, ...] | None = 201,
    ) -> httpx.Response:
        """POST deactivate / decline a partner (``reason`` optional in the body).

        BE has no dedicated ``decline`` endpoint; declining/suspending a partner
        is done here. ``reason`` is sent only when provided so negative tests can
        probe whether the API enforces it. ``expected_status=None`` skips the
        status assertion (for negative cases that inspect the raw response).
        """
        body: dict[str, Any] = {} if reason is None else {"reason": reason}
        return await self.post(
            f"{_PARTNERS_PATH}/{partner_id}/deactivate",
            json=body,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def reactivate_partner(
        self,
        partner_id: str,
        *,
        reason: str,
        expected_status: int | tuple[int, ...] | None = (200, 201),
    ) -> httpx.Response:
        """POST reactivate a SUSPENDED partner (back to active) — what SA UI "Reactivate" calls.

        Route read from the Playwright trace of PARTNER_UI_SA_PARTNER_MODULE_016 (2026-11-27);
        it is not in the saved Swagger snapshot.
        """
        return await self.post(
            f"{_PARTNERS_PATH}/{partner_id}/reactivate",
            json={"reason": reason},
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def change_tier(
        self,
        partner_id: str,
        *,
        tier: str,
        reason: str | None = None,
        expected_status: int | tuple[int, ...] = 201,
    ) -> PartnerWriteResponse:
        """POST upgrade/downgrade a partner tier (``tier`` ∈ registered/select/advanced/premier).

        On success the partner's ``tier`` changes and a ``partner.tier.changed``
        event is recorded (before/after tiers). HTTP 201 / body statusCode 200.
        """
        body: dict[str, Any] = {"tier": tier}
        if reason is not None:
            body["reason"] = reason
        response = await self.post(
            f"{_PARTNERS_PATH}/{partner_id}/upgrade-tier",
            json=body,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_change_tier(
        self,
        partner_id: str,
        *,
        tier: str | None = None,
        reason: str | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST upgrade-tier for negative tests — omit ``tier`` to probe required-field handling.

        On 400 the body's ``message`` is a list of field errors, so callers
        inspect the raw response themselves (no envelope validation).
        """
        body: dict[str, Any] = {}
        if tier is not None:
            body["tier"] = tier
        if reason is not None:
            body["reason"] = reason
        return await self.post(
            f"{_PARTNERS_PATH}/{partner_id}/upgrade-tier",
            json=body,
            expected_status=expected_status,
        )

    async def list_partner_users(
        self,
        *,
        partner_id: str | None = None,
        page: int = 1,
        limit: int = 20,
        expected_status: int | tuple[int, ...] = 200,
        **filters: Any,
    ) -> PartnerListResponse:
        """GET the SA partner-portal users list (optionally filtered by ``partner_id``)."""
        params: dict[str, Any] = {"page": page, "limit": limit}
        if partner_id is not None:
            params["partnerId"] = partner_id
        params.update({k: v for k, v in filters.items() if v is not None})
        response = await self.get(
            _PARTNER_USERS_PATH, params=params, expected_status=expected_status
        )
        return PartnerListResponse.model_validate(response.json())

    async def raw_list_partner_users(
        self, expected_status: int | tuple[int, ...] | None = None, **params: Any
    ) -> httpx.Response:
        """Raw GET partner-users for negative tests — arbitrary params, no schema validation."""
        clean = {k: v for k, v in params.items() if v is not None}
        return await self.get(_PARTNER_USERS_PATH, params=clean, expected_status=expected_status)

    async def invite_partner_user(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] = 201,
    ) -> PartnerWriteResponse:
        """POST invite a partner-portal user. Response ``data`` carries ``userId``."""
        response = await self.post(
            _PARTNER_USERS_PATH,
            json=payload,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_invite_partner_user(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST invite for negative/idempotency tests — arbitrary payload, no validation."""
        return await self.post(_PARTNER_USERS_PATH, json=payload, expected_status=expected_status)

    async def unlock_partner_user(
        self,
        user_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """POST clear a partner user's lockouts, SA-side — BOTH login and MFA at once.

        The SA twin of the portal's ``unlock_team_member``: that one lets a partner admin
        unlock someone in their OWN org, this one lets SA unlock any partner user. Measured
        2026-09-24: calling it on a user who is NOT locked still answers 200, so the response
        code alone proves nothing — a test has to lock the account first and then show the
        login works again.

        ⚠️ Use a THROWAWAY user. Locking the shared portal account blocks every other partner
        test for 30 minutes.
        """
        return await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/unlock",
            json={},
            expected_status=expected_status,
        )

    async def cancel_partner_user_invitation(
        self,
        user_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """POST cancel a pending invitation, SA-side — the user is removed entirely.

        Only a user still ``pending_activation`` (or with an expired invite) can be cancelled;
        it is the one way to clean up a test invite (measured 2026-11-02: 200, user gone).
        """
        return await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/cancel-invitation",
            json={},
            expected_status=expected_status,
        )

    async def reset_partner_user_password(
        self,
        user_id: str,
        *,
        expected_status: int | tuple[int, ...] = 200,
    ) -> PartnerWriteResponse:
        """POST reset a partner-portal user's password — issues a fresh ``tempPassword``."""
        response = await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/reset-password",
            json={},
            expected_status=expected_status,
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_reset_partner_user_password(
        self,
        user_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST reset-password for negative tests — returns the response unvalidated."""
        return await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/reset-password",
            json={},
            expected_status=expected_status,
        )

    async def grant_certification(
        self,
        user_id: str,
        *,
        certification_type: str,
        score: int | None = None,
        external_cert_id: str | None = None,
        expected_status: int | tuple[int, ...] = 201,
    ) -> PartnerWriteResponse:
        """POST grant/renew a certification to a partner user ("certification earned").

        ``certification_type`` ∈ sales_certified / hr_specialist / crm_specialist /
        implementation_certified. On success the cert is ``active`` with
        ``earnedAt`` + ``expiresAt`` and a ``partner.certification.granted`` event.
        """
        body: dict[str, Any] = {"certificationType": certification_type}
        if score is not None:
            body["score"] = score
        if external_cert_id is not None:
            body["externalCertId"] = external_cert_id
        response = await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/certifications",
            json=body,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_grant_certification(
        self,
        user_id: str,
        *,
        certification_type: str | None = None,
        score: int | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST grant-certification for negative tests — returns the response unvalidated."""
        body: dict[str, Any] = {}
        if certification_type is not None:
            body["certificationType"] = certification_type
        if score is not None:
            body["score"] = score
        return await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/certifications",
            json=body,
            expected_status=expected_status,
        )

    async def revoke_certification(
        self,
        user_id: str,
        certification_type: str,
        *,
        reason: str,
        expected_status: int | tuple[int, ...] = 200,
    ) -> PartnerWriteResponse:
        """DELETE revoke a partner user's certification (body ``{reason}`` required).

        Soft-revoke: the cert stays on the record with ``status='revoked'``. HTTP 200.
        """
        response = await self.delete(
            f"{_PARTNER_USERS_PATH}/{user_id}/certifications/{certification_type}",
            json={"reason": reason},
            expected_status=expected_status,
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_revoke_certification(
        self,
        user_id: str,
        certification_type: str,
        *,
        reason: str | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw DELETE revoke-cert for negative tests — returns the response unvalidated."""
        body: dict[str, Any] = {} if reason is None else {"reason": reason}
        return await self.delete(
            f"{_PARTNER_USERS_PATH}/{user_id}/certifications/{certification_type}",
            json=body,
            expected_status=expected_status,
        )

    async def list_partner_certifications(
        self,
        partner_id: str,
        *,
        page: int = 1,
        limit: int = 20,
        expected_status: int | tuple[int, ...] = 200,
        **filters: Any,
    ) -> PartnerListResponse:
        """GET the certifications held across a partner's team (status/type/expiring filters)."""
        params: dict[str, Any] = {"page": page, "limit": limit}
        params.update({k: v for k, v in filters.items() if v is not None})
        response = await self.get(
            f"{_PARTNERS_PATH}/{partner_id}/certifications",
            params=params,
            expected_status=expected_status,
        )
        return PartnerListResponse.model_validate(response.json())

    async def raw_list_partner_certifications(
        self,
        partner_id: str,
        expected_status: int | tuple[int, ...] | None = None,
        **params: Any,
    ) -> httpx.Response:
        """Raw GET partner certifications for negative tests — arbitrary params, no validation."""
        clean = {k: v for k, v in params.items() if v is not None}
        return await self.get(
            f"{_PARTNERS_PATH}/{partner_id}/certifications",
            params=clean,
            expected_status=expected_status,
        )

    async def list_certifications(
        self,
        *,
        page: int = 1,
        limit: int = 20,
        expected_status: int | tuple[int, ...] = 200,
        **filters: Any,
    ) -> PartnerListResponse:
        """GET the SA-wide certifications list (filters: status/certificationType/expiringWithinDays)."""
        params: dict[str, Any] = {"page": page, "limit": limit}
        params.update({k: v for k, v in filters.items() if v is not None})
        response = await self.get(
            _CERTIFICATIONS_PATH, params=params, expected_status=expected_status
        )
        return PartnerListResponse.model_validate(response.json())

    async def raw_list_certifications(
        self, expected_status: int | tuple[int, ...] | None = None, **params: Any
    ) -> httpx.Response:
        """Raw GET SA-wide certifications for negative tests — arbitrary params, no validation."""
        clean = {k: v for k, v in params.items() if v is not None}
        return await self.get(_CERTIFICATIONS_PATH, params=clean, expected_status=expected_status)

    async def assign_territory(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] = 201,
    ) -> PartnerWriteResponse:
        """POST assign a territory to a partner (``CreateTerritoryDto``). Response data carries ``_id``."""
        response = await self.post(
            _TERRITORIES_PATH,
            json=payload,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_assign_territory(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST assign-territory for negative/conflict tests — no validation."""
        return await self.post(_TERRITORIES_PATH, json=payload, expected_status=expected_status)

    async def list_territories(
        self,
        *,
        partner_id: str | None = None,
        page: int = 1,
        limit: int = 20,
        expected_status: int | tuple[int, ...] = 200,
        **filters: Any,
    ) -> PartnerListResponse:
        """GET the SA territories list (filters: partnerId/country/exclusivityType)."""
        params: dict[str, Any] = {"page": page, "limit": limit}
        if partner_id is not None:
            params["partnerId"] = partner_id
        params.update({k: v for k, v in filters.items() if v is not None})
        response = await self.get(_TERRITORIES_PATH, params=params, expected_status=expected_status)
        return PartnerListResponse.model_validate(response.json())

    async def raw_list_territories(
        self, expected_status: int | tuple[int, ...] | None = None, **params: Any
    ) -> httpx.Response:
        """Raw GET territories for negative tests — arbitrary params, no validation."""
        clean = {k: v for k, v in params.items() if v is not None}
        return await self.get(_TERRITORIES_PATH, params=clean, expected_status=expected_status)

    async def get_territory(
        self,
        territory_id: str,
        *,
        expected_status: int | tuple[int, ...] = 200,
    ) -> PartnerWriteResponse:
        """GET a single territory by id."""
        response = await self.get(
            f"{_TERRITORIES_PATH}/{territory_id}", expected_status=expected_status
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_get_territory(
        self,
        territory_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw GET territory by id for negative tests — returns the response unvalidated."""
        return await self.get(
            f"{_TERRITORIES_PATH}/{territory_id}", expected_status=expected_status
        )

    async def delete_territory(
        self,
        territory_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = (200, 204),
    ) -> httpx.Response:
        """DELETE remove a territory assignment by id (also used for test cleanup)."""
        return await self.delete(
            f"{_TERRITORIES_PATH}/{territory_id}",
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def list_attributions(
        self,
        *,
        params: dict[str, Any] | None = None,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """GET partner-tenant attributions across EVERY partner (SA-wide).

        A row is written only once a won deal's tenant is provisioned, so a partner cannot
        create one on demand. Tests use this to DISCOVER an attribution id belonging to some
        other partner at run time — the input needed to prove that the partner-portal detail
        route refuses a foreign id exactly as it refuses one that does not exist. Never used
        to assert the portal's own contract; that is the portal client's job.
        """
        return await self.get(_ATTRIBUTIONS_PATH, params=params, expected_status=expected_status)

    async def get_attribution(
        self,
        attribution_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """GET one attribution by id, SA-wide.

        Unlike the partner-portal twin this is NOT partner-scoped — the controller calls
        ``findByIdScoped(id)`` with no scope argument, so an SA operator legitimately reads
        any partner's row. That difference is the point of the TC that pairs the two.
        """
        return await self.get(
            f"{_ATTRIBUTIONS_PATH}/{attribution_id}", expected_status=expected_status
        )

    async def get_partner_analytics(
        self,
        *,
        params: dict[str, Any] | None = None,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """GET the SA partner-programme analytics — one aggregated read for the Analytics page.

        Query: ``topLimit`` (1–50, default 10), ``from`` (INCLUSIVE) and ``to`` (EXCLUSIVE),
        each ``YYYY-MM-DD`` or an ISO date-time WITH an offset. Measured 2026-10-20:

        * ``scopes`` says which figures follow the range — deals and pending commissions do
          (by created date); partners, top partners and clawback exposure are a snapshot of
          "now" and do not move with it.
        * money is reported PER CURRENCY (``wonAcvByCurrency``, ``commissions.byCurrency``)
          with no exchange-rate conversion, so rows must never be added together. Won deals
          with no stored currency (everything before PR #148) form a ``currency: null`` row.
        * rates are fractions 0–1 rounded to 4 decimals, ``null`` when the denominator is 0.

        It scans every partner and deal, so it carries the setup SLA rather than the
        per-call default.
        """
        return await self.get(
            self.PARTNER_ANALYTICS_PATH,
            params=params,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def disable_partner_user(
        self,
        user_id: str,
        *,
        reason: str,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """POST disable a partner portal user from the SA side.

        ``reason`` is mandatory and audited (max 2,000 chars); an empty or missing one is
        400. Measured 2026-10-16: the user's ``status`` becomes ``suspended`` and every
        session it holds dies at once — the next request answers 401 "Partner session is no
        longer valid". A ghost and a malformed id both answer 404, so the route is no
        existence oracle. Repeating the call is accepted (200), not 409.
        """
        return await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/disable",
            json={"reason": reason},
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def raw_disable_partner_user(
        self,
        user_id: str,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST disable — the body is passed through verbatim for the negative cases."""
        return await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/disable",
            json=payload,
            expected_status=expected_status,
        )

    async def enable_partner_user(
        self,
        user_id: str,
        *,
        reason: str | None = None,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """POST re-enable a disabled partner portal user from the SA side.

        ``reason`` is OPTIONAL here (unlike disable). Enabling does NOT sign the user back
        in — the sessions killed by the disable stay dead and the user must log in again.
        """
        return await self.post(
            f"{_PARTNER_USERS_PATH}/{user_id}/enable",
            json={} if reason is None else {"reason": reason},
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def transfer_attribution(
        self,
        attribution_id: str,
        *,
        target_partner_id: str,
        reason: str,
        approved_by: str,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """POST move an ACTIVE attribution (a client tenant) to another partner.

        ``TransferAttributionDto`` (origin/v26 2026-11-04): ``targetPartnerId``; ``reason``
        10..500 chars; ``approvedBy`` a second SA user, NOT the caller (two-eye). Refused: a
        non-ACTIVE attribution, the partner it already has, a frozen target. On success the
        partner changes, the history gains an entry, ``dealId`` is dropped and the client
        relationships are re-synced.
        """
        return await self.post(
            f"{_ATTRIBUTIONS_PATH}/{attribution_id}/transfer",
            json={
                "targetPartnerId": target_partner_id,
                "reason": reason,
                "approvedBy": approved_by,
            },
            expected_status=expected_status,
        )

    async def terminate_attribution(
        self,
        attribution_id: str,
        *,
        reason: str,
        approved_by: str,
        expected_status: int | tuple[int, ...] | None = (200, 201),
    ) -> httpx.Response:
        """POST terminate an ACTIVE attribution — the ONLY way to release a client tenant.

        Two-eye: ``approvedBy`` is a second SA user and MUST differ from the caller, so pass
        the QA approver's id (the same account the approval chain uses).

        ORDER MATTERS AND IS NOT RECOVERABLE. Terminate while the partner is still ACTIVE.
        Once the partner is soft-deleted it is ``suspended``, and every attribution mutation
        answers ``409 "Partner is suspended; attribution mutations are frozen until it is
        reactivated"`` — and there is NO reactivate route (``PATCH /partners/{id}`` rejects
        ``status``), so the attribution is stranded for good. Measured 2026-10-15: terminate
        first → 201 and ``status='terminated'``, after which the SAME tenant can be attached
        again; delete first → stranded.
        """
        return await self.post(
            f"{_ATTRIBUTIONS_PATH}/{attribution_id}/terminate",
            json={"reason": reason, "approvedBy": approved_by},
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def list_audit_logs(
        self,
        *,
        limit: int = 20,
        expected_status: int | tuple[int, ...] = 200,
        **filters: Any,
    ) -> PartnerListResponse:
        """GET SA audit logs (same envelope as the partner list)."""
        params: dict[str, Any] = {"limit": limit}
        params.update({k: v for k, v in filters.items() if v is not None})
        response = await self.get(
            "/sa-partners-api/v1/sa/audit-logs", params=params, expected_status=expected_status
        )
        return PartnerListResponse.model_validate(response.json())

    async def raw_list_audit_logs(
        self, expected_status: int | tuple[int, ...] | None = None, **params: Any
    ) -> httpx.Response:
        """Raw GET audit-logs for negative tests — arbitrary params, no schema validation.

        On 400 the body's ``message`` is a list of field errors (doesn't fit the
        success envelope), so callers inspect the raw response themselves.
        """
        clean = {k: v for k, v in params.items() if v is not None}
        return await self.get(
            "/sa-partners-api/v1/sa/audit-logs", params=clean, expected_status=expected_status
        )

    async def get_audit_log_stats(
        self,
        *,
        expected_status: int | tuple[int, ...] = 200,
    ) -> PartnerWriteResponse:
        """GET SA audit-log KPI stats — 24h counters + chain integrity (data is an object)."""
        response = await self.get(
            "/sa-partners-api/v1/sa/audit-logs/stats", expected_status=expected_status
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def export_audit_logs(
        self,
        *,
        format: str | None = None,
        expected_status: int | tuple[int, ...] | None = 200,
        **filters: Any,
    ) -> httpx.Response:
        """GET export the SA audit log (``format`` csv|json, default csv).

        Returns the raw response: the body is a file (CSV text or a JSON array),
        NOT the standard envelope — callers inspect ``content-type`` + body. Omit
        ``format`` to exercise the server default; pass ``expected_status=None`` for
        negative cases (invalid format/filter) that inspect the raw error.
        """
        params = {k: v for k, v in {"format": format, **filters}.items() if v is not None}
        # A bulk export (up to the 10k-row cap) is legitimately slow — the default
        # per-read SLA (10s) is unrealistic for it, so use the generous budget +
        # transport timeout. Slowness here is expected, not a perf regression.
        return await self.get(
            "/sa-partners-api/v1/sa/audit-logs/export",
            params=params,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def get_audit_log(
        self,
        log_id: str,
        *,
        expected_status: int | tuple[int, ...] = 200,
    ) -> PartnerWriteResponse:
        """GET a single audit-log entry by id (envelope with the full entry in ``data``)."""
        response = await self.get(
            f"/sa-partners-api/v1/sa/audit-logs/{log_id}", expected_status=expected_status
        )
        return PartnerWriteResponse.model_validate(response.json())

    async def raw_get_audit_log(
        self,
        log_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw GET audit-log by id for negative tests — returns the response unvalidated."""
        return await self.get(
            f"/sa-partners-api/v1/sa/audit-logs/{log_id}", expected_status=expected_status
        )

    # -- approval settings (platform-wide defaults) ------------------------------------------

    async def get_approval_settings(
        self, *, expected_status: int | tuple[int, ...] | None = 200
    ) -> httpx.Response:
        """GET the approval-chain defaults: ``{partner, deal, commission, updatedBy, updatedAt}``.

        Each rule is ``{requiredApprovers, defaultApprovers[]}``; ``deal`` also carries
        ``conflictResolver.defaultResolverId`` and ``markWonApprover.defaultApproverId``.
        """
        return await self.get(_APPROVAL_SETTINGS_PATH, expected_status=expected_status)

    async def put_approval_settings(
        self, body: dict[str, Any], *, expected_status: int | tuple[int, ...] | None = None
    ) -> httpx.Response:
        """PUT (REPLACE) the approval-chain defaults. Global: a test restores what it read.

        Applies only to partners / deals / commissions created afterwards. ``requiredApprovers``
        0..10 with exactly that many ``defaultApprovers`` (0 turns the chain off — automation
        never sends 0).
        """
        return await self.put(_APPROVAL_SETTINGS_PATH, json=body, expected_status=expected_status)

    async def list_client_relationships(
        self,
        *,
        params: dict[str, Any] | None = None,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """GET partner ↔ client-tenant relationships (SA only).

        ``clientTenantId`` or ``partnerId`` is required; ``relationshipType``, ``status``,
        ``page``, ``limit`` (1..100) narrow it.
        """
        return await self.get(
            _CLIENT_RELATIONSHIPS_PATH, params=params, expected_status=expected_status
        )
