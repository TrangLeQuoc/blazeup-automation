"""SA Partner Module — the partner approval chain (UI, stgsa partner detail).

A Pending partner is approved by an approval chain of N approvers chosen per record (team
decision 2026-11-03: the chain replaces PRD B3's fixed 3-stage FSM — PRD_CHANGES_vi.md D1).
The partner turns Active only when every approver has approved; the SA who created it is
never an approver.

    PARTNER_UI_SA_PARTNER_MODULE_004 — the creator configures a chain of 2 approvers.
    PARTNER_UI_SA_PARTNER_MODULE_005 — 1 of 2 approves: the partner stays Pending.
    PARTNER_UI_SA_PARTNER_MODULE_006 — the last approver approves: the partner turns Active.

Three SA accounts: the creator (TEST_EMAIL, ``make_page``), the QA approver ADMIN2
(``make_approver_page``) and the second QA approver ADMIN3 (``make_second_approver_page``).
Each test seeds a throwaway Pending partner through the API and soft-deletes it afterwards.
"""

import pytest
from loguru import logger

from locators.blazeup.admin.partner_detail_locators import PartnerDetailLocators as L
from pages.blazeup.admin.partner_detail_page import PartnerDetailPage
from pytest_support.seeding import seed_partner
from utils.log_helper import async_step


async def _pending_partner(sa_partners_client, created_resources, approvers: list[str]):
    """A throwaway Pending partner whose chain is *approvers* (all required) → (id, name)."""
    created = await seed_partner(sa_partners_client, created_resources.add)
    pid, name = created.partner_id, (created.data or {}).get("name")
    assert pid and name, f"precondition: the partner was not created — {created.data}"
    r = await sa_partners_client.set_partner_approval_config(
        pid, required_approvers=len(approvers), approvers=approvers
    )
    assert r.status_code < 300, f"precondition: chain not assigned — {r.status_code} {r.text}"
    logger.info("SETUP: pending partner {} ({}) → chain of {}", name, pid, len(approvers))
    return pid, name


async def _chain(sa_partners_client, pid: str) -> tuple[dict, list[dict]]:
    """The partner record and its approvalChain, read through the API."""
    data = (await sa_partners_client.get_partner(pid)).data or {}
    return data, data.get("approvalChain") or []


def _names(chain: list[dict]) -> list[str]:
    return [(c.get("approver") or {}).get("fullName", "") for c in chain]


