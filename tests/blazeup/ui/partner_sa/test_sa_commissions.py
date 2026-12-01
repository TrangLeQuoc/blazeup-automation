"""SA Partner Module — commission ledger actions (UI, stgsa Partners / Commission).

    PARTNER_UI_SA_PARTNER_MODULE_029 — the SA approves an ACCRUED commission in its drawer,
        then marks it paid with a payment reference → Paid; the ledger and the drawer show the
        commission's amount and name the approver.
    PARTNER_UI_SA_PARTNER_MODULE_030 — the SA claws back a PAID commission (reason required,
        blank amount = the whole net) → Clawback; no action is left.
    PARTNER_UI_SA_PARTNER_MODULE_031 — the SA rejects an ACCRUED commission (reason required)
        → Disputed; no action is left.
    PARTNER_UI_SA_PARTNER_MODULE_009 — Rate Table: the matrix shows the API rates; a cell edits
        in place (✕ discards, an out-of-range value is refused, Save stores it with previousRate);
        the rate is restored.

Each TC accrues its OWN commission through the BE's test tool on the fixed Referral partner's
won deal (``won_referral_deal``), so no shared row is touched. The ledger has no commission-id
column and lists the newest commission first (``sort=createdAt:desc``), so the TC proves
through the API that the first row is its own before acting, and reads the outcome back by id.

Approve and reject are offered only to an approver on the commission's chain, so setup pins a
1-approver chain to the SA user these UI tests log in as (``sa_user_id``) — a commission has no
human creator, so this is not a self-approval. Money fields are whole units of the row currency
(ADR 029): a 1,200 USD payment at 12 % is $144.
"""

import re
import uuid

import pytest
from loguru import logger

from locators.blazeup.admin.sa_commissions_locators import SaCommissionsLocators as L
from pages.blazeup.admin.sa_commissions_page import SaCommissionsPage
from tests.blazeup.api.partner.test_sa_commission_accrual import (  # noqa: F401 — fixture
    _accrue,
    _approve,
    _status,
    commissions_approver_client,
)
from utils.log_helper import async_step

_RAW_ID = re.compile(r"^[0-9a-f]{24}$")


def _money(text: str) -> float | None:
    m = re.search(r"([\d,]+(?:\.\d+)?)", text or "")
    return float(m.group(1).replace(",", "")) if m else None


async def _setup_newest(commissions, commission_id: str) -> None:
    """The ledger shows the newest commission first — assert it is this TC's own."""
    newest = (await commissions.raw_list_commissions(sort="createdAt:desc", limit=1)).json()
    rows = newest.get("data") or []
    assert rows and rows[0].get("_id") == commission_id, (
        f"the newest commission is {rows[0].get('_id') if rows else None}, not {commission_id} "
        "— another commission was created meanwhile; the ledger's first row is not this TC's"
    )


