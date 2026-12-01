"""SA Commissions API client + response schema (service: sa-partners-api).

SA-side commission ledger under ``/v1/sa/commissions`` — a paginated + filterable list
of partner commissions, per-id detail, and the approve / mark-paid writes the
deal-lifecycle E2E drives (clawback / dispute are not modelled here yet).

Maps to the Partner Platform test plan: PARTNER_API_COMMISSIONS_PAYOUTS_*.
"""

from typing import Any

import httpx
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from api_clients.base_client import BaseClient

_COMMISSIONS_PATH = "/sa-partners-api/v1/sa/commissions"
_RATE_TABLE_PATH = "/sa-partners-api/v1/sa/rate-table"
# BE-provided test tool (spec: "[TEMPORARY TEST TOOL] Simulate a client payment event to
# trigger commission accrual"). Refused 403 "This api only for backend communication" for
# an SA bearer token on 2026-10-23 — it wants the internal api-key.
_TEST_PAYMENT_EVENT_PATH = "/sa-partners-api/v1/sa/admin/test-payment-event"


class RateWriteResponse(BaseModel):
    """Envelope for the rate-table upsert: ``{statusCode, data:{...rate...}, message}``.

    ``data`` carries the persisted rate row (``_id``, tier, dealType, commissionType,
    ``rate``, ``clawbackWindowDays``, and ``previousRate`` — the prior value kept as a
    one-level version trail). HTTP is 201 while the body ``statusCode`` is 200.
    """

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    status_code: int | None = Field(
        default=None, validation_alias=AliasChoices("statusCode", "status_code")
    )
    data: dict[str, Any] = Field(default_factory=dict)
    message: str | None = None


class CommissionListResponse(BaseModel):
    """Envelope for the commission list: ``{statusCode, data[], total, message}``.

    ``data`` is a list of commission ledger entries. Validated as the envelope
    (BaseClient does not auto-unwrap here because we call ``get`` without ``schema=``).
    """

    model_config = ConfigDict(extra="allow", populate_by_name=True)

    status_code: int | None = Field(
        default=None, validation_alias=AliasChoices("statusCode", "status_code")
    )
    data: list[dict[str, Any]] = Field(default_factory=list)
    total: int | None = None
    message: str | None = None


