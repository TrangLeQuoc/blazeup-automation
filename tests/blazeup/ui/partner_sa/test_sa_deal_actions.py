"""SA Partner Module — deal actions on the SA Deals page (UI, stgsa /partners/deals).

    PARTNER_UI_SA_PARTNER_MODULE_032 — ⋮ Extend protection: the dialog is locked until days +
        reasoning are given, refuses more than 180 days, and pushes the expiry out.
    PARTNER_UI_SA_PARTNER_MODULE_033 — Assign mark-won approver: the picker must not offer the
        deal's registrant; the SA picks itself → Mark as Lost / Mark as Won unlock.
    PARTNER_UI_SA_PARTNER_MODULE_034 — Mark as Lost (the assigned mark-won approver) → LOST;
        a lost deal offers no Mark as Won / Lost.
    PARTNER_UI_SA_PARTNER_MODULE_035 — Reject (the assigned approver, review note) → REJECTED;
        an SA user off the chain is offered neither Reject nor Approve.

Each TC builds its own deals on a throwaway partner (deleted at teardown). Every deal is
REGISTERED BY THE QA APPROVER (ADMIN2) through the API, so the SA UI user is never the
registrant: BE rules (probed 2026-11-06) — the registrant may neither approve, nor be or assign
the mark-won approver ("The deal registrant cannot be its mark-won approver" / "You registered
this deal; another SA user must assign its mark-won approver"). An approved deal is approved by
the SA UI user through the API after its chain is pinned to that user.
"""

import contextlib
import re
from datetime import datetime, timedelta

import pytest
from loguru import logger

from locators.blazeup.admin.deal_approval_queue_locators import DealApprovalQueueLocators as L
from pages.blazeup.admin.deal_approval_queue_page import DealApprovalQueuePage
from pytest_support.approval import BlockedApprover
from utils.data_factory import make_deal, make_prospect
from utils.log_helper import async_step


def _require(sa_user_id, sa_deals_approver_client) -> None:
    if not sa_user_id:
        pytest.skip("BLOCKED: the SA UI user's id could not be read")
    if isinstance(sa_deals_approver_client, BlockedApprover):
        pytest.skip("BLOCKED: the QA approver (ADMIN2) is unavailable")


async def _registered(seeded_partner, sa_deals_client, admin2, approvers: list[str]) -> tuple:
    """A deal REGISTERED by ADMIN2 whose approval chain is *approvers* → (id, company)."""
    partner = await seeded_partner(approve=True)
    plan = await sa_deals_client.pick_billing_plan_id()
    prospect = make_prospect()
    deal_id = (await admin2.register_deal(make_deal(partner.partner_id, plan, **prospect))).deal_id
    r = await sa_deals_client.set_deal_approval_config(
        deal_id, required_approvers=1, approvers=approvers
    )
    assert r.status_code < 300, f"approval-config refused: {r.status_code} {r.text[:200]}"
    return deal_id, prospect["prospectName"], plan


async def _approved(seeded_partner, sa_deals_client, admin2, sa_user_id) -> tuple[str, str]:
    """A deal registered by ADMIN2 and APPROVED by the SA UI user (API) → (id, company)."""
    deal_id, company, plan = await _registered(
        seeded_partner, sa_deals_client, admin2, [sa_user_id]
    )
    # As the caller itself (raw): approve_deal() would pin ADMIN2, the registrant.
    r = await sa_deals_client.raw_approve_deal(deal_id, plan_id=plan)
    assert r.status_code < 300, f"approve refused: {r.status_code} {r.text[:200]}"
    status = (await sa_deals_client.get_deal(deal_id)).data.get("status")
    assert status == "approved", f"deal {deal_id} is {status!r}, not approved"
    return deal_id, company


async def _open(queue: DealApprovalQueuePage) -> None:
    await queue.open()
    await queue.wait_ready()
    await queue.wait_deal_list_settled()


