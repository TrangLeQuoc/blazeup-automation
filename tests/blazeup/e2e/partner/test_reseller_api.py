"""E2E — the Reseller partner journey, driven through the API (partner portal + SA).

    PARTNER_API_E2E_RESELLER_001 — the Channel partner in PARTNER_CHANNEL_EMAIL (its deals are
        Reseller): portal registration → SA approval → won (tenant provisioned + attributed) →
        the partner dashboard / My Clients reflect it → bill → payment → commission → paid.

KEPT AS IT WAS (2026-11-06): dev is reworking the Reseller workflow (reseller registration
answers 403 capability_required since ~2026-11-04), so this journey is rebuilt once that lands
— until then it is renamed only (was PARTNER_API_E2E_DEAL_LIFECYCLE_001, TC 2061701). The
Referral journey moved to test_referral_api.py (E2E_REFERRAL_002) with its own flow.

Deletes NOTHING on success: the deal and its tenant stay on staging so a person can open them
on the UI (ids logged at the end). A run that stops BEFORE the deal is won rejects the deal in
teardown, so a half-finished journey never sits in the partner's open pipeline.

Marked ``e2e``: each run provisions a real tenant, so it is excluded from every bulk
selection and runs only on request (``--execute 2061901`` / ``--marker e2e``). UI twin: 12061101.
"""

import asyncio
import contextlib
import time
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from loguru import logger

from api_clients.blazeup.admin.partner.sa_commissions_client import SaCommissionsClient
from api_clients.blazeup.admin.sa_tenants_client import SaTenantsClient
from api_clients.blazeup.partner.auth_client import PartnerAuthClient
from utils.e2e_data import (
    JourneyAccount,
    acv_amount,
    e2e_deal,
    e2e_seats,
    journey_account,
    make_e2e_deal,
    make_e2e_win,
    plan_max_seats,
    prospect_company,
    run_token,
)
from utils.helpers import blocked_reason, require_credentials
from utils.log_helper import async_step
from utils.login_helpers import login_api
from utils.partner_portal import portal_client

# The win stamps wonTenantId at once, but provisioningState stays 'awaited' until the
# tenant is up (~10 s on 2026-10-23); the attribution row and the dashboard aggregate trail it.
_SETTLE_TIMEOUT_S = 90
_SETTLE_INTERVAL_S = 5


async def _poll(read, done, *, timeout_s: float = _SETTLE_TIMEOUT_S):
    """Re-read until ``done(value)`` or the timeout — returns the last value either way."""
    deadline = time.perf_counter() + timeout_s
    value = await read()
    while not done(value) and time.perf_counter() < deadline:
        await asyncio.sleep(_SETTLE_INTERVAL_S)
        value = await read()
    return value


def _data(resp) -> dict:
    body = resp.json()
    return body.get("data", body) if isinstance(body, dict) else {}


@contextlib.asynccontextmanager
async def _portal_session(settings, account: JourneyAccount):
    """Partner-portal API session as *account*; BLOCKED when it is unset or cannot log in."""
    if account.missing:
        pytest.skip(f"BLOCKED: no {account.label} partner account — {account.missing}")
    pbase = str(settings.partner_base_url).rstrip("/")
    try:
        email, password = require_credentials(account.email, account.password)
        token = await login_api(
            str(settings.api_base_url).rstrip("/"),
            pbase,
            email,
            password,
            auth_cls=PartnerAuthClient,
            totp_secret=account.totp_secret,
        )
    except Exception as exc:  # noqa: BLE001 — precondition failure → BLOCKED, not a defect
        pytest.skip(f"BLOCKED: {account.label} partner API login failed — {blocked_reason(exc)}")
    client = portal_client(settings, token, app_origin=pbase)
    try:
        yield client
    finally:
        await client.close()


@pytest_asyncio.fixture
async def sa_tenants_client(settings, api_token):
    client = SaTenantsClient(
        str(settings.api_base_url),
        token=api_token,
        max_response_time_ms=settings.default_response_time_ms * 5,
        app_origin=str(settings.base_url),
    )
    yield client
    await client.close()


@pytest_asyncio.fixture
async def commissions_approver_client(settings, approver_login):
    """SA Commissions client as the QA approver — the actor that approves / pays."""
    if approver_login.blocked_reason:
        yield None
        return
    client = SaCommissionsClient(
        str(settings.api_base_url),
        token=approver_login.token,
        max_response_time_ms=settings.default_response_time_ms * 5,
        app_origin=str(settings.base_url),
    )
    yield client
    await client.close()


