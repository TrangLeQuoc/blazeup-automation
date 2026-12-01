"""E2E — the Referral partner journeys, driven through the API (partner portal + SA).

    PARTNER_API_E2E_REFERRAL_001 — onboarding: SA creates a Referral partner → the QA approver
        approves it → SA invites an admin portal user → the user's first login (temp password)
        → TOTP enrolment → the next login asks for 2FA → the user changes the temp password.
    PARTNER_API_E2E_REFERRAL_002 — a deal to a paid commission: the fixed Referral partner
        (PARTNER_REFERRAL_*) registers a deal → SA approves → SA marks it won → the run WAITS
        while provisioning goes awaited → resolved (19–48 min on staging, 2026-11-02..06) →
        attributed, on the dashboard → a client payment accrues ONE commission → the QA
        approver approves it → SA marks it paid → the partner's portal shows it paid.

_001 covers how a partner account comes to exist (throwaway partner, deleted at the end —
soft delete, BUG-API-021). Who must enrol 2FA is still open (PRD §9.1 vs architecture §14.8,
OQ-14), so it asserts that enrolment WORKS, not that the backend forces it: the API lets an
unenrolled admin in (probed 2026-10-26); the portal UI is what forces the setup screen.

_002 runs on a FIXED account because a deal needs an established partner, and on its OWN new
deal — unlike COMMISSIONS_PAYOUTS_025, which borrows an existing won deal to skip the wait.
The payment comes from the BE's test tool (``SA_INTERNAL_API_KEY``; BLOCKED without it).
It deletes NOTHING on success: the deal, its tenant and its commission stay on staging so a
person can open them (ids logged at the end); a run that stops before Won rejects (registered)
or loses (approved) the deal in teardown.

Marked ``e2e``: each _002 run provisions a real tenant, so both run only on request
(``--execute 2061701 2061702`` / ``--marker e2e``). UI twins: 12060701 / 12060702.
"""

import asyncio
import contextlib
import time
import uuid
from datetime import UTC, datetime

import pytest
import pytest_asyncio
from loguru import logger

from api_clients.blazeup.admin.sa_tenants_client import SaTenantsClient
from api_clients.blazeup.partner.auth_client import PartnerAuthClient
from pytest_support.seeding import seed_partner
from tests.blazeup.api.partner.test_sa_commission_accrual import (  # noqa: F401 — fixture
    _AMOUNT_WHOLE,
    _CURRENCY,
    _approve,
    _pay,
    _payment,
    _status,
    _wait_invoice,
    commissions_approver_client,
)
from utils.data_factory import make_partner, make_partner_user, partner_name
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
from utils.partner_portal import partner_login, portal_client, require_login_password
from utils.totp import fresh_totp

_WRONG_CODE = "000000"
# Provisioning: win → resolved took 19–32 min on staging (2026-11-02..04), 48–58 min on
# 2026-11-06..07 and 72 min on 2026-11-16 (BUG-API-060 tracks the delay, which keeps
# growing). 100 min leaves headroom without letting a stuck deal hold the run for hours.
_RESOLVE_TIMEOUT_S = 100 * 60
_RESOLVE_POLL_S = 30
# The attribution row, the dashboard aggregate and the commission consumer trail their event.
_SETTLE_TIMEOUT_S = 90
_SETTLE_INTERVAL_S = 5


def _body(resp) -> dict:
    body = resp.json() if resp.content else {}
    return body.get("data", body) if isinstance(body, dict) else {}


def _rows(resp) -> list[dict]:
    data = resp.json().get("data")
    if isinstance(data, dict):
        data = data.get("items") or data.get("data") or []
    return data or []


async def _poll(
    read, done, *, timeout_s: float = _SETTLE_TIMEOUT_S, every_s: float = _SETTLE_INTERVAL_S
):
    """Re-read until ``done(value)`` or the timeout — returns the last value either way."""
    deadline = time.perf_counter() + timeout_s
    value = await read()
    while not done(value) and time.perf_counter() < deadline:
        await asyncio.sleep(every_s)
        value = await read()
    return value


