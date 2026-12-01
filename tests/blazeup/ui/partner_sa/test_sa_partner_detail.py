"""SA Partner Module — SA Partner Detail page (UI, stgsa SA Dashboard).

PARTNER_UI_SA_PARTNER_MODULE_013 — the SA-side Partner Detail page loads with its
tabs (Overview / Deals / Commission / Members), the partner-info + Tier & Performance
+ Territory Assignments sections, and — for the Pending partner it onboards — the
Approval-chain panel without the Partner-actions menu. Self-seeds a throwaway partner
via "Onboard Partner" (the Directory list is unreliable on staging).
"""

import pytest
from loguru import logger

from pages.blazeup.admin.partner_detail_page import PartnerDetailPage
from utils.data_factory import partner_name, unique_email
from utils.log_helper import async_step
from utils.ui_cleanup import resolve_partner_id_by_name


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_013(
    sa_cleanup, sa_partners_client, assign_qa_approver, make_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_013: the SA Partner Detail page loads.

    Onboards a throwaway partner, opens its detail, and confirms the detail chrome
    renders: the Overview/Deals/Commission/Members tabs, the Tier & Performance +
    Territory Assignments sections, the partner info (id + type + tier), and the header
    as a Pending partner shows it. Read-only load check (empty-safe).

    Header rule since the approval-chain redesign (confirmed 2026-10-15): the ⋮ "Partner
    actions" menu shows on a PENDING partner only to the SA assigned as its approver. The
    test logs in as the creating admin, which the chain never allows as approver — so the
    expected header is the Approval-chain panel ("0 / N approved") and NO ⋮. Until
    2026-10-14 this step asserted the ⋮ was visible, which belonged to the old
    "⋮ → Approve" flow.

    The chain is pinned per record (1 approver = the QA approver), never left to the
    global Partner setting: on 2026-10-21 that setting was 0, so a UI-onboarded partner
    came up with the chain OFF ("any SA user, including whoever created it, can approve")
    and the creator saw the ⋮ — see pytest_support.approval for why automation never
    relies on a chain of 0.
    """
    detail = make_page(PartnerDetailPage)
    company = partner_name("Detail")
    email = unique_email()

    async with async_step("Setup: onboard a throwaway partner and open its detail"):
        await detail.open_directory()
        await detail.onboard_partner(company, email)
        # Register cleanup as soon as the record exists (before the assertions) so the
        # throwaway partner is removed even when a later step fails. The UI never exposes
        # the partner's `_id`, so cleanup resolves it from this unique company name.
        created_resources.add(lambda: sa_cleanup.delete_partner_by_name(company))
        # Pin the chain to the QA approver (independent of the global setting).
        partner_id = await resolve_partner_id_by_name(sa_partners_client, company)
        assert partner_id, f"precondition: the onboarded partner {company!r} must be found"
        assert await assign_qa_approver(partner_id, kind="partner"), (
            "precondition: the approval chain must be pinned to the QA approver"
        )
        await detail.open_partner(company)

    async with async_step("[1/3] The detail tabs render") as s:
        await s.check_all_visible("tabs", PartnerDetailPage.TABS, detail.tab)

    async with async_step("[2/3] The Overview sections + partner info render") as s:
        await s.check_all_visible("sections", PartnerDetailPage.SECTIONS, detail.section)
        # Anchored to elements: "Channel" and the PAR- code render as their own text
        # nodes (probed live 2026-08-10), so an exact/regex match proves the field is
        # present rather than proving the word occurs somewhere in <main>.
        for label, loc in (
            (f"company name '{company}'", detail.info_value(company)),
            ("Type 'Channel'", detail.info_value("Channel")),
            ("partner ID (PAR-…)", detail.partner_code()),
        ):
            await s.check_visible(label, loc)

    async with async_step(
        "[3/3] Pending partner: Approval chain shown, no Partner actions for a non-assigned SA"
    ) as s:
        await s.check_visible("Approval chain panel", detail.approval_chain_panel())
        progress = await detail.approval_progress()
        s.check(
            "approval progress",
            "0 / N approved (N >= 1)",
            f"{progress[0]} / {progress[1]}" if progress else None,
            ok=progress is not None and progress[0] == 0 and progress[1] >= 1,
        )
        # Hidden for an SA who is not the assigned approver — the creating admin never is.
        await s.check_visible("'Partner actions' ⋮", detail.actions_button(), visible=False)

    logger.info("RESULT: SA Partner Detail loads with tabs, sections, info, and approval chain")
