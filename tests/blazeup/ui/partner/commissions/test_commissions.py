"""Partner Portal — Commissions page (UI, Layer-B content).

Per-page CONTENT tests for the Commissions page (/commissions). Navigation + shell
readiness come from PartnerShellPage; page-specific widgets via CommissionsPage.

    PARTNER_UI_COMMISSIONS_002 — open Commissions: the earned/pending/paid summary
                                 totals + ledger tabs are visible (empty-safe).
    PARTNER_UI_COMMISSIONS_013 — each summary card equals its field in
                                 GET …/commissions/summary.
    PARTNER_UI_COMMISSIONS_014 — each status tab's count equals …/commissions/stats, and
                                 the tab lists only commissions of that status.
    PARTNER_UI_COMMISSIONS_015 — the Dispute dialog: right amount, reason required and
                                 capped, Cancel changes nothing. Never submitted.
    PARTNER_UI_COMMISSIONS_016 — Group By Status / Type keeps every commission, in blocks.
    PARTNER_UI_COMMISSIONS_017 — the Referral partner disputes its own (freshly accrued)
                                 commission → Disputed, no ⋮ menu any more.
"""

import contextlib
import re
import uuid
from datetime import datetime

import pytest
from loguru import logger

from locators.blazeup.partner.commissions_locators import CommissionsLocators
from pages.blazeup.partner.commissions_page import CommissionsPage
from pages.blazeup.partner.deals_page import DealsPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from tests.blazeup.api.partner.test_sa_commission_accrual import _accrue, _status
from utils.log_helper import async_step


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_002(make_partner_page):
    """PARTNER_UI_COMMISSIONS_002: Commissions page shows earned/pending/paid totals + ledger tabs.

    Opens the Commissions page via the shell, then asserts the 4 summary stat cards
    (Pending Payout / Paid YTD / Total Earned / Clawback Risk) each render with a $
    amount, and all ledger status tabs are present. Read-only: works with an empty
    ledger (amounts may be $0) — it verifies the page RENDERS its structure.
    """
    shell = make_partner_page(PartnerShellPage)
    comm = make_partner_page(CommissionsPage)

    async with async_step("Setup: open the Commissions page and let it settle"):
        await shell.open("commissions")
        await shell.wait_ready("commissions")  # marker "Commissions" in <main>
        await comm.wait_list_settled()

    async with async_step("[1/2] The 4 summary totals render, each with a $ amount") as s:
        for label in CommissionsPage.SUMMARY_CARDS:
            if not await comm.summary_card(label).is_visible():
                s.check(f"card '{label}'", "<visible, $ amount>", "<not visible>", ok=False)
                continue
            amount = await comm.summary_amount(label)
            s.check(f"card '{label}'", "<visible, $ amount>", amount, ok=amount.startswith("$"))

    async with async_step("[2/2] All ledger status tabs are visible") as s:
        await s.check_all_visible("ledger tabs", CommissionsPage.TABS, comm.tab)

    logger.info("RESULT: Commissions shows earned/pending/paid totals + all ledger tabs")


