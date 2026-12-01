"""SA Partner Module — add a portal user (member) to a partner (UI, stgsa).

PARTNER_UI_SA_PARTNER_MODULE_014 — from the SA Partner Detail → Members tab, an
SA adds a portal user to an active partner and the new user appears in the Portal
Users list with the Active status.

Scope note: the Members tab exposes only "Add User" (create) + per-row "Reset
Password". There is NO member deactivate/reactivate/suspend control on this build
(verified live 2026-08-03), so the deactivate/reactivate half of this feature is
not automatable — this TC covers the buildable positive path (add + verify).
"""

import re
import uuid

import pytest
from loguru import logger

from locators.blazeup.admin.partner_detail_locators import PartnerDetailLocators
from locators.blazeup.admin.partner_detail_locators import PartnerDetailLocators as L
from pages.blazeup.admin.partner_detail_page import PartnerDetailPage
from pages.blazeup.partner.directory_page import PartnerDirectoryPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from pytest_support.seeding import seed_partner
from utils.data_factory import make_partner, make_partner_user, unique_email
from utils.log_helper import async_step
from utils.partner_portal import (
    fixed_member_session,
    partner_login,
    portal_client,
    require_login_password,
)

# Cap on the lockout discovery loop (measured threshold: 4 — OQ-28, see PARTNER_USERS_015).
_LOCKOUT_PROBE_MAX = 8
_WRONG_PASSWORD = "QA-AUTO WrongPassword!123"


def _throwaway_password() -> str:
    """A random staging-only password for a throwaway portal user (never logged)."""
    return "Qa!" + uuid.uuid4().hex[:12] + "9"


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_014(sa_partners_client, make_page, created_resources):
    """PARTNER_UI_SA_PARTNER_MODULE_014: add a portal user (member) to a partner.

    Seeds a throwaway partner already approved to Active, opens the Members tab
    (empty), invites a portal user ("Invite Portal User": no password — the user sets it
    from the emailed one-time link), and confirms the new user appears as a Pending row
    and the Portal Users count reflects it.

    The partner is created and approved through the API, by the QA approver
    (``seed_partner`` → approval library). Since the approval-chain redesign a Pending
    partner's "⋮ → Approve" is shown only to its ASSIGNED approver, and the creating
    admin can never be one — the old UI approve step timed out (BUG-UI-013, closed
    2026-10-15 as not a bug). Approval is a precondition here, not what is under test.
    """
    detail = make_page(PartnerDetailPage)
    company = "QA-AUTO Member " + unique_email().split("@")[0].split("+")[1]
    member_email = unique_email()

    async with async_step("Setup: seed an Active partner (API, QA approver) and open its detail"):
        # seed_partner registers the deletion at creation time; deleting the partner also
        # removes the portal user added below, so one cleanup covers both.
        await seed_partner(
            sa_partners_client,
            created_resources.add,
            approve=True,
            payload=make_partner(name=company),
        )
        await detail.open_partner(company, status="Active")
        logger.info("SETUP → partner {} is Active", company)

    async with async_step("[1/3] The Members tab shows the Portal Users list (empty)") as s:
        await detail.open_members()
        await s.check_visible("'Portal Users' list", detail.members_heading())
        # The OR here is legitimate — the control is labelled differently when the list
        # is empty — but it is asserted on the BUTTONS, not on a scan of the page text.
        await s.check_visible("'Add User' / 'Add First User' button", detail.add_user_button())

    async with async_step("[2/3] Invite a portal user → 'Invitation sent to …'") as s:
        result = await detail.add_portal_user(first="Qa", last="Auto", email=member_email)
        toast = PartnerDetailLocators.MEMBER_CREATED_TOAST
        s.check(
            "confirmation", toast, toast if toast in result else result[:120], ok=toast in result
        )

    async with async_step("[3/3] The new user appears as a Pending row") as s:
        row = detail.member_row(member_email)
        visible = await s.check_visible(f"row for {member_email}", row)
        assert visible, "the new portal user must appear in the list"  # its text is read below
        row_text = " ".join((await row.inner_text()).split())
        s.check("row status", "contains 'Pending'", row_text, ok="Pending" in row_text)
        heading = " ".join((await detail.members_heading().inner_text()).split())
        s.check("Portal Users heading", "contains '(1)'", heading, ok="(1)" in heading)

    logger.info("RESULT: SA invited a portal user; it appears Pending in the Portal Users list")


