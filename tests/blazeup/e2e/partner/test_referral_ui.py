"""E2E — the Referral partner journeys, driven through the UI (partner portal + SA dashboard).

    PARTNER_UI_E2E_REFERRAL_001 — onboarding: a Referral partner onboarded on the SA Directory
        → approved → an Admin portal user added on the Members tab → that user's first portal
        login lands on the forced 2FA setup → enrols with the shown key → signs in again with
        password + code → sees its own, empty, Registered-tier dashboard.
    PARTNER_UI_E2E_REFERRAL_002 — a deal to a paid commission: the fixed Referral partner
        (PARTNER_REFERRAL_*) registers a deal in the portal wizard → approved and marked Won
        in the SA Deals drawer → the run WAITS while provisioning goes awaited → resolved
        (19–48 min on staging, 2026-11-02..06) → the portal shows it Won, under My Clients and
        on the dashboard → a client payment accrues a commission the portal lists as ACCRUED →
        the SA approves it and marks it paid in the SA Commission drawer → the portal shows it
        PAID.

Two browsers per test: the SA dashboard (the SA UI user) and the partner portal. In _001 the
portal user's credentials only exist mid-test, so its session starts signed out and the test
drives the login; the approval goes through the API QA approver (the creating admin can never
approve its own partner — approval chain, BUG-UI-013 closed as not a bug). Throwaway partner,
deleted at the end (soft delete, BUG-API-021).

In _002 the SA drawers offer Approve / Mark as Won / Approve Commission only to the record's
assigned approver, so the setup assigns those roles to the SA UI user through the API — the
deal is registered by the partner and the commission written by the system, so that user is a
legitimate approver. Two things have no UI and go through the API: the provisioning state
(read, step 6) and the client payment (the BE's test tool, ``SA_INTERNAL_API_KEY``; BLOCKED
without it). No partner-portal API login: the portal refresh token is single-use and the TOTP
code is one per 30 s window, so a second partner session would sign the browser out — API
reads go through the SA token. Deletes NOTHING on success (deal, tenant and commission stay
for a person to check); a run that stops before Won rejects (registered) or loses (approved)
the deal in teardown.

Marked ``e2e``: runs only on request (``--execute 12060701 12060702`` / ``--marker e2e``).
API twins: 2061701 / 2061702.
"""

import asyncio
import contextlib
import re
import time
import uuid

import pytest
from loguru import logger

from locators.blazeup.partner.commissions_locators import CommissionsLocators
from locators.blazeup.partner.dashboard_locators import DashboardLocators
from pages.blazeup.admin.deal_approval_queue_page import DealApprovalQueuePage
from pages.blazeup.admin.partner_detail_page import PartnerDetailPage
from pages.blazeup.admin.sa_commissions_page import SaCommissionsPage
from pages.blazeup.partner.clients_page import ClientsPage
from pages.blazeup.partner.commissions_page import CommissionsPage
from pages.blazeup.partner.dashboard_page import DashboardPage
from pages.blazeup.partner.login_page import PartnerLoginPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from pages.blazeup.partner.register_deal_wizard import RegisterDealWizard
from pages.blazeup.partner.two_factor_setup_page import TwoFactorSetupPage
from pytest_support.approval import BlockedApprover
from tests.blazeup.api.partner.test_sa_commission_accrual import (
    _pay,
    _payment,
    _status,
    _wait_invoice,
)
from tests.blazeup.ui.partner_sa.test_sa_commissions import _setup_newest
from utils.data_factory import partner_name, unique_email
from utils.e2e_data import (
    JourneyAccount,
    admin_email,
    admin_phone,
    e2e_deal,
    e2e_seats,
    journey_account,
    plan_max_seats,
    prospect_company,
    run_token,
    tenant_domain,
)
from utils.log_helper import async_step
from utils.login_helpers import login_ui
from utils.partner_portal import MANUAL_ACTIVATION
from utils.totp import fresh_totp
from utils.ui_cleanup import resolve_partner_id_by_name

