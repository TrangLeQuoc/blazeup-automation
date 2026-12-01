"""E2E — the Reseller partner journey, driven through the UI (partner portal + SA dashboard).

    PARTNER_UI_E2E_RESELLER_001 — the Channel partner in PARTNER_CHANNEL_EMAIL (its wizard
        fixes the deal type to Reseller): registered in the portal wizard → approved in the SA
        drawer → marked won in the SA drawer (tenant provisioned) → the portal shows it Won,
        under My Clients and on the dashboard → commission.

KEPT AS IT WAS (2026-11-06): dev is reworking the Reseller workflow (reseller registration
answers 403 capability_required since ~2026-11-04), so this journey is rebuilt once that lands
— until then it is renamed only (was PARTNER_UI_E2E_DEAL_LIFECYCLE_001, TC 12060701). The
Referral journey moved to test_referral_ui.py (E2E_REFERRAL_002) with its own flow.

Two browsers in one test: the partner portal (the account + its TOTP) and the SA dashboard
(the SA UI user). The SA drawer offers Approve / Mark as Won only to the deal's assigned
approver, so the setup assigns BOTH roles of this one deal to the SA UI user through the
API — the deal is registered by the partner, so that user is a legitimate approver.

No partner-portal API login here: the portal refresh token is single-use and the TOTP code
is one per 30 s window, so a second partner session would sign the browser out. API reads
go through the SA token instead.

Deletes NOTHING on success (deal + tenant stay for a person to check); a run that stops
before Won rejects (registered) or loses (approved) the deal in teardown. Marked ``e2e``:
runs only on request (``--execute 12061101`` / ``--marker e2e``). API twin: 2061901.
"""

import asyncio
import contextlib
import re
import time

import pytest
from loguru import logger

from locators.blazeup.partner.dashboard_locators import DashboardLocators
from pages.blazeup.admin.deal_approval_queue_page import DealApprovalQueuePage
from pages.blazeup.partner.clients_page import ClientsPage
from pages.blazeup.partner.dashboard_page import DashboardPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from pages.blazeup.partner.register_deal_wizard import RegisterDealWizard
from pytest_support.approval import BlockedApprover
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

_PROVISION_TIMEOUT_S = 90
_ACTIVE_CLIENTS = DashboardLocators.ACTIVE_CLIENTS
_AMOUNT_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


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
async def test_partner_ui_e2e_reseller_001(
    settings,
    sa_user_id,
    make_partner_page,
    partner_authenticated_page,
    make_page,
    sa_deals_client,
    sa_deals_approver_client,
):
    """PARTNER_UI_E2E_RESELLER_001: Reseller — one deal from the portal wizard to a won tenant.

    Runs on the Channel partner (PARTNER_CHANNEL_EMAIL), whose wizard fixes the deal type to
    Reseller. Hard steps (1, 3, 5) build on each other; the read-backs soft-collect. The
    commission leg reports BLOCKED: no payment can be triggered from outside the BE.
    """
    await _ui_journey(
        journey_account(settings, "channel"),
        settings,
        sa_user_id,
        make_partner_page,
        partner_authenticated_page,
        make_page,
        sa_deals_client,
        sa_deals_approver_client,
    )


