"""SA Partner Module — reject a partner application (UI, stgsa).

PARTNER_UI_SA_PARTNER_MODULE_017 — the partner's ASSIGNED approver rejects a Pending
application with a reason: the partner moves to Rejected, the reason is shown and stored,
and nothing more can be done to it. The creating admin is never offered Reject.

Two browsers: the creating admin (``make_page``) and the QA approver ADMIN2
(``make_approver_page``) — the approval chain shows Approve / Reject only to the latter.
The partner is a throwaway seeded through the API and soft-deleted afterwards.
"""

import json

import pytest
from loguru import logger

from locators.blazeup.admin.partner_detail_locators import PartnerDetailLocators as L
from pages.blazeup.admin.partner_detail_page import PartnerDetailPage
from pytest_support.approval import assign_single_approver
from pytest_support.seeding import seed_partner
from utils.log_helper import async_step

_REASON = "QA-AUTO: application incomplete — missing company registration"


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_017(
    sa_partners_client, approver_user_id, make_page, make_approver_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_017: the assigned approver rejects a partner application with a reason.

    Steps 3–6 soft-collect so one run reports every gap of the reject flow.
    """
    admin = make_page(PartnerDetailPage)
    approver = make_approver_page(PartnerDetailPage)
    gaps: list[str] = []

    async with async_step("Setup: a Pending partner whose approval chain is the QA approver"):
        if not approver_user_id:
            pytest.skip("BLOCKED: the QA approver (ADMIN2) is not available")
        created = await seed_partner(sa_partners_client, created_resources.add)
        pid, name = created.partner_id, (created.data or {}).get("name")
        assert pid and name, f"precondition: the partner was not created — {created.data}"
        if not await assign_single_approver(
            sa_partners_client.set_partner_approval_config, pid, approver_user_id, label="partner"
        ):
            pytest.skip("BLOCKED: could not pin the partner's approval chain to the QA approver")
        logger.info("SETUP: pending partner {} ({}) → approver ADMIN2", name, pid)

    async with async_step("[1/6] The creating admin is offered no Approve / Reject") as s:
        await admin.open_partner_by_id(pid)
        s.check("status", "Pending", await admin.wait_status(("Pending",)))
        s.check("Partner actions (creator)", "<none>", await admin.actions_offered() or "<none>")

    async with async_step(
        "[2/6] The assigned approver is offered Approve Partner / Reject Partner"
    ) as s:
        await approver.open_partner_by_id(pid)
        s.check(
            "Partner actions (approver)",
            [L.ACTION_APPROVE_PARTNER, L.ACTION_REJECT_PARTNER],
            await approver.actions_offered(),
        )

    async with async_step(
        "[3/6] Reject → a confirm that says it is final; Cancel sends nothing", soft=gaps
    ) as s:
        text = await approver.open_reject()
        s.check(
            "dialog",
            f"<names {name}, says it is final>",
            text,
            ok=name in text and "ends this application" in text,
        )
        sent: list[str] = []
        approver.page.on(
            "request",
            lambda r: sent.append(r.url)
            if r.method == "POST" and r.url.endswith("/reject")
            else None,
        )
        await approver.cancel_reject()
        s.check("reject request after Cancel", "<none>", sent or "<none>", ok=not sent)
        s.check("status after Cancel", "Pending", await approver.wait_status(("Pending",), 3_000))

    async with async_step(
        "[4/6] Reject with a reason → 'Partner rejected', badge Rejected, reason shown", soft=gaps
    ) as s:
        await approver.open_reject()
        status, body = await approver.confirm_reject(_REASON)
        s.check("POST …/reject", "2xx", status, ok=status is not None and 200 <= status < 300)
        s.check("reason sent", _REASON, (json.loads(body or "{}") or {}).get("reviewNotes"))
        toast = await approver.wait_toast_containing(L.REJECTED_TOAST)
        s.check("toast", L.REJECTED_TOAST, toast, ok=L.REJECTED_TOAST in toast)
        s.check("status", "Rejected", await approver.wait_status(("Rejected",)))
        page_text = await approver.detail_text()
        s.check(
            "banner + reason",
            f"{L.REJECTED_BANNER} … {_REASON}",
            page_text[:300],
            ok=L.REJECTED_BANNER in page_text and _REASON in page_text,
        )

    async with async_step("[5/6] The rejection and its reason are stored", soft=gaps) as s:
        stored = (await sa_partners_client.get_partner(pid)).data
        s.check("status (API)", "rejected", stored.get("status"))
        s.check("rejectionReason (API)", _REASON, stored.get("rejectionReason"))
        s.check("rejectedBy (API)", approver_user_id, stored.get("rejectedBy"))

    async with async_step(
        "[6/6] A rejected application cannot be approved or rejected again", soft=gaps
    ) as s:
        await approver.open_partner_by_id(pid)
        s.check(
            "Partner actions (approver, after)",
            "<none>",
            await approver.actions_offered() or "<none>",
        )

    assert not gaps, "Reject-partner gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the assigned approver rejected {} with a stored reason", name)
