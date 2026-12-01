"""Partner Portal — Register-a-Deal wizard, plan picker (UI, MY_PIPELINE).

    PARTNER_UI_MY_PIPELINE_046 — requirement 13.1: the Plan dropdown on step 2 lists the
                                 published standard plans of the catalog, and only those.

Read-only — the wizard is opened and closed, nothing is submitted.
"""

import pytest
from loguru import logger

from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from pages.blazeup.partner.register_deal_wizard import RegisterDealWizard
from utils.data_factory import company_name, unique_domain, unique_email
from utils.log_helper import async_step

_STANDARD = ("starter", "pro", "enterprise")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_046(make_partner_page, sa_deals_client):
    """PARTNER_UI_MY_PIPELINE_046: the wizard's Plan dropdown offers exactly the published standard plans.

    Expected list = the SA catalog's published starter / pro / enterprise plans (read through
    the API — the source the dropdown is meant to mirror), matched by display name.
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: the published standard plans (SA catalog)"):
        published = [
            p
            for p in await sa_deals_client.list_billing_plans(status="published")
            if p.get("edition") in _STANDARD
        ]
        names = sorted(str(p.get("displayName")) for p in published)
        assert names, "precondition: the catalog holds a published standard plan"
        logger.info("SETUP: published standard plans {}", names)

    async with async_step("[1/2] Open the wizard and reach step 2 (Deal info)"):
        await shell.open("deals")
        await shell.wait_ready("deals")
        await wiz.open()
        await wiz.fill_company(company_name("Plan Picker"), unique_domain().split(".")[0])
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", unique_email())
        await wiz.click_next()
        await wiz.wait_step("Step 2 of 3")

    async with async_step("[2/2] The Plan dropdown lists exactly those plans") as s:
        options = await wiz.plan_options()
        missing = [n for n in names if not any(n in o for o in options)]
        extra = [o for o in options if not any(n in o for n in names)]
        s.check("published plans offered", names, missing or "<all offered>", ok=not missing)
        s.check("other plans offered", "<none>", extra or "<none>", ok=not extra)
        s.check("option count", len(names), len(options))
    logger.info("RESULT: the plan picker mirrors the published standard catalog")