_WRONG_CODE = "000000"
_ACTIVE_CLIENTS = DashboardLocators.ACTIVE_CLIENTS
_AMOUNT_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
# Provisioning: win → resolved took 19–32 min on staging (2026-11-02..04), 48–58 min on
# 2026-11-06..07 and 72 min on 2026-11-16 (BUG-API-060 tracks the delay, which keeps
# growing). 100 min leaves headroom without letting a stuck deal hold the run for hours.
_RESOLVE_TIMEOUT_S = 100 * 60
_RESOLVE_POLL_S = 30


def _amount(text: str) -> float | None:
    """The number in a money cell ("₹1,200.00" / "$1,200.00 USD" → 1200.0)."""
    m = _AMOUNT_RE.search(text or "")
    return float(m.group(0).replace(",", "")) if m else None


async def _currency_symbol(page, code: str) -> str:
    """The browser's narrow symbol for an ISO code (INR → ₹, VND → ₫), '' when unknown."""
    if not code:
        return ""
    with contextlib.suppress(Exception):
        return await page.evaluate(
            "c => new Intl.NumberFormat('en', {style: 'currency', currency: c, "
            "currencyDisplay: 'narrowSymbol'}).formatToParts(1)"
            ".find(p => p.type === 'currency').value",
            code,
        )
    return ""


@pytest.mark.ui
@pytest.mark.e2e
async def test_partner_ui_e2e_referral_001(
    settings,
    sa_cleanup,
    sa_partners_client,
    approver_user_id,
    make_page,
    open_partner_session,
    created_resources,
):
    """PARTNER_UI_E2E_REFERRAL_001: Referral — SA onboarding to the admin's 2FA login.

    Hard steps throughout (each needs the previous one's state). Negative check: a wrong
    code on the 2FA setup screen is refused and the screen stays.
    """
    if not approver_user_id:
        pytest.skip(
            "BLOCKED: the QA approver (ADMIN2) is unavailable — the partner cannot be approved"
        )
    detail = make_page(PartnerDetailPage)
    pbase = str(settings.partner_base_url).rstrip("/")
    company = partner_name("Onboarding E2E")
    user_email = unique_email()
    password = "Qa!" + uuid.uuid4().hex[:12] + "9"  # staging-only, never logged
    used_windows: set[int] = set()

    async with async_step("[1/7] SA onboards a Referral partner on the Directory → Pending") as s:
        await detail.open_directory()
        await detail.onboard_partner(company, unique_email(), partner_type="Referral")
        created_resources.add(lambda: sa_cleanup.delete_partner_by_name(company))
        partner_id = await resolve_partner_id_by_name(sa_partners_client, company)
        s.check("partner found (API)", "<id>", partner_id, ok=bool(partner_id))
        assert partner_id, f"the onboarded partner {company!r} was not found"
        record = (await sa_partners_client.get_partner(partner_id)).data
        s.check("type (API)", "referral", record.get("type"))
        s.check("status (API)", "pending", record.get("status"))
        await detail.open_partner(company)
        s.check("status badge", "Pending", await detail.status())
        await s.check_visible("Type 'Referral' on the detail", detail.info_value("Referral"))

    async with async_step("[2/7] The QA approver approves it → Active on the detail page") as s:
        await sa_partners_client.approve_partner(partner_id)
        await detail.page.reload()
        await detail.wait_detail_ready()
        s.check("status badge", "Active", await detail.wait_status(("Active",)))

    async with async_step(
        "[3/7] SA invites an Admin portal user (Members tab) → Pending, link mailed"
    ) as s:
        await detail.open_members()
        toast = await detail.add_portal_user("QA", "Onboarding", user_email, role="Admin")
        s.check("confirmation", "Invitation sent to …", toast, ok="Invitation sent" in toast)
        row = detail.member_row(user_email)
        assert await s.check_visible(f"row for {user_email}", row), "the new user is not listed"
        row_text = " ".join((await row.inner_text()).split())
        s.check("role", "admin", row_text, ok="admin" in row_text.lower())
        s.check("status", "Pending", row_text, ok="Pending" in row_text)

    # Steps 4-7 are the user's first login, which now goes through the emailed activation
    # link (token in the mailbox only, KYB/KYC flow) — manual. BLOCKED, never a false FAIL.
    pytest.skip(MANUAL_ACTIVATION)

    async with open_partner_session("_first_login") as portal_page:
        setup = TwoFactorSetupPage(portal_page, pbase)

        async with async_step("[4/7] First portal login → the forced 2FA setup screen") as s:
            await login_ui(
                portal_page, pbase, user_email, password, login_page_cls=PartnerLoginPage
            )
            s.check(
                "2FA setup screen", "shown", "shown" if await setup.wait_shown() else "not shown"
            )
            shown_key = await setup.setup_key()
            s.check("manual setup key", "<shown>", "***" if shown_key else None, ok=bool(shown_key))

        async with async_step("[5/7] A wrong code is refused; the right one activates 2FA") as s:
            await setup.enter_code(_WRONG_CODE)
            refused = await setup.submit()
            s.check(
                "wrong code → error on the setup screen",
                "Invalid … code",
                refused,
                ok=bool(refused) and refused != "<no outcome>",
            )
            key = await setup.setup_key()  # read again: the key is per page load
            assert key, "no setup key on the 2FA screen"
            await setup.enter_code(await fresh_totp(key, used_windows))
            outcome = await setup.submit()
            s.check("right code → setup screen", "gone", outcome or "gone")
            await PartnerShellPage(portal_page, pbase).wait_ready("dashboard")

    async with open_partner_session("_second_login") as portal_page:
        async with async_step(
            "[6/7] A new session signs in with password + 2FA code → dashboard"
        ) as s:
            await fresh_totp(key, used_windows)  # the enrolment's code may not be replayed
            await login_ui(
                portal_page,
                pbase,
                user_email,
                password,
                login_page_cls=PartnerLoginPage,
                totp_secret=key,
            )
            await PartnerShellPage(portal_page, pbase).wait_ready("dashboard")
            setup2 = TwoFactorSetupPage(portal_page, pbase)
            s.check(
                "2FA setup screen",
                "not shown",
                "shown" if await setup2.heading().is_visible() else "not shown",
            )

        async with async_step(
            "[7/7] The dashboard is the new partner's: Registered tier, no clients"
        ) as s:
            dash = DashboardPage(portal_page, pbase)
            tier = await dash.tier_panel_text()
            s.check("tier", "Registered", tier[:120], ok="registered" in tier.lower())
            s.check(_ACTIVE_CLIENTS, "0", await dash.kpi_value(_ACTIVE_CLIENTS))

    logger.info("RESULT: {} onboarded via UI — admin {} signed in with 2FA", company, user_email)