class SaCommissionsClient(BaseClient):
    """Client for SA-side commission ledger endpoints (sa-partners-api)."""

    async def list_commissions(
        self,
        *,
        page: int | None = None,
        limit: int | None = None,
        status: str | None = None,
        partner_id: str | None = None,
        deal_id: str | None = None,
        expected_status: int | tuple[int, ...] = 200,
    ) -> CommissionListResponse:
        """GET the commission ledger (paginated + filterable). Returns the envelope."""
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if limit is not None:
            params["limit"] = limit
        if status is not None:
            params["status"] = status
        if partner_id is not None:
            params["partnerId"] = partner_id
        if deal_id is not None:
            params["dealId"] = deal_id
        response = await self.get(
            _COMMISSIONS_PATH, params=params or None, expected_status=expected_status
        )
        return CommissionListResponse.model_validate(response.json())

    async def raw_list_commissions(
        self, *, expected_status: int | tuple[int, ...] | None = None, **params: Any
    ) -> httpx.Response:
        """Raw GET commissions for negative tests — returns the response unvalidated."""
        return await self.get(_COMMISSIONS_PATH, params=params, expected_status=expected_status)

    async def get_summary(
        self, *, expected_status: int | tuple[int, ...] | None = 200
    ) -> httpx.Response:
        """GET the SA-wide commission payout summary.

        Four cents totals over every partner: ``totalEarnedCents``, ``totalPendingCents``,
        ``totalPaidCents``, ``clawbackExposureCents``. Takes no parameters and no filters —
        the route is declared before ``:id`` so ``summary`` is never read as an id.
        """
        return await self.get(f"{_COMMISSIONS_PATH}/summary", expected_status=expected_status)

    async def get_commission(
        self, commission_id: str, *, expected_status: int | tuple[int, ...] | None = 200
    ) -> httpx.Response:
        """GET one commission by id.

        Automation cannot create a commission — a row only accrues after the provisioned
        tenant's first payment (see G1) — so in practice this reaches its refusal paths only.
        """
        return await self.get(
            f"{_COMMISSIONS_PATH}/{commission_id}", expected_status=expected_status
        )

    async def simulate_payment_event(
        self,
        body: dict[str, Any],
        *,
        api_key: str | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """POST a simulated client payment — the only trigger automation has for accrual.

        Body ``AdminTestPaymentEventDto``: ``tenantId`` + ``amountMinorUnits`` required;
        ``currency``, ``invoiceId``, ``transactionId``, ``occurredAt`` optional. Raw, because
        the caller must tell "accrued" apart from "this tool is not open to us" (403).

        Auth is the internal ``x-api-key`` (``IS_API_KEY``), not the SA token — pass
        ``settings.sa_internal_api_key``. A 200 only proves the publish: the commission row is
        written later by the accrual consumer, so the caller polls the ledger.
        """
        headers = {"x-api-key": api_key} if api_key else None
        return await self.post(
            _TEST_PAYMENT_EVENT_PATH, json=body, headers=headers, expected_status=expected_status
        )

    async def set_approval_config(
        self,
        commission_id: str,
        *,
        required_approvers: int,
        approvers: list[str],
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """PUT one commission's approval chain (count + approver ids), like deals/partners."""
        return await self.put(
            f"{_COMMISSIONS_PATH}/{commission_id}/approval-config",
            json={"requiredApprovers": required_approvers, "approvers": approvers},
            expected_status=expected_status,
        )

    async def approve_commission(
        self,
        commission_id: str,
        *,
        notes: str | None = None,
        expected_status: int | tuple[int, ...] | None = 201,
    ) -> httpx.Response:
        """POST approve a commission for payout (an SA decision — no money moves yet)."""
        body = {} if notes is None else {"notes": notes}
        return await self.post(
            f"{_COMMISSIONS_PATH}/{commission_id}/approve",
            json=body,
            expected_status=expected_status,
        )

    async def mark_commission_paid(
        self,
        commission_id: str,
        *,
        payment_ref: str,
        expected_status: int | tuple[int, ...] | None = 201,
    ) -> httpx.Response:
        """POST mark an APPROVED commission as paid (finance confirms the disbursement)."""
        return await self.post(
            f"{_COMMISSIONS_PATH}/{commission_id}/mark-paid",
            json={"paymentRef": payment_ref},
            expected_status=expected_status,
        )

    async def dispute_commission(
        self,
        commission_id: str,
        *,
        reason: str,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """POST dispute a commission as SA staff → ``disputed``.

        BE (2026-11-04): allowed from earned / accrued / pending_approval / approved / clawback;
        PAID → 400 "Paid commissions cannot be disputed"; already disputed → 409.
        """
        return await self.post(
            f"{_COMMISSIONS_PATH}/{commission_id}/dispute",
            json={"reason": reason},
            expected_status=expected_status,
        )

    async def reject_commission(
        self,
        commission_id: str,
        *,
        reason: str,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """POST reject a commission as an approver on its chain → ``disputed`` (no "rejected").

        Needs an approval chain (none → 400 "use dispute") and a caller on that chain.
        """
        return await self.post(
            f"{_COMMISSIONS_PATH}/{commission_id}/reject",
            json={"reason": reason},
            expected_status=expected_status,
        )

    async def clawback_commission(
        self,
        commission_id: str,
        *,
        reason: str,
        clawback_amount: int | None = None,
        expected_status: int | tuple[int, ...] | None = None,
    ) -> httpx.Response:
        """POST claw back a PAID commission (manual SA action) → ``clawback``.

        ``clawback_amount`` is WHOLE units of the row currency (ADR 029), 1..net amount; omitted
        = the whole net amount. Not PAID → 400; already clawed back → 409.
        """
        body: dict[str, Any] = {"reason": reason}
        if clawback_amount is not None:
            body["clawbackAmountCents"] = clawback_amount
        return await self.post(
            f"{_COMMISSIONS_PATH}/{commission_id}/clawback",
            json=body,
            expected_status=expected_status,
        )

    async def list_rate_table(
        self, *, expected_status: int | tuple[int, ...] = 200
    ) -> list[dict[str, Any]]:
        """GET the commission rate table — a list of rate rows (one per tier+dealType+commissionType)."""
        response = await self.get(_RATE_TABLE_PATH, expected_status=expected_status)
        return response.json().get("data") or []

    async def upsert_rate(
        self,
        *,
        tier: str,
        deal_type: str,
        commission_type: str,
        rate: float,
        clawback_window_days: int | None = None,
        expected_status: int | tuple[int, ...] = (200, 201),
    ) -> RateWriteResponse:
        """POST upsert a commission rate for a (tier, dealType, commissionType) combo.

        This is an **upsert-in-place** on an existing combo: the row's ``rate`` is
        replaced and the prior value is preserved under ``previousRate`` (a one-level
        version trail). There is no DELETE endpoint, so tests must only upsert an
        EXISTING combo and restore its original rate in teardown.
        """
        body: dict[str, Any] = {
            "tier": tier,
            "dealType": deal_type,
            "commissionType": commission_type,
            "rate": rate,
        }
        if clawback_window_days is not None:
            body["clawbackWindowDays"] = clawback_window_days
        response = await self.post(_RATE_TABLE_PATH, json=body, expected_status=expected_status)
        return RateWriteResponse.model_validate(response.json())

    async def raw_upsert_rate(
        self, body: dict[str, Any], *, expected_status: int | tuple[int, ...] | None = None
    ) -> httpx.Response:
        """Raw POST rate upsert for negative tests — returns the response unvalidated."""
        return await self.post(_RATE_TABLE_PATH, json=body, expected_status=expected_status)
