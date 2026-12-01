"""SA Partner Module — suspend (deactivate) an active partner (UI, stgsa).

PARTNER_UI_SA_PARTNER_MODULE_015 — from the SA Partner Detail page, an active
partner is suspended via Partner actions → Deactivate. Expected: the partner
transitions out of Active (Suspended/Inactive) and portal access is revoked.
PARTNER_UI_SA_PARTNER_MODULE_016 — a suspended partner is reactivated via Partner
actions → Reactivate and is Active again.

The "Deactivate Partner" dialog now has a required 'reason' textarea (FE fix for
BUG-UI-008, verified 2026-09-30); the page object fills it before confirming.
"""

import pytest
from loguru import logger

from pages.blazeup.admin.partner_detail_page import PartnerDetailPage
from pytest_support.seeding import seed_partner
from utils.data_factory import make_partner, unique_email
from utils.log_helper import async_step

# Backend validation strings echoed in the failure banner (contract mismatch proof).
_BE_ERROR_MARKERS = ("Failed to deactivate", "Server Error", "reason should not be empty")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_015(sa_partners_client, make_page, created_resources):
    """PARTNER_UI_SA_PARTNER_MODULE_015: suspend (deactivate) an active partner.

    Seeds a throwaway partner already approved to Active, then deactivates it (with a
    reason) and asserts the partner is suspended (no longer Active) with no error banner.

    The partner is created and approved through the API, by the QA approver
    (``seed_partner`` → approval library): a Pending partner's "⋮ → Approve" is shown only
    to its ASSIGNED approver since the approval-chain redesign, and the creating admin can
    never be one (BUG-UI-013, closed 2026-10-15 as not a bug). Once Active, the ⋮ menu
    shows to Super Admin users — which the automation admin is — so Deactivate is still
    exercised through the UI.
    """
    detail = make_page(PartnerDetailPage)
    company = "QA-AUTO Suspend " + unique_email().split("@")[0].split("+")[1]

    async with async_step("Setup: seed an Active partner (API, QA approver) and open its detail"):
        # seed_partner registers the deletion at creation time — this TC can fail mid-way.
        await seed_partner(
            sa_partners_client,
            created_resources.add,
            approve=True,
            payload=make_partner(name=company),
        )
        await detail.open_partner(company, status="Active")
        status = await detail.status()
        assert status == "Active", f"precondition: partner must be Active, got {status!r}"
        logger.info("SETUP → partner {} is Active", company)

    async with async_step("[1/2] Deactivate (suspend) the active partner"):
        banner = await detail.deactivate_partner()
        logger.info("Deactivate result banner: {}", banner[:200])

    async with async_step("[2/2] The partner is suspended and no error is shown") as s:
        # A marker in the banner means the BE rejected the deactivate (e.g. missing reason,
        # BUG-UI-008). confirm with BE.
        error = next((m for m in _BE_ERROR_MARKERS if m in banner), None)
        excerpt = banner[: banner.find("Overview") if "Overview" in banner else 200].strip()
        s.check("error banner", "<none>", excerpt if error else "<none>", ok=error is None)
        assert error is None, "Deactivate must not be rejected"  # nothing to read past this
        # Read the status BADGE, not the page text. The previous check was
        #   "Active" not in banner or "Suspended" in banner or "Inactive" in banner
        # — three OR'd substring scans of all of <main>, so almost any page satisfied
        # one of them. ("Inactive" never renders on this build at all: verified live
        # 2026-08-10, so that third branch could not ever have been the reason it passed.)
        suspended = ("Suspended", "Inactive")
        status = await detail.wait_status(suspended)
        s.check("status badge", " | ".join(suspended), status, ok=status in suspended)
        if status not in suspended:
            # Tell a stale badge (FE doesn't refetch → suspended after reload, confirm with FE)
            # apart from a real no-op (still not suspended after reload, confirm with BE).
            await detail.page.reload()
            await detail.wait_detail_ready()
            after_reload = await detail.status()
            s.check(
                "status badge (after reload)",
                " | ".join(suspended),
                after_reload,
                ok=after_reload in suspended,
            )

    logger.info("RESULT: partner suspended via UI (status={})", status)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_016(sa_partners_client, make_page, created_resources):
    """PARTNER_UI_SA_PARTNER_MODULE_016: reactivate a suspended partner.

    The Suspended precondition is produced through the API (approve, then deactivate with a
    reason) — suspending through the UI is _015's subject, not this TC's. The partner is then
    reactivated from its SA detail page (Partner actions → Reactivate) and must be Active
    again, on the badge and in the API.
    """
    detail = make_page(PartnerDetailPage)
    company = "QA-AUTO Reactivate " + unique_email().split("@")[0].split("+")[1]

    async with async_step("Setup: seed an Active partner, suspend it (API), open its detail"):
        partner = await seed_partner(
            sa_partners_client,
            created_resources.add,
            approve=True,
            payload=make_partner(name=company),
        )
        await sa_partners_client.deactivate_partner(
            partner.partner_id, reason="QA-AUTO: precondition for the reactivate TC"
        )
        await detail.open_partner(company, status="Suspended")
        status = await detail.status()
        assert status == "Suspended", f"precondition: partner must be Suspended, got {status!r}"

    async with async_step("[1/2] Partner actions → Reactivate") as s:
        offered = await detail.action_offered("Reactivate")
        s.check(
            "Partner actions → Reactivate",
            "<offered>",
            "<offered>" if offered else "<absent>",
            ok=offered,
        )
        if not offered:
            raise AssertionError(s.failure_message())  # nothing to reactivate with
        text = await detail.reactivate_partner()
        error = next(
            (m for m in ("Failed", "Server Error", "should not be empty") if m in text), None
        )
        s.check("error banner", "<none>", error or "<none>", ok=error is None)

    async with async_step("[2/2] The partner is Active again (badge + API)") as s:
        status = await detail.wait_status(("Active",))
        s.check("status badge", "Active", status)
        api_status = (await sa_partners_client.get_partner(partner.partner_id)).data.get("status")
        s.check("API status", "active", api_status)

    logger.info("RESULT: suspended partner reactivated via UI (status={})", status)
