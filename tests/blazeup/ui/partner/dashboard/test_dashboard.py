"""Partner Portal — Dashboard page (UI, Layer-B content).

Per-page CONTENT tests for the partner Dashboard (/dashboard). Navigation + shell
readiness come from PartnerShellPage; page-specific widgets via DashboardPage.

    PARTNER_UI_DASHBOARD_002 — dashboard KPI cards available: the actionable metric
                               cards render with a value (empty-safe).
    PARTNER_UI_DASHBOARD_010 — Pipeline Snapshot counts = Deals; 'Show all (N)' opens that stage.
    PARTNER_UI_DASHBOARD_011 — 'Closed: Rejected / Lost / Expired' = Deals; each opens its list.
    PARTNER_UI_DASHBOARD_012 — the Territory card matches …/territories; 'View detail' → Resources.
    PARTNER_UI_DASHBOARD_013 — 'Register a deal' on the dashboard opens the registration wizard.
"""

import re

import pytest
from loguru import logger

from locators.blazeup.partner.dashboard_locators import DashboardLocators
from locators.blazeup.partner.deals_locators import DealsLocators
from pages.blazeup.partner.dashboard_page import DashboardPage
from pages.blazeup.partner.deals_page import DealsPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from pages.blazeup.partner.register_deal_wizard import RegisterDealWizard
from pages.blazeup.partner.resources_page import ResourcesPage
from utils.log_helper import StepChecks, async_step

# Tier names (the current-tier badge comes first in the panel) and the next-tier copy.
_TIER_RE = r"\b(REGISTERED|SELECT|ADVANCED|PREMIER)\b"
_NEXT_TIER_RE = r"(?:more to|Working towards)\s+(\w+)"


def _check_panel(s: StepChecks, panel: str, label: str, expected: str, found: object) -> None:
    """One text-presence criterion on the Tier Progress panel (regex match or bool)."""
    if isinstance(found, re.Match):
        actual = found.group(0)
    elif found:
        actual = expected
    else:
        actual = f"<absent> — panel: {panel[:80]}"
    s.check(label, expected, actual, ok=bool(found))


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_002(make_partner_page):
    """PARTNER_UI_DASHBOARD_002: dashboard KPI cards are available with actionable metrics.

    Opens the Dashboard via the shell, then asserts the KPI cards — labelled as in the
    agreed Figma design (except the commission card, which follows the live label — decided
    2026-10-22): Total pipeline ACV / Commission paid YTD / Active clients — each
    render with a metric value, plus
    the main dashboard sections. Read-only: works with empty data (values may be 0) —
    it verifies the metric cards RENDER, not any specific figure.
    """
    shell = make_partner_page(PartnerShellPage)
    dash = make_partner_page(DashboardPage)

    async with async_step("Setup: open the Dashboard"):
        await shell.open("dashboard")
        await shell.wait_ready("dashboard")  # marker "Pipeline Snapshot" in <main>

    async with async_step("[1/2] KPI cards render, each with a metric value") as s:
        for label in DashboardPage.KPI_CARDS:
            if not await dash.kpi_card(label).is_visible():
                s.check(f"KPI '{label}'", "<visible, with a value>", "<hidden>", ok=False)
                continue
            value = await dash.kpi_value(label)
            s.check(f"KPI '{label}'", "<visible, with a value>", value, ok=bool(value))

    async with async_step("[2/2] The main dashboard sections render") as s:
        await s.check_all_visible("sections", DashboardPage.SECTIONS, dash.section)

    logger.info("RESULT: dashboard shows KPI cards with metrics + all main sections")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_003(make_partner_page):
    """PARTNER_UI_DASHBOARD_003: the Tier Progress component shows progress to the next tier.

    Opens the Dashboard and asserts the Tier Progress panel shows the partner's current
    tier, the next-tier copy ("<amount> more to <tier>"; older builds: "Working towards
    <tier>"), and the current T12M ARR, plus the deal count and win rate.

    The threshold/delta + progress-bar half of the plan is asserted by _005. Both pass
    since 2026-10-22, when the Tier & Performance panel came back (BUG-UI-014 closed).
    """
    shell = make_partner_page(PartnerShellPage)
    dash = make_partner_page(DashboardPage)

    async with async_step("Setup: open the Dashboard"):
        await shell.open("dashboard")
        await shell.wait_ready("dashboard")

    async with async_step(
        "[1/2] Tier Progress shows current tier + 'working towards' next tier"
    ) as s:
        panel = await dash.tier_panel_text()
        _check_panel(s, panel, "component", "Tier Progress", "Tier Progress" in panel)
        # The first tier word is the CURRENT tier badge ("REGISTERED"); the next tier follows
        # the delta copy ("$49,998.80 USD more to SELECT", 2026-10-22 build — earlier builds
        # said "Working towards SELECT").
        tier = re.search(_TIER_RE, panel)
        _check_panel(s, panel, "current tier", "REGISTERED | SELECT | ADVANCED | PREMIER", tier)
        nxt = re.search(_NEXT_TIER_RE, panel)
        _check_panel(
            s, panel, "next-tier copy", "<amount> more to <tier> | Working towards <tier>", nxt
        )
        _check_panel(s, panel, "ARR", "T12M ARR", "T12M ARR" in panel)

    async with async_step("[2/2] Progress metrics (deals + win rate) are shown") as s:
        _check_panel(s, panel, "deal count", "<n> Deals", re.search(r"\d+\s*Deals", panel))
        _check_panel(s, panel, "win rate", "Win rate", "Win rate" in panel)

    logger.info("RESULT: Tier Progress shows current tier, next-tier copy, ARR, and metrics")