def _card_matches(shown: float | None, field_value) -> bool:
    """A card matches its API field shown as whole units OR as cents / 100.

    The "*Cents" summary fields hold whole units on staging (BUG-UI-030 family) and the card
    prints them as-is; accepting both keeps this TC about WHICH value each card shows, and
    still right once the BE stores real cents and the page divides by 100.
    """
    if shown is None or field_value is None:
        return False
    return any(abs(shown - v) < 0.005 for v in (float(field_value), field_value / 100))


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_013(make_partner_page):
    """PARTNER_UI_COMMISSIONS_013: each summary card shows its field of GET …/commissions/summary."""
    comm = make_partner_page(CommissionsPage)

    async with async_step("Setup: open Commissions and read the summary it loads"):
        api = await comm.open_with_api()
        summary = (api.get("summary") or {}).get("data")
        assert summary is not None, f"precondition: no …/commissions/summary response — {api}"
        logger.info("summary API: {}", summary)

    async with async_step("[1/1] Earned YTD / Pending / Paid YTD / Clawback = the API fields") as s:
        for label, field in CommissionsLocators.SUMMARY_API_FIELDS.items():
            shown = await comm.summary_number(label)
            s.check(
                f"{label} ({field})",
                summary.get(field),
                shown,
                ok=_card_matches(shown, summary.get(field)),
            )

    logger.info("RESULT: the 4 summary cards match …/commissions/summary")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_014(make_partner_page):
    """PARTNER_UI_COMMISSIONS_014: tab counts equal …/stats; each tab lists only its status.

    Every tab is opened, including the empty ones (an empty tab must list nothing). Soft-
    collect: one run names every tab that disagrees.
    """
    comm = make_partner_page(CommissionsPage)
    gaps: list[str] = []

    async with async_step("Setup: open Commissions and read the stats it loads"):
        api = await comm.open_with_api()
        stats = (api.get("stats") or {}).get("data")
        assert stats is not None, f"precondition: no …/commissions/stats response — {api}"
        by_status = stats.get("byStatus") or {}
        logger.info("stats API: {}", stats)

    def expected(tab: str) -> int | None:
        key = CommissionsLocators.TAB_STATS_KEYS[tab]
        return stats.get("total") if key == "total" else by_status.get(key)

    async with async_step("[1/2] Every tab's (N) equals …/commissions/stats", soft=gaps) as s:
        for tab in CommissionsLocators.TAB_STATS_KEYS:
            s.check(f"{tab} (N)", expected(tab), await comm.tab_count(tab))

    async with async_step(
        "[2/2] Each tab lists exactly its commissions, all of that status", soft=gaps
    ) as s:
        for tab in CommissionsLocators.TAB_STATS_KEYS:
            await comm.open_tab(tab)
            want = expected(tab) or 0
            # The table keeps the PREVIOUS tab's rows until the new list paints (measured
            # 2026-11-27: ~0.6 s after the click Disputed still showed the Paid row; after
            # 2.5 s every tab was right) — wait for this tab's rows before reading them.
            await comm.wait_tab_rows(None if tab == "All" else tab, want)
            statuses = await comm.row_statuses()
            listed = await comm.pager_total() if want else len(statuses)
            s.check(f"{tab}: commissions listed", want, listed)
            if tab != "All":
                wrong = [st for st in statuses if not st.upper().startswith(tab.upper())]
                s.check(
                    f"{tab}: STATUS of each row", tab.upper(), wrong or "<all match>", ok=not wrong
                )

    assert not gaps, "Commission tab gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: commission tabs match …/stats and filter by status")


