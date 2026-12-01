"""SA Partner Module — SA Partner Programme Analytics (UI, stgsa SA Dashboard).

Per-page CONTENT test for the SA-side Partner Programme Analytics dashboard
(/partners/analytics, PRD §7). Runs on the SA Dashboard (stgsa) via the super-admin
``make_page`` fixtures.

    PARTNER_UI_SA_PARTNER_MODULE_011 — the SA analytics dashboard: funnel + KPI + tier
                                       distribution + top-partners render and load cleanly.
"""

import pytest
from loguru import logger

from pages.blazeup.admin.partner_analytics_page import PartnerAnalyticsPage
from utils.log_helper import async_step


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_011(make_page):
    """PARTNER_UI_SA_PARTNER_MODULE_011: the SA partner-programme analytics dashboard.

    Opens the SA Partner Programme Analytics dashboard and confirms it renders its
    shell — the summary KPI cards, the Deal Funnel stages, and the Tier Distribution /
    Top Partners sections — then that its data loaded with no backend error.

    Live status (re-verified 2026-10-01): PASSES — the shell renders and the data loads
    with no backend error (BUG-UI-006, the 'limit must not exceed 100' pagination 400,
    is fixed).
    """
    analytics = make_page(PartnerAnalyticsPage)

    async with async_step("Setup: open the SA Partner Programme Analytics dashboard"):
        await analytics.open()
        await analytics.wait_ready()

    async with async_step("[1/3] Summary KPI cards + Deal Funnel stages render") as s:
        await s.check_all_visible("KPI cards", PartnerAnalyticsPage.KPI_CARDS, analytics.kpi_card)
        await s.check_all_visible(
            "funnel stages", PartnerAnalyticsPage.FUNNEL_STAGES, analytics.funnel_stage
        )

    async with async_step("[2/3] The Tier Distribution + Top Partners sections render") as s:
        await s.check_all_visible("sections", PartnerAnalyticsPage.SECTIONS, analytics.section)

    async with async_step("[3/3] The analytics data loads without a server error") as s:
        await analytics.wait_data_settled()  # the queries are async — wait, don't race them
        # A server error means an analytics query is rejected (backend defect, confirm with BE).
        err = await analytics.server_error_text()
        s.check("server error banner", "<none>", err or "<none>", ok=not err)

    logger.info("RESULT: SA analytics dashboard shows funnel + KPIs + sections with data loaded")