async def _check_amounts(s, ledger: SaCommissionsPage, row: dict) -> None:
    """GROSS / NET PAYOUT of the first row and the drawer's Overview equal the row (whole units)."""
    gross, net = row.get("grossAmountCents"), row.get("netAmountCents")
    for header, want in (("GROSS", gross), ("NET PAYOUT", net)):
        shown = await ledger.row_cell(header)
        s.check(f"ledger {header} (whole units)", want, shown, ok=_money(shown) == want)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_029(
    make_page, settings, won_referral_deal, sa_commissions_client, sa_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_029: the SA approves a commission, then marks it paid.

    Steps 1 and 3 (amounts, approver name) soft-collect, so the flow still runs to Paid.
    """
    if not sa_user_id:
        pytest.skip("BLOCKED: the SA UI user's id could not be read")
    commissions = sa_commissions_client
    ledger = make_page(SaCommissionsPage)
    gaps: list[str] = []

    async with async_step("Setup: one ACCRUED commission, chain = the SA UI user (API)"):
        row = await _accrue(commissions, settings, won_referral_deal, "uiapprove")
        cid = row["_id"]
        await commissions.set_approval_config(cid, required_approvers=1, approvers=[sa_user_id])
        await _setup_newest(commissions, cid)
        logger.info("SETUP: commission {} accrued, net {}", cid, row.get("netAmountCents"))

    async with async_step(
        "[1/5] The ledger's first row is the commission: Accrued, its amounts", soft=gaps
    ) as s:
        await ledger.open()
        s.check("STATUS", "Accrued", await ledger.row_cell("STATUS"))
        await _check_amounts(s, ledger, row)

    async with async_step("[2/5] Its drawer offers Reject and Approve Commission only") as s:
        await ledger.open_row(0)
        s.check("drawer Status", "Accrued", await ledger.drawer_status())
        actions = await ledger.drawer_actions()
        s.check(
            "actions",
            [L.REJECT_BUTTON, L.APPROVE_BUTTON],
            sorted(actions),
            ok=sorted(actions) == sorted([L.REJECT_BUTTON, L.APPROVE_BUTTON]),
        )

    async with async_step(
        "[3/5] Approve Commission → Approved, the approver named", soft=gaps
    ) as s:
        await ledger.approve()
        s.check("drawer Status", "Approved", await ledger.wait_drawer_status("Approved"))
        s.check("status (API)", "approved", (await _status(commissions, cid)).get("status"))
        approved_by = await ledger.drawer_field("Approved By")
        s.check(
            "Approved By",
            "<the approver's name>",
            approved_by,
            ok=bool(approved_by) and approved_by != "—" and not _RAW_ID.match(approved_by),
        )

    async with async_step("[4/5] Mark as Paid with a payment reference → Paid") as s:
        ref = f"QA-UI-{uuid.uuid4().hex[:8]}"
        await ledger.mark_paid(ref)
        s.check("drawer Status", "Paid", await ledger.wait_drawer_status("Paid"))
        after = await _status(commissions, cid)
        s.check("status (API)", "paid", after.get("status"))
        s.check("paymentRef (API)", ref, after.get("paymentRef"))
        s.check("drawer Payment Ref", ref, await ledger.drawer_field("Payment Ref"))

    async with async_step("[5/5] A paid commission offers Clawback only") as s:
        s.check("actions", [L.CLAWBACK_BUTTON], await ledger.drawer_actions())

    assert not gaps, "SA commission approve/pay gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: commission {} approved → paid in the SA UI", cid)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_030(
    make_page,
    settings,
    won_referral_deal,
    sa_commissions_client,
    commissions_approver_client,
    approver_user_id,
):
    """PARTNER_UI_SA_PARTNER_MODULE_030: the SA claws back a paid commission in its drawer.

    The commission is accrued, approved (QA approver) and marked paid through the API; the UI
    part is the clawback itself.
    """
    commissions = sa_commissions_client
    ledger = make_page(SaCommissionsPage)

    async with async_step("Setup: one PAID commission (API: accrue → approve → mark paid)"):
        row = await _accrue(commissions, settings, won_referral_deal, "uiclaw")
        cid, net = row["_id"], row.get("netAmountCents")
        code = await _approve(commissions, commissions_approver_client, approver_user_id, cid)
        assert code in (200, 201), f"approve answered {code}"
        await commissions.mark_commission_paid(
            cid, payment_ref=f"qa-ref-{uuid.uuid4().hex[:8]}", expected_status=(200, 201)
        )
        await _setup_newest(commissions, cid)
        logger.info("SETUP: commission {} paid, net {}", cid, net)

    async with async_step("[1/4] The first row is the commission, Paid, offering Clawback") as s:
        await ledger.open()
        s.check("STATUS", "Paid", await ledger.row_cell("STATUS"))
        await ledger.open_row(0)
        s.check("actions", [L.CLAWBACK_BUTTON], await ledger.drawer_actions())

    async with async_step("[2/4] Clawback opens 'Initiate Clawback', locked without a reason") as s:
        await ledger.open_modal(L.CLAWBACK_BUTTON, L.CLAWBACK_DIALOG)
        s.check(
            "Initiate Clawback enabled (empty reason)",
            False,
            await ledger.modal_submit_enabled(L.CLAWBACK_DIALOG, L.CLAWBACK_SUBMIT),
        )

    async with async_step(
        "[3/4] A reason, amount left blank → Clawback of the whole net amount"
    ) as s:
        reason = f"QA-AUTO UI clawback {uuid.uuid4().hex[:6]}"
        await ledger.submit_modal(L.CLAWBACK_DIALOG, reason, L.CLAWBACK_SUBMIT)
        s.check("drawer Status", "Clawback", await ledger.wait_drawer_status("Clawback"))
        after = await _status(commissions, cid)
        s.check("status (API)", "clawback", after.get("status"))
        s.check("clawbackAmountCents (API, whole units)", net, after.get("clawbackAmountCents"))
        s.check("clawbackReason (API)", reason, after.get("clawbackReason"))

    async with async_step("[4/4] A clawed-back commission offers no action") as s:
        s.check("actions", [], await ledger.drawer_actions())

    logger.info("RESULT: commission {} clawed back in the SA UI", cid)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_031(
    make_page, settings, won_referral_deal, sa_commissions_client, sa_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_031: the SA rejects a commission → Disputed."""
    if not sa_user_id:
        pytest.skip("BLOCKED: the SA UI user's id could not be read")
    commissions = sa_commissions_client
    ledger = make_page(SaCommissionsPage)

    async with async_step("Setup: one ACCRUED commission, chain = the SA UI user (API)"):
        row = await _accrue(commissions, settings, won_referral_deal, "uireject")
        cid = row["_id"]
        await commissions.set_approval_config(cid, required_approvers=1, approvers=[sa_user_id])
        await _setup_newest(commissions, cid)
        logger.info("SETUP: commission {} accrued", cid)

    async with async_step("[1/4] The first row is the commission, Accrued, offering Reject") as s:
        await ledger.open()
        s.check("STATUS", "Accrued", await ledger.row_cell("STATUS"))
        await ledger.open_row(0)
        actions = await ledger.drawer_actions()
        s.check("actions", "<has Reject>", actions, ok=L.REJECT_BUTTON in actions)

    async with async_step("[2/4] Reject opens 'Reject Commission', locked without a reason") as s:
        await ledger.open_modal(L.REJECT_BUTTON, L.REJECT_DIALOG)
        s.check(
            "Reject Commission enabled (empty reason)",
            False,
            await ledger.modal_submit_enabled(L.REJECT_DIALOG, L.REJECT_SUBMIT),
        )

    async with async_step("[3/4] A reason, then Reject Commission → Disputed") as s:
        reason = f"QA-AUTO UI reject {uuid.uuid4().hex[:6]}"
        await ledger.submit_modal(L.REJECT_DIALOG, reason, L.REJECT_SUBMIT)
        s.check("drawer Status", "Disputed", await ledger.wait_drawer_status("Disputed"))
        after = await _status(commissions, cid)
        s.check("status (API)", "disputed", after.get("status"))
        s.check("disputeReason (API)", reason, after.get("disputeReason"))
        s.check("drawer Dispute Reason", reason, await ledger.drawer_field("Dispute Reason"))

    async with async_step("[4/4] A disputed commission offers no action") as s:
        s.check("actions", [], await ledger.drawer_actions())

    logger.info("RESULT: commission {} rejected → disputed in the SA UI", cid)


# The cell edited by _009: a combination few deals use (Select is the rarest tier on staging,
# co-sell the rarest deal type), and it is restored in a finally, so a deal approved meanwhile
# would at worst stamp the edited rate for a few seconds.
_RATE_TIER, _RATE_DEAL = "select", "co_sell"


def _pct(rate) -> str:
    return f"{float(rate) * 100:.1f}%"


async def _rate_row(commissions, tier: str, deal_type: str) -> dict:
    rows = await commissions.list_rate_table()
    return next(
        (
            r
            for r in rows
            if r.get("tier") == tier
            and r.get("dealType") == deal_type
            and r.get("commissionType") == deal_type
        ),
        {},
    )


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_009(make_page, sa_commissions_client):
    """PARTNER_UI_SA_PARTNER_MODULE_009: the SA edits one commission rate in the Rate Table.

    Re-scoped 2026-11-06 from the PRD's versioned NN/EN/EE rate table (v1 has no lifecycle
    bands): the matrix shows the live rate of every tier × deal type, a cell edits in place,
    ✕ discards, an out-of-range value is refused, and Save stores the new rate with the old
    one kept as ``previousRate``. The original rate is restored through the API in a finally.
    Steps 1 and 3 soft-collect.
    """
    commissions = sa_commissions_client
    ledger = make_page(SaCommissionsPage)
    gaps: list[str] = []
    tier, deal = _RATE_TIER, _RATE_DEAL

    async with async_step(f"Setup: the live {tier} × {deal} rate (API)"):
        orig = await _rate_row(commissions, tier, deal)
        assert orig.get("rate") is not None, f"no {tier} × {deal} rate row"
        orig_rate = float(orig["rate"])
        new_rate = round(orig_rate + 0.01, 4)
        logger.info("SETUP: {} × {} = {} → will try {}", tier, deal, orig_rate, new_rate)

    try:
        async with async_step(
            "[1/4] The matrix shows every tier × deal type rate of the API", soft=gaps
        ) as s:
            await ledger.open()
            await ledger.open_rate_table()
            rows = await commissions.list_rate_table()
            wrong = []
            for r in rows:
                shown = await ledger.rate_shown(r["tier"], r["dealType"])
                if shown != _pct(r["rate"]):
                    wrong.append(f"{r['tier']}×{r['dealType']}: {shown} ≠ {_pct(r['rate'])}")
            s.check(
                f"{len(rows)} cells = API rate", "<all equal>", wrong or "<all equal>", ok=not wrong
            )

        async with async_step("[2/4] A cell edits in place; ✕ discards, nothing is saved") as s:
            await ledger.edit_rate(tier, deal)
            shown = await ledger.rate_editor_value(tier, deal)
            s.check(
                "editor value (percent)",
                f"{orig_rate * 100:.1f}",
                shown,
                ok=abs(float(shown or 0) - orig_rate * 100) < 0.05,
            )
            await ledger.set_rate(tier, deal, f"{new_rate * 100:.1f}", save=False)
            s.check("editor closed", False, await ledger.rate_editor_open(tier, deal))
            s.check(
                "rate (API) unchanged",
                orig_rate,
                (await _rate_row(commissions, tier, deal)).get("rate"),
            )

        async with async_step("[3/4] An out-of-range rate (150 %) is refused", soft=gaps) as s:
            await ledger.edit_rate(tier, deal)
            await ledger.set_rate(tier, deal, "150")
            after = (await _rate_row(commissions, tier, deal)).get("rate")
            s.check("rate (API) unchanged", orig_rate, after, ok=float(after) == orig_rate)
            if await ledger.rate_editor_open(tier, deal):
                await ledger.set_rate(tier, deal, f"{orig_rate * 100:.1f}", save=False)

        async with async_step(
            "[4/4] A valid rate → saved for that deal type; the old one kept as previousRate"
        ) as s:
            await ledger.edit_rate(tier, deal)
            sent = await ledger.set_rate(tier, deal, f"{new_rate * 100:.1f}")
            s.check("save request sent", "<POST rate-table>", sent, ok=sent is not None)
            sent = sent or {}
            s.check("request dealType", deal, sent.get("dealType"))
            s.check("request commissionType", deal, sent.get("commissionType"))
            saved = await _rate_row(commissions, tier, deal)
            s.check(
                "rate (API)",
                new_rate,
                saved.get("rate"),
                ok=abs(float(saved.get("rate") or 0) - new_rate) < 1e-6,
            )
            s.check(
                "previousRate.rate (API)", orig_rate, (saved.get("previousRate") or {}).get("rate")
            )
            s.check("cell", _pct(new_rate), await ledger.rate_shown(tier, deal))
    finally:
        await commissions.upsert_rate(
            tier=tier,
            deal_type=deal,
            commission_type=orig.get("commissionType") or deal,
            rate=orig_rate,
        )
        # A save with the wrong commissionType adds a stray (tier, dealType, commissionType)
        # row that cannot be deleted (2026-11-06) — level it to the live rate so the matrix
        # keeps showing the truth.
        for r in await commissions.list_rate_table():
            if (
                r.get("tier") == tier
                and r.get("dealType") == deal
                and r.get("commissionType") != deal
            ):
                await commissions.upsert_rate(
                    tier=tier, deal_type=deal, commission_type=r["commissionType"], rate=orig_rate
                )
        restored = (await _rate_row(commissions, tier, deal)).get("rate")
        logger.info("TEARDOWN: {} × {} restored to {} (now {})", tier, deal, orig_rate, restored)

    assert not gaps, "Rate Table gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: {} × {} edited {} → {} and restored", tier, deal, orig_rate, new_rate)