def _amount(text: str) -> float | None:
    m = re.search(r"([\d,]+(?:\.\d+)?)", text or "")
    return float(m.group(1).replace(",", "")) if m else None


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_015(make_partner_page):
    """PARTNER_UI_COMMISSIONS_015: the Dispute dialog is right, guarded, and Cancel changes nothing.

    NEVER submits: the shared partner has one real commission, and a dispute would move it out
    of ACCRUED for every other test. Every write request is recorded to prove nothing is sent.
    Steps 3–4 soft-collect.
    """
    comm = make_partner_page(CommissionsPage)
    gaps: list[str] = []

    async with async_step("Setup: open Commissions; the first commission's status and amount"):
        api = await comm.open_with_api()
        stats = (api.get("stats") or {}).get("data") or {}
        if not stats.get("total"):
            pytest.skip("BLOCKED: the partner has no commission to open a dispute on")
        disputed = await comm.tab_count("Disputed")
        # The row whose ⋮ the steps open — the FIRST row carrying a menu, not row 0: Disputed
        # and Paid rows have no ⋮, and on 2026-11-26 row 0 was a Disputed $34 while the only
        # ⋮ sat on an Accrued $48 row, so the amount was compared with the wrong commission.
        row = None
        for i in range(await comm.data_row_count()):
            if await comm.row_has_actions(i):
                row = i
                break
        if row is None:
            # 2026-11-04: the partner's only commission was already Disputed (not by this TC —
            # it never submits), and a disputed row has no ⋮ menu. Nothing left to dispute.
            pytest.skip(
                f"BLOCKED: no commission row can be disputed (Disputed ({disputed})) — needs "
                "an ACCRUED commission on the shared partner"
            )
        code = await comm.row_cell("COMMISSION", row)
        status = await comm.row_cell(CommissionsLocators.STATUS_COLUMN, row)
        amount = await comm.row_cell(CommissionsLocators.AMOUNT_COLUMN, row)
        writes = comm.watch_writes()
        logger.info(
            "Commission {} (row {}): {} · {} · Disputed ({})", code, row, status, amount, disputed
        )

    async with async_step("[1/5] The row's ⋮ menu offers Dispute") as s:
        items = await comm.row_action_items()
        s.check(
            "menu items", "<has Dispute>", items, ok=CommissionsLocators.ACTION_DISPUTE in items
        )

    async with async_step(
        "[2/5] Dispute opens 'Raise a Dispute' for that amount, reason empty"
    ) as s:
        await comm.open_dispute()
        shown = await comm.dispute_amount()
        s.check("amount", amount, shown, ok=_amount(shown) == _amount(amount))
        s.check("reason counter", 0, await comm.dispute_counter())
        s.check("Submit Dispute enabled", False, await comm.dispute_submit_enabled())

    async with async_step(
        "[3/5] A blank (spaces-only) reason does not enable Submit", soft=gaps
    ) as s:
        await comm.fill_dispute_reason("     ")
        s.check("Submit Dispute enabled", False, await comm.dispute_submit_enabled())

    async with async_step("[4/5] The reason is capped at 2000 characters", soft=gaps) as s:
        await comm.fill_dispute_reason("Q" * (CommissionsLocators.DISPUTE_REASON_MAX + 1))
        s.check(
            "reason length",
            CommissionsLocators.DISPUTE_REASON_MAX,
            len(await comm.dispute_reason_value()),
        )
        s.check(
            "reason counter", CommissionsLocators.DISPUTE_REASON_MAX, await comm.dispute_counter()
        )

    async with async_step("[5/5] Cancel → nothing sent, the commission is unchanged") as s:
        await comm.cancel_dispute()
        s.check("dialog open", False, await comm.dispute_open())
        s.check("write requests", "<none>", writes or "<none>", ok=not writes)
        s.check("status", status, await comm.row_cell(CommissionsLocators.STATUS_COLUMN, row))
        s.check("Disputed (N)", disputed, await comm.tab_count("Disputed"))

    assert not gaps, "Dispute dialog gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the Dispute dialog is guarded and Cancel changed nothing")