@pytest.mark.api
@pytest.mark.e2e
async def test_partner_api_e2e_reseller_001(
    settings,
    sa_deals_client,
    sa_partners_client,
    sa_commissions_client,
    sa_tenants_client,
    commissions_approver_client,
    approver_user_id,
):
    """PARTNER_API_E2E_RESELLER_001: Reseller — one deal from registration to a paid commission.

    Runs on the Channel partner (PARTNER_CHANNEL_EMAIL), whose deals are Reseller. Hard steps (1–4)
    build on each other; the read-backs (5–7) soft-collect. Step 8 reports BLOCKED while no
    payment can be triggered from outside the BE (test-payment-event answers 403).
    """
    await _api_journey(
        journey_account(settings, "channel"),
        settings,
        sa_deals_client,
        sa_partners_client,
        sa_commissions_client,
        sa_tenants_client,
        commissions_approver_client,
        approver_user_id,
    )


async def _api_journey(
    account: JourneyAccount,
    settings,
    sa_deals_client,
    sa_partners_client,
    sa_commissions_client,
    sa_tenants_client,
    commissions_approver_client,
    approver_user_id,
) -> None:
    """The deal lifecycle on *account* — see the module docstring for the steps."""
    async with _portal_session(settings, account) as shared_portal:
        await _journey_steps(
            account,
            shared_portal,
            settings,
            sa_deals_client,
            sa_partners_client,
            sa_commissions_client,
            sa_tenants_client,
            commissions_approver_client,
            approver_user_id,
        )