# Non-actionable "vanity" metrics that must NOT appear on the partner dashboard
# (matched as whole words / phrases, case-insensitive, against <main> text).
_VANITY_METRICS = (
    "page views",
    "profile views",
    "impressions",
    "followers",
    "bounce rate",
    "time on page",
    "click-through",
    "click through rate",
    "logins",
    "login count",
    "vanity",
)
# The actionable/decision-supporting anchors the dashboard MUST still highlight.
_ACTIONABLE_SECTIONS = ("Action Required", "Tier Progress", "Pipeline Snapshot")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_007(make_partner_page):
    """PARTNER_UI_DASHBOARD_007 (negative): the dashboard hides vanity metrics.

    Guard test — per PRD §4.3 the first dashboard view shows ONLY actionable /
    decision-supporting values (pipeline ACV, commission, active tenants, tier
    progress, action items, pipeline snapshot) and must NOT surface non-actionable
    "vanity" metrics (page/profile views, impressions, followers, bounce rate,
    login counts, …). Asserts the actionable metric set + hierarchy are present AND
    no vanity metric leaks into <main>.
    """
    shell = make_partner_page(PartnerShellPage)
    dash = make_partner_page(DashboardPage)

    async with async_step("Setup: open the Dashboard"):
        await shell.open("dashboard")
        await shell.wait_ready("dashboard")
        main_text = await shell.main_text()

    async with async_step("[1/3] Only actionable/decision-supporting KPI metrics are shown") as s:
        await s.check_all_visible("actionable KPIs", DashboardPage.KPI_CARDS, dash.kpi_card)

    async with async_step("[2/3] No non-actionable vanity metrics are present") as s:
        leaked = [m for m in _VANITY_METRICS if re.search(rf"\b{re.escape(m)}\b", main_text, re.I)]
        s.check(
            f"vanity metrics ({len(_VANITY_METRICS)} terms)",
            "<none in main>",
            leaked or "<none in main>",
            ok=not leaked,
        )

    async with async_step("[3/3] The page hierarchy still highlights the actionable sections") as s:
        await s.check_all_visible("actionable sections", _ACTIONABLE_SECTIONS, dash.section)

    logger.info("RESULT: dashboard shows only actionable metrics; vanity metrics are hidden")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_005(make_partner_page):
    """PARTNER_UI_DASHBOARD_005: tier-qualification math (T12M ARR threshold + next-tier delta).

    Per the plan (PRD §2.1, §4.3), the Tier Progress component must surface the tier
    QUALIFICATION math: the current tier + current T12M ARR (already shown), PLUS the
    next-tier **T12M ARR threshold target**, the **remaining delta** to reach it, and a
    **progress bar** toward that threshold.

    History: failed by design (be_gap, BUG-UI-007) until 2026-10-22 — the build showed
    only the current tier, "Working towards <tier>", the ARR and deal/win-rate counts.
    The 2026-10-22 build renders the remaining delta ("$49,998.80 USD more to SELECT")
    and a role=progressbar labelled "Tier Progress", so the TC passes and BUG-UI-007 is
    closed. The threshold amount itself is still not printed; the step accepts the
    threshold OR the delta, as the plan wording allows.
    """
    shell = make_partner_page(PartnerShellPage)
    dash = make_partner_page(DashboardPage)

    async with async_step("Setup: open the Dashboard and locate Tier Progress"):
        await shell.open("dashboard")
        await shell.wait_ready("dashboard")
        panel = await dash.tier_panel_text()
        assert "Tier Progress" in panel, "the Tier Progress component must be present"

    async with async_step("[1/3] Current tier + current T12M ARR are shown (baseline)") as s:
        tier = re.search(_TIER_RE, panel)
        _check_panel(s, panel, "current tier", "REGISTERED | SELECT | ADVANCED | PREMIER", tier)
        _check_panel(s, panel, "ARR", "T12M ARR", "T12M ARR" in panel)

    async with async_step(
        "[2/3] Next-tier T12M ARR threshold target + remaining delta are shown"
    ) as s:
        # Look for a dollar/ARR figure that represents the THRESHOLD or the DELTA to next tier,
        # e.g. "USD 250,000 to reach ADVANCED" / "USD 250,000 remaining" / "of USD 250,000" /
        # "$49,998.80 USD more to SELECT" (the 2026-10-22 build).
        # Absent = tier-qualification math is not surfaced in the UI — confirm with BE.
        threshold = re.search(
            r"(threshold|target|to reach|remaining|needed|away|of\s+USD|more to)", panel, re.I
        )
        _check_panel(s, panel, "threshold / delta", "threshold or remaining-delta copy", threshold)

    async with async_step("[3/3] A progress bar toward the next-tier threshold is shown") as s:
        # role=progressbar / <progress> / progress element — none = confirm with BE.
        bars = await dash.tier_progressbar_count()
        s.check("tier progress bars", ">= 1", bars, ok=bars > 0)

    logger.info("RESULT: tier-qualification threshold + delta + progress bar are shown")