async def _portal_login(settings, account: JourneyAccount):
    """A fresh partner-portal API client signed in as *account* (password + TOTP)."""
    pbase = str(settings.partner_base_url).rstrip("/")
    email, password = require_credentials(account.email, account.password)
    token = await login_api(
        str(settings.api_base_url).rstrip("/"),
        pbase,
        email,
        password,
        auth_cls=PartnerAuthClient,
        totp_secret=account.totp_secret,
    )
    return portal_client(settings, token, app_origin=pbase)


@contextlib.asynccontextmanager
async def _portal_session(settings, account: JourneyAccount):
    """Partner-portal API session as *account*; BLOCKED when it is unset or cannot log in."""
    if account.missing:
        pytest.skip(f"BLOCKED: no {account.label} partner account — {account.missing}")
    try:
        client = await _portal_login(settings, account)
    except Exception as exc:  # noqa: BLE001 — precondition failure → BLOCKED, not a defect
        pytest.skip(f"BLOCKED: {account.label} partner API login failed — {blocked_reason(exc)}")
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


async def _portal_commission(portal, commission_id: str, status: str) -> dict:
    """The partner's own ledger row for *commission_id* among its *status* rows ({} if absent)."""
    for page in range(1, 21):
        rows = _rows(
            await portal.list_commissions(params={"status": status, "limit": 100, "page": page})
        )
        hit = next((r for r in rows if r.get("_id") == commission_id), None)
        if hit or len(rows) < 100:
            return hit or {}
    return {}