async def _journey_steps(
    account: JourneyAccount,
    shared_portal,
    settings,
    sa_deals_client,
    sa_partners_client,
    sa_commissions_client,
    sa_tenants_client,
    commissions_approver_client,
    approver_user_id,
) -> None:
    if not approver_user_id:
        pytest.skip(
            "BLOCKED: the QA approver (ADMIN2) is unavailable — the deal cannot be approved"
        )

    token = run_token()
    gaps: list[str] = []
    blocked: list[str] = []
    deal_id = tenant_id = None
    won = False
    # Amounts are whole units of the plan's currency, never converted (PRD_CHANGES_vi.md D2).
    expected_acv = acv_amount("estimated_acv_usd")
    actual_acv = acv_amount("actual_acv_usd")

    try:
        async with async_step(f"Setup: {account.label} partner — type, plan, dashboard baseline"):
            # The plan the partner's own wizard offers first — the deal's currency follows it.
            plans = _rows(await shared_portal.list_plans())
            assert plans, "the portal offers no billing plan to register a deal on"
            plan_id = plans[0]["_id"]
            seats = e2e_seats(plans[0])
            logger.info(
                "PLAN: {} — top tier {} seats → deal seats {}",
                plans[0].get("displayName"),
                plan_max_seats(plans[0]) or "uncapped",
                seats,
            )
            before = _data(await shared_portal.get_dashboard())
            actual_type = (before.get("partner") or {}).get("type")
            if actual_type != account.api_type:
                pytest.skip(
                    f"BLOCKED: the {account.label} account is a {actual_type!r} partner, "
                    f"expected {account.api_type!r} — fix the account in .env"
                )
            logger.info(
                "BASELINE: pipeline={} deals={} clients={} tier.arrCents={} performance={}",
                before.get("pipeline"),
                before.get("deals"),
                before.get("clients"),
                (before.get("tier") or {}).get("arrCents"),
                before.get("performance"),
            )

        async with async_step("[1/8] Partner registers the deal on the portal API") as s:
            body = make_e2e_deal(
                plan_id, token, settings, deal_type=account.rule.deal_type, seats=seats
            )
            created = _data(await shared_portal.register_deal(body))
            deal_id = created.get("_id")
            s.check("deal id", "<created>", deal_id, ok=bool(deal_id))
            s.check("status", "registered", created.get("status"))
            s.check(
                f"dealType ({account.label} partner)",
                account.rule.deal_type,
                created.get("dealType"),
            )
            s.check("prospectName", body["prospectName"], created.get("prospectName"))
            s.check("estimatedAcvCents", expected_acv, created.get("estimatedAcvCents"))
            s.check("currency (from the plan)", "<recorded>", created.get("currency"), ok=True)
            partner_id = created.get("partnerId")

        async with async_step(
            "[2/8] The deal is in the partner's pipeline (deal list + dashboard)", soft=gaps
        ) as s:
            mine = _data(await shared_portal.get_deal(deal_id))
            s.check("portal deal status", "registered", mine.get("status"))
            # The pipeline total is in USD: the deal counts with its converted value.
            converted = mine.get("convertedAcvCents") or 0
            s.check("convertedAcvCents (USD)", "> 0", converted, ok=converted > 0)
            after = _data(await shared_portal.get_dashboard())
            p0, p1 = before.get("pipeline") or {}, after.get("pipeline") or {}
            s.check("pipeline.openCount", p0.get("openCount", 0) + 1, p1.get("openCount"))
            # ±1 cent: the dashboard sums unrounded conversions, the deal shows its own rounded.
            want = p0.get("openEstimatedAcvCents", 0) + converted
            got = p1.get("openEstimatedAcvCents")
            s.check(
                "pipeline.openEstimatedAcvCents (±1)", want, got, ok=abs((got or 0) - want) <= 1
            )
            s.check(
                "performance.dealsCount",
                (before.get("performance") or {}).get("dealsCount", 0) + 1,
                (after.get("performance") or {}).get("dealsCount"),
            )

        async with async_step(
            "[3/8] SA approves the deal (QA approver) → partner sees Approved"
        ) as s:
            approved = await sa_deals_client.approve_deal(deal_id, plan_id=plan_id)
            s.check("SA status", "approved", approved.data.get("status"))
            s.check(
                "portal status",
                "approved",
                _data(await shared_portal.get_deal(deal_id)).get("status"),
            )

        async with async_step("[4/8] SA marks the deal won → tenant provisioned") as s:
            industry_id = await sa_deals_client.pick_industry_id(e2e_deal().get("industry"))
            win = make_e2e_win(plan_id, token, settings, industry_id=industry_id, seats=seats)
            result = await sa_deals_client.win_deal(deal_id, win_intake=win)
            won = result.data.get("status") == "won"
            s.check("status", "won", result.data.get("status"))
            deal = await _poll(
                lambda: sa_deals_client.get_deal(deal_id),
                lambda d: d.data.get("provisioningState") == "resolved",
            )
            tenant_id = deal.data.get("wonTenantId")
            s.check("wonTenantId", "<stamped>", tenant_id, ok=bool(tenant_id))
            s.check("provisioningState", "resolved", deal.data.get("provisioningState"))
            s.check("actualAcvCents", actual_acv, deal.data.get("actualAcvCents"))
            deal_currency = deal.data.get("currency")
            logger.info(
                "won ACV {} {} (the plan's currency, not converted)", actual_acv, deal_currency
            )

        async with async_step(
            "[5/8] The tenant is attributed to the partner (SA ledger + My Clients)", soft=gaps
        ) as s:
            rows = await _poll(
                lambda: sa_partners_client.list_attributions(
                    params={"partnerId": partner_id, "clientTenantId": tenant_id, "limit": 5}
                ),
                lambda r: bool(_rows(r)),
            )
            row = next(iter(_rows(rows)), {})
            s.check("attribution clientTenantId", tenant_id, row.get("clientTenantId"))
            s.check("attribution dealId", deal_id, row.get("dealId"))
            s.check("attribution status", "active", row.get("status"))
            s.check("attribution currency (the deal's)", deal_currency, row.get("currency"))
            s.check("attribution arrCents (= won ACV)", actual_acv, row.get("arrCents"))
            clients = _rows(await shared_portal.list_clients(params={"limit": 100}))
            ids = [c.get("clientTenantId") for c in clients]
            s.check("My Clients has the tenant", tenant_id, ids, ok=tenant_id in ids)

        async with async_step("[6/8] The partner dashboard reflects the won deal", soft=gaps) as s:
            p0 = before.get("pipeline") or {}
            final = await _poll(
                lambda: shared_portal.get_dashboard(),
                lambda r: (_data(r).get("clients") or {}).get("activeTotal", 0)
                > (before.get("clients") or {}).get("activeTotal", 0),
            )
            final = _data(final)
            p2 = final.get("pipeline") or {}
            s.check(
                "pipeline.openCount (back to baseline)", p0.get("openCount"), p2.get("openCount")
            )
            s.check(
                "pipeline.openEstimatedAcvCents (back to baseline)",
                p0.get("openEstimatedAcvCents"),
                p2.get("openEstimatedAcvCents"),
            )
            s.check(
                "deals.won",
                (before.get("deals") or {}).get("won", 0) + 1,
                (final.get("deals") or {}).get("won"),
            )
            s.check(
                "clients.activeTotal",
                (before.get("clients") or {}).get("activeTotal", 0) + 1,
                (final.get("clients") or {}).get("activeTotal"),
            )
            s.check(
                "tier.arrCents",
                (before.get("tier") or {}).get("arrCents", 0) + actual_acv,
                (final.get("tier") or {}).get("arrCents"),
            )

        async with async_step(
            "[7/8] Provisioning bills the tenant (an invoice exists)", soft=gaps
        ) as s:
            inv = await _poll(
                lambda: sa_tenants_client.list_tenant_invoices(tenant_id),
                lambda r: bool(r.json().get("total")),
                timeout_s=30,
            )
            s.check(
                "tenant invoices", ">= 1", inv.json().get("total"), ok=bool(inv.json().get("total"))
            )
            billing = _data(await sa_tenants_client.get_billing_tenant(tenant_id))
            s.check("billing-tenant status", "<recorded>", billing.get("status"), ok=True)

        async with async_step(
            "[8/8] Payment → commission accrues → SA approves → marks paid → portal shows it paid",
            soft=gaps,
        ) as s:
            pay = await sa_commissions_client.simulate_payment_event(
                {
                    "tenantId": tenant_id,
                    "amountMinorUnits": actual_acv,
                    "currency": "USD",
                    "invoiceId": f"qa-e2e-inv-{token}",
                    "transactionId": f"qa-e2e-txn-{token}",
                    "occurredAt": datetime.now(UTC).isoformat().replace("+00:00", "Z"),
                }
            )
            if pay.status_code == 403:
                reason = (
                    "no payment trigger open to automation — POST /v1/sa/admin/test-payment-event "
                    f"answered 403 {pay.json().get('message')!r}; tenant {tenant_id} "
                    "has no paid invoice, so no commission can accrue"
                )
                logger.warning("BLOCKED: {}", reason)
                blocked.append(reason)
            else:
                s.check(
                    "payment event", "200 | 201", pay.status_code, ok=pay.status_code in (200, 201)
                )
                await _commission_leg(
                    s,
                    sa_commissions_client,
                    commissions_approver_client,
                    approver_user_id,
                    shared_portal,
                    partner_id,
                    deal_id,
                    token,
                )

        logger.info(
            "KEPT on staging ({}): deal {} ({}) → tenant {} on partner {}",
            account.label,
            deal_id,
            prospect_company(token),
            tenant_id,
            partner_id,
        )
        assert not gaps, "Gaps on the deal lifecycle:\n  - " + "\n  - ".join(gaps)
        if blocked:
            pytest.skip("BLOCKED: " + "; ".join(blocked))
    finally:
        if deal_id and not won:
            # Never leave a half-finished journey in the shared partner's open pipeline.
            with contextlib.suppress(Exception):
                await sa_deals_client.reject_deal(
                    deal_id, review_notes="QA-AUTO E2E stopped before won", expected_status=None
                )
                logger.info("TEARDOWN: deal {} rejected (journey stopped before won)", deal_id)