@pytest.mark.ui
@pytest.mark.e2e
async def test_partner_ui_e2e_referral_002(
    settings,
    sa_user_id,
    make_referral_partner_page,
    referral_partner_page,
    make_page,
    sa_deals_client,
    sa_deals_approver_client,
    sa_commissions_client,
):
    """PARTNER_UI_E2E_REFERRAL_002: Referral — one deal from the portal wizard to a paid commission.

    Hard steps build on each other (1, 3, 5, 6, 9–11); the portal read-backs (2, 4, 7, 8)
    soft-collect so the run still reaches the commission. Step 6 waits for provisioning, up
    to 100 min.
    """
    if not sa_user_id or isinstance(sa_deals_approver_client, BlockedApprover):
        pytest.skip("BLOCKED: the SA UI user id / QA approver is unavailable")
    if not settings.sa_internal_api_key:
        pytest.skip(
            "BLOCKED: SA_INTERNAL_API_KEY is not set — no client payment can be simulated, "
            "so no commission can accrue"
        )
    account = journey_account(settings, "referral")
    if account.missing:
        pytest.skip(f"BLOCKED: no {account.label} partner account — {account.missing}")
    await _referral_deal_journey(
        account,
        settings,
        sa_user_id,
        make_referral_partner_page,
        referral_partner_page,
        make_page,
        sa_deals_client,
        sa_deals_approver_client,
        sa_commissions_client,
    )


