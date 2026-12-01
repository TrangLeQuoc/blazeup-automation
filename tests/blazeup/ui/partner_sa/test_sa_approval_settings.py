"""SA Partner Module — Approval Settings page (UI, stgsa /partners/approval-settings).

    PARTNER_UI_SA_PARTNER_MODULE_036 — the page shows the API's approval-chain defaults;
        changing the Commission payouts default approver enables Discard / Save; Discard puts
        it back, Save stores it; a required count with too few approvers cannot be saved.

The settings are GLOBAL: the test snapshots them through the API and puts them back in a
finally. Only the Commission payouts rule is touched (automation pins every commission's own
chain anyway), and the required count is never set to 0.
"""

import copy

import pytest
from loguru import logger

from pages.blazeup.admin.approval_settings_page import ApprovalSettingsPage
from utils.log_helper import async_step

RULES = ("partner", "deal", "commission")
TITLES = {
    "partner": "Partner applications",
    "deal": "Deal registrations",
    "commission": "Commission payouts",
}


def _body(settings: dict) -> dict:
    return {k: copy.deepcopy(settings[k]) for k in RULES}


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_036(
    make_page, settings, sa_partners_client, sa_user_id, approver_user_id
):
    """PARTNER_UI_SA_PARTNER_MODULE_036: Approval Settings — read, Discard, Save, refuse.

    Steps 1 and 4 soft-collect. The snapshot read first is restored in a finally.
    """
    if not (sa_user_id and approver_user_id):
        pytest.skip("BLOCKED: the SA / QA approver user ids could not be read")
    sa = sa_partners_client
    page = make_page(ApprovalSettingsPage)
    gaps: list[str] = []
    title = TITLES["commission"]

    async with async_step("Setup: snapshot the approval settings (API)"):
        snapshot = (await sa.get_approval_settings()).json().get("data") or {}
        current = (snapshot["commission"].get("defaultApprovers") or [None])[0]
        target_id, target_email = (
            (approver_user_id, settings.admin2_email)
            if current != approver_user_id
            else (sa_user_id, settings.test_email)
        )
        logger.info("SETUP: commission default {} → will try {}", current, target_id)
    try:
        async with async_step(
            "[1/4] The page shows the API's settings, nothing to save", soft=gaps
        ) as s:
            await page.open()
            for rule, sec in TITLES.items():
                s.check(
                    f"{sec}: required approvers",
                    snapshot[rule]["requiredApprovers"],
                    await page.required(sec),
                )
            before_names = await page.approver_names(title)
            s.check(
                f"{title}: approver slots",
                snapshot["commission"]["requiredApprovers"],
                len(before_names),
            )
            s.check("Save enabled", False, await page.save_enabled())
            s.check("Discard enabled", False, await page.discard_enabled())

        async with async_step(
            "[2/4] Change the commission default approver; Discard puts it back"
        ) as s:
            await page.change_approver(title, 1, target_email)
            s.check("Save enabled", True, await page.save_enabled())
            s.check("Discard enabled", True, await page.discard_enabled())
            await page.discard()
            s.check(
                f"{title}: approvers after Discard", before_names, await page.approver_names(title)
            )
            now = (await sa.get_approval_settings()).json().get("data") or {}
            s.check(
                "commission rule (API) unchanged", snapshot["commission"], now.get("commission")
            )

        async with async_step("[3/4] Change it again and Save → stored") as s:
            await page.change_approver(title, 1, target_email)
            await page.save()
            now = (await sa.get_approval_settings()).json().get("data") or {}
            s.check(
                "commission.defaultApprovers (API)",
                [target_id],
                (now.get("commission") or {}).get("defaultApprovers"),
            )
            s.check("partner rule untouched", snapshot["partner"], now.get("partner"))
            s.check("Save enabled after saving", False, await page.save_enabled())

        async with async_step(
            "[4/4] Required approvers 2 with one approver cannot be saved", soft=gaps
        ) as s:
            stored = (await sa.get_approval_settings()).json().get("data") or {}
            await page.set_required(title, 2)
            enabled = await page.save_enabled()
            s.check("Save enabled (2 required, 1 chosen)", False, enabled)
            if enabled:  # the form let it through — the BE must still refuse it
                await page.save()
            now = (await sa.get_approval_settings()).json().get("data") or {}
            s.check("commission rule (API) unchanged", stored["commission"], now.get("commission"))
    finally:
        resp = await sa.put_approval_settings(_body(snapshot))
        restored = (await sa.get_approval_settings()).json().get("data") or {}
        logger.info(
            "TEARDOWN: settings restored ({}) — equal: {}",
            resp.status_code,
            {k: restored.get(k) for k in RULES} == {k: snapshot[k] for k in RULES},
        )

    assert not gaps, "Approval Settings gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Approval Settings read / discard / save checked and restored")