@pytest.mark.api
@pytest.mark.e2e
async def test_partner_api_e2e_referral_001(
    settings, sa_partners_client, approver_user_id, created_resources
):
    """PARTNER_API_E2E_REFERRAL_001: Referral — SA onboarding to the admin's 2FA login.

    Hard steps throughout: each one needs the state the previous one produced. Negative
    checks ride along where they cost nothing extra: a wrong enrolment code, a wrong 2FA
    login code, and the temp password after it was changed.
    """
    if not approver_user_id:
        pytest.skip(
            "BLOCKED: the QA approver (ADMIN2) is unavailable — the partner cannot be approved"
        )
    company = partner_name("Onboarding E2E")
    used_windows: set[int] = set()
    pbase = str(settings.partner_base_url).rstrip("/")
    anon = portal_client(settings, app_origin=pbase)
    created_resources.add(anon.close)

    async with async_step("[1/7] SA creates a Referral partner → Pending") as s:
        # seed_partner registers the delete at creation time, before any check below.
        created = await seed_partner(
            sa_partners_client,
            created_resources.add,
            payload=make_partner(name=company, type="referral"),
        )
        partner_id = created.partner_id
        s.check("partner id", "<created>", partner_id, ok=bool(partner_id))
        assert partner_id, "the partner was not created"
        s.check("status", "pending", created.data.get("status"))
        s.check("type", "referral", created.data.get("type"))
        s.check("tier", "registered", created.data.get("tier"))
        # Members join only an ACTIVE partner (KYB/KYC flow, dev 2026-11-02).
        early = await sa_partners_client.raw_invite_partner_user(
            make_partner_user(partner_id, role="admin")
        )
        s.check("invite while Pending", 409, early.status_code)

    async with async_step("[2/7] The QA approver approves it → Active") as s:
        await sa_partners_client.approve_partner(partner_id)
        s.check(
            "status",
            "active",
            (await sa_partners_client.get_partner(partner_id)).data.get("status"),
        )

    async with async_step(
        "[3/7] SA invites an admin portal user → pending activation, link mailed"
    ) as s:
        invited = await sa_partners_client.invite_partner_user(
            make_partner_user(partner_id, role="admin")
        )
        email = invited.data.get("email")
        s.check("role", "admin", invited.data.get("role"))
        s.check("user status", "pending_activation", invited.data.get("status"))
        s.check("activationEmailSent", True, invited.data.get("activationEmailSent"))
        expires = invited.data.get("invitationExpiresAt")
        s.check("invitationExpiresAt", "<set>", expires, ok=bool(expires))
        s.check("password handed back", None, "***" if invited.data.get("tempPassword") else None)
        refused = await anon.login(email, "QA-AUTO Before!Activation1", expected_status=None)
        s.check(
            "login before activation",
            "refused (4xx)",
            refused.status_code,
            ok=400 <= refused.status_code < 500,
        )
        assert email, "the invite returned no email"

    # Steps 4–7 need the user's first login, which now goes through the emailed activation
    # link (token in the mailbox only) — a manual test. BLOCKED here, never a false FAIL.
    temp_password = require_login_password(invited.data)

    async with async_step(
        "[4/7] First login with the temp password → signed in, 2FA not enrolled"
    ) as s:
        resp = await partner_login(anon, email, temp_password)
        token = resp.json().get("accessToken")
        s.check("HTTP status (login)", 200, resp.status_code)
        s.check("accessToken", "<issued>", "***" if token else None, ok=bool(token))
        assert token, "the first login did not return a token"
        portal = portal_client(settings, token, app_origin=pbase)
        created_resources.add(portal.close)
        me = _body(await portal.me())
        s.check("me.partnerId", partner_id, me.get("partnerId"))
        s.check("me.role", "admin", me.get("role"))
        s.check("me.type", "referral", me.get("type"))
        s.check("me.tier", "registered", me.get("tier"))
        s.check("me.mfaEnrolled", False, me.get("mfaEnrolled"))

    async with async_step(
        "[5/7] TOTP enrolment: a wrong code is refused, the right one enrols"
    ) as s:
        setup = _body(await portal.mfa_setup("totp"))
        secret = setup.get("secret")
        s.check("setup secret", "<issued>", "***" if secret else None, ok=bool(secret))
        s.check(
            "setup otpauth uri",
            "<issued>",
            "***" if setup.get("uri") else None,
            ok=bool(setup.get("uri")),
        )
        assert secret, "mfa/setup returned no secret"
        bad = await portal.mfa_enroll_totp(_WRONG_CODE, expected_status=None)
        s.check("HTTP status (wrong code)", 400, bad.status_code)
        ok = await portal.mfa_enroll_totp(
            await fresh_totp(secret, used_windows), expected_status=None
        )
        s.check(
            "HTTP status (right code)",
            "200 | 201 | 204",
            ok.status_code,
            ok=ok.status_code in (200, 201, 204),
        )
        me = _body(await portal.me())
        s.check("me.mfaEnrolled", True, me.get("mfaEnrolled"))
        s.check("me.mfaMethods", ["totp"], me.get("mfaMethods"))

    async with async_step(
        "[6/7] The next login asks for 2FA; a wrong code is refused, the right one signs in"
    ) as s:
        login = _body(await partner_login(anon, email, temp_password))
        challenge = login.get("challengeToken")
        s.check("mfaRequired", True, login.get("mfaRequired"))
        s.check("method", "totp", login.get("method"))
        s.check("accessToken withheld", None, "***" if login.get("accessToken") else None)
        assert challenge, "the login returned no 2FA challenge"
        bad = await anon.mfa_verify(challenge, _WRONG_CODE, expected_status=None)
        s.check("HTTP status (wrong code)", 401, bad.status_code)
        verified = await anon.mfa_verify(
            challenge, await fresh_totp(secret, used_windows), expected_status=None
        )
        token = verified.json().get("accessToken") if verified.content else None
        s.check("HTTP status (right code)", 200, verified.status_code)
        s.check("accessToken", "<issued>", "***" if token else None, ok=bool(token))
        assert token, "2FA verify did not return a token"
        portal2 = portal_client(settings, token, app_origin=pbase)
        created_resources.add(portal2.close)

    async with async_step("[7/7] The user replaces the temp password; only the new one works") as s:
        new_password = "Qa!" + uuid.uuid4().hex[:12] + "9"
        changed = await portal2.change_password(temp_password, new_password, expected_status=None)
        s.check(
            "HTTP status (change-password)",
            "200 | 204",
            changed.status_code,
            ok=changed.status_code in (200, 204),
        )
        old = await partner_login(anon, email, temp_password)
        s.check(
            "login with the temp password",
            "refused (4xx)",
            old.status_code,
            ok=400 <= old.status_code < 500,
        )
        new = await partner_login(anon, email, new_password)
        s.check("login with the new password → 2FA challenge", True, _body(new).get("mfaRequired"))

    logger.info("RESULT: {} onboarded — admin {} signed in with 2FA", company, email)


