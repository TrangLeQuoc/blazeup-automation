"""SA Partner Module — SA Deal Approval Queue (UI, stgsa SA Dashboard).

Per-page CONTENT tests for the SA-side Deal Approval Queue (/partners/deals, PRD
§5.2). Runs on the SA Dashboard (stgsa) via the super-admin ``make_page`` fixtures.

    PARTNER_UI_SA_PARTNER_MODULE_007 — the SA deal approval queue renders its shell
                                       and its deal list loads (no backend error).
    PARTNER_UI_SA_PARTNER_MODULE_001 — the SA resolves a conflict FOR a partner, with
                                       reasoning → decision saved, competitor rejected.
    PARTNER_UI_SA_PARTNER_MODULE_002 — the SA resolves a conflict AGAINST a partner → the
                                       written reasoning + prospect confirmation show.
    PARTNER_UI_SA_PARTNER_MODULE_008 — the SA approves a co-sell deal (and assigns its
                                       rep) → approval starts the protection clock.

The conflict / approval TCs build their own records: throwaway partners (deleted at
teardown) whose deals are registered by the QA approver (ADMIN2), so the SA UI user has no
interest in them and may be assigned as their resolver / approver. The shared partner's
data is never touched.
"""

import contextlib
import re
from datetime import UTC, datetime, timedelta

import pytest
from loguru import logger

from pages.blazeup.admin.deal_approval_queue_page import DealApprovalQueuePage
from pytest_support.approval import BlockedApprover
from utils.data_factory import make_deal, make_prospect
from utils.log_helper import async_step


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_007(make_page):
    """PARTNER_UI_SA_PARTNER_MODULE_007: the SA deal approval queue loads its deals.

    Opens the SA Deal Approval Queue and confirms it renders its shell — the
    Deal Type + Conflict filter groups and the deals table header — then that the
    queue actually LOADS its deals (no backend error).

    History: this was `be_gap` until 2026-08-10. The deal-list fetch used to fail with
    "Server Error / Invalid id: 'pro-v1'" (BUG-UI-005), so no rows loaded even though
    partners had open deals — step [2] failed by design to surface it. BE fixed it; the
    marker was removed and the TC is back inside the merge gate.
    """
    queue = make_page(DealApprovalQueuePage)

    async with async_step("Setup: open the SA Deal Approval Queue (/partners/deals)"):
        await queue.open()
        await queue.wait_ready()

    async with async_step("[1/2] The queue shell renders — filters + deals table header") as s:
        # Deal Type / Conflict are Quick Filter groups in the Filter popover since 2026-11-03.
        popover = await queue.open_filter()
        await s.check_all_visible(
            "filter groups (Filter popover)",
            DealApprovalQueuePage.FILTERS,
            lambda name: queue.filter_group(popover, name),
        )
        await queue.page.mouse.click(5, 5)  # close it; Escape is swallowed
        await popover.wait_for(state="hidden", timeout=5_000)
        headers = await queue.column_headers()
        missing = [h for h in DealApprovalQueuePage.TABLE_HEADERS if h not in headers]
        s.check("table headers", DealApprovalQueuePage.TABLE_HEADERS, headers, ok=not missing)

    async with async_step("[2/2] The deal list loads without a server error") as s:
        await queue.wait_deal_list_settled()  # the fetch is async — wait, don't race it
        # A server error here means the SA deal-list API fails (backend defect, confirm with BE).
        err = await queue.server_error_text()
        s.check("server error banner", "<none>", err or "<none>", ok=not err)

    logger.info("RESULT: SA deal approval queue renders and loads its deals")


def _require_actors(sa_user_id, sa_deals_approver_client) -> None:
    if not sa_user_id:
        pytest.skip("BLOCKED: the SA UI user's id could not be read")
    if isinstance(sa_deals_approver_client, BlockedApprover):
        pytest.skip("BLOCKED: the QA approver (ADMIN2) is unavailable")


async def _conflict_pair(seeded_partner, sa_deals_client, approver, sa_user_id) -> dict:
    """Two partners register the same prospect; the second deal is flagged.

    Registered by the QA approver, then the SA UI user assigns ITSELF as the flagged deal's
    resolver — the registrant is refused ("You have an interest in this conflict").
    """
    first = await seeded_partner(approve=True)
    second = await seeded_partner(approve=True)
    plan_id = await sa_deals_client.pick_billing_plan_id()
    prospect = make_prospect()
    a = await approver.register_deal(make_deal(first.partner_id, plan_id, **prospect))
    b = await approver.register_deal(make_deal(second.partner_id, plan_id, **prospect))
    assert b.data.get("conflictStatus") == "flagged", (
        f"precondition: the 2nd registration must be flagged, got {b.data.get('conflictStatus')!r}"
    )
    r = await sa_deals_client.set_conflict_resolver(b.deal_id, sa_user_id)
    assert r.status_code < 300, f"assigning the SA UI user as resolver failed: {r.status_code}"
    return {
        "company": prospect["prospectName"],
        "a": a.deal_id,
        "b": b.deal_id,
        "a_partner": first.data.get("name"),
    }


