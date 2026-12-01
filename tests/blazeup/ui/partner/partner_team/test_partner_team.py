"""Partner Portal — Directory / Team (UI).

PARTNER_UI_PARTNER_TEAM_001 — invite a team member: the dialog captures email + name +
                              role (no password — the member sets it from the emailed
                              link), the invite is sent, the member is listed PENDING
                              with its role, and Cancel invitation removes it.
PARTNER_UI_PARTNER_TEAM_004 — the summary cards match the list.
PARTNER_UI_PARTNER_TEAM_005 — Group By / Filter / Search narrow the list correctly.
PARTNER_UI_PARTNER_TEAM_006 — a member's ⋮ menu offers the actions its state allows.
PARTNER_UI_PARTNER_TEAM_007 — the admin disables and re-enables a member.
PARTNER_UI_PARTNER_TEAM_008 — the admin resets a member's password.
PARTNER_UI_PARTNER_TEAM_009 — Add member refuses bad input, and says why.
PARTNER_UI_PARTNER_TEAM_010 — Reset Password from the Member details drawer works in one click.
PARTNER_UI_PARTNER_TEAM_011 — a non-admin member cannot manage the team.
PARTNER_UI_PARTNER_TEAM_012 — the admin unlocks a locked-out member.
PARTNER_UI_PARTNER_TEAM_013 — Add member with a chosen role (Sales) → listed SALES, PENDING.
PARTNER_UI_PARTNER_TEAM_014 — column sorting orders the list both ways.
PARTNER_UI_PARTNER_TEAM_015 — paging: 20 per page, Go to page, last page.
PARTNER_UI_PARTNER_TEAM_016 — combined filters, kept across a reload.
PARTNER_UI_PARTNER_TEAM_017 — the Member drawer shows what the API returned.
PARTNER_UI_PARTNER_TEAM_018 — a disabled member's open session is thrown out.
PARTNER_UI_PARTNER_TEAM_019 — more than 100 members: SA and the portal still list them all.

_007 / _008 / _010 / _012 / _018 act on the Channel partner's fixed Viewer TEST MEMBER
(``test_members`` in config/blazeup/config.yaml), which SA resets first — enable → unlock →
new temp password — through the API, so the portal admin's own session is untouched and
each TC starts clean; nothing they do touches any other member. _004 / _005 / _006 only read.

CLEANUP: an invite that was never activated is removed with "Cancel invitation" (portal
⋮ menu, or ``POST /v1/sa/partner-users/:id/cancel-invitation``) — since 2026-11-01 every
invite is such a pending user, so _001 / _013 leave nothing behind. A member that has
signed in once cannot be deleted (there is no endpoint) — and a fresh invitee cannot sign
in without the e-mailed activation link (KYB/KYC flow, 2026-11-02) — which is why the tests
that need a signed-in member reuse the fixed test member instead.
"""

import re

import pytest
from loguru import logger

from locators.blazeup.admin.partner_detail_locators import PartnerDetailLocators as SAL
from locators.blazeup.partner.directory_locators import PartnerDirectoryLocators as L
from pages.blazeup.admin.partner_detail_page import PartnerDetailPage
from pages.blazeup.partner.directory_page import PartnerDirectoryPage
from pages.blazeup.partner.login_page import PartnerLoginPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from utils.data_factory import make_partner_user, unique_email
from utils.log_helper import async_step
from utils.login_helpers import login_ui
from utils.partner_portal import fixed_member_session, partner_login, portal_client
from utils.sorting import icu_sort_key
from utils.test_members import members_of

# Lockout discovery cap (measured threshold 4 — OQ-28, see PARTNER_USERS_015).
_LOCKOUT_PROBE_MAX = 8
_WRONG_PASSWORD = "QA-AUTO WrongPassword!123"
# Both list pages fetch ONE request with limit=100 (probed 2026-10-29), so a team just
# above that is the case that shows whether anyone is cut off. TEAM_019 tops the shared
# partner up to this many users with invitations, and cancels them afterwards.
_BIG_TEAM = 105

_EMAIL_COLUMN = 4
_MENU_ACTIVE = {L.ACTION_VIEW, L.ACTION_RESET, L.ACTION_UNLOCK, L.ACTION_DISABLE}
_MENU_DEACTIVATED = {L.ACTION_VIEW, L.ACTION_RESET, L.ACTION_UNLOCK, L.ACTION_ENABLE}
_MENU_SELF = {L.ACTION_VIEW, L.ACTION_RESET, L.ACTION_UNLOCK}


def _contiguous(values: list[str]) -> bool:
    """True when equal values sit in one block each (what a grouping produces)."""
    blocks = [v for i, v in enumerate(values) if i == 0 or v != values[i - 1]]
    return len(blocks) == len(set(blocks))


async def _team_page(make_partner_page) -> PartnerDirectoryPage:
    shell = make_partner_page(PartnerShellPage)
    await shell.open("directory")
    await shell.wait_ready("directory")
    team = make_partner_page(PartnerDirectoryPage)
    await team.wait_table()
    return team


async def _team_member(sa_partners_client, settings, partner_profile) -> dict:
    """The Channel partner's fixed Viewer test member, reset by SA — the TC's own member.

    Reset = enable → unlock → new temp password (``member_session``), so a TC may disable,
    lock or re-password it freely: the next TC starts clean. Costs no invite (staging caps
    them, and a fresh invitee cannot sign in without the e-mailed activation link).
    """
    if not partner_profile.get("id"):
        pytest.skip("BLOCKED: the shared partner's id could not be read")
    session = await fixed_member_session(
        sa_partners_client, settings, role="viewer", partner="channel"
    )
    await session.portal.close()  # the TCs sign in themselves
    found = members_of("channel", settings.provision_admin_email or "", role="viewer")
    if found[0].partner_id != partner_profile["id"]:
        pytest.skip(
            "BLOCKED: test_members.channel is not the partner the portal UI logs in to "
            f"({found[0].partner_id} vs {partner_profile['id']})"
        )
    logger.info("SETUP: fixed test member {} reset by SA", session.email)
    return {"email": session.email, "password": session.password, "id": session.user_id}


