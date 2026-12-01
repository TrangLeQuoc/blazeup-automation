"""Partner Portal — My Pipeline (Deals) page (UI, Layer-B content).

Per-page CONTENT tests for the Deal Pipeline page (/deals). Navigation + shell
readiness come from PartnerShellPage; page-specific widgets are read via DealsPage.

    PARTNER_UI_MY_PIPELINE_014 — open my pipeline: all stage controls + their deal
                                 counts are visible (works with an empty pipeline).
    _024 — clicking a deal row opens the Deal Detail drawer.
    _025 — the Filter popover opens with the filter builder.
    _032 — deals table renders rows + the expected columns.
    _033 — a stage control filters the list to that status (count matches).
    _034 — the Deal Detail drawer shows the clicked deal's info sections.
    _035 — pagination: page 2 loads a different set of deals.
    _036 — each row's DEAL TYPE / ESTIMATED ACV / STATUS are well-formed.
    _037 — a zero-count stage shows the 'No deals found' empty state.
    _015 — the Deal Detail Activity Log shows registration + approval history.
    _026 — the Deal Type filter narrows the list to that type.
    _028 / _029 — add a shared note / upload a document from the Deal Detail drawer.
    _030 — the Deal Detail shows the assigned BlazeUp rep.
    _031 — 'Request extension' opens a protection-extension request.

_024/_025 + _032-_037 need a partner WITH deals; they run against the shared seeded
partner (102 deals live 2026-10-02). They became writeable only after the BE fixed
the deals-list endpoint (was 400 "Invalid id: 'pro-v1'" on legacy-slug plan refs,
which had blocked the whole deal-list/detail family — _024/_025 included).

_015 and _026-_031 read an APPROVED deal of the shared partner (4 live on 2026-10-21,
all with a running protection clock) and change nothing.
"""

import datetime
import re

import pytest
from loguru import logger

from locators.blazeup.partner.deals_locators import DealsLocators
from pages.blazeup.partner.dashboard_page import DashboardPage
from pages.blazeup.partner.deals_page import DealsPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from utils.log_helper import async_step
from utils.partner_rules import RuleNotSpecified, expected_deal_type
from utils.sorting import icu_sort_key

# Deal-type / status vocab for the typed-cell checks (_036). Case-insensitive.
_DEAL_TYPES = ("referral", "reseller", "co-sell", "cosell", "co sell")
_STATUSES = (
    "pending",
    "approved",
    "won",
    "lost",
    "expired",
    "in progress",
    "registered",
    "rejected",  # own stage tab since 2026-11-03 ("Rejected (7)")
)


async def _open_deals(make_partner_page):
    """Open the Deals page via the shell and wait for the list to settle."""
    shell = make_partner_page(PartnerShellPage)
    deals = make_partner_page(DealsPage)
    await shell.open("deals")
    await shell.wait_ready("deals")
    await deals.wait_list_settled()
    return deals


async def _open_approved_deal(deals: DealsPage) -> str:
    """Switch to the Approved stage and open the first deal's drawer; return its Deal ID."""
    await deals.click_stage("Approved")
    if not await deals.wait_stage_applied("Approved", await deals.stage_button_count("Approved")):
        pytest.skip("BLOCKED: the shared partner has no Approved deal to open")
    deal_id = await deals.row_cell(0, "DEAL ID")
    await deals.open_detail(0)
    return deal_id


async def _drawer_has(deals: DealsPage, pattern: re.Pattern[str], css: str = "") -> str | None:
    """Search every drawer tab for a control/text; return the tab it is on, or None.

    Only the tabs the drawer has: a Reseller deal has no "Earnings" tab (req 4.5 — earning
    info only for Referral / Co-sell), and the first Approved deal is a Reseller one since
    2026-11-26.
    """
    for tab in DealsLocators.DETAIL_TABS:
        if not await deals.detail_tab(tab).count():
            continue
        await deals.open_detail_tab(tab)
        drawer = deals.detail_drawer()
        hits = drawer.get_by_text(pattern).or_(drawer.get_by_role("button", name=pattern))
        if css:
            hits = hits.or_(drawer.locator(css))
        if await hits.count():
            return tab
    return None