async def _ui_journey(
    account: JourneyAccount,
    settings,
    sa_user_id,
    make_partner_page,
    partner_authenticated_page,
    make_page,
    sa_deals_client,
    sa_deals_approver_client,
) -> None:
    """The deal lifecycle on *account*'s portal session — see the module docstring."""
    sa_user = sa_user_id
    if not sa_user or isinstance(sa_deals_approver_client, BlockedApprover):
        pytest.skip("BLOCKED: the SA UI user id / QA approver is unavailable")

    d = e2e_deal()
    token = run_token()
    company = prospect_company(token)
    email = admin_email(settings, token)
    gaps: list[str] = []
    deal_id = tenant_id = None

    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)
    clients = make_partner_page(ClientsPage)
    dash = make_partner_page(DashboardPage)
    queue = make_page(DealApprovalQueuePage)
    portal = partner_authenticated_page

    async def _portal_card() -> tuple[str, str]:
        """(stage, deal-type tag) of the deal on the dashboard's Pipeline Snapshot.

        The snapshot shows each stage's most recently active deals; the Deals list is not
        sorted by recency, so a fresh deal is not reliably on its page 1 (2026-10-26).
        """
        await shell.open("dashboard")
        await shell.wait_ready("dashboard")
        return await dash.snapshot_card(company)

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

        async with async_step("[1/8] Partner registers the deal in the portal wizard") as s:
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
            logger.info(
                "Registered {} — estimatedAcvCents={} {} (convertedAcvCents={})",
                deal_id,
                created.get("estimatedAcvCents"),
                created.get("currency"),
                created.get("convertedAcvCents"),
            )

        async with async_step(
            "[2/8] The portal pipeline shows the deal as Pending, with its deal type",
            soft=gaps,
        ) as s:
            stage, tag = await _portal_card()
            s.check("Pipeline Snapshot stage", "PENDING", stage or "<card absent>")
            s.check(
                f"deal-type tag ({account.label} partner)",
                account.rule.deal_type_label.upper(),
                tag or "<card absent>",
            )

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

        async with async_step("[3/8] SA approves the deal in the Partners / Deals drawer") as s:
            await queue.open()
            await queue.wait_ready()
            await queue.wait_deal_list_settled()
            s.check("row status before", "REGISTERED", await queue.row_status(company))
            await queue.open_deal(company)
            await queue.approve_deal(company, f"QA-AUTO E2E approve ({token})")
            s.check(
                "row status after", "APPROVED", await queue.wait_row_status(company, "APPROVED")
            )

        async with async_step("[4/8] The portal pipeline shows the deal Approved", soft=gaps) as s:
            stage, _ = await _portal_card()
            s.check("Pipeline Snapshot stage", "APPROVED", stage or "<card absent>")

        async with async_step("[5/8] SA fills the tenant admin and marks the deal Won") as s:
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
            "[6/8] The tenant is provisioned (SA API: wonTenantId, resolved)", soft=gaps
        ) as s:
            deadline = time.perf_counter() + _PROVISION_TIMEOUT_S
            deal = (await sa_deals_client.get_deal(deal_id)).data
            while deal.get("provisioningState") != "resolved" and time.perf_counter() < deadline:
                await asyncio.sleep(5)
                deal = (await sa_deals_client.get_deal(deal_id)).data
            tenant_id = deal.get("wonTenantId")
            s.check("status", "won", deal.get("status"))
            s.check("wonTenantId", "<stamped>", tenant_id, ok=bool(tenant_id))
            s.check("provisioningState", "resolved", deal.get("provisioningState"))
            # No BE money field here: a UI test checks the amounts the UI shows (step 7).
        if not tenant_id:
            pytest.fail("no tenant was provisioned — the rest of the journey has nothing to check")

        async with async_step(
            "[7/8] The portal pipeline shows the deal Won and the tenant under My Clients, "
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
            "[8/8] The dashboard counts the new client (Active clients +1)", soft=gaps
        ) as s:
            await shell.open("dashboard")
            await shell.wait_ready("dashboard")
            tenants_after = int((await dash.kpi_value(_ACTIVE_CLIENTS)) or 0)
            s.check(_ACTIVE_CLIENTS, tenants_before + 1, tenants_after)
            logger.info("Tier panel now: {}", await dash.tier_panel_text())

        logger.info(
            "KEPT on staging ({}): deal {} ({}) → tenant {}",
            account.label,
            deal_id,
            company,
            tenant_id,
        )
        logger.warning(
            "BLOCKED (not run): payment → commission → paid — no payment trigger is open to "
            "automation (POST /v1/sa/admin/test-payment-event answers 403, backend-only)"
        )
        assert not gaps, "Gaps on the deal lifecycle (UI):\n  - " + "\n  - ".join(gaps)
        pytest.skip(
            "BLOCKED: commission leg — no payment trigger open to automation "
            "(test-payment-event 403); every earlier step passed"
        )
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