async def _reject_leftovers(sa_deals_client, *deal_ids) -> None:
    """Best-effort: a still-registered deal of a throwaway partner is rejected."""
    for deal_id in deal_ids:
        with contextlib.suppress(Exception):
            if (await sa_deals_client.get_deal(deal_id)).data.get("status") == "registered":
                await sa_deals_client.reject_deal(
                    deal_id, review_notes="QA-AUTO cleanup", expected_status=None
                )


def _shown(text: str, needle: str) -> str:
    return "<shown>" if needle in text else "<absent>"


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_001(
    make_page, seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_001: resolving a conflict FOR a partner saves the decision.

    PRD §3 Scenario D / §5.2: the SA picks the partner the prospect works with and writes
    why. The decision is saved on the deal and the competing deal is force-rejected. The
    "parties notified" half is not observable here (throwaway partners have no inbox and
    staging sends no mail) — the saved decision is what the notice is built from.
    """
    _require_actors(sa_user_id, sa_deals_approver_client)
    queue = make_page(DealApprovalQueuePage)
    reasoning = "QA-AUTO: prospect confirmed by email that they work with this partner"

    async with async_step("Setup: two partners register the same prospect; SA UI user resolves"):
        pair = await _conflict_pair(
            seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
        )
        company = pair["company"]
    try:
        async with async_step(
            "[1/3] The flagged deal's drawer shows the conflict to its resolver"
        ) as s:
            await queue.open()
            await queue.wait_ready()
            await queue.wait_deal_list_settled()
            await queue.open_deal(company)
            text = await queue.wait_drawer_text(company, pair["a_partner"])
            s.check(
                "'You resolve this conflict'",
                "<shown>",
                _shown(text, "You resolve this conflict"),
                ok="You resolve this conflict" in text,
            )
            s.check(
                "competing deal's partner",
                pair["a_partner"],
                pair["a_partner"] if pair["a_partner"] in text else "<absent>",
                ok=pair["a_partner"] in text,
            )

        async with async_step("[2/3] Resolve FOR this partner with a written reasoning"):
            await queue.resolve_conflict(
                company, decision="Resolve for this partner", reasoning=reasoning
            )

        async with async_step(
            "[3/3] The decision is saved and the competing deal is rejected"
        ) as s:
            b = (await sa_deals_client.get_deal(pair["b"])).data
            res = b.get("conflictResolution") or {}
            s.check("conflictStatus", "resolved_for_partner", b.get("conflictStatus"))
            s.check("decision", "resolved_for_partner", res.get("decision"))
            s.check("reasoning", reasoning, res.get("reasoning"))
            s.check("resolvedBy", sa_user_id, res.get("resolvedBy"))
            a_status = (await sa_deals_client.get_deal(pair["a"])).data.get("status")
            s.check("competing deal status", "rejected", a_status)
    finally:
        await _reject_leftovers(sa_deals_client, pair["a"], pair["b"])


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_002(
    make_page, seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_002: a resolved conflict shows prospect confirmation + reasoning.

    Resolved AGAINST the flagged partner (the other branch from _001). The drawer must then
    show the decision with the SA's written reasoning and the prospect's confirmation — the
    evidence the decision rests on (PRD §3 Scenario D).
    """
    _require_actors(sa_user_id, sa_deals_approver_client)
    queue = make_page(DealApprovalQueuePage)
    # Must not contain "prospect confirm" or "against" — steps 2-3 look for those on the drawer.
    reasoning = "QA-AUTO: the other registration came first and holds the relationship"
    gaps: list[str] = []

    async with async_step("Setup: two partners register the same prospect; SA UI user resolves"):
        pair = await _conflict_pair(
            seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
        )
        company = pair["company"]
    try:
        async with async_step("[1/3] Resolve AGAINST this partner with a written reasoning") as s:
            await queue.open()
            await queue.wait_ready()
            await queue.wait_deal_list_settled()
            await queue.open_deal(company)
            await queue.resolve_conflict(
                company, decision="Resolve against this partner", reasoning=reasoning
            )
            b = (await sa_deals_client.get_deal(pair["b"])).data
            s.check("conflictStatus", "resolved_against_partner", b.get("conflictStatus"))

        async with async_step(
            "[2/3] The drawer shows the decision and the written reasoning", soft=gaps
        ) as s:
            await queue.page.reload()
            await queue.wait_ready()
            await queue.wait_deal_list_settled()
            await queue.open_deal(company)
            text = await queue.wait_drawer_text(company, reasoning)
            s.check("written reasoning", reasoning, _shown(text, reasoning), ok=reasoning in text)
            decided = bool(re.search(r"resolved against|against this partner", text, re.I))
            s.check(
                "decision", "<resolved against>", "<shown>" if decided else "<absent>", ok=decided
            )

        async with async_step("[3/3] The prospect confirmation is shown", soft=gaps) as s:
            confirmed = bool(re.search(r"prospect confirm", text, re.I))
            s.check(
                "prospect confirmation",
                "<shown>",
                "<shown>" if confirmed else "<absent>",
                ok=confirmed,
            )
    finally:
        await _reject_leftovers(sa_deals_client, pair["a"], pair["b"])
    assert not gaps, "Gaps on the resolved conflict:\n  - " + "\n  - ".join(gaps)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_008(
    make_page, seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_008: the SA approves a co-sell deal → protection starts.

    PRD §5.2: approving a co-sell deal starts the deal-protection clock. Assigning a BlazeUp
    rep on approval (PRD §5.2 / §6.2) is NOT checked: PO (Renil) stopped assigning a BlazeUp
    person to a co-sell deal for the revenue split; the co-sell type and flow remain
    (BUG-UI-029 closed 2026-11-05).
    """
    _require_actors(sa_user_id, sa_deals_approver_client)
    queue = make_page(DealApprovalQueuePage)
    gaps: list[str] = []

    async with async_step("Setup: a co-sell deal (QA approver registers; SA UI user approves)"):
        partner = await seeded_partner(approve=True)
        plan_id = await sa_deals_client.pick_billing_plan_id()
        prospect = make_prospect()
        deal = await sa_deals_approver_client.register_deal(
            make_deal(partner.partner_id, plan_id, dealType="co_sell", **prospect)
        )
        deal_id, company = deal.deal_id, prospect["prospectName"]
        r = await sa_deals_client.set_deal_approval_config(
            deal_id, required_approvers=1, approvers=[sa_user_id]
        )
        assert r.status_code < 300, f"assigning the SA UI user as approver failed: {r.status_code}"
    try:
        async with async_step(
            "[1/3] Before approval the co-sell deal's protection has not started", soft=gaps
        ) as s:
            await queue.open()
            await queue.wait_ready()
            await queue.wait_deal_list_settled()
            await queue.open_deal(company)
            text = await queue.drawer_text(company)
            cosell = bool(re.search(r"co-?sell", text, re.I))
            s.check("deal type", "Co-sell", "Co-sell" if cosell else "<other>", ok=cosell)
            s.check("protection", "Starts on approval", await queue.protection_text(company))

        async with async_step("[2/3] Approve Deal → the row reads APPROVED") as s:
            approved_at = datetime.now(UTC)
            await queue.approve_deal(company, "QA-AUTO approve co-sell")
            s.check("row status", "APPROVED", await queue.wait_row_status(company, "APPROVED"))

        async with async_step("[3/3] Approval started the protection clock", soft=gaps) as s:
            await queue.open_deal(company)
            shown = await queue.protection_text(company)
            m = re.search(r"(\d+)\s+days left\s+of\s+(\d+)", shown)
            s.check(
                "drawer protection",
                "<N> days left of <N> d",
                shown,
                ok=bool(m) and m.group(1) == m.group(2),
            )
            d = (await sa_deals_client.get_deal(deal_id)).data
            total = d.get("protectionTotalDays")
            expires = d.get("protectionExpiresAt")
            expected = approved_at + timedelta(days=int(total or 0))
            actual = (
                datetime.fromisoformat(str(expires).replace("Z", "+00:00")) if expires else None
            )
            s.check(
                f"protectionExpiresAt ≈ approval + {total} d",
                expected.date().isoformat(),
                actual.isoformat() if actual else "<unset>",
                ok=bool(actual and total and abs((actual - expected).total_seconds()) < 86_400),
            )
    finally:
        await _reject_leftovers(sa_deals_client, deal_id)
    assert not gaps, "Gaps on the co-sell approval:\n  - " + "\n  - ".join(gaps)