# A reviewer/actor rendered as a raw Mongo ObjectId instead of a person's name.
_RAW_ID = re.compile(r"^[0-9a-f]{24}$")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_014(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_014: open My Pipeline — all deal stages and their counts are visible.

    Opens the Deals page via the shell, then asserts the pipeline shows every stage
    control (All/Pending/Approved/In Progress/Won/Lost/Expired) each with a numeric deal
    count, plus the pipeline summary and the Register CTA. Read-only: works with an empty
    pipeline (counts may be 0) — it verifies the stages RENDER, not any specific data.

    The stages are rendered as BUTTONS labelled "<Stage> <count>" (the FE moved off
    role=tab and added "In Progress" — verified live 2026-10-08), so they are read through
    ``stage_button``/``stage_button_count``, not the old role=tab locator.
    """
    shell = make_partner_page(PartnerShellPage)
    deals = make_partner_page(DealsPage)

    async with async_step("Setup: open the Deals page (My Pipeline) and let it settle"):
        await shell.open("deals")
        await shell.wait_ready("deals")  # marker "Deal Pipeline" in <main>; fast-fail on panel
        await deals.wait_list_settled()  # deals-list fetch done + spinner gone (stable page)

    async with async_step("[1/3] Every pipeline stage control is visible") as s:
        await s.check_all_visible("stage controls", DealsPage.STAGES, deals.stage_button)

    async with async_step("[2/3] Every stage control shows a numeric deal count") as s:
        counts: dict[str, int | None] = {}
        for stage in DealsPage.STAGES:
            counts[stage] = await deals.stage_button_count(stage)
        bad = [st for st, c in counts.items() if c is None or c < 0]
        s.check("stage counts", "<numeric, >= 0>", counts, ok=not bad)

    async with async_step("[3/3] Pipeline summary + Register CTA are visible") as s:
        # The "N deals in your pipeline" line became a KPI-card strip on 2026-10-21.
        await s.check_all_visible(
            "summary KPI cards", DealsLocators.SUMMARY_CARDS, deals.summary_card
        )
        await s.check_visible("'Register a deal' CTA", deals.register_button())

    logger.info("RESULT: My Pipeline shows all 6 stages with counts {}", counts)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_032(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_032: My Pipeline deals table renders rows + the expected columns.

    On a partner that HAS deals, the table shows the documented columns and at least
    one data row, and the first row carries a Deal ID and a STATUS. Proves the
    deals-list renders (the regression that _024/_025 were blocked on).
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("[1/3] The deals table shows the expected column headers") as s:
        headers = [h.upper() for h in await deals.column_headers()]
        # The ACV column is headed "ESTIMATED ANNUAL" since the 2026-10-21 redesign.
        wanted = ("DEAL ID", "DOMAIN", "DEAL TYPE", "ESTIMATED ANNUAL", "STATUS")
        missing = [c for c in wanted if c not in headers]
        s.check(
            "table headers",
            list(wanted),
            f"missing: {missing}" if missing else headers,
            ok=not missing,
        )

    async with async_step("[2/3] At least one deal row is rendered") as s:
        # The shared partner has deals; 0 rows means the list failed to render.
        n = await deals.data_row_count()
        s.check("rows on page 1", ">= 1", n, ok=n > 0)

    async with async_step("[3/3] The first row carries a Deal ID and a STATUS value") as s:
        deal_id = await deals.row_cell(0, "DEAL ID")
        status = await deals.row_status(0)
        s.check("row 0 DEAL ID", "<non-empty>", deal_id, ok=bool(deal_id.strip()))
        s.check("row 0 STATUS", "<non-empty>", status, ok=bool(status.strip()))


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_033(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_033: a stage control filters the list to that status.

    Picks a non-'All' stage whose count is between 1 and one page (<=20), clicks it,
    and asserts the rendered rows match: row count equals the stage count and every
    row's STATUS is that stage.
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("[1/3] Pick a non-empty stage that fits on one page (1..20 deals)") as s:
        target, target_count = None, None
        for stage in DealsLocators.STAGE_BUTTONS[1:]:
            c = await deals.stage_button_count(stage)
            if c is not None and 1 <= c <= 20:
                target, target_count = stage, c
                break
        s.check(
            "stage with 1..20 deals",
            "<found>",
            f"{target} ({target_count})" if target else "<none>",
            ok=bool(target),
        )
        assert target, "a stage with 1..20 deals is needed"  # steps 2-3 click it

    async with async_step("[2/3] Click the stage and the list shows exactly its deals") as s:
        await deals.click_stage(target)
        # Count AND statuses: a count match alone may still be the previous (All) view.
        applied = await deals.wait_stage_applied(target, target_count)
        s.check(
            f"rows after clicking '{target}'",
            f"{target_count} '{target}' rows",
            f"{target_count} '{target}' rows"
            if applied
            else f"not switched ({await deals.data_row_count()} rows)",
            ok=applied,
        )
        n = target_count

    async with async_step("[3/3] Every rendered row has that stage's STATUS") as s:
        statuses = [(await deals.row_status(i)).lower() for i in range(n)]
        wrong = [f"row {i}: {st!r}" for i, st in enumerate(statuses) if target.lower() not in st]
        s.check(f"STATUS of {n} row(s)", target, wrong or target, ok=not wrong)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_024(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_024: clicking a deal row opens the Deal Detail drawer.

    Was BLOCKED by the deals-list 400 defect (no rows rendered). Now: click the first
    row → the 'Deal Detail' drawer opens in place (no route change).
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("Setup: there is at least one deal row to open"):
        assert await deals.data_row_count() > 0, "no deal rows to open"

    async with async_step("[1/2] Click the first deal row → the Deal Detail drawer opens") as s:
        url_before = deals.page.url
        await deals.open_detail(0)
        await s.check_visible("'Deal Detail' drawer", deals.detail_heading())

    async with async_step("[2/2] The drawer opens in place (URL stays on /deals)") as s:
        s.check("URL", url_before, deals.page.url)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_025(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_025: the Filter popover opens with the filter builder.

    Was BLOCKED together with _024. The portal has no free-text search box; filtering
    is a radix popover 'builder' (a field combobox defaulting to Deal Type + an
    'Add Filter' control). This verifies that entry point opens and is interactive.

    '+ Add Filter' must follow the fields still free: with one free field or more a click
    appends a row; with none it is disabled. BUG-UI-017 was an ENABLED button that did
    nothing. Since 2026-11-03 the only field is Deal Type and the opening row already uses
    it, so the disabled branch is the one exercised.
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("[1/3] Click Filter → the filter popover opens") as s:
        popover = await deals.open_filter()
        await s.check_visible("Filter popover", popover)

    async with async_step(
        "[2/3] The popover exposes the filter builder ('Add Filter' control)"
    ) as s:
        n = await popover.get_by_text(DealsLocators.FILTER_ADD_BUTTON, exact=False).count()
        s.check(f"'{DealsLocators.FILTER_ADD_BUTTON}' controls in popover", ">= 1", n, ok=n >= 1)

    async with async_step(
        "[3/3] '+ Add Filter' follows the free fields — adds a row, or is disabled when none"
    ) as s:
        rows = await deals.filter_row_count(popover)
        fields = await deals.filter_field_options(popover)
        free = len(fields) - rows
        s.check("filter fields / rows in use", "<read>", f"{fields} / {rows}", ok=bool(fields))
        if free > 0:
            await deals.click_add_filter(popover)
            s.check(
                "filter rows after '+ Add Filter'", rows + 1, await deals.filter_row_count(popover)
            )
        else:
            disabled = await deals.add_filter_button(popover).is_disabled()
            s.check(
                "'+ Add Filter' with no free field",
                "disabled",
                "disabled" if disabled else "enabled",
            )


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_034(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_034: the Deal Detail drawer shows the clicked deal's info.

    Opens the first deal's detail and asserts the drawer carries its info sections
    (DEAL INFO + COMPANY INFO) and the row's company/domain text appears inside it —
    i.e. the drawer reflects the deal that was clicked, not a blank shell.
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("Setup: capture the first row's DOMAIN/company, then open its detail"):
        assert await deals.data_row_count() > 0, "no deal rows to open"
        row_domain = await deals.row_cell(0, "DOMAIN")
        await deals.open_detail(0)

    async with async_step("[1/2] The drawer shows the DEAL INFO and COMPANY INFO sections") as s:
        await s.check_all_visible(
            "drawer sections", DealsLocators.DETAIL_SECTIONS, deals.detail_section
        )

    async with async_step(
        "[2/2] The drawer reflects the clicked deal (its company/domain text appears)"
    ) as s:
        # The DOMAIN cell holds company + contact; assert a meaningful token from it
        # shows in the drawer.
        token = next((t for t in re.split(r"\s{2,}|\t|\n", row_domain) if len(t.strip()) >= 3), "")
        s.check("company token from row DOMAIN", "<derived>", token or row_domain, ok=bool(token))
        assert token, "a company token is needed to search the drawer"  # used below
        hits = await deals.detail_drawer().get_by_text(token.strip(), exact=False).count()
        s.check(f"{token.strip()!r} in drawer", ">= 1 match", hits, ok=hits >= 1)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_037(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_037: a zero-count stage shows the 'No deals found' empty state.

    Picks a stage whose tab count is 0 (e.g. Lost/Expired), clicks it, and asserts the
    table renders no rows and the empty-state message appears.
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("[1/3] Find a stage with a zero deal count") as s:
        empty_stage = None
        for stage in DealsLocators.STAGE_BUTTONS[1:]:
            if (await deals.stage_button_count(stage)) == 0:
                empty_stage = stage
                break
        s.check("zero-count stage", "<found>", empty_stage or "<none>", ok=bool(empty_stage))
        assert empty_stage, "a zero-count stage is needed"  # steps 2-3 click it

    async with async_step("[2/3] Switching to it shows the 'No deals found' empty state") as s:
        await deals.click_stage(empty_stage)
        shown = await deals.wait_empty_state()
        s.check(
            f"'{empty_stage}' empty state",
            "'No deals found' visible",
            "'No deals found' visible" if shown else "<not shown>",
            ok=shown,
        )

    async with async_step("[3/3] No deal data rows are listed under the empty stage") as s:
        s.check(f"rows under '{empty_stage}'", 0, await deals.data_row_count())


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_035(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_035: pagination — page 2 loads a different set of deals.

    Requires more than one page of deals (All count > one page). Captures page 1's
    first Deal ID, jumps to page 2, and asserts rows still render and the first Deal ID
    changed (a new page actually loaded).
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("Setup: ensure there is more than one page of deals"):
        total = await deals.stage_button_count("All")
        if await deals.page_input().count() == 0 or (total is not None and total <= 20):
            pytest.skip(f"BLOCKED: only {total} deals — pagination not exercised (needs > 1 page)")
        page1_id = await deals.row_cell(0, "DEAL ID")
        logger.info("SETUP: total={} page1 first id={!r}", total, page1_id)

    async with async_step("[1/2] Jump to page 2 → a new page of deals loads") as s:
        await deals.go_to_page(2)
        changed = await deals.wait_first_deal_changed(page1_id)
        s.check(
            "first DEAL ID",
            f"!= page 1 ({page1_id})",
            "<changed>" if changed else page1_id,
            ok=changed,
        )
        n = await deals.data_row_count()
        s.check("rows on page 2", ">= 1", n, ok=n > 0)

    async with async_step("[2/2] Page 2's first deal differs from page 1") as s:
        page2_id = await deals.row_cell(0, "DEAL ID")
        s.check("page 2 first DEAL ID", f"!= {page1_id}", page2_id, ok=page2_id != page1_id)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_036(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_036: each deal row's DEAL TYPE / ESTIMATED ACV / STATUS are well-formed.

    Reads the first few rows and checks the typed columns: DEAL TYPE is a known deal
    type, ESTIMATED ACV carries a currency amount, and STATUS is a known pipeline
    status. All rows are checked (failures collected) so one bad row never hides others.
    """
    deals = await _open_deals(make_partner_page)
    gaps: list[str] = []

    async with async_step("Setup: there are rows to inspect"):
        n = min(await deals.data_row_count(), 5)
        assert n > 0, "no deal rows to inspect"

    for i in range(n):
        async with async_step(
            f"[{i + 1}/{n}] Row {i}: DEAL TYPE / ESTIMATED ACV / STATUS are valid", soft=gaps
        ) as s:
            dtype = (await deals.row_cell(i, "DEAL TYPE")).lower()
            acv = await deals.row_cell(i, "ESTIMATED ANNUAL")
            status = (await deals.row_status(i)).lower()
            s.check(
                "DEAL TYPE", "<known deal type>", dtype, ok=any(t in dtype for t in _DEAL_TYPES)
            )
            s.check("ESTIMATED ACV", "<has an amount>", acv, ok=bool(re.search(r"\d", acv)))
            s.check("STATUS", "<known status>", status, ok=any(x in status for x in _STATUSES))

    assert not gaps, "Malformed deal rows:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: {} rows have well-formed type/ACV/status", n)