def _require(*ids: str) -> None:
    if not all(ids):
        pytest.skip(
            "BLOCKED: the QA approvers are not available (ADMIN2 + ADMIN3 must both be "
            "configured and sign in) — a chain of 2 non-creating approvers cannot be built"
        )


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_004(
    settings,
    sa_partners_client,
    approver_user_id,
    second_approver_user_id,
    make_page,
    created_resources,
):
    """PARTNER_UI_SA_PARTNER_MODULE_004: the creator configures a chain of 2 approvers.

    Starts from a chain of 1 (ADMIN2) and raises it to 2 in "Configure approval" by picking
    ADMIN3. The picker must not offer the creator (the BE refuses a chain that contains the
    requester) nor an approver already in the chain. Steps 3–5 soft-collect.
    """
    _require(approver_user_id, second_approver_user_id)
    admin = make_page(PartnerDetailPage)
    gaps: list[str] = []
    creator, first_email = settings.test_email.lower(), settings.admin2_email.lower()

    async with async_step("Setup: a Pending partner with a chain of 1 approver (ADMIN2)"):
        pid, _ = await _pending_partner(sa_partners_client, created_resources, [approver_user_id])
        _, chain = await _chain(sa_partners_client, pid)
        first_name = _names(chain)[0]

    async with async_step("[1/5] The creator sees the chain: 0 / 1 approved, Configure") as s:
        await admin.open_partner_by_id(pid)
        s.check("status", "Pending", await admin.wait_status(("Pending",)))
        s.check("progress", (0, 1), await admin.approval_progress())
        s.check("chain", [(first_name, "Pending")], await admin.approval_chain_entries())
        await s.check_visible("Configure", admin.configure_button())

    async with async_step("[2/5] Configure approval opens on the current chain") as s:
        text = await admin.open_configure()
        s.check("dialog", "<currently needs 1 approver(s)>", text, ok="needs 1 approver" in text)

    async with async_step(
        "[3/5] Required approvers = 2 — approver 2's picker offers neither the creator nor "
        "ADMIN2 (already approver 1)",
        soft=gaps,
    ) as s:
        await admin.set_required_approvers(2)
        offered = await admin.approver_options(2)
        logger.info("Approver 2 picker: {} SA users", len(offered))
        for label, email in (("the creator", creator), ("ADMIN2 (approver 1)", first_email)):
            hits = [o for o in offered if email in o.lower()]
            s.check(f"{label} offered", "<not offered>", hits or "<not offered>", ok=not hits)

    async with async_step("[4/5] Pick ADMIN3 as approver 2 → Apply sends the chain of 2") as s:
        picked = await admin.pick_approver(2, settings.admin3_email, open_picker=False)
        logger.info("Picked approver 2: {}", picked)
        text = await admin.configure_text()
        s.check("result line", "<Result: 2 approver(s)>", text, ok="2 approver(s)" in text)
        status, body = await admin.apply_configure()
        s.check("approval-config request", "2xx", status, ok=bool(status) and status < 300)
        s.check("requiredApprovers sent", 2, body.get("requiredApprovers"))
        s.check(
            "approvers sent",
            [approver_user_id, second_approver_user_id],
            body.get("approvers"),
        )

    async with async_step(
        "[5/5] The chain now needs both: 0 / 2 approved, both Pending (UI + API)", soft=gaps
    ) as s:
        await admin.open_partner_by_id(pid)
        data, chain = await _chain(sa_partners_client, pid)
        s.check("progress", (0, 2), await admin.wait_approval_progress((0, 2)))
        s.check(
            "chain (UI)",
            [(n, "Pending") for n in _names(chain)],
            await admin.approval_chain_entries(),
        )
        s.check("requiredApprovers (API)", 2, data.get("requiredApprovers"))
        s.check(
            "approvers (API)",
            [approver_user_id, second_approver_user_id],
            [c.get("approverId") for c in chain],
        )
        s.check("decisions (API)", ["pending", "pending"], [c.get("decision") for c in chain])
        s.check("status (API)", "pending", data.get("status"))

    assert not gaps, "Configure-approval gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the creator configured a chain of 2 approvers")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_005(
    sa_partners_client,
    sa_approver_client,
    approver_user_id,
    second_approver_user_id,
    make_page,
    make_approver_page,
    created_resources,
):
    """PARTNER_UI_SA_PARTNER_MODULE_005: 1 of 2 approvers approves — the partner stays Pending.

    ADMIN2 approves in the UI; ADMIN3 has not. Steps 3–5 soft-collect.
    """
    _require(approver_user_id, second_approver_user_id)
    admin = make_page(PartnerDetailPage)
    approver = make_approver_page(PartnerDetailPage)
    gaps: list[str] = []

    async with async_step("Setup: a Pending partner with a chain of 2 (ADMIN2, ADMIN3)"):
        pid, _ = await _pending_partner(
            sa_partners_client, created_resources, [approver_user_id, second_approver_user_id]
        )
        _, chain = await _chain(sa_partners_client, pid)
        first, second = _names(chain)

    async with async_step("[1/5] The creator sees 0 / 2 approved and no Partner actions") as s:
        await admin.open_partner_by_id(pid)
        s.check("progress", (0, 2), await admin.approval_progress())
        s.check("Partner actions (creator)", "<none>", await admin.actions_offered() or "<none>")

    async with async_step("[2/5] ADMIN2 approves: ⋮ → Approve Partner") as s:
        await approver.open_partner_by_id(pid)
        s.check(
            "Partner actions (ADMIN2)",
            [L.ACTION_APPROVE_PARTNER, L.ACTION_REJECT_PARTNER],
            await approver.actions_offered(),
        )
        status = await approver.approve_in_chain()
        s.check("POST …/approve", "2xx", status, ok=bool(status) and status < 300)

    async with async_step(
        "[3/5] ADMIN2 sees 1 / 2 approved, the partner still Pending, nothing left to approve",
        soft=gaps,
    ) as s:
        await approver.open_partner_by_id(pid)
        s.check("progress", (1, 2), await approver.wait_approval_progress((1, 2)))
        s.check(
            "chain",
            [(first, "Approved"), (second, "Pending")],
            await approver.approval_chain_entries(),
        )
        s.check("status", "Pending", await approver.wait_status(("Pending",)))
        s.check(
            "Partner actions (ADMIN2, after)",
            "<none>",
            await approver.actions_offered() or "<none>",
        )

    async with async_step("[4/5] The creator sees the same: 1 / 2, Pending", soft=gaps) as s:
        await admin.open_partner_by_id(pid)
        s.check("progress", (1, 2), await admin.wait_approval_progress((1, 2)))
        s.check("status", "Pending", await admin.wait_status(("Pending",)))

    async with async_step(
        "[5/5] Stored: pending, ADMIN2 approved / ADMIN3 pending; a 2nd approve by ADMIN2 is refused",
        soft=gaps,
    ) as s:
        data, chain = await _chain(sa_partners_client, pid)
        s.check("status (API)", "pending", data.get("status"))
        s.check("decisions (API)", ["approved", "pending"], [c.get("decision") for c in chain])
        s.check("approvedAt (API)", "<absent>", data.get("approvedAt") or "<absent>")
        again = await sa_approver_client.raw_approve_partner(pid)
        s.check("ADMIN2 approves again", 400, again.status_code)

    assert not gaps, "Partial-approval gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: 1 of 2 approvals left the partner Pending")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_006(
    sa_partners_client,
    sa_approver_client,
    approver_user_id,
    second_approver_user_id,
    make_page,
    make_second_approver_page,
    created_resources,
):
    """PARTNER_UI_SA_PARTNER_MODULE_006: the last approver approves — the partner turns Active.

    ADMIN2 has approved (API setup); ADMIN3 approves in the UI. Steps 3–4 soft-collect.
    """
    _require(approver_user_id, second_approver_user_id)
    admin = make_page(PartnerDetailPage)
    last = make_second_approver_page(PartnerDetailPage)
    gaps: list[str] = []

    async with async_step("Setup: a chain of 2 where ADMIN2 has already approved (API)"):
        pid, _ = await _pending_partner(
            sa_partners_client, created_resources, [approver_user_id, second_approver_user_id]
        )
        r = await sa_approver_client.raw_approve_partner(pid)
        assert r.status_code < 300, f"precondition: ADMIN2 approve — {r.status_code} {r.text}"
        _, chain = await _chain(sa_partners_client, pid)
        first, second = _names(chain)

    async with async_step("[1/4] ADMIN3 sees 1 / 2 approved and is offered Approve / Reject") as s:
        await last.open_partner_by_id(pid)
        s.check("progress", (1, 2), await last.approval_progress())
        s.check(
            "Partner actions (ADMIN3)",
            [L.ACTION_APPROVE_PARTNER, L.ACTION_REJECT_PARTNER],
            await last.actions_offered(),
        )

    async with async_step("[2/4] ADMIN3 approves: ⋮ → Approve Partner") as s:
        status = await last.approve_in_chain()
        s.check("POST …/approve", "2xx", status, ok=bool(status) and status < 300)

    async with async_step(
        "[3/4] The partner is Active: 2 / 2 approved, both Approved (ADMIN3 + creator view)",
        soft=gaps,
    ) as s:
        await last.open_partner_by_id(pid)
        s.check("status (ADMIN3)", "Active", await last.wait_status(("Active",)))
        s.check("progress (ADMIN3)", (2, 2), await last.wait_approval_progress((2, 2)))
        s.check(
            "chain",
            [(first, "Approved"), (second, "Approved")],
            await last.approval_chain_entries(),
        )
        await admin.open_partner_by_id(pid)
        s.check("status (creator)", "Active", await admin.wait_status(("Active",)))
        s.check("progress (creator)", (2, 2), await admin.approval_progress())

    async with async_step(
        "[4/4] Stored: active, approved by ADMIN3, approvedAt set", soft=gaps
    ) as s:
        data, chain = await _chain(sa_partners_client, pid)
        s.check("status (API)", "active", data.get("status"))
        s.check("decisions (API)", ["approved", "approved"], [c.get("decision") for c in chain])
        s.check("approvedBy (API)", second_approver_user_id, data.get("approvedBy"))
        s.check(
            "approvedAt (API)", "<set>", data.get("approvedAt"), ok=bool(data.get("approvedAt"))
        )

    assert not gaps, "Final-approval gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the last approval turned the partner Active")