def _iso(value) -> datetime | None:
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")) if value else None


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_032(
    make_page, seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_032: ⋮ Extend protection pushes the deal's expiry out.

    Positive + negative in one run: locked while empty, more than 180 days refused (nothing
    changes), then 30 days → expiry + 30 days. Step 2 soft-collects.
    """
    _require(sa_user_id, sa_deals_approver_client)
    queue = make_page(DealApprovalQueuePage)
    gaps: list[str] = []

    async with async_step("Setup: an APPROVED deal (protection running)"):
        deal_id, company = await _approved(
            seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
        )
        before = (await sa_deals_client.get_deal(deal_id)).data
        expires = _iso(before.get("protectionExpiresAt"))
        assert expires, f"approved deal {deal_id} has no protectionExpiresAt"
        logger.info("SETUP: deal {} expires {}", deal_id, expires)

    async with async_step("[1/3] ⋮ Extend protection opens its dialog, locked while empty") as s:
        await _open(queue)
        items = await queue.row_action(company, L.ACTION_EXTEND)
        s.check("⋮ items", f"<has {L.ACTION_EXTEND}>", items, ok=L.ACTION_EXTEND in items)
        await queue.modal(L.EXTEND_DIALOG).wait_for(state="visible", timeout=10_000)
        s.check(
            "Extend Protection enabled (empty)",
            False,
            await queue.modal_button(L.EXTEND_DIALOG, L.EXTEND_SUBMIT).is_enabled(),
        )

    async with async_step("[2/3] More than 180 days is refused; nothing changes", soft=gaps) as s:
        await queue.fill_extend(181, "QA-AUTO extend too long")
        submit = queue.modal_button(L.EXTEND_DIALOG, L.EXTEND_SUBMIT)
        enabled = await submit.is_enabled()
        s.check("Extend Protection enabled (181 days)", False, enabled)
        if enabled:  # the dialog let it through — the BE must still refuse it
            await queue.click_on(submit, L.EXTEND_SUBMIT)
            await queue.page.wait_for_timeout(2_000)
        after = _iso((await sa_deals_client.get_deal(deal_id)).data.get("protectionExpiresAt"))
        s.check("protectionExpiresAt (API) unchanged", expires, after, ok=after == expires)
        await queue.page.keyboard.press("Escape")
        await queue.page.wait_for_timeout(500)

    async with async_step("[3/3] 30 days with a reason → the expiry moves out by 30 days") as s:
        await _open(queue)
        await queue.row_action(company, L.ACTION_EXTEND)
        await queue.fill_extend(30, "QA-AUTO extend 30 days")
        await queue.click_on(queue.modal_button(L.EXTEND_DIALOG, L.EXTEND_SUBMIT), L.EXTEND_SUBMIT)
        await queue.modal(L.EXTEND_DIALOG).wait_for(state="hidden", timeout=15_000)
        after = _iso((await sa_deals_client.get_deal(deal_id)).data.get("protectionExpiresAt"))
        shift = (after - expires) if after else None
        s.check(
            "protectionExpiresAt (API) shift",
            "30 days",
            str(shift),
            ok=shift is not None and abs(shift - timedelta(days=30)) < timedelta(minutes=5),
        )

    assert not gaps, "Extend protection gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: deal {} protection extended by 30 days", deal_id)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_033(
    make_page, settings, seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_033: the SA assigns the mark-won approver from the drawer.

    The dialog says "The person who registered the deal cannot be picked", so the picker must
    not offer the registrant (ADMIN2). Step 2 soft-collects.
    """
    _require(sa_user_id, sa_deals_approver_client)
    queue = make_page(DealApprovalQueuePage)
    gaps: list[str] = []
    registrant = (settings.admin2_email or "").lower()

    async with async_step("Setup: an APPROVED deal registered by ADMIN2, no mark-won approver"):
        deal_id, company = await _approved(
            seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
        )
        assert not (await sa_deals_client.get_deal(deal_id)).data.get("markWonApproverId")

    async with async_step("[1/4] Needs a mark-won approver: Mark as Lost / Won are locked") as s:
        await _open(queue)
        await queue.open_deal(company)
        text = await queue.wait_drawer_text(company, L.MARK_WON_APPROVER_BUTTON)
        s.check(
            "drawer",
            f"<says {L.NEEDS_MARK_WON}>",
            L.NEEDS_MARK_WON in text,
            ok=L.NEEDS_MARK_WON in text,
        )
        s.check(
            "Mark as Lost enabled",
            False,
            await queue.drawer_button_enabled(company, L.MARK_LOST_BUTTON),
        )
        s.check(
            "Mark as Won enabled",
            False,
            await queue.drawer_button_enabled(company, L.MARK_WON_BUTTON),
        )

    async with async_step(
        "[2/4] Assign approver: the picker does not offer the deal's registrant", soft=gaps
    ) as s:
        options = await queue.mark_won_approver_options(company)
        offered = [o for o in options if registrant and registrant in o.lower()]
        s.check(
            "registrant (ADMIN2) offered",
            "<not offered>",
            offered or "<not offered>",
            ok=not offered,
        )

    async with async_step("[3/4] Pick the SA UI user, Assign → it is the mark-won approver") as s:
        await queue.pick_mark_won_approver(settings.test_email)
        assigned = (await sa_deals_client.get_deal(deal_id)).data.get("markWonApproverId")
        s.check("markWonApproverId (API)", sa_user_id, assigned)

    async with async_step("[4/4] Mark as Lost / Mark as Won are unlocked for it") as s:
        s.check(
            "Mark as Lost enabled",
            True,
            await queue.drawer_button_enabled(company, L.MARK_LOST_BUTTON),
        )
        s.check(
            "Mark as Won enabled",
            True,
            await queue.drawer_button_enabled(company, L.MARK_WON_BUTTON),
        )

    assert not gaps, "Mark-won approver gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: deal {} mark-won approver = the SA UI user", deal_id)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_034(
    make_page, seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_034: the mark-won approver marks a deal lost.

    Mark as Lost acts at once — no confirmation, no reason (probed 2026-11-06).
    """
    _require(sa_user_id, sa_deals_approver_client)
    queue = make_page(DealApprovalQueuePage)

    async with async_step("Setup: an APPROVED deal; mark-won approver = the SA UI user (API)"):
        deal_id, company = await _approved(
            seeded_partner, sa_deals_client, sa_deals_approver_client, sa_user_id
        )
        r = await sa_deals_client.set_mark_won_approver(deal_id, sa_user_id)
        assert r.status_code < 300, f"assigning the mark-won approver failed: {r.status_code}"

    async with async_step("[1/3] The drawer offers Mark as Lost, enabled") as s:
        await _open(queue)
        await queue.open_deal(company)
        await queue.wait_drawer_text(company, L.MARK_LOST_BUTTON)
        s.check(
            "Mark as Lost enabled",
            True,
            await queue.drawer_button_enabled(company, L.MARK_LOST_BUTTON),
        )

    async with async_step("[2/3] Mark as Lost → the deal is LOST") as s:
        await queue.mark_lost(company)
        s.check("row status", "LOST", await queue.wait_row_status(company, "LOST"))
        s.check(
            "status (API)", "lost", (await sa_deals_client.get_deal(deal_id)).data.get("status")
        )

    async with async_step("[3/3] A lost deal offers neither Mark as Won nor Mark as Lost") as s:
        await queue.open_deal(company)
        await queue.page.wait_for_timeout(1_500)
        s.check(
            "Mark as Lost", None, await queue.drawer_button_enabled(company, L.MARK_LOST_BUTTON)
        )
        s.check("Mark as Won", None, await queue.drawer_button_enabled(company, L.MARK_WON_BUTTON))

    logger.info("RESULT: deal {} marked lost in the SA UI", deal_id)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_035(
    make_page,
    seeded_partner,
    sa_deals_client,
    sa_deals_approver_client,
    sa_user_id,
    second_approver_user_id,
):
    """PARTNER_UI_SA_PARTNER_MODULE_035: the assigned approver rejects a deal with a review note.

    Negative first: on a deal whose chain names another SA user, the SA UI user is offered
    neither Reject nor Approve Deal.
    """
    _require(sa_user_id, sa_deals_approver_client)
    if not second_approver_user_id:
        pytest.skip("BLOCKED: no second SA user (ADMIN3) to own the other deal's chain")
    queue = make_page(DealApprovalQueuePage)
    ids: list[str] = []

    async with async_step("Setup: two REGISTERED deals — chain = the SA UI user / another SA"):
        mine, mine_co, _ = await _registered(
            seeded_partner, sa_deals_client, sa_deals_approver_client, [sa_user_id]
        )
        other, other_co, _ = await _registered(
            seeded_partner, sa_deals_client, sa_deals_approver_client, [second_approver_user_id]
        )
        ids += [mine, other]
    try:
        async with async_step("[1/3] Off the chain: no Reject, no Approve Deal") as s:
            await _open(queue)
            await queue.open_deal(other_co)
            await queue.page.wait_for_timeout(1_500)
            s.check("Reject", None, await queue.drawer_button_enabled(other_co, L.REJECT_BUTTON))
            s.check(
                "Approve Deal", None, await queue.drawer_button_enabled(other_co, L.APPROVE_BUTTON)
            )
            await queue.close_drawer(other_co)

        async with async_step(
            "[2/3] The approver writes a review note and rejects → REJECTED"
        ) as s:
            note = "QA-AUTO UI reject"
            await queue.open_deal(mine_co)
            await queue.wait_drawer_text(mine_co, L.APPROVE_BUTTON)
            await queue.reject_deal(mine_co, note)
            s.check("row status", "REJECTED", await queue.wait_row_status(mine_co, "REJECTED"))
            d = (await sa_deals_client.get_deal(mine)).data
            s.check("status (API)", "rejected", d.get("status"))
            noted = note in str(d.get("reviewNotes") or d)
            s.check("review note stored (API)", note, "<stored>" if noted else "<absent>", ok=noted)

        async with async_step("[3/3] A rejected deal offers neither Reject nor Approve Deal") as s:
            await queue.open_deal(mine_co)
            await queue.page.wait_for_timeout(1_500)
            s.check("Reject", None, await queue.drawer_button_enabled(mine_co, L.REJECT_BUTTON))
            s.check(
                "Approve Deal", None, await queue.drawer_button_enabled(mine_co, L.APPROVE_BUTTON)
            )
    finally:
        for deal_id in ids:  # the off-chain deal stays registered otherwise
            with contextlib.suppress(Exception):
                if (await sa_deals_client.get_deal(deal_id)).data.get("status") == "registered":
                    await sa_deals_approver_client.reject_deal(
                        deal_id, review_notes="QA-AUTO cleanup", expected_status=None
                    )

    logger.info("RESULT: deal {} rejected in the SA UI", mine)