# An Activity Log entry, probed 2026-11-03: "<Action> by <actor>" over a date line
# ("Oct 29, 2026"). An SA actor carries a "BlazeUp" badge glued to the name in inner_text.
_ENTRY = re.compile(r"^(?P<action>[A-Z][\w ]*?) by (?P<actor>.+?)(?:BlazeUp)?$")
_DATE_LINE = re.compile(r"^[A-Z][a-z]{2} \d{1,2}, \d{4}$")


def _timeline(text: str) -> list[tuple[str, str, str]]:
    """Activity Log entries as (action, actor, date), read from the drawer text."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines[:-1]):
        m = _ENTRY.match(line)
        if m and _DATE_LINE.match(lines[i + 1]):
            out.append((m["action"], m["actor"].strip(), lines[i + 1]))
    return out


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_015(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_015: the Deal Detail timeline shows registration + approval history.

    Opens an APPROVED deal and reads its Activity Log tab. The deal was registered by the
    partner and reviewed by SA, so the timeline must carry both events, each with a
    readable actor and a date. Read-only.

    Each entry reads "<Action> by <actor>" over its date (layout probed 2026-11-03).
    """
    deals = await _open_deals(make_partner_page)
    gaps: list[str] = []

    async with async_step("Setup: open the first Approved deal's detail drawer"):
        deal_id = await _open_approved_deal(deals)
        logger.info("SETUP: opened {}", deal_id)

    async with async_step("[1/3] Open the Activity Log tab → the timeline renders") as s:
        await deals.open_detail_tab("Activity Log")
        entries = _timeline(await deals.detail_text())
        s.check(
            "timeline entries",
            ">= 2 (registered + reviewed)",
            [f"{a} by {who}" for a, who, _ in entries],
            ok=len(entries) >= 2,
        )
        assert entries, "the timeline must have entries to inspect"  # steps 2-3 read them

    async with async_step(
        "[2/3] The registration entry names the partner and a date", soft=gaps
    ) as s:
        reg = next((e for e in entries if "regist" in e[0].lower()), None)
        s.check("registration entry", "<present>", reg[0] if reg else "<absent>", ok=bool(reg))
        if reg:
            _, actor, when = reg
            s.check(
                "registered by",
                "<partner name>",
                actor,
                ok=bool(actor) and not _RAW_ID.match(actor),
            )
            s.check("registered on", "<a date>", when, ok=bool(re.search(r"\d{4}", when)))

    async with async_step(
        "[3/3] The approval entry names the reviewer (a person, not an id) and a date", soft=gaps
    ) as s:
        rev = next((e for e in entries if re.search(r"review|approv", e[0], re.I)), None)
        s.check("approval entry", "<present>", rev[0] if rev else "<absent>", ok=bool(rev))
        if rev:
            _, actor, when = rev
            s.check(
                "reviewed by",
                "<reviewer's name>",
                actor,
                ok=bool(actor) and not _RAW_ID.match(actor),
            )
            s.check("reviewed on", "<a date>", when, ok=bool(re.search(r"\d{4}", when)))

    assert not gaps, "Deal timeline gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the Activity Log shows the registration and approval history")