def _contiguous(values: list[str]) -> bool:
    """True when equal values sit next to each other (what Group By does — no headers)."""
    seen: list[str] = []
    for v in values:
        if not seen or seen[-1] != v:
            if v in seen:
                return False
            seen.append(v)
    return True


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_016(make_partner_page):
    """PARTNER_UI_COMMISSIONS_016: Group By Status / Type keeps every commission, equal values together.

    Steps soft-collect.
    """
    comm = make_partner_page(CommissionsPage)
    gaps: list[str] = []

    async with async_step("Setup: open Commissions and read the stats it loads"):
        api = await comm.open_with_api()
        total = ((api.get("stats") or {}).get("data") or {}).get("total")
        if not total:
            pytest.skip("BLOCKED: the partner has no commission to group")

    for n, (option, column) in enumerate(
        (("Status", CommissionsLocators.STATUS_COLUMN), ("Type", CommissionsLocators.TYPE_COLUMN)),
        start=1,
    ):
        async with async_step(f"[{n}/3] Group By {option}", soft=gaps) as s:
            await comm.group_by(option)
            s.check(
                "URL ?group=", CommissionsLocators.GROUP_BY_OPTIONS[option], comm.url_param("group")
            )
            values = await comm.column_values(column)
            s.check("commissions listed", min(total, 20), len(values))
            s.check(
                f"{column} forms blocks",
                "<grouped>",
                values,
                ok=bool(values) and _contiguous(values),
            )

    async with async_step("[3/3] Group By None → back to the plain list", soft=gaps) as s:
        await comm.group_by("None")
        s.check("URL ?group=", None, comm.url_param("group"))
        s.check(
            "commissions listed",
            min(total, 20),
            len(await comm.column_values(CommissionsLocators.STATUS_COLUMN)),
        )

    assert not gaps, "Group By gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Group By keeps every commission")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_017(
    make_referral_partner_page, settings, won_referral_deal, sa_commissions_client
):
    """PARTNER_UI_COMMISSIONS_017: the partner disputes its own commission → Disputed.

    The submitting twin of _015 (which never submits): the commission is accrued for THIS run
    through the BE's test tool on the Referral partner's won deal, so the dispute changes no
    shared row. The Referral partner's portal login drives the UI; the SA API only creates the
    commission and reads it back.
    """
    comm = make_referral_partner_page(CommissionsPage)
    gaps: list[str] = []

    async with async_step("Setup: one ACCRUED commission of the Referral partner (API)"):
        row = await _accrue(sa_commissions_client, settings, won_referral_deal, "uidispute")
        cid, net = row["_id"], row.get("netAmountCents")
        logger.info(
            "SETUP: commission {} ({}) accrued, net {}", cid, comm.commission_code(cid), net
        )

    async with async_step(
        "[1/4] Commissions lists it: ACCRUED, its amount, a ⋮ menu", soft=gaps
    ) as s:
        await comm.open_with_api()
        await comm.wait_list_settled()
        found = await comm.reveal_row(cid)
        s.check(
            f"row {comm.commission_code(cid)}",
            "<listed>",
            "<listed>" if found else "<absent>",
            ok=found,
        )
        assert found, "the commission is not in the ledger"  # steps 2-4 act on its row
        s.check("status", "ACCRUED", await comm.row_of_cell(cid, CommissionsLocators.STATUS_COLUMN))
        amount = await comm.row_of_cell(cid, CommissionsLocators.AMOUNT_COLUMN)
        s.check("amount (whole units)", net, amount, ok=_amount(amount) == net)
        s.check("⋮ menu", True, await comm.row_of_has_actions(cid))

    async with async_step("[2/4] ⋮ → Dispute opens 'Raise a Dispute', Submit locked") as s:
        items = await comm.row_of_action_items(cid)
        s.check(
            "menu items", "<has Dispute>", items, ok=CommissionsLocators.ACTION_DISPUTE in items
        )
        await comm.open_dispute()
        shown = await comm.dispute_amount()
        s.check("amount", net, shown, ok=_amount(shown) == net)
        s.check("Submit Dispute enabled (empty reason)", False, await comm.dispute_submit_enabled())

    async with async_step("[3/4] A reason, then Submit Dispute → the commission is DISPUTED") as s:
        reason = f"QA-AUTO UI dispute {uuid.uuid4().hex[:6]}"
        await comm.fill_dispute_reason(reason)
        s.check("Submit Dispute enabled", True, await comm.dispute_submit_enabled())
        await comm.submit_dispute()
        after = await _status(sa_commissions_client, cid)
        s.check("status (API)", "disputed", after.get("status"))
        s.check("disputeReason (API)", reason, after.get("disputeReason"))

    async with async_step(
        "[4/4] After a reload the row reads DISPUTED and offers no ⋮ menu", soft=gaps
    ) as s:
        await comm.open_with_api()
        await comm.wait_list_settled()
        await comm.reveal_row(cid)
        s.check(
            "status", "DISPUTED", await comm.row_of_cell(cid, CommissionsLocators.STATUS_COLUMN)
        )
        s.check("⋮ menu", False, await comm.row_of_has_actions(cid))

    assert not gaps, "Portal dispute gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the partner disputed commission {}", cid)


