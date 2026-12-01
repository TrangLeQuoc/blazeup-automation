"""Partner Pipeline Management API — a partner's own deals list (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_PIPELINE_MANAGEMENT_*.

``GET /sa-partners-api/v1/partner/portal/deals`` (partner JWT) lists the partner's
OWN deals, filterable by status. Sessions are minted self-contained from the SA side
(`utils.partner_portal`). GET read-only → idempotency N/A.
"""

import pytest
from loguru import logger

from utils.data_factory import make_deal, make_prospect
from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session


async def _register_own_deal(portal, sa_deals_client) -> str:
    plan_id = await sa_deals_client.pick_billing_plan_id()
    r = await portal.register_deal(make_deal(None, plan_id, **make_prospect()))
    return (r.json().get("data") or {}).get("_id")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_pipeline_management_001(referral_portal, sa_deals_client):
    """PARTNER_API_PIPELINE_MANAGEMENT_001: partner lists deals - only its OWN deals are returned.

    The partner registers a deal, then GET /partner/portal/deals returns it and every
    row is scoped to the partner (partnerId == own) — no cross-partner leakage.
    """
    async with async_step("Setup: the Referral partner registers a deal"):
        portal, pid, _uid = referral_portal
        deal_id = await _register_own_deal(portal, sa_deals_client)
        assert deal_id, "precondition: the partner must be able to register a deal"
        logger.info("SETUP: partner {} + deal {}", pid, deal_id)

    async with async_step("[1/2] GET own deals list") as s:
        resp = await portal.list_deals(params={"limit": 20})
        deals = resp.json().get("data") or []
        s.check("rows", ">= 1", len(deals), ok=isinstance(deals, list) and bool(deals))

    async with async_step("[2/2] The registered deal appears + list scoped to own partner") as s:
        found = any((d.get("_id") or d.get("id")) == deal_id for d in deals)
        s.check("registered deal in list", deal_id, deal_id if found else "<absent>", ok=found)
        foreign = [d.get("partnerId") for d in deals if str(d.get("partnerId")) != str(pid)]
        s.check("partnerId of every row", pid, foreign or pid, ok=not foreign)

    logger.info("RESULT: partner own-deals list verified (scoped)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_pipeline_management_002(referral_portal, sa_deals_client):
    """PARTNER_API_PIPELINE_MANAGEMENT_002: partner lists deals with a status filter - filter applied.

    Filtering the own-deals list by ``status=registered`` returns only registered
    deals (and includes the freshly-registered one).
    """
    async with async_step("Setup: the Referral partner registers a deal"):
        portal, pid, _uid = referral_portal
        deal_id = await _register_own_deal(portal, sa_deals_client)
        assert deal_id, "precondition: deal must be registered"

    async with async_step("[1/1] Filter by status=registered") as s:
        resp = await portal.list_deals(params={"limit": 20, "status": "registered"})
        deals = resp.json().get("data") or []
        s.check("rows", ">= 1", len(deals), ok=bool(deals))
        wrong = sorted({d.get("status") for d in deals if d.get("status") != "registered"})
        s.check("status of every row", "registered", wrong or "registered", ok=not wrong)
        found = any((d.get("_id") or d.get("id")) == deal_id for d in deals)
        s.check("registered deal in list", deal_id, deal_id if found else "<absent>", ok=found)

    logger.info("RESULT: partner deals status-filter verified")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_pipeline_management_011(referral_portal):
    """PARTNER_API_PIPELINE_MANAGEMENT_011: deals list invalid filter/pagination - rejected (4xx, never 5xx).

    Negative counterpart of _001/_002. An out-of-enum status and an oversized limit
    are both validated by the BE and rejected with 4xx + a clear message (never 5xx).
    All cases run (failures collected) so one gap never hides the others.
    """
    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal

    # (label, query params, expected message hint) — invalid filters must be REJECTED (4xx), never 5xx.
    cases = [
        ("bad status enum", {"status": "bogus"}, "status"),
        ("limit over max", {"limit": 999999}, "limit"),
    ]
    gaps: list[str] = []
    for idx, (label, params, hint) in enumerate(cases, start=1):
        async with async_step(f"[{idx}/{len(cases)}] Reject invalid list: {label}", soft=gaps) as s:
            r = await portal.list_deals(params=params, expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "deals-list invalid filter/pagination gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: partner deals invalid filter/pagination rejected (4xx, never 5xx)")