async def _first_non_referral(deals: DealsPage, total: int | None) -> tuple[int, str] | None:
    """(page, deal type) of the first non-Referral row, scanning EVERY page; None if none.

    Page 1 alone is not enough: the list is sorted by last update, and on 2026-10-27 the
    shared partner's first 20 rows were all Referral while its Reseller deals sat on page 7
    — the TC reported BLOCKED although the precondition held, and a filtered page 1 of
    Referral rows proved nothing. Leaves the list on page 1.
    """
    per_page = await deals.data_row_count()
    pages = -(-(total or 0) // per_page) if per_page else 1
    found = None
    for n in range(1, max(pages, 1) + 1):
        if n > 1:
            first = await deals.row_cell(0, "DEAL ID")
            await deals.go_to_page(n)
            await deals.wait_first_deal_changed(first)
        for i in range(await deals.data_row_count()):
            deal_type = (await deals.row_cell(i, "DEAL TYPE")).lower()
            if deal_type != "referral":
                found = (n, deal_type)
                break
        if found:
            break
    if (found and found[0] > 1) or (not found and pages > 1):
        await deals.go_to_page(1)
    return found


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_026(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_026: filtering by Deal Type narrows the pipeline to that type.

    Picks Deal Type = Referral in the filter builder and asserts the list is narrowed:
    every row is a Referral deal and the total drops below the unfiltered total (the
    partner holds Reseller deals too, checked first). Covers the "apply a filter" half
    of _025 as well. Read-only (a filter is client state).
    """
    deals = await _open_deals(make_partner_page)
    gaps: list[str] = []

    async with async_step("Setup: record the unfiltered total; a non-Referral deal must exist"):
        before = await deals.total_deals()
        found = await _first_non_referral(deals, before)
        if found is None:
            pytest.skip(f"BLOCKED: all {before} deal(s) are Referral — narrowing is not provable")
        logger.info("SETUP: total={} first non-Referral deal: page {} ({})", before, *found)

    async with async_step("[1/3] Apply Deal Type = Referral → one filter is active") as s:
        await deals.apply_filter_value("Referral")
        label = (await deals.filter_button().first.inner_text()).strip()
        s.check("Filter button", "1 Filter", label)
        # The filtered list re-fetches after the popover closes; read it once it has.
        await deals.wait_total_changed(before)

    async with async_step("[2/3] Every listed deal is a Referral deal", soft=gaps) as s:
        listed = await deals.total_deals()
        other = await _first_non_referral(deals, listed)
        s.check(
            f"DEAL TYPE of {listed} row(s)",
            "referral",
            f"also {[other[1]]} (page {other[0]})" if other else "referral",
            ok=not other,
        )

    async with async_step("[3/3] The total drops below the unfiltered total", soft=gaps) as s:
        after = await deals.total_deals()
        s.check(
            "total (Referral)",
            f"< unfiltered {before}",
            after,
            ok=after is not None and before is not None and after < before,
        )

    assert not gaps, "Deal Type filter gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the Deal Type filter narrows the pipeline")


_NOTE_CONTROL = re.compile(r"add (a )?note|new note|write a note|post note", re.I)
_UPLOAD_CONTROL = re.compile(r"upload|attach|add (a )?(document|file)", re.I)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_028(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_028: a shared note can be added to a deal.

    Opens an Approved deal and looks, across all four drawer tabs, for the control that
    adds a shared note. The drawer shows the registration NOTES read-only; posting a new
    note (and asserting it appears with author + timestamp) follows once the control
    exists — it is not on the 2026-10-21 build, so the TC stops at step 1.
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("Setup: open the first Approved deal's detail drawer"):
        deal_id = await _open_approved_deal(deals)
        logger.info("SETUP: opened {}", deal_id)

    async with async_step("[1/1] The drawer offers an 'add note' control") as s:
        tab = await _drawer_has(deals, _NOTE_CONTROL, "textarea")
        s.check(
            "add-note control (any tab)",
            "<present>",
            f"on tab {tab}" if tab else "<absent>",
            ok=bool(tab),
        )

    logger.info("RESULT: the deal drawer exposes an add-note control")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_029(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_029: a document can be uploaded to a deal.

    Opens an Approved deal and looks, across all four drawer tabs, for an upload/attach
    control (or a file input). Uploading and asserting the document appears follows once
    the control exists — it is not on the 2026-10-21 build, so the TC stops at step 1.
    """
    deals = await _open_deals(make_partner_page)

    async with async_step("Setup: open the first Approved deal's detail drawer"):
        deal_id = await _open_approved_deal(deals)
        logger.info("SETUP: opened {}", deal_id)

    async with async_step("[1/1] The drawer offers an upload-document control") as s:
        tab = await _drawer_has(deals, _UPLOAD_CONTROL, "input[type=file]")
        s.check(
            "upload control (any tab)",
            "<present>",
            f"on tab {tab}" if tab else "<absent>",
            ok=bool(tab),
        )

    logger.info("RESULT: the deal drawer exposes an upload-document control")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_031(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_031: 'Request extension' opens a protection-extension request.

    On an APPROVED deal with a running protection clock, the row's "Deal actions" menu
    offers "Request extension". Choosing it must open an extension request (a form with a
    reason and a submit action) — not just the deal detail. Nothing is submitted.
    """
    deals = await _open_deals(make_partner_page)

    async with async_step(
        "Setup: Approved stage; the first deal has a running protection clock"
    ) as s:
        await deals.click_stage("Approved")
        if not await deals.wait_stage_applied(
            "Approved", await deals.stage_button_count("Approved")
        ):
            pytest.skip("BLOCKED: the shared partner has no Approved deal")
        clock = await deals.row_cell(0, "PROTECTION")
        s.check(
            "row 0 PROTECTION", "<days left>", clock, ok=bool(re.search(r"\d+\s*/\s*\d+d", clock))
        )

    async with async_step("[1/2] Deal actions → 'Request extension'") as s:
        await deals.open_row_action(0, DealsLocators.ROW_ACTION_EXTEND)
        s.check(
            "menu item clicked", DealsLocators.ROW_ACTION_EXTEND, DealsLocators.ROW_ACTION_EXTEND
        )

    async with async_step("[2/2] An extension request form opens (reason + submit)") as s:
        form = deals.extension_request_form()
        opened = await form.count() > 0
        what = (
            "extension form"
            if opened
            else (
                "Deal Detail drawer" if await deals.detail_heading().is_visible() else "<nothing>"
            )
        )
        s.check("opened", "extension request form", what, ok=opened)
        if opened:
            fields = await form.first.locator("textarea, input").count()
            s.check("reason field", ">= 1", fields, ok=fields >= 1)

    logger.info("RESULT: 'Request extension' opens the protection-extension request")


_DEAL_TYPE_TAGS = ("REFERRAL", "RESELLER", "CO-SELL")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_039(make_partner_page, partner_profile):
    """PARTNER_UI_MY_PIPELINE_039: a reseller's pipeline cards carry the RESELLER billing tag.

    PRD §3 Scenario B / §4.5: a reseller deal is billed through the reseller, and the pipeline
    shows it — on the dashboard's Pipeline Snapshot cards and in the Deals list's DEAL TYPE
    column. Read-only, on the shared (Channel = Reseller/VAR) partner.
    """
    try:
        rule = expected_deal_type(partner_profile.get("type"))
    except RuleNotSpecified as exc:
        pytest.skip(f"BLOCKED: {exc}")
    if rule.deal_type != "reseller":
        pytest.skip(f"BLOCKED: the UI partner is {rule.sa_label}, it registers no reseller deals")
    shell = make_partner_page(PartnerShellPage)
    dash = make_partner_page(DashboardPage)
    deals = make_partner_page(DealsPage)

    async with async_step(
        "[1/2] Every Pipeline Snapshot card carries a deal-type tag; RESELLER shows"
    ) as s:
        await shell.open("dashboard")
        await shell.wait_ready("dashboard")
        cards, tags = await dash.pipeline_snapshot_tags()
        s.check("cards with a deal-type tag", cards, len(tags), ok=cards > 0 and len(tags) == cards)
        s.check("RESELLER tag on a card", "RESELLER", "RESELLER" if "RESELLER" in tags else tags)

    async with async_step("[2/2] The Deals list (stage Won) shows RESELLER in DEAL TYPE") as s:
        # The list is not sorted by creation, so page 1 of "All" may hold no reseller deal;
        # Won fits one page and holds the reseller deals the UI E2E journey wins.
        await shell.open("deals")
        await shell.wait_ready("deals")
        await deals.wait_list_settled()
        await deals.click_stage("Won")
        await deals.wait_stage_applied("Won", await deals.stage_button_count("Won") or 0)
        values = [await deals.row_cell(i, "DEAL TYPE") for i in range(await deals.data_row_count())]
        unknown = [v for v in values if v.upper() not in _DEAL_TYPE_TAGS]
        s.check("DEAL TYPE values", list(_DEAL_TYPE_TAGS), unknown or "<all known>", ok=not unknown)
        s.check(
            "a RESELLER row",
            "RESELLER",
            "RESELLER" if "RESELLER" in [v.upper() for v in values] else values,
        )

    logger.info("RESULT: reseller deals carry the RESELLER tag on cards and rows")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_040(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_040: List / Grid / Board views show the same pipeline.

    The stage tabs (List view) are the reference: Grid shows the first page of the same
    deals, Board's column counts and "Closed:" footer must equal the tabs. The view is kept
    in the URL, so a reload stays on it. Steps 2–4 soft-collect.
    """
    deals = await _open_deals(make_partner_page)
    gaps: list[str] = []
    stages = (*DealsLocators.BOARD_COLUMNS.values(), *DealsLocators.BOARD_CLOSED)

    async with async_step("[1/5] List view is the default: the table and the stage tabs") as s:
        s.check("selected view", "List view", await deals.selected_view())
        s.check("table shown", True, await deals.table_visible())
        total = await deals.stage_button_count("All")
        counts = await deals.stage_counts(stages)
        s.check("All (N)", "<number>", total, ok=total is not None)
        logger.info("Stage tabs: All={} {}", total, counts)

    async with async_step("[2/5] Grid view → one card per deal, first page", soft=gaps) as s:
        await deals.switch_view("Grid view")
        s.check("URL ?view=", "grid", deals.view_param())
        s.check("selected view", "Grid view", await deals.selected_view())
        s.check("cards", min(DealsLocators.PAGE_SIZE, total or 0), await deals.grid_card_count())

    async with async_step(
        "[3/5] Board view → its total, columns and 'Closed:' equal the stage tabs", soft=gaps
    ) as s:
        await deals.switch_view("Board view")
        s.check("URL ?view=", "board", deals.view_param())
        board = await deals.board_numbers()
        s.check("'N deals'", total, board["total"])
        for stage in stages:
            s.check(f"{stage}", counts[stage], board[stage])

    async with async_step("[4/5] A reload stays on Board view", soft=gaps) as s:
        await deals.reload()
        s.check("URL ?view=", "board", deals.view_param())
        s.check("'N deals' after reload", total, (await deals.board_numbers())["total"])

    async with async_step("[5/5] List view → back to the table") as s:
        await deals.switch_view("List view")
        s.check("selected view", "List view", await deals.selected_view())
        s.check("table shown", True, await deals.table_visible())
        s.check("All (N)", total, await deals.stage_button_count("All"))

    assert not gaps, "View switch gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: List / Grid / Board show the same {} deals", total)


def _contiguous(values: list[str]) -> bool:
    """True when equal values sit next to each other (what Group By does — no headers)."""
    seen: list[str] = []
    for v in values:
        if not seen or seen[-1] != v:
            if v in seen:
                return False
            seen.append(v)
    return True


def _date(cell: str) -> datetime.date | None:
    """'26 Oct, 2026' → a date (None when the cell holds none)."""
    m = re.search(r"(\d{1,2}) ([A-Z][a-z]{2}),? (\d{4})", cell)
    return datetime.datetime.strptime(" ".join(m.groups()), "%d %b %Y").date() if m else None


def _ordered(values: list[str], reverse: bool) -> bool:
    """Sorted either like the browser (localeCompare) or case-insensitively — the list
    is sorted server-side, so either collation is accepted; a wrong order fails both."""
    for key in (icu_sort_key, str.casefold):
        if values == sorted(values, key=key, reverse=reverse):
            return True
    return False


def _misplaced_across(asc: list[str], desc: list[str]) -> list[str]:
    """Names page 1 of one direction holds that page 1 of the other direction rules out.

    Each page can be in order on its own while the whole list is not: page 1 asc all
    capitalised and page 1 desc all lower-case is exactly how a case-sensitive sort looks
    (2026-11-02). Under a case-insensitive order nothing on desc page 1 may sort before the
    last name of asc page 1, and nothing on asc page 1 after the last name of desc page 1.
    Empty when either accepted collation holds.
    """
    bad: list[str] = []
    for key in (icu_sort_key, str.casefold):
        bad = [v for v in desc if v not in asc and key(v) < key(asc[-1])]
        bad += [v for v in asc if v not in desc and key(v) > key(desc[-1])]
        if not bad:
            return []
    return bad


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_041(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_041: Board columns show their first cards + 'Show N more' = the count.

    Expected values come from the GET …/deals/board the view loads. Steps soft-collect.
    """
    deals = make_partner_page(DealsPage)
    gaps: list[str] = []

    async with async_step("Setup: open Board view and read the …/deals/board it loads"):
        api = await deals.open_with_api("/deals?view=board")
        columns = {
            c["status"]: c
            for c in ((api.get("board") or {}).get("data") or {}).get("columns") or []
        }
        assert columns, f"precondition: no …/deals/board response — {list(api)}"
        shown = await deals.board_columns()
        logger.info(
            "board API: {}",
            {k: (v.get("count"), len(v.get("deals") or [])) for k, v in columns.items()},
        )

    async with async_step(
        "[1/2] Each column: cards shown + 'Show N more' = its count = the API", soft=gaps
    ) as s:
        for stage, col in shown.items():
            api_col = columns.get(DealsLocators.STAGE_STATUS[stage]) or {}
            s.check(f"{stage} count", api_col.get("count"), col["count"])
            s.check(f"{stage} cards shown", len(api_col.get("deals") or []), col["cards"])
            s.check(
                f"{stage} cards + more",
                col["count"],
                (col["cards"] or 0) + (col["more"] or 0),
            )

    async with async_step("[2/2] 'Show N more' loads more cards, the total stays", soft=gaps) as s:
        stage, col = next(((st, c) for st, c in shown.items() if c["more"]), (None, None))
        if stage is None:
            s.check("a column with more", "<one>", "<none — every column fits>", ok=True)
        else:
            await deals.board_show_more(col["more"])
            after = (await deals.board_columns())[stage]
            s.check(
                f"{stage} cards grew",
                f"> {col['cards']}",
                after["cards"],
                ok=after["cards"] > col["cards"],
            )
            s.check(f"{stage} cards + more", col["count"], after["cards"] + after["more"])

    assert not gaps, "Board column gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: board columns show their cards and 'Show N more' adds up")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_042(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_042: Group By Status / Deal Type / Tier keeps every deal, in blocks.

    Grouping (like Team / My Clients) keeps equal values next to each other — no headers —
    and is written to the URL (?group=). Tier has no column in the table, so only the
    URL and the total are checked for it. Steps soft-collect.
    """
    deals = await _open_deals(make_partner_page)
    gaps: list[str] = []
    total = await deals.stage_button_count("All")

    for n, (option, column) in enumerate(
        (("Status", "STATUS"), ("Deal Type", "DEAL TYPE"), ("Tier", None)), start=1
    ):
        async with async_step(f"[{n}/4] Group By {option}", soft=gaps) as s:
            await deals.group_by(option)
            s.check("URL ?group=", DealsLocators.GROUP_BY_OPTIONS[option], deals.url_param("group"))
            rng = await deals.pagination_range()
            s.check("deals listed", total, rng[2] if rng else None)
            if column:
                values = await deals.column_values(column)
                s.check(
                    f"{column} forms blocks",
                    "<grouped>",
                    values,
                    ok=bool(values) and _contiguous(values),
                )

    async with async_step("[4/4] Group By None → back to the plain list", soft=gaps) as s:
        await deals.group_by("None")
        s.check("URL ?group=", None, deals.url_param("group"))
        rng = await deals.pagination_range()
        s.check("deals listed", total, rng[2] if rng else None)

    assert not gaps, "Group By gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Group By keeps every deal and groups the column")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_043(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_043: the 4 summary cards on Deals equal GET …/deals/stats.

    "Total Estimated ACV (Won)" is matched as the field value OR value / 100: the "*Cents"
    fields hold whole units on staging (BUG-UI-030 family), see PARTNER_UI_COMMISSIONS_013.
    """
    deals = make_partner_page(DealsPage)

    async with async_step("Setup: open Deals and read the …/deals/stats it loads"):
        api = await deals.open_with_api()
        stats = (api.get("stats") or {}).get("data")
        assert stats is not None, f"precondition: no …/deals/stats response — {list(api)}"
        logger.info("stats API: {}", stats)

    async with async_step(
        "[1/1] Total Est. ACV (Won) / Pending approval / Won / Conflict = the API"
    ) as s:
        for label, field in DealsLocators.STATS_CARDS.items():
            want = (
                stats.get(field[0], {}).get(field[1])
                if isinstance(field, tuple)
                else stats.get(field)
            )
            shown = await deals.stats_card_value(label)
            ok = (
                shown is not None
                and want is not None
                and any(abs(shown - v) < 0.005 for v in (float(want), want / 100))
            )
            s.check(f"{label}", want, shown, ok=ok)

    logger.info("RESULT: the Deals summary cards match …/deals/stats")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_044(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_044: column sorting both ways, page size and the last page.

    Sorting is server-side (?sort=<key>:<dir>, aria-sort on the header): page 1 must be in
    order, and page 1 asc and page 1 desc must agree on ONE case-insensitive order — each
    page alone cannot show a case-sensitive sort when its names happen to share a case.
    Steps soft-collect.
    """
    deals = await _open_deals(make_partner_page)
    gaps: list[str] = []
    total = await deals.stage_button_count("All")

    async with async_step("[1/4] COMPANY: ascending, then descending", soft=gaps) as s:
        pages: dict[str, list[str]] = {}
        for direction, reverse in (("asc", False), ("desc", True)):
            aria = await deals.sort_by("company")
            values = await deals.column_values("COMPANY")
            pages[direction] = values
            logger.info("COMPANY {}: {}", direction, values)
            s.check(f"URL ?sort= ({direction})", f"company:{direction}", deals.url_param("sort"))
            s.check(f"aria-sort ({direction})", "ascending" if not reverse else "descending", aria)
            s.check(
                f"page 1 in {direction} order",
                "<sorted>",
                values,
                ok=bool(values) and _ordered(values, reverse),
            )
        misplaced = (
            _misplaced_across(pages["asc"], pages["desc"]) if pages["asc"] and pages["desc"] else []
        )
        s.check(
            "names out of case-insensitive order across asc/desc page 1",
            [],
            misplaced,
            ok=not misplaced,
        )

    async with async_step("[2/4] LAST UPDATED: ascending, then descending", soft=gaps) as s:
        for direction, reverse in (("asc", False), ("desc", True)):
            await deals.sort_by("lastUpdated")
            cells = await deals.column_values("LAST UPDATED")
            dates = [d for d in (_date(c) for c in cells) if d]
            s.check(
                f"URL ?sort= ({direction})", f"lastUpdated:{direction}", deals.url_param("sort")
            )
            s.check(
                f"page 1 dates in {direction} order",
                "<sorted>",
                [d.isoformat() for d in dates],
                ok=bool(dates) and dates == sorted(dates, reverse=reverse),
            )

    async with async_step("[3/4] 50 / page → 50 deals on page 1", soft=gaps) as s:
        await deals.set_page_size(50)
        await deals.wait_row_count(min(50, total or 0), timeout=15_000)
        s.check("rows", min(50, total or 0), await deals.data_row_count())
        s.check("range", (1, min(50, total or 0), total), await deals.pagination_range())

    async with async_step("[4/4] Go to the last page → it ends at the total", soft=gaps) as s:
        last = -(-(total or 0) // 50)
        await deals.go_to_page(last)
        await deals.wait_row_count((total or 0) - 50 * (last - 1), timeout=15_000)
        rng = await deals.pagination_range()
        s.check("last page range", (50 * (last - 1) + 1, total, total), rng)
        s.check("rows", (total or 0) - 50 * (last - 1), await deals.data_row_count())

    assert not gaps, "Sort / paging gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: sorting and paging behave on {} deals", total)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_045(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_045: each deal's ⋮ menu fits its status.

    Every non-empty stage: "View details" opens that deal. "Request extension" asks SA to
    extend deal PROTECTION (PRD §5.2 / OQ-20 — after a hard expiry); a closed deal (Won,
    Lost, Rejected) has nothing left to protect, so it must not be offered there.
    Read-only: the extension request is never opened. Soft-collect per stage.
    """
    deals = await _open_deals(make_partner_page)
    gaps: list[str] = []
    stages = [
        st for st in DealsLocators.STAGE_STATUS if (await deals.stage_button_count(st) or 0) > 0
    ]

    for n, stage in enumerate(stages, start=1):
        async with async_step(
            f"[{n}/{len(stages)}] {stage}: the ⋮ menu fits the status", soft=gaps
        ) as s:
            await deals.click_stage(stage)
            count = await deals.stage_button_count(stage) or 0
            await deals.wait_stage_applied(
                stage, min(count, DealsLocators.PAGE_SIZE), timeout=15_000
            )
            company = await deals.row_cell(0, "COMPANY")
            items = await deals.row_menu_items(0)
            s.check(f"{stage}: View details offered", True, "View details" in items)
            if stage in ("Won", "Lost", "Rejected"):
                s.check(f"{stage}: Request extension offered", False, "Request extension" in items)
            await deals.open_row_action(0, "View details")
            detail = await deals.detail_text()
            s.check(
                f"{stage}: drawer shows the deal",
                company,
                company if company in detail else "<other deal>",
            )
            await deals.close_detail()

    assert not gaps, "Row menu gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the ⋮ menu fits each status")
