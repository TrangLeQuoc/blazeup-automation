"""Partner Portal API — a partner's own-account read endpoints (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_PARTNER_PORTAL_*.

All endpoints are under ``/sa-partners-api/v1/partner/portal/*`` and require a
PARTNER JWT (not the SA token). The session is minted self-contained from the SA
side via ``utils.partner_portal.mint_partner_session`` (which also returns the
partner_id + user_id so the SA can seed own-scoped data). All read endpoints here
are GET (read-only → idempotency N/A). No billing plan → no sa-plans dependency
(except _002 deal-detail, which needs a registered deal — deferred while sa-plans
is down).
"""

import pytest
from loguru import logger

from utils.data_factory import make_deal, make_prospect, make_territory
from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session

_SENSITIVE = ("password", "token", "secret", "pwd", "credential")
_GHOST_ID = "000000000000000000000000"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_001(referral_portal):
    """PARTNER_API_PARTNER_PORTAL_001: partner gets its own account profile - details returned.

    GET /partner/portal/profile (partner JWT) returns the partner's own account
    (code/email/name/tier/status) with no sensitive field leaked. No params → no
    invalid-input negative; 401 auth belongs to Auth & Access Control. GET → no
    idempotency TC.
    """
    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal
        logger.info("SETUP: partner-portal session for partner {}", pid)

    async with async_step("[1/1] GET own profile") as s:
        resp = await portal.get_profile()
        d = resp.json().get("data") or {}
        s.check("data", "<non-empty object>", type(d).__name__, ok=isinstance(d, dict) and bool(d))
        s.check("_id (logged-in partner)", pid, d.get("_id") or d.get("id"))
        for f in ("code", "email", "tier", "status"):
            s.check(f, "<present>", d.get(f), ok=bool(d.get(f)))
        leaked = [k for k in d if any(w in str(k).lower() for w in _SENSITIVE)]
        s.check("sensitive keys", "<none>", leaked or "<none>", ok=not leaked)

    logger.info("RESULT: partner own-profile verified")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_004(referral_portal):
    """PARTNER_API_PARTNER_PORTAL_004: partner gets its own commission summary - earned/pending/paid totals.

    GET /partner/portal/commissions/summary returns the cents totals
    (totalEarnedCents / totalPendingCents / totalPaidCents / clawbackExposureCents)
    as non-negative ints. No params → no invalid-input negative; GET → no idempotency.
    """
    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal

    async with async_step("[1/1] GET own commission summary") as s:
        resp = await portal.get_commissions_summary()
        d = resp.json().get("data") or {}
        s.check("data", "<non-empty object>", type(d).__name__, ok=isinstance(d, dict) and bool(d))
        for f in ("totalEarnedCents", "totalPendingCents", "totalPaidCents"):
            v = d.get(f)
            s.check(
                f,
                "<int cents >= 0>",
                v,
                ok=isinstance(v, int) and not isinstance(v, bool) and v >= 0,
            )

    logger.info("RESULT: partner commission summary verified")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_005(
    referral_portal, sa_partners_client, created_resources
):
    """PARTNER_API_PARTNER_PORTAL_005: partner gets its own assigned territories - territory list returned.

    SA assigns a territory to the partner; GET /partner/portal/territories returns it
    scoped to the partner. No params → no invalid-input negative; GET → no idempotency.
    """
    async with async_step("Setup: SA assigns a territory to the Referral partner"):
        portal, pid, _uid = referral_portal
        terr = await sa_partners_client.assign_territory(make_territory(pid, countries=["DE"]))
        tid = terr.data.get("_id") or terr.data.get("id")
        if tid:
            created_resources.add(lambda: sa_partners_client.delete_territory(tid))
        logger.info("SETUP: partner {} + territory {}", pid, tid)

    async with async_step("[1/1] GET own territories") as s:
        resp = await portal.get_territories()
        terrs = resp.json().get("data") or []
        s.check("rows", ">= 1", len(terrs), ok=isinstance(terrs, list) and bool(terrs))
        found = any((t.get("_id") or t.get("id")) == tid for t in terrs)
        s.check("assigned territory in list", tid, tid if found else "<absent>", ok=found)
        foreign = [t.get("partnerId") for t in terrs if str(t.get("partnerId")) != str(pid)]
        s.check("partnerId of every row", pid, foreign or pid, ok=not foreign)

    logger.info("RESULT: partner own-territories verified")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_006(referral_portal):
    """PARTNER_API_PARTNER_PORTAL_006: partner gets its own tier commission rates - tier rates returned.

    GET /partner/portal/rates returns the tier-specific commission rates as a list.
    No params → no invalid-input negative; GET → no idempotency.
    """
    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal

    async with async_step("[1/1] GET own commission rates") as s:
        resp = await portal.get_rates()
        rates = resp.json().get("data")
        s.check("data", "<list>", type(rates).__name__, ok=isinstance(rates, list))
        if rates:
            bad = [r for r in rates if not (isinstance(r, dict) and r)]
            s.check(f"{len(rates)} rate(s)", "<non-empty objects>", bad or "<all ok>", ok=not bad)
        else:
            logger.warning("rates empty for this tier (registered); the list is well-formed")

    logger.info("RESULT: partner tier commission rates verified ({} rate(s))", len(rates or []))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_003(
    referral_portal, sa_partners_client, created_resources
):
    """PARTNER_API_PARTNER_PORTAL_003: partner gets its own certifications - active certs listed.

    SA grants a cert to the partner user; GET /partner/portal/certifications lists the
    partner's own certs with the right schema (certificationType/status/earnedAt). GET
    → no idempotency. Negative (invalid filter) is covered by _013.
    """
    cert_type = "sales_certified"
    async with async_step("Setup: SA grants a cert to the Referral partner's user"):
        portal, pid, uid = referral_portal
        await sa_partners_client.grant_certification(uid, certification_type=cert_type, score=90)
        created_resources.add(  # the shared account keeps no QA certification
            lambda: sa_partners_client.revoke_certification(
                uid, cert_type, reason="QA-AUTO cleanup", expected_status=(200, 404)
            )
        )
        logger.info("SETUP: partner {} user {} granted '{}'", pid, uid, cert_type)

    async with async_step("[1/2] GET own certifications") as s:
        resp = await portal.get_certifications()
        certs = resp.json().get("data") or []
        s.check("rows", ">= 1", len(certs), ok=isinstance(certs, list) and bool(certs))

    async with async_step("[2/2] The granted cert appears with the right schema") as s:
        mine = next((c for c in certs if c.get("certificationType") == cert_type), None)
        s.check(f"'{cert_type}' in list", "<present>", "<present>" if mine else None, ok=bool(mine))
        assert mine, "the granted cert must appear in the partner's own list"  # read below
        for f in ("status", "earnedAt", "expiresAt"):
            s.check(f, "<present>", mine.get(f), ok=bool(mine.get(f)))

    logger.info("RESULT: partner own-certifications verified")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_013(referral_portal):
    """PARTNER_API_PARTNER_PORTAL_013: own certifications with invalid filter - rejected (4xx, never 5xx).

    Negative counterpart of _003. Out-of-enum status / certificationType and oversized
    limit must be rejected with 4xx (never 5xx). All cases run (failures collected).
    """
    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal

    cases = [
        ("bad status enum", {"status": "bogus"}, "status must be one of"),
        (
            "bad certificationType enum",
            {"certificationType": "bogus"},
            "certificationtype must be one of",
        ),
        ("limit over max", {"limit": 999999}, "must not exceed"),
    ]
    gaps: list[str] = []
    for idx, (label, params, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject invalid cert filter: {label}", soft=gaps
        ) as s:
            r = await portal.get_certifications(params=params, expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "portal-certifications negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all {} invalid portal-cert filters rejected (never 5xx)", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_002(referral_portal, sa_deals_client):
    """PARTNER_API_PARTNER_PORTAL_002: partner retrieves its own deal by id - full record.

    The partner registers its own deal (POST /partner/portal/deals), then GET
    /partner/portal/deals/{id} returns the full record scoped to the partner.
    """
    async with async_step("Setup: the Referral partner registers a deal"):
        portal, pid, _uid = referral_portal
        plan_id = await sa_deals_client.pick_billing_plan_id()
        created = await portal.register_deal(make_deal(None, plan_id, **make_prospect()))
        deal_id = (created.json().get("data") or {}).get("_id")
        assert deal_id, "precondition: the partner must be able to register a deal"
        logger.info("SETUP: partner {} + deal {}", pid, deal_id)

    async with async_step("[1/1] GET the own deal by id") as s:
        resp = await portal.get_deal(deal_id)
        d = resp.json().get("data") or {}
        s.check("_id", deal_id, d.get("_id") or d.get("id"))
        s.check("partnerId (logged-in partner)", str(pid), str(d.get("partnerId")))
        for f in ("dealType", "prospectName", "status"):
            s.check(f, "<present>", d.get(f), ok=bool(d.get(f)))

    logger.info("RESULT: partner own deal-detail verified")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_012(referral_portal):
    """PARTNER_API_PARTNER_PORTAL_012: get own deal with invalid id - rejected with the correct code.

    Negative counterpart of _002. A GHOST id (well-formed but non-existent) → 404
    'not found'; a MALFORMED id → 400 'invalid id'. All cases run (failures collected).

    Note: unlike the SA-side get-by-id endpoints (which return 400 for a ghost id — a
    known gap), THIS partner-portal endpoint correctly returns 404. This test pins that
    correct behavior so a regression toward 400 would be caught.
    """
    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal

    # (label, id, expected_status, message hint)
    cases = [
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
    ]
    gaps: list[str] = []
    for idx, (label, did, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject get own deal: {label} → {want_status}", soft=gaps
        ) as s:
            r = await portal.get_deal(did, expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())
    assert not gaps, "portal deal-detail negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: invalid own-deal-by-id rejected (ghost 404 / malformed 400)")