def _money(text: str) -> tuple[float | None, str]:
    """'$1,200 USD' → (1200.0, 'USD'); (None, '') when the cell holds no amount."""
    m = re.search(r"([\d,]+(?:\.\d+)?)\s*([A-Z]{3})?", text or "")
    return (float(m.group(1).replace(",", "")), m.group(2) or "") if m else (None, "")


def _date(text: str):
    with contextlib.suppress(ValueError):
        return datetime.strptime(text, CommissionsLocators.DATE_FORMAT).date()
    return None


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_003(make_referral_partner_page):
    """PARTNER_UI_COMMISSIONS_003: a paid commission carries its whole trace, deal close to payment.

    The ledger opens no detail view (probed 2026-11-16): the trace IS the row — applied deal,
    base × rate = amount, the payout date, who approved it and the clawback expiry. Read on
    the fixed Referral partner, whose ledger holds paid rows; read-only. Displayed values are
    checked against each other, never against BE fields. Steps 1–5 soft-collect.
    """
    comm = make_referral_partner_page(CommissionsPage)
    deals = make_referral_partner_page(DealsPage)
    empty = CommissionsLocators.EMPTY_CELL
    gaps: list[str] = []

    async with async_step("Setup: the Referral partner's Commissions → Paid tab"):
        await comm.open_with_api()
        await comm.open_tab("Paid")
        if not await comm.wait_first_row_status("PAID"):
            pytest.skip("BLOCKED: the Referral partner has no PAID commission to trace")
        row = await comm.row_cells(0)
        code = row.get("APPLIED DEAL", "")
        logger.info("SETUP: paid commission {} on deal {}", row.get("COMMISSION"), code)

    async with async_step(
        "[1/6] The paid row fills every trace column, status PAID", soft=gaps
    ) as s:
        missing = [
            c for c in CommissionsLocators.LEDGER_COLUMNS if row.get(c, empty) in ("", empty)
        ]
        s.check("empty trace columns", "<none>", missing or "<none>", ok=not missing)
        s.check("STATUS", "PAID", row.get("STATUS"))

    async with async_step("[2/6] AMOUNT = BASE × RATE, in one currency", soft=gaps) as s:
        amount, cur_a = _money(row.get("AMOUNT", ""))
        base, cur_b = _money(row.get("BASE", ""))
        rate = float(row.get("RATE", "0").rstrip("%") or 0) / 100
        want = round((base or 0) * rate, 2)
        s.check(
            "AMOUNT",
            f"{want} (= {base} × {rate:.0%})",
            amount,
            ok=amount is not None and abs(amount - want) < 0.01,
        )
        s.check("currency (AMOUNT / BASE)", cur_b, cur_a)

    async with async_step("[3/6] The clawback window ends after the payout date", soft=gaps) as s:
        paid_on = _date(row.get("PAYOUT DATE", ""))
        expiry = _date(row.get("CLAWBACK EXPIRY", ""))
        s.check(
            "CLAWBACK EXPIRY",
            f"> PAYOUT DATE ({row.get('PAYOUT DATE')})",
            row.get("CLAWBACK EXPIRY"),
            ok=bool(paid_on and expiry and expiry > paid_on),
        )

    async with async_step("[4/6] A paid commission offers no action", soft=gaps) as s:
        s.check("⋮ on the paid row", False, await comm.row_has_actions(0))

    async with async_step(
        "[5/6] An accrued (unpaid) row has no payout date and no approver yet", soft=gaps
    ) as s:
        await comm.open_tab("Accrued")
        if await comm.wait_first_row_status("ACCRUED"):
            accrued = await comm.row_cells(0)
            s.check("PAYOUT DATE (accrued)", empty, accrued.get("PAYOUT DATE"))
            s.check("APPROVED BY (accrued)", empty, accrued.get("APPROVED BY"))
        else:
            logger.info("no accrued commission to contrast with — step not applicable")

    async with async_step("[6/6] The applied deal is listed as WON on the Deals page") as s:
        await deals.goto("/deals?status=won")
        await deals.wait_list_settled()
        found = await deals.reveal_deal(code)
        s.check(f"deal {code}", "<listed under Won>", "<listed>" if found else "<absent>", ok=found)
        if found:
            s.check(f"deal {code} STATUS", "WON", (await deals.status_of_code(code)).upper())

    assert not gaps, "Commission trace gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: paid commission {} traced to won deal {}", row.get("COMMISSION"), code)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_010(make_referral_partner_page):
    """PARTNER_UI_COMMISSIONS_010: a clawed-back commission shows as CLAWBACK, closed and out of Paid.

    What the partner sees once a clawback is applied. Automation cannot cause the plan's
    trigger (a client churning early), and the SA-side clawback itself is covered by
    PARTNER_UI_SA_PARTNER_MODULE_030 — this TC reads the clawback rows the Referral partner
    already has (read-only). Steps 2–4 soft-collect.
    """
    comm = make_referral_partner_page(CommissionsPage)
    empty = CommissionsLocators.EMPTY_CELL
    gaps: list[str] = []

    async with async_step("Setup: the Referral partner's Commissions → Clawback tab"):
        await comm.open_with_api()
        expected = await comm.tab_count("Clawback")
        if not expected:
            pytest.skip("BLOCKED: the Referral partner has no CLAWBACK commission")
        await comm.open_tab("Clawback")
        assert await comm.wait_first_row_status("CLAWBACK"), "the Clawback tab did not load"

    async with async_step("[1/4] Clawback (N) lists N rows, every one CLAWBACK") as s:
        codes = await comm.all_codes()
        s.check("rows listed", expected, len(codes))
        await comm.open_tab("Clawback")  # back to page 1
        await comm.wait_first_row_status("CLAWBACK")
        statuses = await comm.row_statuses()
        wrong = sorted({x for x in statuses if x.upper() != "CLAWBACK"})
        s.check("STATUS of every row (page 1)", "CLAWBACK", wrong or "CLAWBACK", ok=not wrong)

    async with async_step(
        "[2/4] Each row still shows what was clawed back: amount, base, rate, payout, approver",
        soft=gaps,
    ) as s:
        for i in range(await comm.data_row_count()):
            row = await comm.row_cells(i)
            missing = [
                c
                for c in ("AMOUNT", "BASE", "RATE", "PAYOUT DATE", "APPROVED BY")
                if row.get(c, empty) in ("", empty)
            ]
            s.check(
                f"{row.get('COMMISSION')} empty columns",
                "<none>",
                missing or "<none>",
                ok=not missing,
            )

    async with async_step(
        "[3/4] A clawed-back commission offers no action (no Dispute)", soft=gaps
    ) as s:
        with_actions = [
            i for i in range(await comm.data_row_count()) if await comm.row_has_actions(i)
        ]
        s.check("rows with ⋮", "<none>", with_actions or "<none>", ok=not with_actions)

    async with async_step(
        "[4/4] No clawed-back commission is still listed as Paid", soft=gaps
    ) as s:
        await comm.open_tab("Paid")
        await comm.wait_first_row_status("PAID")
        paid = set(await comm.all_codes())
        both = sorted(set(codes) & paid)
        s.check("codes in both Clawback and Paid", "<none>", both or "<none>", ok=not both)

    assert not gaps, "Clawback display gaps:\n  - " + "\n  - ".join(gaps)
    logger.info(
        "RESULT: {} clawed-back commission(s) shown as CLAWBACK, closed, not Paid", len(codes)
    )
