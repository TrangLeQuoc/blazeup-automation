"""SA Partner Module — Partner Directory page (UI, stgsa SA Dashboard).

Per-page CONTENT tests for the SA-side Partner Directory (/partners). Navigation +
shell readiness come from the SA ``ShellPage``; page-specific widgets via
``PartnerDirectoryPage``. Runs on the SA Dashboard (stgsa) via the ``make_page`` /
``authenticated_page`` (super-admin) fixtures — NOT the partner portal (stgpartners).

    PARTNER_UI_SA_PARTNER_MODULE_003 — the Partner Directory loads with its filters
                                       and partner table (empty-safe).
"""

import pytest
from loguru import logger

from pages.blazeup.admin.partner_directory_page import PartnerDirectoryPage
from pages.blazeup.admin.shell_page import ShellPage
from utils.log_helper import async_step

SECTION = "partners"


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_003(make_page):
    """PARTNER_UI_SA_PARTNER_MODULE_003: the SA Partner Directory loads (filters + rows).

    Opens the SA Dashboard "Partners" area and confirms the Partner Directory
    renders: the breadcrumb + summary stat cards, the Status/Tier filter controls +
    the "Onboard Partner" action, and the partner table with its full column header.
    Read-only + empty-safe: with no partners the table shows its "No Data Found"
    empty state (data rows appear here once partners exist) — it verifies the
    directory STRUCTURE renders, not any specific partner row.
    """
    shell = make_page(ShellPage)
    directory = make_page(PartnerDirectoryPage)

    async with async_step("Setup: open the SA Partner Directory"):
        await shell.open(SECTION)
        await shell.wait_ready(SECTION)  # marker "Partners" in <main>

    async with async_step("[1/3] The directory loads with its breadcrumb + summary cards") as s:
        await s.check_visible("'Directory' breadcrumb", directory.breadcrumb())
        await s.check_all_visible(
            "summary cards", PartnerDirectoryPage.SUMMARY_CARDS, directory.summary_card
        )

    async with async_step("[2/3] The filter controls + Onboard action are visible") as s:
        await s.check_visible(
            "'Onboard Partner' button", directory.action_button("Onboard Partner")
        )
        # Status / Tier are Quick Filter groups in the Filter popover since 2026-11-03.
        popover = await directory.open_filter()
        await s.check_all_visible(
            "filter groups (Filter popover)",
            PartnerDirectoryPage.FILTERS,
            lambda name: directory.filter_group(popover, name),
        )
        await directory.page.mouse.click(5, 5)  # close it; Escape is swallowed
        await popover.wait_for(state="hidden", timeout=5_000)

    async with async_step(
        "[3/3] The partner table renders (full column header; rows when present)"
    ) as s:
        headers = await directory.column_headers()
        missing = [h for h in PartnerDirectoryPage.TABLE_HEADERS if h not in headers]
        s.check("table headers", PartnerDirectoryPage.TABLE_HEADERS, headers, ok=not missing)
        rows = await directory.data_row_count()
        if rows == 0:
            await s.check_visible("0 rows → 'No Data Found'", directory.empty_state())
        else:
            s.check("partner rows", "<recorded>", rows, ok=True)

    logger.info("RESULT: SA Partner Directory loads with filters + partner table structure")