@pytest.mark.api
@pytest.mark.e2e
async def test_partner_api_e2e_referral_002(
    settings,
    sa_deals_client,
    sa_partners_client,
    sa_commissions_client,
    sa_tenants_client,
    commissions_approver_client,
    approver_user_id,
):
    """PARTNER_API_E2E_REFERRAL_002: Referral — one deal from registration to a paid commission.

    Hard steps build on each other (1, 3–5, 9–11); the read-backs (2, 6–8) soft-collect so the
    run still reaches the commission. Step 5 waits for provisioning, up to 100 min.
    """
    if not approver_user_id:
        pytest.skip(
            "BLOCKED: the QA approver (ADMIN2) is unavailable — the deal cannot be approved"
        )
    if not settings.sa_internal_api_key:
        pytest.skip(
            "BLOCKED: SA_INTERNAL_API_KEY is not set — no client payment can be simulated, "
            "so no commission can accrue"
        )
    account = journey_account(settings, "referral")
    async with _portal_session(settings, account) as portal:
        await _referral_deal_journey(
            account,
            portal,
            settings,
            sa_deals_client,
            sa_partners_client,
            sa_commissions_client,
            sa_tenants_client,
            commissions_approver_client,
            approver_user_id,
        )


async def _referral_deal_journey(
    account: JourneyAccount,
    portal,
    settings,
    sa_deals_client,
    sa_partners_client,
    sa_commissions_client,
    sa_tenants_client,
    commissions_approver_client,
    approver_user_id,
) -> None:
    token = run_token()
    gaps: list[str] = []
    deal_id = tenant_id = partner_id = commission_id = None
    relogged = None  # the portal client opened after the provisioning wait (closed at the end)
    # Amounts are whole units of the plan's currency, never converted (PRD_CHANGES_vi.md D2).
    expected_acv = acv_amount("estimated_acv_usd")
    actual_acv = acv_amount("actual_acv_usd")

    try:
        async with async_step("Setup: Referral partner — type, plan, dashboard baseline"):
            # The plan the partner's own wizard offers first — the deal's currency follows it.
            plans = _rows(await portal.list_plans())
            assert plans, "the portal offers no billing plan to register a deal on"
            plan_id = plans[0]["_id"]
            seats = e2e_seats(plans[0])
            logger.info(
                "PLAN: {} — top tier {} seats → deal seats {}",
                plans[0].get("displayName"),
                plan_max_seats(plans[0]) or "uncapped",
                seats,
            )
            before = _body(await portal.get_dashboard())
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

        async with async_step("[1/11] Partner registers a Referral deal on the portal API") as s:
            body = make_e2e_deal(
                plan_id, token, settings, deal_type=account.rule.deal_type, seats=seats
            )
            created = _body(await portal.register_deal(body))
            deal_id = created.get("_id")
            partner_id = created.get("partnerId")
            s.check("deal id", "<created>", deal_id, ok=bool(deal_id))
            s.check("status", "registered", created.get("status"))
            s.check("dealType", account.rule.deal_type, created.get("dealType"))
            s.check("prospectName", body["prospectName"], created.get("prospectName"))
            s.check("estimatedAcvCents", expected_acv, created.get("estimatedAcvCents"))

        async with async_step(
            "[2/11] The deal is in the partner's pipeline (deal + dashboard)", soft=gaps
        ) as s:
            mine = _body(await portal.get_deal(deal_id))
            s.check("portal deal status", "registered", mine.get("status"))
            # The pipeline total is in USD: the deal counts with its converted value.
            converted = mine.get("convertedAcvCents") or 0
            s.check("convertedAcvCents (USD)", "> 0", converted, ok=converted > 0)
            after = _body(await portal.get_dashboard())
            p0, p1 = before.get("pipeline") or {}, after.get("pipeline") or {}
            s.check("pipeline.openCount", p0.get("openCount", 0) + 1, p1.get("openCount"))
            # ±1: the dashboard sums unrounded conversions, the deal shows its own rounded.
            want = p0.get("openEstimatedAcvCents", 0) + converted
            got = p1.get("openEstimatedAcvCents")
            s.check(
                "pipeline.openEstimatedAcvCents (±1)", want, got, ok=abs((got or 0) - want) <= 1
            )

        async with async_step(
            "[3/11] SA approves the deal (QA approver) → the partner sees it Approved"
        ) as s:
            approved = await sa_deals_client.approve_deal(deal_id, plan_id=plan_id)
            s.check("SA status", "approved", approved.data.get("status"))
            s.check(
                "portal status", "approved", _body(await portal.get_deal(deal_id)).get("status")
            )

        async with async_step(
            "[4/11] SA marks the deal won → Won, provisioning starts (awaited)"
        ) as s:
            industry_id = await sa_deals_client.pick_industry_id(e2e_deal().get("industry"))
            win = make_e2e_win(plan_id, token, settings, industry_id=industry_id, seats=seats)
            result = await sa_deals_client.win_deal(deal_id, win_intake=win)
            won_at = time.perf_counter()
            s.check("status", "won", result.data.get("status"))
            deal = (await sa_deals_client.get_deal(deal_id)).data
            s.check(
                "provisioningState right after the win", "awaited", deal.get("provisioningState")
            )
            s.check("goLiveAt (not before provisioning)", None, deal.get("goLiveAt"))
            s.check("actualAcvCents", actual_acv, deal.get("actualAcvCents"))

        async with async_step(
            "[5/11] Wait until provisioning goes awaited → resolved (up to 100 min)"
        ) as s:
            seen: list[str] = []

            async def _read():
                d = (await sa_deals_client.get_deal(deal_id)).data
                state = d.get("provisioningState")
                if not seen or seen[-1] != state:
                    seen.append(state)
                    logger.info(
                        "provisioningState = {} after {:.1f} min",
                        state,
                        (time.perf_counter() - won_at) / 60,
                    )
                return d

            deal = await _poll(
                _read,
                lambda d: d.get("provisioningState") == "resolved",
                timeout_s=_RESOLVE_TIMEOUT_S,
                every_s=_RESOLVE_POLL_S,
            )
            waited = round((time.perf_counter() - won_at) / 60, 1)
            logger.info("provisioning states seen: {} — {} min", " → ".join(map(str, seen)), waited)
            tenant_id = deal.get("wonTenantId")
            s.check(
                f"provisioningState (after {waited} min)", "resolved", deal.get("provisioningState")
            )
            s.check("wonTenantId", "<stamped>", tenant_id, ok=bool(tenant_id))
            s.check("goLiveAt", "<stamped>", deal.get("goLiveAt"), ok=bool(deal.get("goLiveAt")))
            rate = deal.get("commissionRate")
            s.check("commissionRate", "<stamped>", rate, ok=rate is not None)
            deal_currency = deal.get("currency")
            # The portal access token lives < 1 h — it answered 401 after the 58-min wait of
            # 2026-11-07 — so the partner signs in again before the read-backs.
            portal = await _portal_login(settings, account)
            relogged = portal
            logger.info("portal: signed in again after the wait")

        async with async_step(
            "[6/11] The tenant is attributed to the partner (SA ledger + My Clients)", soft=gaps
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
            clients = _rows(await portal.list_clients(params={"limit": 100}))
            ids = [c.get("clientTenantId") for c in clients]
            s.check("My Clients has the tenant", tenant_id, ids, ok=tenant_id in ids)

        async with async_step("[7/11] The partner dashboard reflects the won deal", soft=gaps) as s:
            p0 = before.get("pipeline") or {}
            final = _body(
                await _poll(
                    lambda: portal.get_dashboard(),
                    lambda r: (_body(r).get("clients") or {}).get("activeTotal", 0)
                    > (before.get("clients") or {}).get("activeTotal", 0),
                )
            )
            p2 = final.get("pipeline") or {}
            s.check(
                "pipeline.openCount (back to baseline)", p0.get("openCount"), p2.get("openCount")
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
            "[8/11] Provisioning bills the tenant (an invoice exists)", soft=gaps
        ) as s:
            # Status checked, not raised: a soft step only collects s.check failures, and a
            # missing invoice (BUG-API-059: the SA invoice API answers 404) must not stop the
            # commission leg below.
            inv = await _poll(
                lambda: sa_tenants_client.list_tenant_invoices(tenant_id, expected_status=None),
                lambda r: r.status_code == 200 and bool(r.json().get("total")),
                timeout_s=30,
            )
            s.check("GET tenant invoices", 200, inv.status_code)
            total = inv.json().get("total") if inv.status_code == 200 else None
            s.check("tenant invoices", ">= 1", total, ok=bool(total))

        async with async_step(
            "[9/11] A 1,200 USD client payment → ONE accrued commission = rate × amount"
        ) as s:
            invoice = f"qa-e2e-inv-{token}"
            code = await _pay(sa_commissions_client, settings, _payment(tenant_id, invoice))
            s.check("test-payment-event", 200, code)
            accrued = await _wait_invoice(sa_commissions_client, deal_id, invoice)
            s.check("rows for the invoice", 1, len(accrued))
            row = accrued[0] if accrued else {}
            commission_id = row.get("_id")
            s.check("status", "accrued", row.get("status"))
            s.check("partnerId", partner_id, row.get("partnerId"))
            s.check("currency", _CURRENCY, row.get("currency"))
            s.check("basisCents (whole units)", _AMOUNT_WHOLE, row.get("basisCents"))
            s.check("rate (the deal's)", rate, row.get("rate"))
            s.check(
                "grossAmountCents",
                round(_AMOUNT_WHOLE * float(rate or 0)),
                row.get("grossAmountCents"),
            )
            net = row.get("netAmountCents")
            assert commission_id, "no commission row to continue with"

        async with async_step("[10/11] The QA approver approves the commission → Approved") as s:
            code = await _approve(
                sa_commissions_client, commissions_approver_client, approver_user_id, commission_id
            )
            s.check("HTTP status (approve)", "200 | 201", code, ok=code in (200, 201))
            s.check(
                "status",
                "approved",
                (await _status(sa_commissions_client, commission_id)).get("status"),
            )

        async with async_step(
            "[11/11] SA marks it paid → Paid; the partner's portal shows it paid"
        ) as s:
            paid_before = _body(await portal.get_commissions_summary()).get("totalPaidCents", 0)
            ref = f"qa-e2e-{uuid.uuid4().hex[:8]}"
            resp = await sa_commissions_client.mark_commission_paid(
                commission_id, payment_ref=ref, expected_status=None
            )
            s.check(
                "HTTP status (mark-paid)",
                "200 | 201",
                resp.status_code,
                ok=resp.status_code in (200, 201),
            )
            after = await _status(sa_commissions_client, commission_id)
            s.check("status", "paid", after.get("status"))
            s.check("paymentRef", ref, after.get("paymentRef"))
            mine = await _portal_commission(portal, commission_id, "paid")
            s.check("portal ledger row (status=paid)", commission_id, mine.get("_id"))
            s.check("portal row net amount", net, mine.get("netAmountCents"))
            paid_after = _body(await portal.get_commissions_summary()).get("totalPaidCents", 0)
            s.check(
                "portal totalPaidCents",
                f"{paid_before} + {net}",
                paid_after,
                ok=paid_after == paid_before + (net or 0),
            )

        logger.info(
            "KEPT on staging (referral): deal {} ({}) → tenant {} on partner {}; commission {}",
            deal_id,
            prospect_company(token),
            tenant_id,
            partner_id,
            commission_id,
        )
        assert not gaps, "Gaps on the Referral journey:\n  - " + "\n  - ".join(gaps)
    finally:
        if relogged is not None:
            await relogged.close()
        if deal_id:
            with contextlib.suppress(Exception):
                state = (await sa_deals_client.get_deal(deal_id)).data.get("status")
                if state == "registered":
                    await sa_deals_client.reject_deal(
                        deal_id, review_notes="QA-AUTO E2E stopped", expected_status=None
                    )
                    logger.info("TEARDOWN: deal {} rejected (stopped before approval)", deal_id)
                elif state == "approved":
                    await sa_deals_client.lose_deal(
                        deal_id, notes="QA-AUTO E2E stopped", expected_status=None
                    )
                    logger.info("TEARDOWN: deal {} marked lost (stopped before won)", deal_id)