async def _drop_invite(team, sa_partners_client, email: str, invite: dict) -> None:
    """Cleanup: cancel *email*'s invitation — by id (SA API) when the invite returned one,
    else from its row menu. Best-effort: a step already cancelled it in the normal case."""
    data = invite.get("data", invite) if isinstance(invite.get("data", invite), dict) else {}
    user_id = data.get("userId") or data.get("_id") or data.get("id")
    try:
        if user_id:
            await sa_partners_client.cancel_partner_user_invitation(user_id, expected_status=None)
            return
        await team.reset_view()
        await team.search(email)
        if await team.member_row(email).count():
            await team.cancel_invitation(email)
    except Exception as exc:  # noqa: BLE001 — cleanup must not mask the test's verdict
        logger.warning("CLEANUP: could not cancel the invitation of {}: {}", email, exc)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_001(make_partner_page, sa_partners_client):
    """PARTNER_UI_PARTNER_TEAM_001: invite a partner team member (invitation sent with role).

    Opens Team, invites a new member through "Add member" (unique email + name, default
    Role), and confirms: no password is asked (the member sets it from the emailed link,
    2026-11-01), the invite toasts "Invitation sent to …", the member is listed PENDING with
    its role, and "Cancel invitation" removes it again — so the run leaves nothing behind.
    """
    shell = make_partner_page(PartnerShellPage)
    directory = make_partner_page(PartnerDirectoryPage)
    email = unique_email()
    invite: dict = {}

    async with async_step("Setup: open the partner Team page"):
        await shell.open("directory")
        await shell.wait_ready("directory")
        await directory.wait_table()

    try:
        async with async_step("[1/5] The member table + 'Add member' render") as s:
            headers = await directory.column_headers()
            missing = [h for h in PartnerDirectoryPage.TABLE_HEADERS if h not in headers]
            s.check("table headers", PartnerDirectoryPage.TABLE_HEADERS, headers, ok=not missing)
            await s.check_visible(
                f"'{PartnerDirectoryPage.INVITE_LABEL}' button", directory.invite_button()
            )

        async with async_step(
            "[2/5] The dialog asks email + name + role, no password, and explains the link"
        ) as s:
            await directory.open_invite()
            await directory.fill_invite(email, "QA", "AutoInvite")
            role = await directory.current_role()
            s.check("Role (default)", L.DEFAULT_ROLE, role)
            s.check("password field", 0, await directory.invite_password_field().count())
            text = await directory.invite_dialog_text()
            s.check(
                "link note",
                f"<contains '{L.INVITE_LINK_NOTE}'>",
                text,
                ok=L.INVITE_LINK_NOTE in text,
            )

        async with async_step("[3/5] Send Invite → 2xx and 'Invitation sent to …'") as s:
            status, invite = await directory.send_invite_response()
            s.check("invite request", "2xx", status, ok=status is not None and 200 <= status < 300)
            toast = await directory.wait_toast(L.INVITE_SENT_TOAST)
            s.check(
                "toast", f"{L.INVITE_SENT_TOAST} {email} …", toast or "<none>", ok=email in toast
            )
            s.check(
                "link expiry",
                f"<mentions '{L.INVITE_EXPIRY_TEXT}'>",
                toast or "<none>",
                ok=L.INVITE_EXPIRY_TEXT in toast.lower(),
            )

        async with async_step("[4/5] The member is listed with its role, status PENDING") as s:
            await directory.reset_view()
            await directory.search(email)
            row = directory.member_row(email)
            await row.wait_for(state="visible", timeout=15_000)
            row_text = " ".join((await row.inner_text()).split())
            s.check("role", role.upper(), row_text, ok=role.upper() in row_text)
            s.check("status", L.STATUS_PENDING, await directory.row_status(email))

        async with async_step("[5/5] Cancel invitation → the member is gone") as s:
            await directory.cancel_invitation(email)
            s.check(
                "row after cancel",
                "<gone>",
                await directory.member_row(email).count(),
                ok=not await directory.member_row(email).count(),
            )
    finally:
        if await directory.member_row(email).count():
            await _drop_invite(directory, sa_partners_client, email, invite)

    logger.info("RESULT: member invited (PENDING, link mailed) and the invitation cancelled")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_004(make_partner_page):
    """PARTNER_UI_PARTNER_TEAM_004: the summary cards match the list.

    "Team members", "Active members" and "Pending invitations" are counts of the list
    below them, so each one is compared with the list's own total (the pager's "of N")
    under the matching Status filter — and the three statuses must add up to the whole.
    """
    team = await _team_page(make_partner_page)

    async with async_step("[1/3] The three summary cards show a number") as s:
        cards = {
            label: await team.card_value(label)
            for label in (L.CARD_TOTAL, L.CARD_ACTIVE, L.CARD_PENDING)
        }
        for label, value in cards.items():
            s.check(label, "<a number>", value, ok=value is not None)
        assert all(v is not None for v in cards.values()), "a summary card has no number"

    async with async_step("[2/3] 'Team members' = the list's total (no filter)") as s:
        total = await team.pager_total()
        s.check(L.CARD_TOTAL, total, cards[L.CARD_TOTAL])

    async with async_step(
        "[3/3] 'Active members' / 'Pending invitations' = the list filtered by that status"
    ) as s:
        by_status = {}
        for status in L.FILTER_STATUSES:
            await team.reset_view()
            await team.apply_filter(status)
            by_status[status] = await team.pager_total()
        s.check(L.CARD_ACTIVE, by_status["Active"], cards[L.CARD_ACTIVE])
        s.check(L.CARD_PENDING, by_status["Pending"], cards[L.CARD_PENDING])
        s.check(
            "Active + Pending + Deactivated",
            cards[L.CARD_TOTAL],
            sum(v or 0 for v in by_status.values()),
        )

    logger.info("RESULT: cards {} match the list ({})", cards, by_status)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_005(make_partner_page, settings):
    """PARTNER_UI_PARTNER_TEAM_005: Group By / Filter / Search narrow the list correctly.

    Grouping does not draw group headers on this build — it orders the rows so each
    role (or status) forms one block, which is what is checked. A search that matches
    nothing must show the empty state rather than an empty table.
    """
    team = await _team_page(make_partner_page)
    own_email = settings.partner_channel_email

    async with async_step("[1/5] Group By Role puts each role in one block") as s:
        await team.group_by("Role")
        roles = await team.column_values(L.COLUMN_ROLE)
        s.check(
            "roles on page 1 form blocks", "<grouped>", roles, ok=bool(roles) and _contiguous(roles)
        )

    async with async_step("[2/5] Group By Status puts each status in one block") as s:
        await team.reset_view()
        await team.group_by("Status")
        statuses = await team.column_values(L.COLUMN_STATUS)
        s.check(
            "statuses on page 1 form blocks",
            "<grouped>",
            statuses,
            ok=bool(statuses) and _contiguous(statuses),
        )

    async with async_step("[3/5] Filter by Status / Role keeps only matching rows") as s:
        for column, value, shown in (
            (L.COLUMN_STATUS, "Deactivated", L.STATUS_DEACTIVATED),
            (L.COLUMN_ROLE, "Admin", "ADMIN"),
        ):
            await team.reset_view()
            await team.apply_filter(value)
            cells = await team.column_values(column)
            s.check(
                f"Filter {value} → every row {shown}",
                shown,
                sorted(set(cells)),
                ok=bool(cells) and set(cells) == {shown},
            )

    async with async_step("[4/5] Search by email, then by name, finds the member") as s:
        await team.reset_view()
        await team.search(own_email)
        rows = await team.row_texts()
        s.check("search by email → rows", 1, len(rows))
        s.check("the row is that member", own_email, rows, ok=any(own_email in r for r in rows))
        # The MEMBER cell is "<avatar initial>\n<name>" — search by the name line only.
        name = (await team.column_values(0))[0].splitlines()[-1].strip() if rows else ""
        await team.reset_view()
        await team.search(name)
        rows = await team.row_texts()
        s.check(
            f"search by name '{name}' → every row has it",
            name,
            len(rows),
            ok=bool(rows) and all(name.lower() in r.lower() for r in rows),
        )
        s.check(
            "…and the member is among them", own_email, rows, ok=any(own_email in r for r in rows)
        )

    async with async_step("[5/5] A search that matches nothing shows the empty state") as s:
        await team.reset_view()
        await team.search("zz-qa-no-such-member-" + unique_email().split("@")[0][-8:])
        await s.check_visible(f"'{L.EMPTY_STATE}'", team.empty_state())
        s.check("rows", 0, await team.member_count())

    logger.info("RESULT: group / filter / search behave")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_006(
    make_partner_page, settings, sa_partners_client, partner_profile
):
    """PARTNER_UI_PARTNER_TEAM_006: a member's ⋮ menu offers the actions its state allows.

    Active member → Disable (no Enable); deactivated member → Enable (no Disable); an
    invitation (PENDING / INVITE EXPIRED) → Resend / Cancel invitation; the signed-in admin's
    own row → neither Disable nor Enable, so nobody can lock themselves out. Read-only: a
    deactivated member is created (SA API) only when the partner has none.
    """
    team = await _team_page(make_partner_page)
    own_email = settings.partner_channel_email

    async with async_step("[1/4] An active member: View / Reset / Unlock / Disable") as s:
        await team.apply_filter("Active")
        emails = [e for e in await team.column_values(_EMAIL_COLUMN) if e != own_email]
        assert emails, "precondition: the partner needs an active member besides the admin"
        items = await team.row_actions(emails[0])
        s.check(
            f"menu of {emails[0]}",
            sorted(_MENU_ACTIVE),
            sorted(items),
            ok=set(items) == _MENU_ACTIVE,
        )

    async with async_step("[2/4] A deactivated member: Enable instead of Disable") as s:
        await team.reset_view()
        await team.apply_filter("Deactivated")
        emails = await team.column_values(_EMAIL_COLUMN) if await team.member_count() else []
        if not emails:
            member = await _team_member(sa_partners_client, settings, partner_profile)
            await sa_partners_client.disable_partner_user(
                member["id"], reason="QA-AUTO TEAM_006 setup"
            )
            await team.reset_view()
            await team.search(member["email"])
            emails = [member["email"]]
        items = await team.row_actions(emails[0])
        s.check(
            f"menu of {emails[0]}",
            sorted(_MENU_DEACTIVATED),
            sorted(items),
            ok=set(items) == _MENU_DEACTIVATED,
        )

    async with async_step(
        "[3/4] An invitation (PENDING / INVITE EXPIRED): View / Resend / Cancel invitation"
    ) as s:
        await team.reset_view()
        await team.apply_filter("Pending")
        email = await team.first_invite_row()
        if not email:
            await team.reset_view()
            email = await team.first_invite_row()
        assert email, "precondition: the partner needs a pending or expired invitation"
        items = await team.row_actions(email)
        resend = [i for i in items if re.match(L.ACTION_RESEND_RE, i)]
        s.check(
            f"menu of {email}",
            [L.ACTION_VIEW, L.ACTION_RESEND, L.ACTION_CANCEL_INVITE],
            items,
            ok=set(items) - set(resend) == {L.ACTION_VIEW, L.ACTION_CANCEL_INVITE}
            and len(resend) == 1,
        )

    async with async_step("[4/4] The admin's own row: no Disable / Enable") as s:
        await team.reset_view()
        await team.search(own_email)
        items = await team.row_actions(own_email)
        s.check("own menu", sorted(_MENU_SELF), sorted(items), ok=set(items) == _MENU_SELF)

    logger.info("RESULT: row menus follow the member's state")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_007(
    make_partner_page, settings, sa_partners_client, partner_profile, created_resources
):
    """PARTNER_UI_PARTNER_TEAM_007: the admin disables and re-enables a member.

    Disable needs a reason (its button stays off until one is typed) and takes effect at
    once: the row reads DEACTIVATED, "Active members" drops by one and the member can no
    longer sign in. Enable (reason optional) reverses all three.
    """
    member = await _team_member(sa_partners_client, settings, partner_profile)
    anon = portal_client(settings, app_origin=str(settings.partner_base_url))
    created_resources.add(anon.close)
    team = await _team_page(make_partner_page)
    email = member["email"]

    async with async_step("Setup: the test member (reset by SA) can sign in; find its row") as s:
        resp = await partner_login(anon, email, member["password"])
        s.check("member login (before)", 200, resp.status_code)
        active_before = await team.card_value(L.CARD_ACTIVE)
        await team.search(email)
        s.check("row status", L.STATUS_ACTIVE, await team.row_status(email))

    async with async_step("[1/4] Disable without a reason is not allowed") as s:
        await team.choose_action(email, L.ACTION_DISABLE)
        enabled = await team.confirm_enabled(L.DISABLE_CONFIRM)
        s.check(
            f"'{L.DISABLE_CONFIRM}' with an empty reason",
            "disabled",
            "enabled" if enabled else "disabled",
        )

    async with async_step("[2/4] Disable with a reason → DEACTIVATED, Active members −1") as s:
        await team.fill_reason("QA-AUTO TEAM_007: disable the test member")
        await team.confirm(L.DISABLE_CONFIRM)
        s.check(
            "row status",
            L.STATUS_DEACTIVATED,
            await team.wait_row_status(email, L.STATUS_DEACTIVATED),
        )
        s.check(L.CARD_ACTIVE, (active_before or 0) - 1, await team.card_value(L.CARD_ACTIVE))

    async with async_step("[3/4] The disabled member cannot sign in") as s:
        resp = await partner_login(anon, email, member["password"])
        s.check(
            "member login (disabled)",
            "refused (4xx)",
            resp.status_code,
            ok=400 <= resp.status_code < 500,
        )
        s.check(
            "message", "<account not active>", resp.text[:120], ok="not active" in resp.text.lower()
        )

    async with async_step(
        "[4/4] Enable (no reason) → ACTIVE, Active members back, sign-in works"
    ) as s:
        await team.choose_action(email, L.ACTION_ENABLE)
        enabled = await team.confirm_enabled(L.ENABLE_CONFIRM)
        s.check(
            f"'{L.ENABLE_CONFIRM}' with no reason",
            "enabled",
            "enabled" if enabled else "disabled",
        )
        await team.confirm(L.ENABLE_CONFIRM)
        s.check("row status", L.STATUS_ACTIVE, await team.wait_row_status(email, L.STATUS_ACTIVE))
        s.check(L.CARD_ACTIVE, active_before, await team.card_value(L.CARD_ACTIVE))
        resp = await partner_login(anon, email, member["password"])
        s.check("member login (enabled)", 200, resp.status_code)

    logger.info("RESULT: member {} disabled and re-enabled from the Team page", email)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_008(
    make_partner_page, settings, sa_partners_client, partner_profile, created_resources
):
    """PARTNER_UI_PARTNER_TEAM_008: the admin resets a member's password.

    Reset asks to confirm, then shows the new temporary password once. The member's old
    password stops working and the new one signs in.
    """
    member = await _team_member(sa_partners_client, settings, partner_profile)
    anon = portal_client(settings, app_origin=str(settings.partner_base_url))
    created_resources.add(anon.close)
    team = await _team_page(make_partner_page)
    email = member["email"]

    async with async_step("Setup: the test member signs in with the password SA just reset") as s:
        resp = await partner_login(anon, email, member["password"])
        s.check("member login (old password)", 200, resp.status_code)
        await team.search(email)

    async with async_step("[1/3] Reset Password → confirm → the new password is shown once") as s:
        new_password = await team.reset_member_password(email)
        s.check(
            "new temporary password",
            "<shown>",
            "***" if new_password else None,
            ok=bool(new_password),
        )
        s.check("differs from the old one", True, new_password != member["password"])
        assert new_password, "no temporary password was shown"

    async with async_step("[2/3] The old password no longer signs in") as s:
        resp = await partner_login(anon, email, member["password"])
        s.check(
            "login (old password)",
            "refused (4xx)",
            resp.status_code,
            ok=400 <= resp.status_code < 500,
        )

    async with async_step("[3/3] The new password signs in") as s:
        resp = await partner_login(anon, email, new_password)
        s.check("login (new password)", 200, resp.status_code)

    logger.info("RESULT: member {} password reset from the Team page", email)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_009(make_partner_page, settings):
    """PARTNER_UI_PARTNER_TEAM_009: Add member refuses bad input, and says why.

    Empty and malformed emails are stopped by the browser before any request. An email that
    is already a member must be refused AND explained to the admin — not left as a silent
    dialog. (The "password under 8 characters" case went with the password field,
    2026-11-01.) Step 3 soft-collects.
    """
    team = await _team_page(make_partner_page)
    gaps: list[str] = []

    async with async_step("[1/3] Required fields empty → nothing is sent") as s:
        await team.open_invite()
        base = await team.invite_dialog_text()
        status = await team.send_invite_status()
        s.check("invite request", "<not sent>", status, ok=status is None)
        message = await team.email_validation_message()
        s.check("Email field message", "<required>", message, ok=bool(message))

    async with async_step("[2/3] A malformed email → the browser stops it") as s:
        await team.fill_invite("not-an-email", "QA", "BadEmail")
        status = await team.send_invite_status()
        s.check("invite request", "<not sent>", status, ok=status is None)
        message = await team.email_validation_message()
        s.check("Email field message", "<explains the format>", message, ok=bool(message))
        await team.close_invite()

    async with async_step(
        "[3/3] An email that is already a member is refused with a reason", soft=gaps
    ) as s:
        await team.open_invite()
        await team.fill_invite(settings.partner_channel_email, "QA", "Duplicate")
        status = await team.send_invite_status()
        s.check(
            "invite request", "refused (4xx)", status, ok=status is not None and 400 <= status < 500
        )
        feedback = await team.invite_feedback(base)
        s.check("error shown to the admin", "<a message>", feedback or "<none>", ok=bool(feedback))
        await team.close_invite()

    assert not gaps, "Add member gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Add member refuses bad input with a reason")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_010(
    make_partner_page, settings, sa_partners_client, partner_profile, created_resources
):
    """PARTNER_UI_PARTNER_TEAM_010: Reset Password from the Member details drawer works in one click.

    BUG-UI-038 (manual repro, Edge, 2026-10-28): opened from the drawer's own ⋮, the
    confirm dialog sat UNDER the drawer's overlay — the first click only closed the drawer,
    a second one reset. Here the confirm button must be the topmost element, and ONE real
    mouse click at it (no Playwright actionability wait, which would mask an overlay) must
    reset. Steps 2–3 soft-collect so both symptoms are reported.
    """
    member = await _team_member(sa_partners_client, settings, partner_profile)
    anon = portal_client(settings, app_origin=str(settings.partner_base_url))
    created_resources.add(anon.close)
    team = await _team_page(make_partner_page)
    email = member["email"]
    gaps: list[str] = []

    async with async_step("Setup: the test member (reset by SA) signs in; find its row") as s:
        resp = await partner_login(anon, email, member["password"])
        s.check("member login (old password)", 200, resp.status_code)
        await team.search(email)

    async with async_step("[1/4] ⋮ → View details opens the member's drawer") as s:
        text = await team.open_details(email)
        s.check("drawer shows the member", email, text[:160], ok=email in text)

    async with async_step(
        "[2/4] Drawer ⋮ → Reset Password: the confirm dialog is on top", soft=gaps
    ) as s:
        await team.drawer_action(L.ACTION_RESET)
        confirm = team.confirm_button(L.RESET_CONFIRM)
        on_top = await team.is_topmost(confirm)
        s.check("'Reset Password' button is the topmost element", True, on_top)

    async with async_step(
        "[3/4] ONE click on Reset Password resets (temporary password shown)", soft=gaps
    ) as s:
        await team.click_like_a_user(confirm, "Confirm · Reset Password")
        new_password = await team.read_temp_password()
        s.check(
            "temporary password after ONE click",
            "<shown>",
            "***" if new_password else "<not shown — the click did not reach the button>",
            ok=bool(new_password),
        )

    async with async_step("[4/4] The old password is refused, the new one signs in") as s:
        if not new_password:
            s.check("new password", "<available>", None, ok=False)
        else:
            old = await partner_login(anon, email, member["password"])
            s.check(
                "login (old password)",
                "refused (4xx)",
                old.status_code,
                ok=400 <= old.status_code < 500,
            )
            new = await partner_login(anon, email, new_password)
            s.check("login (new password)", 200, new.status_code)

    assert not gaps, "Drawer reset gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Reset Password from the drawer works in one click for {}", email)