async def _seeded_partner_with_members(
    sa_partners_client, created_resources, count: int, *, need_login: bool = True
):
    """An Active throwaway partner (API, QA approver) with *count* Viewer portal users.

    Invited users are ``pending_activation`` and activate only from the emailed link, so
    ``need_login=True`` (a test that signs in as them) reports BLOCKED — manual test.
    ``need_login=False`` returns the pending users (email + id, no password).
    """
    company = "QA-AUTO Members " + unique_email().split("@")[0].split("+")[1]
    created = await seed_partner(
        sa_partners_client, created_resources.add, approve=True, payload=make_partner(name=company)
    )
    members = []
    for _ in range(count):
        invited = await sa_partners_client.invite_partner_user(
            make_partner_user(created.partner_id, role="viewer")
        )
        members.append(
            {
                "email": invited.data.get("email"),
                "password": require_login_password(invited.data) if need_login else None,
                "id": invited.data.get("userId"),
            }
        )
    assert all(m["email"] for m in members), "an invite returned no email"
    return company, members


async def _test_member(sa_partners_client, settings, partner_profile) -> dict:
    """The shared Channel partner's fixed Viewer test member, reset by SA (enable → unlock →
    new temp password). Costs no invite; each TC may disable / lock / re-password it, the
    next one starts clean. Lives on the partner the portal UI logs in to."""
    if not partner_profile.get("id"):
        pytest.skip("BLOCKED: the shared partner's id could not be read")
    session = await fixed_member_session(
        sa_partners_client, settings, role="viewer", partner="channel"
    )
    await session.portal.close()  # the TCs sign in themselves
    return {"email": session.email, "password": session.password, "id": session.user_id}


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_020(partner_profile, make_page):
    """PARTNER_UI_SA_PARTNER_MODULE_020: the Members row offers the actions its state allows.

    Active user → Reset Password / Unlock / Disable. Suspended user → Enable only (nothing
    else can be done to a disabled account until it is re-enabled). An invitation (Pending /
    Invite expired) → Resend invitation / Cancel invitation.

    Read-only, on the shared partner's existing members: since the KYB/KYC invite flow
    (2026-11-02) a fresh member stays Pending until it activates from the emailed link, and a
    Pending user cannot be disabled (409) — so a throwaway partner can no longer be seeded
    with an Active and a Suspended member.
    """
    if not partner_profile.get("id"):
        pytest.skip("BLOCKED: the shared partner's id could not be read")
    detail = make_page(PartnerDetailPage)

    async with async_step("Setup: open the shared partner's Members tab"):
        await detail.open_partner_by_id(partner_profile["id"])
        await detail.open_members()

    cases = (
        (
            "[1/3] An Active user: Reset Password / Unlock / Disable",
            (L.MEMBER_STATUS_ACTIVE,),
            [L.MEMBER_ACTION_RESET, L.MEMBER_ACTION_UNLOCK, L.MEMBER_ACTION_DISABLE],
        ),
        (
            "[2/3] A Suspended user: Enable only",
            (L.MEMBER_STATUS_SUSPENDED,),
            [L.MEMBER_ACTION_ENABLE],
        ),
        (
            "[3/3] An invitation (Pending / Invite expired): Resend / Cancel invitation",
            L.MEMBER_INVITE_STATUSES,
            ["Resend invitation", L.MEMBER_ACTION_CANCEL_INVITE],
        ),
    )
    for title, statuses, expected in cases:
        async with async_step(title) as s:
            email = await detail.first_member_with_status(*statuses)
            assert email, f"precondition: the shared partner has no member in {statuses}"
            actions = await detail.member_actions(email)
            # "Resend invitation" reads "Resend in Ns" during its 1-minute cooldown.
            actions = [
                "Resend invitation" if re.match(L.MEMBER_ACTION_RESEND_RE, a) else a
                for a in actions
            ]
            s.check(f"actions of {email}", expected, actions)

    logger.info("RESULT: Members actions follow the user's state")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_021(
    settings,
    sa_partners_client,
    partner_profile,
    make_page,
    make_partner_page,
    created_resources,
):
    """PARTNER_UI_SA_PARTNER_MODULE_021: SA disables a portal user (reason required) and re-enables it.

    Runs on the shared partner with its fixed test member, so the portal side can be checked
    too: SA shows "Suspended", the partner's own Team page shows "DEACTIVATED" (two
    domains, two words — accepted as-is), and the user cannot sign in until re-enabled.
    """
    if not partner_profile.get("id"):
        pytest.skip("BLOCKED: the shared partner's id could not be read")
    detail = make_page(PartnerDetailPage)
    team = make_partner_page(PartnerDirectoryPage)
    anon = portal_client(settings, app_origin=str(settings.partner_base_url))
    created_resources.add(anon.close)

    async with async_step(
        "Setup: the shared partner's test member (reset by SA); open its Members tab"
    ) as s:
        member = await _test_member(sa_partners_client, settings, partner_profile)
        email, password = member["email"], member["password"]
        resp = await partner_login(anon, email, password)
        s.check("member login (before)", 200, resp.status_code)
        await detail.open_partner_by_id(partner_profile["id"])
        await detail.open_members()

    async with async_step("[1/4] Disable without a reason is not allowed") as s:
        await detail.click_member_action(email, L.MEMBER_ACTION_DISABLE)
        enabled = await detail.member_confirm_enabled(L.MEMBER_ACTION_DISABLE)
        s.check("'Disable' with an empty reason", "disabled", "enabled" if enabled else "disabled")

    async with async_step("[2/4] Disable with a reason → Suspended; the user cannot sign in") as s:
        await detail.fill_member_reason("QA-AUTO _021: disable a throwaway member")
        await detail.confirm_member_dialog(L.MEMBER_ACTION_DISABLE)
        s.check(
            "SA status",
            L.MEMBER_STATUS_SUSPENDED,
            await detail.wait_member_status(email, L.MEMBER_STATUS_SUSPENDED),
        )
        resp = await partner_login(anon, email, password)
        s.check(
            "member login (disabled)",
            "refused (4xx)",
            resp.status_code,
            ok=400 <= resp.status_code < 500,
        )

    async with async_step("[3/4] The partner's Team page shows the member DEACTIVATED") as s:
        shell = make_partner_page(PartnerShellPage)
        await shell.open("directory")
        await shell.wait_ready("directory")
        await team.wait_table()
        await team.search(email)
        s.check("portal status", "DEACTIVATED", await team.wait_row_status(email, "DEACTIVATED"))

    async with async_step("[4/4] Enable (reason optional) → Active; the user signs in again") as s:
        await detail.click_member_action(email, L.MEMBER_ACTION_ENABLE)
        enabled = await detail.member_confirm_enabled(L.MEMBER_ACTION_ENABLE)
        s.check("'Enable' with no reason", "enabled", "enabled" if enabled else "disabled")
        await detail.confirm_member_dialog(L.MEMBER_ACTION_ENABLE)
        s.check(
            "SA status",
            L.MEMBER_STATUS_ACTIVE,
            await detail.wait_member_status(email, L.MEMBER_STATUS_ACTIVE),
        )
        resp = await partner_login(anon, email, password)
        s.check("member login (enabled)", 200, resp.status_code)

    logger.info("RESULT: SA disabled and re-enabled portal user {}", email)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_022(
    settings, sa_partners_client, partner_profile, make_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_022: SA unlocks a locked portal user.

    The user is locked first by wrong passwords (the threshold is measured, not assumed —
    OQ-28), then even the right password is refused. One click on Unlock (no confirm —
    accepted as-is) and the right password works again. The effect is the proof: Unlock
    on an unlocked user also "succeeds".
    """
    detail = make_page(PartnerDetailPage)
    anon = portal_client(settings, app_origin=str(settings.partner_base_url))
    created_resources.add(anon.close)

    async with async_step(
        "Setup: the shared partner's test member (reset by SA); open its Members tab"
    ) as s:
        member = await _test_member(sa_partners_client, settings, partner_profile)
        resp = await partner_login(anon, member["email"], member["password"])
        s.check("member login (before)", 200, resp.status_code)
        await detail.open_partner_by_id(partner_profile["id"])
        await detail.open_members()

    async with async_step(
        "[1/3] Wrong passwords lock the user; then the right one is refused"
    ) as s:
        locked_at = None
        for attempt in range(1, _LOCKOUT_PROBE_MAX + 1):
            resp = await partner_login(anon, member["email"], _WRONG_PASSWORD)
            if "too many failed" in resp.text.lower():
                locked_at = attempt
                break
        s.check(
            "locked after N wrong passwords",
            f"N <= {_LOCKOUT_PROBE_MAX}",
            locked_at,
            ok=bool(locked_at),
        )
        assert locked_at, "precondition: the user could not be locked"
        resp = await partner_login(anon, member["email"], member["password"])
        s.check(
            "login with the right password (locked)",
            "refused",
            resp.status_code,
            ok=resp.status_code != 200,
        )

    async with async_step("[2/3] SA clicks Unlock on the user's row") as s:
        status = await detail.unlock_member(member["email"])
        s.check("unlock request", "2xx", status, ok=status is not None and 200 <= status < 300)
        s.check("status", L.MEMBER_STATUS_ACTIVE, await detail.member_status(member["email"]))

    async with async_step("[3/3] The right password signs in again") as s:
        resp = await partner_login(anon, member["email"], member["password"])
        s.check("member login (unlocked)", 200, resp.status_code)

    logger.info(
        "RESULT: SA unlocked {} (locked after {} wrong passwords)", member["email"], locked_at
    )


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_023(sa_partners_client, make_page, created_resources):
    """PARTNER_UI_SA_PARTNER_MODULE_023: SA Invite Portal User refuses bad input with a reason, keeps the role.

    Empty required fields are caught in the form ("Required", no request). A malformed
    email and an email that is already a user reach the API (400 / 409) and its message is
    shown (inline in the form since 2026-11-04, a toast before). Steps 2-3 soft-collect. A valid user with Role = Finance is listed as Finance, Pending. There is no
    password field any more (the user sets it from the emailed link, 2026-11-02).
    """
    detail = make_page(PartnerDetailPage)

    async with async_step("Setup: Active partner + 1 invited user (API); open its Members tab"):
        company, (existing,) = await _seeded_partner_with_members(
            sa_partners_client, created_resources, 1, need_login=False
        )
        await detail.open_partner(company, status="Active")
        await detail.open_members()

    async with async_step("[1/4] Empty form → 'Required' on each field, nothing sent") as s:
        await detail.open_add_user()
        status = await detail.submit_add_user()
        s.check("invite request", "<not sent>", status, ok=status is None)
        s.check(
            "inline 'Required' messages",
            ">= 3",
            await detail.add_user_inline_errors(),
            ok=await detail.add_user_inline_errors() >= 3,
        )

    cases = (
        ("[2/4] A malformed email", "not-an-email", 400, "email must be an email"),
        # The 409 reason reads "This email can't be invited." since 2026-11-04 (it named
        # the email as already a user before) — no longer says whether the user exists.
        ("[3/4] An email that is already a user", existing["email"], 409, "can't be invited"),
    )
    gaps: list[str] = []
    for title, email, code, message in cases:
        async with async_step(f"{title} → {code} and the reason is shown", soft=gaps) as s:
            await detail.fill_add_user("QA", "Negative", email)
            # ONE click, as a user would: on 2026-11-04 the first click after the empty
            # submit only cleared the 'Required' hints and sent nothing (a second click
            # sent it) — that is the defect this step reports, so no retry here.
            status = await detail.submit_add_user()
            s.check("invite request", code, status)
            shown = await detail.wait_add_user_message(message)
            s.check("reason shown", f"<contains '{message}'>", shown, ok=message in shown)

    async with async_step(
        "[4/4] A valid user with Role = Finance → listed as Finance, Pending"
    ) as s:
        await detail.reopen_members()  # a fresh form — the refused one stays open otherwise
        email = unique_email()
        await detail.add_portal_user("QA", "Finance", email, role="Finance")
        s.check("role", "Finance", await detail.member_role(email))
        s.check("status", "Pending", await detail.member_status(email))

    assert not gaps, "Invite Portal User gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: SA Add User validates input and keeps the chosen role")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_024(
    settings, sa_partners_client, partner_profile, make_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_024: SA resets a portal user's password from the Members tab.

    Reset Password runs at once (no confirm — accepted as-is) and shows the new password in
    an inline panel; the old password stops working and the new one signs in.
    """
    detail = make_page(PartnerDetailPage)
    anon = portal_client(settings, app_origin=str(settings.partner_base_url))
    created_resources.add(anon.close)

    async with async_step(
        "Setup: the shared partner's test member that signs in; open Members"
    ) as s:
        member = await _test_member(sa_partners_client, settings, partner_profile)
        resp = await partner_login(anon, member["email"], member["password"])
        s.check("member login (old password)", 200, resp.status_code)
        await detail.open_partner_by_id(partner_profile["id"])
        await detail.open_members()

    async with async_step("[1/3] Reset Password → the panel shows a new password") as s:
        new_password = await detail.reset_member_password(member["email"])
        s.check("new password", "<shown>", "***" if new_password else None, ok=bool(new_password))
        s.check("differs from the old one", True, new_password != member["password"])
        assert new_password, "no new password was shown"

    async with async_step("[2/3] The old password no longer signs in") as s:
        resp = await partner_login(anon, member["email"], member["password"])
        s.check(
            "login (old password)",
            "refused (4xx)",
            resp.status_code,
            ok=400 <= resp.status_code < 500,
        )

    async with async_step("[3/3] The new password signs in") as s:
        resp = await partner_login(anon, member["email"], new_password)
        s.check("login (new password)", 200, resp.status_code)

    logger.info("RESULT: SA reset {}'s password from the UI", member["email"])


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_018(
    channel_portal, sa_partners_client, make_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_018: SA re-sends a portal user's invitation from the Members tab.

    The plan's case is an EXPIRED invite, which only exists 72 h after it was sent — so every
    run invites a fresh user (the shared Channel partner's admin, portal API: SA invites are
    rate-limited) and re-sends THAT invitation (team decision 2026-11-04). Covers the
    60-second cooldown, the confirm, the resend itself and the renewed expiry. The
    invitation is cancelled afterwards. Steps 3–4 soft-collect.
    """
    portal, partner_id, _ = channel_portal
    detail = make_page(PartnerDetailPage)
    email = unique_email()
    gaps: list[str] = []

    async with async_step("Setup: a fresh invitation on the Channel partner; open its Members tab"):
        resp = await portal.invite_team_member(
            {"email": email, "firstName": "QA", "lastName": "Resend", "role": "viewer"}
        )
        user = resp.json().get("data", resp.json())
        user_id = user.get("userId") or user.get("_id") or user.get("id")
        assert user_id, f"precondition: the invite returned no user id — {user}"
        created_resources.add(
            lambda: sa_partners_client.cancel_partner_user_invitation(user_id, expected_status=None)
        )
        first_expiry = user.get("invitationExpiresAt")
        await detail.open_partner_by_id(partner_id)
        await detail.open_members()

    async with async_step(
        "[1/4] A fresh invitation: Pending, Resend locked by its countdown, Cancel available"
    ) as s:
        s.check("status", L.MEMBER_STATUS_PENDING, await detail.member_status(email))
        buttons = dict(await detail.member_buttons(email))
        cooldown = next((b for b in buttons if re.match(L.MEMBER_RESEND_COOLDOWN_RE, b)), None)
        s.check(
            "Resend",
            "'Resend in Ns', disabled",
            buttons,
            ok=bool(cooldown) and buttons.get(cooldown) is False,
        )
        s.check(
            f"{L.MEMBER_ACTION_CANCEL_INVITE} enabled",
            True,
            buttons.get(L.MEMBER_ACTION_CANCEL_INVITE),
        )

    async with async_step(
        "[2/4] After the cooldown: Resend → a confirm naming the user; Cancel sends nothing"
    ) as s:
        s.check("Resend ready within 90 s", True, await detail.wait_resend_ready(email))
        text = await detail.open_resend(email)
        s.check(
            "dialog",
            "<a new link; the previous one stops working>",
            text,
            ok="new link" in text and "stop working" in text,
        )
        sent: list[str] = []
        detail.page.on(
            "request",
            lambda r: sent.append(r.url)
            if r.method == "POST" and r.url.endswith("/resend-invitation")
            else None,
        )
        await detail.cancel_resend()
        s.check("resend request after Cancel", "<none>", sent or "<none>", ok=not sent)

    async with async_step(
        "[3/4] Resend → 'New invitation sent to …', still Pending, cooldown again", soft=gaps
    ) as s:
        await detail.open_resend(email)
        status = await detail.confirm_resend()
        s.check(
            "POST …/resend-invitation", "2xx", status, ok=status is not None and 200 <= status < 300
        )
        toast = await detail.wait_toast_containing(L.MEMBER_RESEND_TOAST)
        s.check("toast", f"{L.MEMBER_RESEND_TOAST} {email}.", toast, ok=email in toast)
        s.check("status", L.MEMBER_STATUS_PENDING, await detail.member_status(email))
        buttons = dict(await detail.member_buttons(email))
        again = next((b for b in buttons if re.match(L.MEMBER_RESEND_COOLDOWN_RE, b)), None)
        s.check(
            "Resend after resending",
            "'Resend in Ns', disabled",
            buttons,
            ok=bool(again) and buttons.get(again) is False,
        )

    async with async_step(
        "[4/4] The invitation is renewed (later expiry), still pending", soft=gaps
    ) as s:
        users = await sa_partners_client.list_partner_users(partner_id=partner_id, limit=100)
        row = next((u for u in users.data or [] if u.get("email") == email), {})
        s.check("status (API)", "pending_activation", row.get("status"))
        expiry = row.get("invitationExpiresAt")
        s.check(
            "invitationExpiresAt (API)",
            f"> {first_expiry}",
            expiry,
            ok=bool(expiry) and bool(first_expiry) and str(expiry) > str(first_expiry),
        )

    assert not gaps, "Resend-invitation gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: SA re-sent {}'s invitation with a renewed link", email)