def _rows(resp) -> list[dict]:
    data = resp.json().get("data")
    if isinstance(data, dict):
        data = data.get("items") or data.get("data") or []
    return data or []


async def _commission_leg(
    s, sa_commissions, approver_commissions, approver_id, portal, partner_id, deal_id, token
) -> None:
    """Accrued commission → SA approve (QA approver) → mark paid → portal paid total grows."""
    paid_before = _data(await portal.get_commissions_summary()).get("totalPaidCents", 0)
    listed = await _poll(
        lambda: sa_commissions.list_commissions(partner_id=partner_id, deal_id=deal_id, limit=5),
        lambda r: bool(r.data),
    )
    row = next(iter(listed.data), {})
    cid = row.get("_id")
    s.check("commission accrued", "<row>", cid, ok=bool(cid))
    if not cid:
        return
    s.check(
        "commission amountCents",
        "> 0",
        row.get("amountCents"),
        ok=(row.get("amountCents") or 0) > 0,
    )
    if approver_commissions is None:
        s.check("QA approver", "<available>", None, ok=False)
        return
    await sa_commissions.set_approval_config(cid, required_approvers=1, approvers=[approver_id])
    ok = await approver_commissions.approve_commission(
        cid, notes="QA-AUTO E2E", expected_status=None
    )
    s.check("approve", "201", ok.status_code, ok=ok.status_code in (200, 201))
    paid = await approver_commissions.mark_commission_paid(
        cid, payment_ref=f"qa-e2e-{token}", expected_status=None
    )
    s.check("mark-paid", "201", paid.status_code, ok=paid.status_code in (200, 201))
    paid_after = _data(await portal.get_commissions_summary()).get("totalPaidCents", 0)
    s.check(
        "portal totalPaidCents",
        f"{paid_before} + {row.get('amountCents')}",
        paid_after,
        ok=paid_after == paid_before + (row.get("amountCents") or 0),
    )