async def _lock_out(anon, email: str) -> int | None:
    """Wrong passwords until the login says 'too many failed'; return the attempt count."""
    for attempt in range(1, _LOCKOUT_PROBE_MAX + 1):
        resp = await partner_login(anon, email, _WRONG_PASSWORD)
        if "too many failed" in resp.text.lower():
            return attempt
    return None


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_011(settings, open_partner_session):
    """PARTNER_UI_PARTNER_TEAM_011: a non-admin member cannot manage the team.

    The fixed Viewer (PARTNER_VIEWER_*) signs in to the portal and opens /team: the page
    says only partner admins can manage members, and offers neither "Add member" nor any
    member action. (A throwaway member can no longer sign in — activation is by emailed
    link since 2026-10-29 — so the fixed account is used; it is only read, never changed.)
    """
    if not (settings.partner_viewer_email and settings.partner_viewer_password):
        pytest.skip("BLOCKED: PARTNER_VIEWER_EMAIL / PARTNER_VIEWER_PASSWORD are not configured")
    pbase = str(settings.partner_base_url).rstrip("/")

    async with open_partner_session("_viewer") as page:
        shell = PartnerShellPage(page, pbase)
        team = PartnerDirectoryPage(page, pbase)

        async with async_step("Setup: the Viewer signs in to the portal") as s:
            await login_ui(
                page,
                pbase,
                settings.partner_viewer_email,
                settings.partner_viewer_password,
                login_page_cls=PartnerLoginPage,
                totp_secret=settings.partner_viewer_totp_secret,
            )
            s.check("signed in", "<not on /login>", page.url, ok=not shell.signed_out())

        async with async_step("[1/2] /team tells a Viewer that admin access is required") as s:
            await shell.open("directory")
            shown = await team.wait_admin_required()
            s.check(f"'{L.ADMIN_REQUIRED}'", "<visible>", "<visible>" if shown else "<hidden>")

        async with async_step("[2/2] No Add member, no member actions") as s:
            await s.check_visible(f"'{L.INVITE_BUTTON}'", team.invite_button(), visible=False)
            s.check("member action menus", 0, await team.member_actions_buttons().count())

    logger.info("RESULT: a Viewer cannot manage the team")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_012(
    make_partner_page, settings, sa_partners_client, partner_profile, created_resources
):
    """PARTNER_UI_PARTNER_TEAM_012: the admin unlocks a locked-out member.

    The member is locked first by wrong passwords (threshold measured, not assumed — OQ-28),
    so even the right password is refused. ⋮ → Unlock (no confirm) toasts "User lockouts
    cleared" and the right password works again — the effect is the proof.
    """
    member = await _team_member(sa_partners_client, settings, partner_profile)
    anon = portal_client(settings, app_origin=str(settings.partner_base_url))
    created_resources.add(anon.close)
    team = await _team_page(make_partner_page)
    email = member["email"]

    async with async_step("Setup: lock the member out with wrong passwords") as s:
        locked_at = await _lock_out(anon, email)
        s.check(
            "locked after N wrong passwords",
            f"N <= {_LOCKOUT_PROBE_MAX}",
            locked_at,
            ok=bool(locked_at),
        )
        assert locked_at, "precondition: the member could not be locked"
        resp = await partner_login(anon, email, member["password"])
        s.check(
            "right password while locked", "refused", resp.status_code, ok=resp.status_code != 200
        )
        await team.search(email)

    async with async_step("[1/2] ⋮ → Unlock clears the lockout") as s:
        toast = await team.unlock_member(email)
        s.check("toast", L.UNLOCK_TOAST, toast, ok=L.UNLOCK_TOAST in toast)

    async with async_step("[2/2] The right password signs in again") as s:
        resp = await partner_login(anon, email, member["password"])
        s.check("member login (unlocked)", 200, resp.status_code)

    logger.info("RESULT: {} unlocked from the Team page (locked after {})", email, locked_at)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_013(make_partner_page, sa_partners_client):
    """PARTNER_UI_PARTNER_TEAM_013: Add member with a chosen role → listed with that role, PENDING.

    TEAM_001 keeps the default role. Here the admin picks Sales; the invite is sent and the
    member is listed SALES, PENDING. Signing in as it needs the emailed activation link
    (2026-11-01) — a manual test. The invitation is cancelled afterwards.
    """
    team = await _team_page(make_partner_page)
    email = unique_email()
    invite: dict = {}

    try:
        async with async_step("[1/2] Add member: email, name, Role = Sales → invitation sent") as s:
            await team.open_invite()
            await team.fill_invite(email, "QA", "SalesMember")
            await team.select_invite_role("Sales")
            s.check("Role", "Sales", await team.current_role())
            status, invite = await team.send_invite_response()
            s.check("invite request", "2xx", status, ok=status is not None and 200 <= status < 300)
            toast = await team.wait_toast(L.INVITE_SENT_TOAST)
            s.check(
                "toast", f"{L.INVITE_SENT_TOAST} {email} …", toast or "<none>", ok=email in toast
            )

        async with async_step("[2/2] The member is listed with role SALES, status PENDING") as s:
            await team.reset_view()
            await team.search(email)
            rows = await team.row_texts()
            s.check(
                "row", f"{email} … SALES", rows, ok=any(email in r and "SALES" in r for r in rows)
            )
            s.check("status", L.STATUS_PENDING, await team.row_status(email))
    finally:
        await _drop_invite(team, sa_partners_client, email, invite)

    logger.info("RESULT: member {} invited as Sales (PENDING)", email)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_014(make_partner_page):
    """PARTNER_UI_PARTNER_TEAM_014: column sorting orders the list both ways.

    A header click sorts ascending (aria-sort, ?sort=<key>:asc), a second click descending.
    Checked on MEMBER and EMAIL, compared case-insensitively on page 1.
    """
    team = await _team_page(make_partner_page)

    for n, (key, index, label) in enumerate(
        (("member", 0, "MEMBER"), ("email", _EMAIL_COLUMN, "EMAIL")), start=1
    ):
        async with async_step(f"[{n}/2] {label}: ascending, then descending") as s:
            await team.reset_view()
            for expected_sort, reverse in (("ascending", False), ("descending", True)):
                aria = await team.sort_by(key)
                values = [
                    v.splitlines()[-1].strip().lower() for v in await team.column_values(index)
                ]
                s.check(f"{label} aria-sort", expected_sort, aria)
                s.check(
                    f"{label} page 1 {expected_sort}",
                    "<sorted>",
                    values[:5],
                    ok=bool(values) and values == sorted(values, key=icu_sort_key, reverse=reverse),
                )

    logger.info("RESULT: sorting works both ways")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_015(make_partner_page):
    """PARTNER_UI_PARTNER_TEAM_015: paging — 20 per page, Go to page, last page.

    Needs more than 40 members (the shared partner has them). Page 2 continues page 1 with
    no overlap; Go to page jumps; a page number past the end lands on the last page.
    """
    team = await _team_page(make_partner_page)

    async with async_step("[1/4] Page 1 shows 20 of N") as s:
        first = await team.pager_range()
        assert first and first[2] > 2 * L.PAGE_SIZE, (
            f"precondition: > 40 members needed, got {first}"
        )
        total = first[2]
        s.check("range", (1, L.PAGE_SIZE, total), first)
        s.check("rows", L.PAGE_SIZE, await team.member_count())
        page1 = set(await team.column_values(_EMAIL_COLUMN))

    async with async_step("[2/4] Page 2 continues with the next 20, no overlap") as s:
        second = await team.open_page(2)
        s.check("range", (L.PAGE_SIZE + 1, 2 * L.PAGE_SIZE, total), second)
        page2 = set(await team.column_values(_EMAIL_COLUMN))
        s.check("members shared with page 1", 0, len(page1 & page2))

    async with async_step("[3/4] Go to page 3") as s:
        third = await team.go_to_page(3)
        s.check("range", (2 * L.PAGE_SIZE + 1, min(3 * L.PAGE_SIZE, total), total), third)

    async with async_step("[4/4] Go to a page past the end → the last page") as s:
        last = await team.go_to_page(99)
        last_page = -(-total // L.PAGE_SIZE)
        start = (last_page - 1) * L.PAGE_SIZE + 1
        s.check("range", (start, total, total), last)
        s.check("rows", total - start + 1, await team.member_count())

    logger.info("RESULT: paging over {} members works", total)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_016(make_partner_page):
    """PARTNER_UI_PARTNER_TEAM_016: combined filters, kept across a reload.

    Status = Active AND Role = Admin together: the Filter button counts 2, the URL carries
    both (?status=active&role=admin), every row matches both — and a reload keeps it all.
    """
    team = await _team_page(make_partner_page)

    async def read() -> tuple[list[str], list[str], list[str]]:
        return (
            await team.column_values(L.COLUMN_STATUS),
            await team.column_values(L.COLUMN_ROLE),
            await team.column_values(_EMAIL_COLUMN),
        )

    async with async_step("[1/2] Status = Active + Role = Admin") as s:
        await team.apply_filter("Active")
        await team.apply_filter("Admin")
        s.check("Filter badge", 2, await team.filter_badge())
        s.check(
            "URL",
            "status=active & role=admin",
            team.page.url,
            ok="status=active" in team.page.url and "role=admin" in team.page.url,
        )
        statuses, roles, emails = await read()
        s.check(
            "every row ACTIVE",
            {L.STATUS_ACTIVE},
            set(statuses),
            ok=bool(statuses) and set(statuses) == {L.STATUS_ACTIVE},
        )
        s.check(
            "every row ADMIN", {"ADMIN"}, set(roles), ok=bool(roles) and set(roles) == {"ADMIN"}
        )

    async with async_step("[2/2] A reload keeps both filters and the same rows") as s:
        url = team.page.url
        await team.reload()
        s.check("URL after reload", url, team.page.url)
        s.check("Filter badge", 2, await team.filter_badge())
        s.check("rows after reload", sorted(emails), sorted((await read())[2]))

    logger.info("RESULT: {} admins match both filters, kept after reload", len(emails))


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_017(make_partner_page, settings):
    """PARTNER_UI_PARTNER_TEAM_017: the Member drawer shows what the API returned.

    Opening View details fetches the member's deals and commissions; the drawer's numbers
    (deal count, won/closed, total commission) must be those of the two responses. Uses the
    admin's own row — it has deals.
    """
    team = await _team_page(make_partner_page)
    own_email = settings.partner_channel_email

    async with async_step("[1/2] Open the admin's own drawer and capture its two requests") as s:
        await team.search(own_email)
        got = await team.open_details_with_api(own_email)
        s.check("deals response", "<captured>", "deals" in got, ok="deals" in got)
        s.check("commissions response", "<captured>", "commissions" in got, ok="commissions" in got)
        shown = PartnerDirectoryPage.drawer_stats(got["text"])
        s.check("drawer stats", "<parsed>", shown, ok=bool(shown))
        assert shown and "deals" in got and "commissions" in got, "nothing to compare"

    async with async_step("[2/2] Deals / win rate / commission match the responses") as s:
        deals = got["deals"].get("data") or []
        won = sum(1 for d in deals if d.get("status") == "won")
        closed = sum(1 for d in deals if d.get("status") in ("won", "lost"))
        commission = (
            sum(c.get("amountCents") or 0 for c in got["commissions"].get("data") or []) / 100
        )
        s.check("Deals", got["deals"].get("total"), shown["deals"])
        s.check("won / closed", f"{won}/{closed}", f"{shown['won']}/{shown['closed']}")
        s.check("Total commission (USD)", f"{commission:.2f}", shown["commission"])

    logger.info("RESULT: drawer {} matches the API", shown)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_018(
    make_partner_page, open_partner_session, settings, sa_partners_client, partner_profile
):
    """PARTNER_UI_PARTNER_TEAM_018: a disabled member's open session is thrown out.

    The member is signed in on its own browser; the admin disables it from the Team page;
    the member's next page load lands on the login screen. Re-enabled at the end.
    """
    member = await _team_member(sa_partners_client, settings, partner_profile)
    team = await _team_page(make_partner_page)
    pbase = str(settings.partner_base_url).rstrip("/")
    email = member["email"]

    async with open_partner_session("_member") as page:
        member_shell = PartnerShellPage(page, pbase)
        try:
            async with async_step("Setup: the member is signed in on its own browser") as s:
                await login_ui(
                    page, pbase, email, member["password"], login_page_cls=PartnerLoginPage
                )
                await member_shell.wait_ready("dashboard")
                s.check(
                    "member on the dashboard",
                    "<signed in>",
                    page.url,
                    ok=not member_shell.signed_out(),
                )

            async with async_step("[1/2] The admin disables the member (with a reason)") as s:
                await team.search(email)
                await team.choose_action(email, L.ACTION_DISABLE)
                await team.fill_reason("QA-AUTO TEAM_018: end an open session")
                await team.confirm(L.DISABLE_CONFIRM)
                s.check(
                    "row status",
                    L.STATUS_DEACTIVATED,
                    await team.wait_row_status(email, L.STATUS_DEACTIVATED),
                )

            async with async_step(
                "[2/2] The member's next page load lands on the login screen"
            ) as s:
                await member_shell.open("deals")
                s.check("member signed out", True, await member_shell.wait_signed_out())
        finally:
            await sa_partners_client.enable_partner_user(member["id"], expected_status=None)

    logger.info("RESULT: disabling {} ended its open session", email)


def _invite_id(body: dict) -> str | None:
    """The new user's id from an invite response (``{"data": {...}}`` or the bare record)."""
    data = body.get("data", body) if isinstance(body, dict) else {}
    data = data if isinstance(data, dict) else {}
    return data.get("userId") or data.get("_id") or data.get("id")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_team_019(
    make_partner_page, make_page, sa_partners_client, partner_profile
):
    """PARTNER_UI_PARTNER_TEAM_019: more than 100 members — SA and the portal still list them all.

    Both pages load the members with ONE request of limit=100 and page in the browser
    (probed 2026-10-29), so a team above 100 is the case that shows whether anyone is cut
    off. Runs on the shared partner (86 users on 2026-11-02): the portal admin tops it up to
    105 with invitations from "Add member" (pending users — no password, no
    activation needed), then SA lists every user (newest invite included), and the portal's
    total and last page cover everyone and the OLDEST member is findable (the portal sorts
    newest first). Every invitation is cancelled afterwards. Steps 1–2 soft-collect.

    Why not a throwaway partner any more: its admin would have to activate from the emailed
    link (manual since 2026-11-02), and SA-side invites are rate-limited (429) while portal
    invites are not.
    """
    if not partner_profile.get("id"):
        pytest.skip("BLOCKED: the shared partner's id could not be read")
    team = make_partner_page(PartnerDirectoryPage)
    shell = make_partner_page(PartnerShellPage)
    invited: list[tuple[str, str | None]] = []
    gaps: list[str] = []

    try:
        async with async_step(
            f"Setup: top the shared partner up to {_BIG_TEAM}+ users (invites)"
        ) as s:
            listed = await team.list_load(shell.open("directory"))
            assert 200 <= listed["status"] < 300, f"precondition: the Team list failed — {listed}"
            before = listed["total"]
            for n in range(max(0, _BIG_TEAM - before)):
                email = unique_email()
                status, body = await team.invite_member(email, "QA", f"BigTeam{n + 1:02d}")
                assert status is not None and 200 <= status < 300, f"invite {email}: {status}"
                invited.append((email, _invite_id(body)))
            total = before + len(invited)
            s.check("users before", "<recorded>", before, ok=True)
            s.check("invitations sent", max(0, _BIG_TEAM - before), len(invited))
            s.check("users now", f">= {_BIG_TEAM}", total, ok=total >= _BIG_TEAM)
            newest = invited[-1][0] if invited else ""

        async with async_step(f"[1/2] SA Members lists all {total} users", soft=gaps) as s:
            detail = make_page(PartnerDetailPage)
            await detail.open_partner_by_id(partner_profile["id"])
            await detail.open_members()
            await detail.wait_members_loaded()
            s.check("Portal Users (N)", total, await detail.members_heading_count())
            s.check("rows listed", total, await detail.member_row_count())
            # SA lists oldest first: its first row is the member the portal shows last.
            oldest = await detail.first_member_with_status(*SAL.MEMBER_STATUSES)
            if newest:
                listed_newest = bool(await detail.member_row(newest).count())
                s.check(
                    "newest user listed",
                    newest,
                    "<listed>" if listed_newest else "<missing>",
                    ok=listed_newest,
                )

        async with async_step(
            f"[2/2] The portal's Team page covers all {total} users", soft=gaps
        ) as s:
            listed = await team.reload()
            s.check(
                "list request",
                "2xx",
                f"{listed['status']} {listed['error']}".strip(),
                ok=200 <= listed["status"] < 300,
            )
            if 200 <= listed["status"] < 300:
                s.check("API total", total, listed["total"])
                s.check("rows the list request returned", total, listed["rows"])
                s.check("Showing … of N", total, (await team.pager_range() or (0, 0, 0))[2])
                last = await team.go_to_page(99)
                s.check("last page ends at", total, (last or (0, 0, 0))[1])
                assert oldest, "SA listed no member to look up"
                await team.search(oldest)
                logger.info("Oldest member (first on SA): {}", oldest)
                s.check("oldest member findable", 1, await team.member_count())
            else:
                await s.check_visible("error panel shown", team.load_error())
    finally:
        # Pending users only: Cancel invitation removes them entirely.
        for email, user_id in invited:
            try:
                if user_id:
                    await sa_partners_client.cancel_partner_user_invitation(
                        user_id, expected_status=None
                    )
                else:
                    await _drop_invite(team, sa_partners_client, email, {})
            except Exception as exc:  # noqa: BLE001 — keep cancelling the rest
                logger.warning("CLEANUP: could not cancel the invitation of {}: {}", email, exc)
        logger.info("CLEANUP: cancelled {} invitation(s)", len(invited))

    assert not gaps, f"A team of {total}:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: SA and the portal list all {} members", total)