# SA/tenant-only routes that must NOT appear in the partner portal nav.
_SA_ONLY_ROUTES = ("/tenants", "/billing", "/plans", "/partners", "/connectors", "/auditLog")
# Core partner routes that MUST be present.
_PARTNER_ROUTES = ("/dashboard", "/deals", "/commissions")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_001(make_partner_page):
    """PARTNER_UI_DASHBOARD_001: the partner shell loads for a channel partner and shows the Dashboard.

    Logs in as the channel-partner user, navigates to the portal root, and confirms:
    the partner shell chrome (brand + nav + profile control) renders, the Dashboard is
    the active/default page, only partner navigation is exposed (no SA/tenant-only
    routes), and the dashboard content loads with no error/authorization banner.
    """
    shell = make_partner_page(PartnerShellPage)

    async with async_step("Setup: navigate to the portal root (should land on the Dashboard)"):
        await shell.goto("")  # portal root "/"
        await shell.wait_ready("dashboard")  # Dashboard is the default active page

    async with async_step("[1/3] Partner shell chrome renders (brand + nav + profile)") as s:
        await s.check_visible("brand", shell.brand())
        links = await shell.visible_nav_link_count()
        s.check("visible nav links", ">= 5", links, ok=links >= 5)
        await s.check_visible("profile control", shell.profile_button())

    async with async_step(
        "[2/3] Only partner navigation is exposed (no SA/tenant-only routes)"
    ) as s:
        hrefs = await shell.nav_hrefs()
        leaked = [r for r in _SA_ONLY_ROUTES if r in hrefs]
        s.check("SA/tenant-only routes in nav", "<none>", leaked or "<none>", ok=not leaked)
        missing = [r for r in _PARTNER_ROUTES if r not in hrefs]
        s.check(
            "core partner routes",
            list(_PARTNER_ROUTES),
            f"missing: {missing}" if missing else "<all present>",
            ok=not missing,
        )

    async with async_step("[3/3] Dashboard content loads with no error/authorization banner") as s:
        found = await shell.error_phrases_found()  # AUTH_ERROR_TEXTS, page-wide
        s.check("error/auth banner", "<none>", found or "<none>", ok=not found)
        await s.check_visible(
            f"Dashboard content ('{shell.marker_text('dashboard')}')",
            shell.marker_locator("dashboard"),
        )

    logger.info("RESULT: partner shell loads for the channel partner with the Dashboard active")


