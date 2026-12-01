"""SA Dashboard — Audit Log (stgsa /audit-log) (UI, SECURITY_COMPLIANCE).

    PARTNER_UI_SECURITY_COMPLIANCE_002 — an SA action on a partner shows in the SA audit
                                         log, with its actor and action.

The action is real and self-contained: a throwaway partner is created by the SA UI user
and approved by the QA approver (both through the API — the subject here is the log, not
the actions), then deleted at teardown.
"""

import pytest
from loguru import logger

from pages.blazeup.admin.audit_log_page import AuditLogPage
from utils.log_helper import async_step

_CATEGORY = "Partner"


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_002(make_page, seeded_partner):
    """PARTNER_UI_SECURITY_COMPLIANCE_002: a completed SA action is visible in the audit log.

    PRD §9 (audit): every SA action on a partner is logged with who did what to which record.
    The log is written asynchronously, so the page is polled (≤ 2 min) before concluding.
    """
    audit = make_page(AuditLogPage)

    async with async_step("Setup: an SA action — create a partner, the QA approver approves it"):
        partner = await seeded_partner(approve=True)
        name = partner.data.get("name")
        logger.info("SETUP: partner {} ({}) created + approved", name, partner.partner_id)

    async with async_step(
        f"[1/2] Audit Log → category '{_CATEGORY}' lists events for the partner"
    ) as s:
        await audit.open()
        await audit.filter_category(_CATEGORY)
        hits = await audit.wait_rows_naming(name, category=_CATEGORY)
        newest = (await audit.row_texts(limit=1) or ["<no rows>"])[0]
        s.check(
            f"rows naming {name!r}",
            ">= 1",
            len(hits) or f"0 (newest row: {newest[:90]})",
            ok=bool(hits),
        )

    async with async_step("[2/2] The entry names the action and the actor") as s:
        approved = [h for h in hits if "partner.account.approved" in h]
        s.check(
            "partner.account.approved row",
            "<present>",
            approved[0][:120] if approved else "<absent>",
            ok=bool(approved),
        )
        s.check(
            "actor on the row",
            "QA Automation",
            "QA Automation" if approved and "QA Automation" in approved[0] else "<absent>",
            ok=bool(approved) and "QA Automation" in approved[0],
        )