async def _referral_deal_journey(
    account: JourneyAccount,
    settings,
    sa_user,
    make_partner_page,
    portal,
    make_page,
    sa_deals_client,
    sa_deals_approver_client,
    sa_commissions_client,
) -> None:
    d = e2e_deal()
    token = run_token()
    company = prospect_company(token)
    email = admin_email(settings, token)
    gaps: list[str] = []
    deal_id = tenant_id = commission_id = None

    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)
    clients = make_partner_page(ClientsPage)
    dash = make_partner_page(DashboardPage)
    comm = make_partner_page(CommissionsPage)
    queue = make_page(DealApprovalQueuePage)
    ledger = make_page(SaCommissionsPage)

    async def _portal_card() -> tuple[str, str]:
        """(stage, deal-type tag) of the deal on the dashboard's Pipeline Snapshot.

        The snapshot shows each stage's most recently active deals; the Deals list is not
        sorted by recency, so a fresh deal is not reliably on its page 1 (2026-10-26).
        """
        await shell.open("dashboard")
        await shell.wait_ready("dashboard")
        return await dash.snapshot_card(company)

    async def _portal_commission_status() -> str:
        await comm.open_with_api()
        await comm.wait_list_settled()
        if not await comm.reveal_row(commission_id):
            return "<absent>"
        return await comm.row_of_cell(commission_id, CommissionsLocators.STATUS_COLUMN)

    try:
        async with async_step("Setup: portal baseline — Active clients on the dashboard"):
            await shell.open("dashboard")
            await shell.wait_ready("dashboard")
            tenants_before = int((await dash.kpi_value(_ACTIVE_CLIENTS)) or 0)
            logger.info("BASELINE: Active clients = {}", tenants_before)

        captured: dict = {}

        async def _on_resp(r):
            if r.request.method == "POST" and r.url.rstrip("/").endswith("/portal/deals"):
                with contextlib.suppress(Exception):
                    captured.update(status=r.status, body=await r.json())

        portal.on("response", lambda r: asyncio.create_task(_on_resp(r)))

        async with async_step("[1/11] Partner registers the deal in the portal wizard") as s:
            await shell.open("deals")
            await shell.wait_ready("deals")
            await wiz.open()
            await wiz.fill_company(company, tenant_domain(token))
            await wiz.select_country(d.get("country_name"))
            await wiz.fill_contact(d.get("contact_name", "QA-AUTO E2E Contact"), email)
            await wiz.click_next()
            await wiz.wait_step("Step 2 of 3")
            plan_name = await wiz.pick_first_plan()
            plan = await wiz.plan(plan_name)
            seats = e2e_seats(plan)
            logger.info(
                "PLAN: {} — top tier {} seats → deal seats {}",
                plan_name,
                (plan_max_seats(plan) or "uncapped") if plan else "<plan list not read>",
                seats,
            )
            await wiz.fill_seats(seats)
            await wiz.pick_expected_close_date()
            await wiz.click_next()
            await wiz.wait_step("Step 3 of 3")
            currency = await wiz.deal_currency()
            logger.info("Summary: the deal is in {!r} (the plan's currency)", currency)
            await wiz.submit()
            deadline = time.perf_counter() + 30
            while not captured and time.perf_counter() < deadline:
                await portal.wait_for_timeout(200)
            created = (captured.get("body") or {}).get("data") or {}
            deal_id = created.get("_id")
            s.check(
                "register POST",
                "200 | 201",
                captured.get("status"),
                ok=captured.get("status") in (200, 201),
            )
            s.check("deal id", "<created>", deal_id, ok=bool(deal_id))
            s.check("status", "registered", created.get("status"))

        async with async_step(
            "[2/11] The portal pipeline shows the deal Pending, tagged Referral", soft=gaps
        ) as s:
            stage, tag = await _portal_card()
            s.check("Pipeline Snapshot stage", "PENDING", stage or "<card absent>")
            s.check("deal-type tag", account.rule.deal_type_label.upper(), tag or "<card absent>")

        async with async_step(
            "Setup: assign this deal's approver + mark-won approver to the SA UI user"
        ):
            r1 = await sa_deals_approver_client.set_deal_approval_config(
                deal_id, required_approvers=1, approvers=[sa_user]
            )
            r2 = await sa_deals_approver_client.set_mark_won_approver(deal_id, sa_user)
            assert r1.status_code < 300 and r2.status_code < 300, (
                f"assigning the SA UI user failed: approval-config {r1.status_code}, "
                f"mark-won-approver {r2.status_code}"
            )

        async with async_step("[3/11] SA approves the deal in the Partners / Deals drawer") as s:
            await queue.open()
            await queue.wait_ready()
            await queue.wait_deal_list_settled()
            s.check("row status before", "REGISTERED", await queue.row_status(company))
            await queue.open_deal(company)
            await queue.approve_deal(company, f"QA-AUTO E2E approve ({token})")
            s.check(
                "row status after", "APPROVED", await queue.wait_row_status(company, "APPROVED")
            )

        async with async_step("[4/11] The portal pipeline shows the deal Approved", soft=gaps) as s:
            stage, _ = await _portal_card()
            s.check("Pipeline Snapshot stage", "APPROVED", stage or "<card absent>")

        async with async_step("[5/11] SA fills the tenant admin and marks the deal Won") as s:
            await queue.open_deal(company)
            await queue.fill_won_details(
                company,
                actual_acv=int(d["actual_acv_usd"]),
                website=str(d.get("website", "www.example.com")).split("://", 1)[-1],
                industry=d.get("industry", "Information Technology"),
                first_name=settings.provision_admin_first_name or "QA-AUTO",
                last_name=settings.provision_admin_last_name or "E2E Admin",
                email=email,
                # The picker defaults to the PROSPECT's country (+84 for VN); a US number is
                # refused client-side ("Enter a valid phone number") and Mark as Won sends nothing.
                phone=admin_phone(settings)["number"],
            )
            won = await queue.mark_won(company)
            won_at = time.perf_counter()
            logger.info("Mark as Won → {}", won)
            s.check(
                "mark-won request",
                "2xx",
                f"{won['status']} {won['body']}" if won else "<not sent>",
                ok=bool(won) and 200 <= won["status"] < 300,
            )
            s.check(
                "row status", "WON", await queue.wait_row_status(company, "WON", timeout=90_000)
            )

        async with async_step(
            "[6/11] Wait until provisioning goes awaited → resolved (SA API, up to 100 min)"
        ) as s:
            deal = (await sa_deals_client.get_deal(deal_id)).data
            s.check(
                "provisioningState right after the win", "awaited", deal.get("provisioningState")
            )
            seen = [deal.get("provisioningState")]
            deadline = won_at + _RESOLVE_TIMEOUT_S
            while deal.get("provisioningState") != "resolved" and time.perf_counter() < deadline:
                await asyncio.sleep(_RESOLVE_POLL_S)
                deal = (await sa_deals_client.get_deal(deal_id)).data
                if deal.get("provisioningState") != seen[-1]:
                    seen.append(deal.get("provisioningState"))
                    logger.info(
                        "provisioningState = {} after {:.1f} min",
                        seen[-1],
                        (time.perf_counter() - won_at) / 60,
                    )
            waited = round((time.perf_counter() - won_at) / 60, 1)
            logger.info("provisioning states seen: {} — {} min", " → ".join(map(str, seen)), waited)
            tenant_id = deal.get("wonTenantId")
            s.check(
                f"provisioningState (after {waited} min)", "resolved", deal.get("provisioningState")
            )
            s.check("wonTenantId", "<stamped>", tenant_id, ok=bool(tenant_id))
            s.check("goLiveAt", "<stamped>", deal.get("goLiveAt"), ok=bool(deal.get("goLiveAt")))
            # No BE money field here: a UI test checks the amounts the UI shows (step 7, 9).

        async with async_step(
            "[7/11] The portal pipeline shows the deal Won and the tenant under My Clients, "
            "its ARR at signing = the Actual ACV entered, in the deal's currency",
            soft=gaps,
        ) as s:
            stage, _ = await _portal_card()
            s.check("Pipeline Snapshot stage", "WON", stage or "<card absent>")
            await clients.open()
            await clients.wait_ready()
            found = await clients.wait_client(tenant_id)
            s.check("My Clients row", tenant_id, tenant_id if found else "<absent>", ok=found)
            if found:
                row = await clients.client_cells(tenant_id)
                logger.info("My Clients row: {}", row)
                s.check("client STATUS", "ACTIVE", row.get("STATUS"))
                # UI against UI: the SA typed Actual ACV at Mark as Won (step 5); the wizard
                # Summary named the deal's currency (step 1). Amounts are whole units of the
                # plan's currency, never converted (PRD_CHANGES_vi.md D2).
                arr = row.get("ARR AT SIGNING", "")
                acv = int(d["actual_acv_usd"])
                s.check(
                    "ARR AT SIGNING amount (= Actual ACV entered)",
                    f"{acv:,.2f}",
                    arr,
                    ok=_amount(arr) == acv,
                )
                symbol = await _currency_symbol(portal, currency)
                s.check(
                    f"ARR AT SIGNING currency (= Summary's {currency or '<not shown>'})",
                    f"{currency} / {symbol}",
                    arr,
                    ok=bool(currency) and (currency in arr or bool(symbol) and symbol in arr),
                )

        async with async_step(
            "[8/11] The dashboard counts the new client (Active clients +1)", soft=gaps
        ) as s:
            await shell.open("dashboard")
            await shell.wait_ready("dashboard")
            tenants_after = int((await dash.kpi_value(_ACTIVE_CLIENTS)) or 0)
            s.check(_ACTIVE_CLIENTS, tenants_before + 1, tenants_after)

        async with async_step(
            "[9/11] A client payment (BE test tool) → the portal Commissions lists the "
            "commission ACCRUED, with its amount"
        ) as s:
            invoice = f"qa-e2e-inv-{token}"
            code = await _pay(sa_commissions_client, settings, _payment(tenant_id, invoice))
            s.check("test-payment-event (API)", 200, code)
            accrued = await _wait_invoice(sa_commissions_client, deal_id, invoice)
            assert len(accrued) == 1, f"no single commission row for invoice {invoice}: {accrued}"
            commission_id, net = accrued[0]["_id"], accrued[0].get("netAmountCents")
            logger.info(
                "commission {} ({}) accrued, net {}",
                commission_id,
                comm.commission_code(commission_id),
                net,
            )
            s.check("portal status", "ACCRUED", await _portal_commission_status())
            amount = await comm.row_of_cell(commission_id, CommissionsLocators.AMOUNT_COLUMN)
            s.check("portal amount (whole units)", net, amount, ok=_amount(amount) == net)

        async with async_step(
            "[10/11] SA approves it in the Partners / Commission drawer → Approved"
        ) as s:
            await sa_commissions_client.set_approval_config(
                commission_id, required_approvers=1, approvers=[sa_user]
            )
            await _setup_newest(sa_commissions_client, commission_id)
            await ledger.open()
            s.check("ledger first row STATUS", "Accrued", await ledger.row_cell("STATUS"))
            await ledger.open_row(0)
            await ledger.approve()
            s.check("drawer Status", "Approved", await ledger.wait_drawer_status("Approved"))
            s.check(
                "status (API)",
                "approved",
                (await _status(sa_commissions_client, commission_id)).get("status"),
            )

        async with async_step(
            "[11/11] SA marks it paid with a payment reference → Paid; the portal shows it PAID"
        ) as s:
            ref = f"QA-E2E-{uuid.uuid4().hex[:8]}"
            await ledger.mark_paid(ref)
            s.check("drawer Status", "Paid", await ledger.wait_drawer_status("Paid"))
            s.check("drawer Payment Ref", ref, await ledger.drawer_field("Payment Ref"))
            s.check("portal status", "PAID", await _portal_commission_status())

        logger.info(
            "KEPT on staging (referral): deal {} ({}) → tenant {}; commission {}",
            deal_id,
            company,
            tenant_id,
            commission_id,
        )
        assert not gaps, "Gaps on the Referral journey (UI):\n  - " + "\n  - ".join(gaps)
    finally:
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