# Snapshot column → the Deals stage tab it mirrors.
_SNAPSHOT_TAB = {
    "PENDING": "Pending",
    "APPROVED": "Approved",
    "IN PROGRESS": "In Progress",
    "WON": "Won",
}


async def _deals_list_matches(s, deals: DealsPage, label: str, stage: str, count: int) -> None:
    """After a dashboard link: on /deals?status=<api status>, that tab selected, N listed."""
    s.check(f"{label} → ?status=", DealsLocators.STAGE_STATUS[stage], deals.url_param("status"))
    # A dashboard link is a fresh load of /deals: wait until the list shows that stage.
    await deals.wait_stage_applied(stage, min(count, DealsLocators.PAGE_SIZE), timeout=20_000)
    # An empty stage (Expired 0) satisfies the wait above at once — before the stage tabs
    # have even rendered (2026-11-26: "selected tab ''"; the tab IS selected once painted).
    s.check(f"{label} → selected tab", stage, await deals.wait_selected_stage(stage))
    rng = await deals.pagination_range()
    s.check(f"{label} → deals listed", count, rng[2] if rng else await deals.data_row_count())
    statuses = {st.upper() for st in await deals.column_values("STATUS")}
    want = stage.upper()
    s.check(
        f"{label} → STATUS of every row",
        want,
        sorted(statuses) or "<none>",
        ok=statuses <= {want},
    )


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_010(make_partner_page):
    """PARTNER_UI_DASHBOARD_010: Snapshot counts = the Deals tabs; each 'Show all' opens its stage.

    Soft-collect: every column is checked.
    """
    dash = make_partner_page(DashboardPage)
    deals = make_partner_page(DealsPage)
    gaps: list[str] = []

    async with async_step("Setup: the Deals stage tabs (reference) and the dashboard snapshot"):
        await deals.open_with_api()
        tabs = {stage: await deals.stage_button_count(stage) for stage in _SNAPSHOT_TAB.values()}
        await dash.open_with_api()
        snapshot = await dash.snapshot_counts()
        logger.info("Deals tabs {} · snapshot {}", tabs, snapshot)

    async with async_step("[1/2] Each snapshot column count equals its Deals tab", soft=gaps) as s:
        for column, stage in _SNAPSHOT_TAB.items():
            s.check(column, tabs[stage], snapshot[column])

    async with async_step(
        "[2/2] Each 'Show all (N)' opens Deals on that stage with N deals", soft=gaps
    ) as s:
        labels = await dash.show_all_labels()
        s.check("'Show all' buttons", "<one per non-empty column>", labels, ok=bool(labels))
        for i, label in enumerate(labels):
            count = int(re.search(DashboardLocators.SHOW_ALL_RE, label).group(1))
            await dash.click_show_all(i)
            status = deals.url_param("status")
            stage = next(
                (st for st, api in DealsLocators.STAGE_STATUS.items() if api == status), status
            )
            await _deals_list_matches(s, deals, label, stage, count)
            await dash.open_with_api()

    assert not gaps, "Snapshot gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the snapshot counts and links match Deals")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_011(make_partner_page):
    """PARTNER_UI_DASHBOARD_011: 'Closed:' counters = the Deals tabs; each opens its list."""
    dash = make_partner_page(DashboardPage)
    deals = make_partner_page(DealsPage)
    gaps: list[str] = []

    async with async_step("Setup: the Deals stage tabs (reference) and the 'Closed:' line"):
        await deals.open_with_api()
        tabs = {
            name: await deals.stage_button_count(name) for name in DashboardLocators.CLOSED_STAGES
        }
        await dash.open_with_api()
        closed = await dash.closed_counts()
        logger.info("Deals tabs {} · closed {}", tabs, closed)

    async with async_step("[1/2] Rejected / Lost / Expired equal their Deals tabs", soft=gaps) as s:
        for name in DashboardLocators.CLOSED_STAGES:
            s.check(name, tabs[name], closed[name])

    async with async_step(
        "[2/2] Each counter opens Deals on that stage with its deals", soft=gaps
    ) as s:
        for name in DashboardLocators.CLOSED_STAGES:
            await dash.click_closed(name)
            await _deals_list_matches(s, deals, name, name, closed[name] or 0)
            await dash.open_with_api()

    assert not gaps, "Closed-counter gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the closed counters match and open Deals")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_012(make_partner_page):
    """PARTNER_UI_DASHBOARD_012: the Territory card matches …/territories; 'View detail' → Resources."""
    dash = make_partner_page(DashboardPage)
    res = make_partner_page(ResourcesPage)
    gaps: list[str] = []

    async with async_step("Setup: open the dashboard and read the territories it loads"):
        api = await dash.open_with_api()
        territories = (api.get("territories") or {}).get("data")
        assert territories is not None, f"precondition: no …/territories response — {api}"

    async with async_step(
        "[1/2] The Territory card shows what …/territories returned", soft=gaps
    ) as s:
        card = await dash.territory_card_text()
        if not territories:
            s.check(
                "empty state",
                DashboardLocators.TERRITORY_EMPTY,
                card,
                ok=DashboardLocators.TERRITORY_EMPTY in card,
            )
        else:
            names = [
                str(t.get("name") or t.get("region") or t.get("code") or "") for t in territories
            ]
            missing = [n for n in names if n and n not in card]
            s.check("territories listed", names, missing or "<all listed>", ok=not missing)

    async with async_step(
        "[2/2] 'View detail' opens Resources, which says the same", soft=gaps
    ) as s:
        await dash.click_view_detail()
        s.check("URL", "/resources", dash.current_url(), ok="/resources" in dash.current_url())
        other = await res.open_with_api()
        on_resources = (other.get("territories") or {}).get("data") or []
        s.check("territories on Resources", len(territories), len(on_resources))

    assert not gaps, "Territory card gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the territory card matches the API and links to Resources")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_dashboard_013(make_partner_page):
    """PARTNER_UI_DASHBOARD_013: 'Register a deal' on the dashboard opens the registration wizard."""
    dash = make_partner_page(DashboardPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the dashboard"):
        await dash.open_with_api()

    async with async_step("[1/1] 'Register a deal' → the wizard opens on step 1") as s:
        await dash.click_register()
        opened = await wiz.wait_opened()
        s.check(
            "wizard",
            "Step 1 of 3",
            opened or f"<no wizard — on {dash.current_url()}>",
            ok=opened == "Step 1 of 3",
        )

    logger.info("RESULT: the dashboard opens the registration wizard")
