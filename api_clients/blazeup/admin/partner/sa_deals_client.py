"""SA Deals API client + response schemas (service: sa-partners-api).

SA-side deal-registration & pipeline endpoints under ``/v1/sa/deals``. Registering
a deal needs a ``planId`` from the billing-plan catalog (sa-plans-api), so a small
read-only helper to pick a published plan lives here too.

Maps to the Partner Platform test plan: PARTNER_API_DEAL_REGISTRATION_PIPELINE_*.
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

_DEALS_PATH = "/sa-partners-api/v1/sa/deals"
_BILLING_PLANS_PATH = "/sa-plans-api/v1/billing-plans"  # read-only catalog (sa-plans-api)
_MAX_PLAN_PAGES = 50  # 5,000 plans — far above the catalog; only a guard against a loop
# Editions a partner can register a deal on (the portal catalogue filters to these).
_STANDARD_EDITIONS = ("starter", "pro", "enterprise")
_INDUSTRIES_PATH = "/sa-partners-api/common/industries"  # read-only catalog (25 rows)


class DealWriteResponse(BaseModel):
    """Envelope for deal write endpoints: ``{statusCode, data:{...deal...}, message}``.

    ``data`` carries the persisted deal (``_id``, ``status`` e.g. "registered",
    ``dealType``, ``protectionExpiresAt``, ``conflictStatus``, ...). HTTP is 201
    on register while the body ``statusCode`` is 200 (same pattern as partners).
    """

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    status_code: int | None = Field(
        default=None, validation_alias=AliasChoices("statusCode", "status_code")
    )
    data: dict[str, Any] = Field(default_factory=dict)
    message: str | None = None

    @property
    def deal_id(self) -> "str | None":
        return self.data.get("_id") or self.data.get("id")


class SaDealsClient(BaseClient):
    """Client for SA-side deal-registration & pipeline endpoints (sa-partners-api)."""

    # The approval chain forbids the REQUESTER from approving its own deal, and this client
    # is the one that registered it. The fixture layer attaches a second client (the QA
    # approver) plus its user id; `approve_deal` / `reject_deal` then assign the chain to
    # that approver and let IT make the call. Left unset, the chain is not touched and the
    # creator makes the call — which the BE refuses while the chain is on.
    approver_client: "SaDealsClient | None" = None
    approver_user_id: str = ""

    async def _pin_single_approver(self, deal_id: str) -> None:
        """Assign this deal exactly one approver — the QA account — before approve/reject.

        Never 0: a count of 0 turns the chain off and would let the creator approve its own
        deal, which is the control the chain exists to enforce (and a defect FE is fixing).
        With no QA approver id the chain is left as it is — the same rule as
        ``SaPartnersClient._pin_single_approver`` and ``pytest_support.approval``. (This copy
        used to fall back to 0 in that case, contradicting the line above.)
        Best-effort — the approve/reject that follows is what the caller asserts on.
        """
        if not self.approver_user_id:
            return
        with contextlib.suppress(Exception):
            await self.set_deal_approval_config(
                deal_id, required_approvers=1, approvers=[self.approver_user_id]
            )

    async def pick_industry_id(
        self, name: str = "Information Technology", *, expected_status: int = 200
    ) -> str:
        """Return an industry id from the SA catalog — what ``WinDealDto.industry`` wants.

        The field is documented as "Industry id from sa catalog", NOT a free-text label.
        The win intake used to send the literal ``"Technology"``, which is not in the
        catalog at all (25 rows; the closest is "Information Technology", id 21) — the BE
        then answered 422 ``[PARTNER_NOT_ACTIVE]``, a message about something else entirely,
        which sent the investigation after a non-existent partner bug (2026-10-19).

        Matches *name* case-insensitively, then falls back to the first row, so a renamed
        catalog entry degrades to a valid id instead of a 422.
        """
        rows = (await self.get(_INDUSTRIES_PATH, expected_status=expected_status)).json().get(
            "data"
        ) or []
        if not rows:
            raise RuntimeError("the SA industry catalog is empty — cannot build a win intake")
        wanted = name.strip().lower()
        row = next((r for r in rows if str(r.get("name", "")).strip().lower() == wanted), rows[0])
        return str(row.get("_id"))

    async def pick_plan_module(self) -> dict[str, str]:
        """Return one ``{_id, name}`` from the plan-modules catalog (sa-plans-api).

        A CUSTOM-plan deal (``isCustomPlan: true``) carries an inline plan whose ``modules``
        must name at least one real module — this is the picker the UI uses. Prefers an
        ACTIVE row and falls back to the first one.
        """
        body = (
            await self.get(
                f"{_BILLING_PLANS_PATH}/plan-modules",
                expected_status=200,
                max_response_time_ms=SETUP_RESPONSE_TIME_MS,
                timeout=SETUP_HTTP_TIMEOUT_S,
            )
        ).json()
        rows = body.get("data") or []
        if isinstance(rows, dict):
            rows = rows.get("items") or rows.get("modules") or []
        if not rows:
            raise RuntimeError("the plan-modules catalog is empty — cannot build a custom plan")
        row = next((r for r in rows if r.get("status") == "ACTIVE"), rows[0])
        return {"_id": str(row["_id"]), "name": str(row["name"])}

    async def pick_billing_plan_id(self, *, expected_status: int | tuple[int, ...] = 200) -> str:
        """Return a published billing plan's id — needed to register a deal.

        Reads the billing-plan catalog (sa-plans-api). Prefers a ``published`` STANDARD
        edition (starter/pro/enterprise); falls back to any published plan, then to the
        first plan returned.

        Custom plans (``custom-plan-…``, minted per deal by the custom-plan TCs) are
        published too and sort first, but a partner cannot register on one — the portal
        answers 404 "We couldn't find an available billing plan" (2026-10-21, TC 2061403).
        """
        response = await self.get(
            _BILLING_PLANS_PATH, params={"limit": 50}, expected_status=expected_status
        )
        plans = response.json().get("data") or []
        if not plans:
            raise RuntimeError("no billing plans available to register a deal")
        live = [p for p in plans if p.get("status") == "published"]
        standard = [p for p in live if p.get("edition") in _STANDARD_EDITIONS]
        published = (standard or live or plans)[0]
        # Register requires the plan's Mongo **_id** (ObjectId). The human-readable
        # slug ('planId') is now rejected with 400 "Invalid id: '<slug>'" (BE
        # contract — verified 2026-07-24). Prefer _id; fall back to planId only if
        # the catalog omits _id.
        plan_id = published.get("_id") or published.get("planId")
        if not plan_id:
            raise RuntimeError(
                f"billing plan has no _id/planId to register a deal with: {published!r}"
            )
        return plan_id

    async def list_billing_plans(self, **params: Any) -> list[dict[str, Any]]:
        """Every billing plan matching *params* (``status``, ``edition`` …), all pages."""
        rows: list[dict[str, Any]] = []
        seen: set[str] = set()
        # Capped, and stops on a page that adds nothing new: a backend that ignores `page`
        # would otherwise hand back the same full page forever and hang the run.
        for page in range(1, _MAX_PLAN_PAGES + 1):
            response = await self.get(
                _BILLING_PLANS_PATH, params={**params, "page": page, "limit": 100}
            )
            data = response.json().get("data") or []
            batch = data.get("items", []) if isinstance(data, dict) else data
            ids = {str(p.get("_id") or p.get("planId") or id(p)) for p in batch}
            if not ids - seen:
                return rows
            seen |= ids
            rows += batch
            if len(batch) < 100:
                return rows
        return rows

    async def raw_get_billing_plan(
        self,
        plan_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """GET a billing plan by id (sa-plans-api) — used to prove a planId is absent."""
        return await self.get(f"{_BILLING_PLANS_PATH}/{plan_id}", expected_status=expected_status)

    async def get_plan_currency(self, plan_id: str) -> str:
        """Return the ISO currency a billing plan is priced in (e.g. ``INR``).

        A deal registered against a plan is denominated in the PLAN's currency — the BE
        resolves it from the plan in the DB, not from the `currency` the client sends.
        """
        response = await self.raw_get_billing_plan(plan_id, expected_status=200)
        currency = str((response.json().get("data") or {}).get("currency") or "").upper()
        if not currency:
            raise RuntimeError(f"billing plan {plan_id} carries no currency")
        return currency

    async def register_deal(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] = 201,
    ) -> DealWriteResponse:
        """POST register a new partner deal."""
        response = await self.post(
            _DEALS_PATH,
            json=payload,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return DealWriteResponse.model_validate(response.json())

    async def raw_register_deal(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST register for negative tests — no schema validation."""
        return await self.post(_DEALS_PATH, json=payload, expected_status=expected_status)

    async def assign_tenant(
        self,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] | None = 201,
    ) -> httpx.Response:
        """POST attach an EXISTING tenant to a partner — creates a won deal + attribution.

        The only way automation can mint a "My Clients" row today: the normal route (register
        → approve → win → async provisioning) cannot be driven, because ``/win`` is uncallable
        while BUG-API-043 is open and staging's provisioning worker leaves won deals unresolved.
        This endpoint stamps ``status='won'``, ``wonTenantId`` and ``goLiveAt`` directly.

        Required: ``partnerId``, ``tenantId`` (the zero-padded tenant id, e.g. ``000363``),
        ``dealType``, ``actualAcvCents``, ``prospectName``, ``prospectCountry``, ``planId``.
        ``attributionSource`` becomes required when ``dealType='admin_attach'``, which also
        wants ``reason`` + ``approvedBy`` (two-eye).

        It MUTATES SHARED STAGING DATA — it attaches a real tenant. Always release it with
        :meth:`SaPartnersClient.terminate_attribution` BEFORE the partner is deleted; see that
        method for why the order cannot be undone.
        """
        return await self.post(
            f"{_DEALS_PATH}/assign-tenant",
            json=payload,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )

    async def list_deals(
        self,
        *,
        params: dict | None = None,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """GET the SA-wide deal list.

        Filters accepted by the spec (2026-09-17): ``partnerId``, ``status``, ``dealType``,
        ``conflictStatus``, ``search``, ``provisioningState``, plus ``page``/``limit``/``sort``.
        Returns the raw response so one method serves the positive case and the negative one
        (``expected_status=None`` → the test asserts the code).

        This is the SA view over EVERY partner's deals — 1405 rows on staging 2026-09-17 — so
        a test must filter rather than assume anything about the unfiltered page.
        """
        return await self.get(_DEALS_PATH, params=params, expected_status=expected_status)

    async def get_deal_stats(
        self,
        *,
        params: dict | None = None,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """GET SA-wide deal-pipeline KPIs, filterable by the same fields as the list.

        Same aggregate as the partner-portal twin PLUS ``byProvisioningState``
        (awaited/overdue/resolved/legacy_unknown), which is SA-only (AC-19/AC-20) and must
        never appear on the portal surface (§2.1). Every bucket is zero-filled, so a missing
        status key is a defect rather than "no rows in that state".
        """
        return await self.get(
            f"{_DEALS_PATH}/stats", params=params, expected_status=expected_status
        )

    async def link_tenant(
        self,
        deal_id: str,
        body: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] | None = 200,
    ) -> httpx.Response:
        """POST SA remediation — link an already-provisioned tenant to a stuck WON deal.

        ``LinkProvisionedTenantDto``: ``tenantId`` (non-empty, <= 64 chars, and NOT the platform
        tenant), ``goLiveAt`` (ISO date, bounded ``closedAt <= goLiveAt <= now``) and ``reason``
        (10-500 chars).

        Only the REFUSAL paths are reachable from automation. Guard 3 calls ``tenantExists()``
        against the real tenants collection, so a fabricated ``tenantId`` is always a 400, and
        Guard 7 lets one tenant back only one WON deal — meaning the success path would need a
        real, unclaimed tenant that automation cannot provision. See P2-19 in
        ENDPOINT_BUILD_LIST.md.
        """
        return await self.post(
            f"{_DEALS_PATH}/{deal_id}/link-tenant", json=body, expected_status=expected_status
        )

    async def get_deal(
        self,
        deal_id: str,
        *,
        expected_status: int | tuple[int, ...] = 200,
    ) -> DealWriteResponse:
        """GET a single deal by id."""
        response = await self.get(f"{_DEALS_PATH}/{deal_id}", expected_status=expected_status)
        return DealWriteResponse.model_validate(response.json())

    async def raw_update_deal(
        self,
        deal_id: str,
        payload: dict[str, Any],
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw PATCH a deal — no schema validation.

        Raw because the interesting cases are what the BE REFUSES: an unrecognised
        field is stripped from the response, and a body of only non-editable fields is
        rejected 400 "No editable fields provided". Both need the response as-is.
        """
        return await self.patch(
            f"{_DEALS_PATH}/{deal_id}", json=payload, expected_status=expected_status
        )

    async def approve_deal(
        self,
        deal_id: str,
        *,
        plan_id: str | None = None,
        review_notes: str | None = None,
        expected_status: int | tuple[int, ...] = 201,
    ) -> DealWriteResponse:
        """POST approve a registered deal (body ``ApproveDealDto``: ``planId`` required, ``reviewNotes`` optional).

        The BE now requires ``planId`` at approval (locks the plan/rate). When
        ``plan_id`` is not supplied it is auto-resolved from the deal's own record
        (a GET), so existing callers keep working. On success the deal transitions
        ``registered`` → ``approved`` and stamps ``reviewedAt`` + ``reviewedBy``.
        HTTP 201 / body statusCode 200.
        """
        if plan_id is None:
            plan_id = (await self.get_deal(deal_id)).data.get("planId")
        # A registered deal carries an approval chain; approving one whose chain is
        # unassigned is refused with 400 "Approval chain not assigned yet — an SA must assign
        # the approvers first". Assign it to the QA approver, then let THAT actor approve —
        # the creator may not approve its own deal. `raw_approve_deal` deliberately skips
        # this, so the negative tests still see the untouched behaviour.
        await self._pin_single_approver(deal_id)
        body: dict[str, Any] = {"planId": plan_id}
        if review_notes is not None:
            body["reviewNotes"] = review_notes
        response = await (self.approver_client or self).post(
            f"{_DEALS_PATH}/{deal_id}/approve",
            json=body,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return DealWriteResponse.model_validate(response.json())

    async def set_deal_approval_config(
        self,
        deal_id: str,
        *,
        required_approvers: int,
        approvers: list[str] | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """PUT the approval chain of ONE registered deal (count + approvers).

        The deal-side twin of the partner "Configure approval" dialog;
        ``requiredApprovers: 0`` turns the chain off for that deal only, leaving the global
        Approval Settings untouched. Returns the raw response so callers can treat a refusal
        as non-fatal.
        """
        return await self.put(
            f"{_DEALS_PATH}/{deal_id}/approval-config",
            json={"requiredApprovers": required_approvers, "approvers": approvers or []},
            expected_status=expected_status,
        )

    async def set_mark_won_approver(
        self,
        deal_id: str,
        approver_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """PUT the ONE SA user allowed to mark this deal won.

        Separate from the approval chain: a deal carries its own ``markWonApproverId``, and
        ``POST /win`` by anyone else is refused with 403 "Only the assigned mark-won approver
        can mark this deal won" (BE change seen 2026-10-16). Global Approval Settings assign a
        default, but NOT when that person registered the deal — the detail page then reads
        "Nobody can mark this deal won until an SA user is assigned as its mark-won approver",
        so the assignment is made per deal here rather than relying on the global setting.
        Returns the raw response so callers can treat a refusal as non-fatal.
        """
        return await self.put(
            f"{_DEALS_PATH}/{deal_id}/mark-won-approver",
            json={"approverId": approver_id},
            expected_status=expected_status,
        )

    async def set_conflict_resolver(
        self,
        deal_id: str,
        resolver_id: str,
        *,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """PUT the SA user who will resolve this flagged deal's conflict.

        A role of its own, separate from both the approval chain and the mark-won approver:
        ``POST /resolve-conflict`` by anyone else is refused with 403 "Only the assigned
        conflict resolver can resolve this conflict" (seen 2026-10-20). Per the DTO the
        resolver may not be "a registrant of any participating deal" — in automation the
        main SA client registers every deal of a conflict, so the QA approver is the one
        eligible resolver. Returns the raw response so callers can treat a refusal as
        non-fatal.
        """
        return await self.put(
            f"{_DEALS_PATH}/{deal_id}/conflict/resolver",
            json={"resolverId": resolver_id},
            expected_status=expected_status,
        )

    async def _pin_conflict_resolver(self, deal_id: str) -> None:
        """Make the QA approver this conflict's resolver (best-effort).

        Assigned BY the QA approver, mirroring :meth:`_pin_mark_won_approver`: the registrant
        is the one actor the BE refuses for these per-deal roles.
        """
        if not (self.approver_user_id and self.approver_client):
            return
        with contextlib.suppress(Exception):
            await self.approver_client.set_conflict_resolver(deal_id, self.approver_user_id)

    async def _pin_mark_won_approver(self, deal_id: str) -> None:
        """Make the QA approver the one actor allowed to win this deal (best-effort).

        Assigned BY the QA approver, not by this client: the SA who registered the deal is
        refused with 403 "You registered this deal; another SA user must assign its mark-won
        approver" (2026-10-16), and in automation this client is always the registrant.
        """
        if not (self.approver_user_id and self.approver_client):
            return
        with contextlib.suppress(Exception):
            await self.approver_client.set_mark_won_approver(deal_id, self.approver_user_id)

    async def raw_approve_deal(
        self,
        deal_id: str,
        *,
        plan_id: str | None = None,
        review_notes: str | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST approve for negative tests — returns the response unvalidated.

        Sends a placeholder ``planId`` by default so an id-level negative (ghost /
        malformed / illegal-state) is what the endpoint rejects, not a missing planId.
        """
        body: dict[str, Any] = {"planId": plan_id or "start-today2"}
        if review_notes is not None:
            body["reviewNotes"] = review_notes
        return await self.post(
            f"{_DEALS_PATH}/{deal_id}/approve", json=body, expected_status=expected_status
        )

    async def extend_protection(
        self,
        deal_id: str,
        *,
        added_days: int,
        reasoning: str,
        expected_status: int | tuple[int, ...] = 201,
    ) -> DealWriteResponse:
        """POST manually extend a deal's protection window (SA action + reasoning).

        Body ``ExtendProtectionDto{addedDays, reasoning}`` (both required). On
        success the deal's ``protectionExpiresAt`` is pushed out by ``addedDays``.
        HTTP 201 / body statusCode 200 (same pattern as the other deal writes).
        """
        response = await self.post(
            f"{_DEALS_PATH}/{deal_id}/extend-protection",
            json={"addedDays": added_days, "reasoning": reasoning},
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return DealWriteResponse.model_validate(response.json())

    async def raw_extend_protection(
        self,
        deal_id: str,
        *,
        added_days: int | None = None,
        reasoning: str | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST extend-protection for negative tests — returns the response unvalidated."""
        body: dict[str, Any] = {}
        if added_days is not None:
            body["addedDays"] = added_days
        if reasoning is not None:
            body["reasoning"] = reasoning
        return await self.post(
            f"{_DEALS_PATH}/{deal_id}/extend-protection", json=body, expected_status=expected_status
        )

    async def reject_deal(
        self,
        deal_id: str,
        *,
        review_notes: str | None = None,
        expected_status: int | tuple[int, ...] = 201,
    ) -> DealWriteResponse:
        """POST reject a registered deal (body ``ReviewDealDto{reviewNotes}``, optional).

        On success the deal transitions ``registered`` → ``rejected``. HTTP 201.
        """
        # Rejecting runs through the same chain as approving, so an unassigned chain is
        # refused the same way — assign it first (see `approve_deal`).
        await self._pin_single_approver(deal_id)
        body: dict[str, Any] = {} if review_notes is None else {"reviewNotes": review_notes}
        response = await (self.approver_client or self).post(
            f"{_DEALS_PATH}/{deal_id}/reject",
            json=body,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return DealWriteResponse.model_validate(response.json())

    async def raw_reject_deal(
        self,
        deal_id: str,
        *,
        review_notes: str | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST reject for negative tests — returns the response unvalidated."""
        body: dict[str, Any] = {} if review_notes is None else {"reviewNotes": review_notes}
        return await self.post(
            f"{_DEALS_PATH}/{deal_id}/reject", json=body, expected_status=expected_status
        )

    async def win_deal(
        self,
        deal_id: str,
        *,
        win_intake: dict[str, Any],
        expected_status: int | tuple[int, ...] = 201,
    ) -> DealWriteResponse:
        """POST mark an APPROVED deal as won + capture tenant-provisioning intake.

        Body is ``WinDealDto`` — required: ``companyWebsite``, ``industry``,
        ``adminFirstName``, ``adminLastName``; optional: ``actualAcvCents``, ``notes``,
        ``companyName``, ``tenantDomain``, ``planId``, ``billingCycle`` (monthly/annual),
        ``numberOfEmployee``, ``region`` (us-west1/asia-south1/me-west1/asia-southeast1),
        ``country``, ``adminEmail``, ``adminPhoneNumber``, ``adminPassword``.

        Precondition: the deal must be ``approved`` (winning a ``registered`` deal is a
        400 illegal transition). On success ``status`` → ``won``, ``actualAcvCents`` is
        stored, tenant provisioning is kicked off (async, downstream) and a
        ``partner.deal.won`` audit event is written. HTTP 201 / body statusCode 200.

        Winning is gated the same way approving is: only the deal's assigned mark-won
        approver may call it, and that may not be whoever registered the deal. So the QA
        approver is assigned first and makes the call — ``raw_win_deal`` deliberately skips
        both, so the negative tests still see the untouched behaviour.
        """
        await self._pin_mark_won_approver(deal_id)
        response = await (self.approver_client or self).post(
            f"{_DEALS_PATH}/{deal_id}/win",
            json=win_intake,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return DealWriteResponse.model_validate(response.json())

    async def raw_win_deal(
        self,
        deal_id: str,
        *,
        win_intake: dict[str, Any],
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST win for negative tests — returns the response unvalidated."""
        return await self.post(
            f"{_DEALS_PATH}/{deal_id}/win", json=win_intake, expected_status=expected_status
        )

    async def lose_deal(
        self,
        deal_id: str,
        *,
        notes: str | None = None,
        expected_status: int | tuple[int, ...] = 201,
    ) -> DealWriteResponse:
        """POST mark an APPROVED deal as lost (body ``LoseDealDto{notes}``, optional).

        Precondition: the deal must be ``approved`` (losing a ``registered`` deal is a
        400 illegal transition). On success ``status`` → ``lost``. HTTP 201.

        Gated by the SAME role as winning: only the deal's assigned mark-won approver may
        close it either way — 403 "Only the assigned mark-won approver can mark this deal
        lost" (seen 2026-10-20). So, exactly like :meth:`win_deal`, the QA approver is
        assigned first and makes the call. ``raw_lose_deal`` skips both on purpose.
        """
        await self._pin_mark_won_approver(deal_id)
        body: dict[str, Any] = {} if notes is None else {"notes": notes}
        response = await (self.approver_client or self).post(
            f"{_DEALS_PATH}/{deal_id}/lose",
            json=body,
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return DealWriteResponse.model_validate(response.json())

    async def raw_lose_deal(
        self,
        deal_id: str,
        *,
        notes: str | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST lose for negative tests — returns the response unvalidated."""
        body: dict[str, Any] = {} if notes is None else {"notes": notes}
        return await self.post(
            f"{_DEALS_PATH}/{deal_id}/lose", json=body, expected_status=expected_status
        )

    async def resolve_conflict(
        self,
        deal_id: str,
        *,
        decision: str,
        reasoning: str,
        expected_status: int | tuple[int, ...] = 201,
    ) -> DealWriteResponse:
        """POST resolve a flagged deal conflict (``decision`` + ``reasoning`` required).

        ``decision`` ∈ resolved_for_partner / resolved_against_partner. On success
        ``conflictStatus`` becomes the decision and ``conflictResolution`` is stamped
        (decision, reasoning, resolvedBy, resolvedAt) — and is immutable thereafter.

        Only the assigned conflict resolver may call it, so the QA approver is assigned as
        resolver first and makes the call. ``raw_resolve_conflict`` skips both on purpose,
        so the negative tests still see the untouched behaviour.
        """
        await self._pin_conflict_resolver(deal_id)
        response = await (self.approver_client or self).post(
            f"{_DEALS_PATH}/{deal_id}/resolve-conflict",
            json={"decision": decision, "reasoning": reasoning},
            expected_status=expected_status,
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            timeout=SETUP_HTTP_TIMEOUT_S,
        )
        return DealWriteResponse.model_validate(response.json())

    async def raw_resolve_conflict(
        self,
        deal_id: str,
        *,
        decision: str | None = None,
        reasoning: str | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """Raw POST resolve-conflict for negative tests — returns the response unvalidated."""
        body: dict[str, Any] = {}
        if decision is not None:
            body["decision"] = decision
        if reasoning is not None:
            body["reasoning"] = reasoning
        return await self.post(
            f"{_DEALS_PATH}/{deal_id}/resolve-conflict", json=body, expected_status=expected_status
        )
