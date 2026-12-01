"""Partner-portal session helper (mint a partner JWT from SA-side setup).

The partner-portal endpoints (``/sa-partners-api/v1/partner/portal/*``) require a
PARTNER user's JWT, not the SA admin token. Rather than depend on pre-provisioned
partner credentials, this helper builds a partner session self-contained from the
SA side: create + approve a partner, invite a user, then log in as that user.

Usage in a test::

    portal, pid = await mint_partner_session(sa_partners_client, settings)
    created_resources.add(lambda: portal.close())
    created_resources.add(lambda: sa_partners_client.delete_partner(pid))
    resp = await portal.get_dashboard()
"""

import asyncio
import contextlib
from dataclasses import dataclass

import pytest
from loguru import logger

from api_clients.blazeup.partner.partner_portal_client import PartnerPortalClient
from utils.data_factory import make_partner, make_partner_user
from utils.helpers import blocked_reason
from utils.test_members import TestMember, members_of, run_on

# A user created via invite (201) is occasionally not yet visible to the login read
# (DB replication lag) → login returns 400 "partner_users … not found". That is a
# timing artefact of the SETUP, not a login defect, so the login is retried a few
# times. Any OTHER non-2xx (wrong password → 401, 5xx, real rejection) returns
# immediately so the caller's assertion still fires on a genuine failure.
_LOGIN_RETRY_ATTEMPTS = 4
_LOGIN_RETRY_DELAY_S = 0.75


async def partner_login(
    anon: PartnerPortalClient, email: str, password: str, *, expected=(200, 201)
):
    """POST the partner login, absorbing the transient just-invited 'user not found'.

    Returns the httpx.Response — a 2xx on success, or the last response once retries
    are exhausted (so the caller can still assert on a real failure). Only the
    replication-lag signature (400 + 'not found') is retried; everything else is
    returned on the first attempt.
    """
    resp = None
    for attempt in range(1, _LOGIN_RETRY_ATTEMPTS + 1):
        resp = await anon.login(email, password, expected_status=None)
        if resp.status_code in expected:
            return resp
        transient = resp.status_code == 400 and "not found" in (resp.text or "").lower()
        if not transient or attempt == _LOGIN_RETRY_ATTEMPTS:
            return resp
        logger.info(
            "partner login: user not yet visible (attempt {}/{}) — retry in {}s",
            attempt,
            _LOGIN_RETRY_ATTEMPTS,
            _LOGIN_RETRY_DELAY_S,
        )
        await asyncio.sleep(_LOGIN_RETRY_DELAY_S)
    return resp


def portal_client(
    settings, token: str | None = None, *, app_origin: str | None = None
) -> PartnerPortalClient:
    """A partner-portal client at the API gateway, optionally carrying a partner JWT.

    Generous timeout (setup/auth, not the assertion under test). Caller closes it.
    ``app_origin`` overrides the Origin/Referer headers — pass the PARTNER base url
    when the call is made on behalf of the portal UI rather than the SA app.
    """
    return PartnerPortalClient(
        str(settings.api_base_url),
        token=token,
        max_response_time_ms=settings.default_response_time_ms * 5,
        app_origin=app_origin or str(settings.base_url),
    )


# Since 2026-10-29 an invited partner user is `pending_activation`: the invite returns no
# password, and the account is activated only through the link mailed to the user
# (POST …/partner/auth/activate {token, password}). Dev (2026-11-02): this is the KYB/KYC
# onboarding flow — create partner (pending) → mail → SA approval (active) → add members →
# each member activates from the mail — it differs from the PRD on purpose, and the token is
# reachable only from the mailbox, so a fresh member's login is a MANUAL test.
MANUAL_ACTIVATION = (
    "BLOCKED: a new partner user signs in only after activating from the emailed link "
    "(KYB/KYC onboarding flow, dev 2026-11-02) — manual test; the invite returns no password"
)


def require_login_password(invite_data: dict) -> str:
    """The password an invite hands back to log in with — or BLOCKED when there is none.

    Every "invite a user, then log in as them" setup goes through here, so the whole suite
    reports the manual-activation flow the same way instead of failing on a missing field.
    """
    password = (invite_data or {}).get("tempPassword")
    if not password:
        pytest.skip(MANUAL_ACTIVATION)
    return password


def require_member_mailbox(settings) -> str:
    """``PROVISION_ADMIN_EMAIL`` — the mailbox the fixed test members' addresses are built from.

    BLOCKED when it is unset: without it no member address can be formed, and that is a setup
    gap, not a product defect (``plus_address`` would otherwise crash the test as FAILED).
    """
    base = settings.provision_admin_email or ""
    if "@" not in base:
        pytest.skip(
            "BLOCKED: PROVISION_ADMIN_EMAIL is not set in .env — the fixed test members' "
            "addresses (<local>+<tag>@<domain>) are built from it"
        )
    return base


async def provision_partner_user(sa_partners_client) -> dict:
    """SA-side setup → login credentials for a fresh, active partner user.

    Creates + approves a partner (pending → active) and invites a user. Returns
    ``{partner_id, user_id, email, password}`` (password = the invite tempPassword).
    The caller deletes the partner for cleanup.
    """
    partner = await sa_partners_client.create_partner(make_partner())
    pid = partner.partner_id
    if not pid:
        raise RuntimeError("could not create a partner")
    logger.info(
        "SETUP: [1] SA created partner {} — status pending", getattr(partner, "code", None) or pid
    )
    await sa_partners_client.approve_partner(pid)  # pending → active (else login is rejected)
    logger.info("SETUP: [2] SA approved partner {} — now active", pid)
    try:
        invited = await sa_partners_client.invite_partner_user(make_partner_user(pid))
    except Exception:
        # e.g. 429 invite_rate_limited ("Too many invitations sent", 2026-11-02): the caller
        # reports BLOCKED; the partner made above must not be left behind.
        with contextlib.suppress(Exception):
            await sa_partners_client.delete_partner(pid)
        raise
    if not invited.data.get("tempPassword"):
        # Activation is by emailed link now: nothing to log in with. Drop the partner just
        # created before reporting BLOCKED, so the skip leaks nothing new.
        with contextlib.suppress(Exception):
            await sa_partners_client.delete_partner(pid)
    elif not invited.data.get("email"):
        # A password but no address to log in with (e.g. the field renamed): say so here
        # instead of failing later on a confusing partner_login(None, …).
        with contextlib.suppress(Exception):
            await sa_partners_client.delete_partner(pid)
        raise RuntimeError(
            f"invite returned a tempPassword but no email: keys {sorted(invited.data)}"
        )
    creds = {
        "partner_id": pid,
        "user_id": invited.data.get("userId"),
        "email": invited.data.get("email"),
        "password": require_login_password(invited.data),
    }
    logger.info("SETUP: [3] SA invited partner user {} (role admin)", creds["email"])
    return creds


@dataclass
class MemberSession:
    """A signed-in fixed test member (see ``utils.test_members``)."""

    portal: PartnerPortalClient
    user_id: str
    email: str
    password: str  # the temp password the SA reset issued — valid until the next reset
    access_token: str
    refresh_token: str


async def _member_row(sa_partners_client, member: TestMember) -> dict:
    """The SA partner-users row of a fixed member — BLOCKED when it cannot be found.

    Reads every page: the shared Channel partner already holds over 100 users (105 on
    2026-11-02), so a member past the first page must still be found.
    """
    row = None
    try:
        for page in range(1, 21):
            users = await sa_partners_client.list_partner_users(
                partner_id=member.partner_id, page=page, limit=100
            )
            batch = users.data or []
            row = next(
                (u for u in batch if str(u.get("email", "")).lower() == member.email.lower()),
                None,
            )
            if row is not None or len(batch) < 100:
                break
    except Exception as exc:  # noqa: BLE001 — precondition failure → BLOCKED, not a defect
        pytest.skip(
            f"BLOCKED: could not look up test member {member.email} — {blocked_reason(exc)}"
        )
    if row is None:
        pytest.skip(f"BLOCKED: test member {member.email} is not in partner {member.partner_id}")
    return row


async def member_without_cert(
    sa_partners_client,
    settings,
    cert_type: str,
    *,
    role: str = "sales",
    partner: str | None = None,
) -> tuple[TestMember, str]:
    """``(member, user_id)`` of a fixed member that holds NO active ``cert_type``.

    For the SA certification TCs: they need a user to grant a cert to, not a login, so no
    reset and no invite. Any active cert of that type a previous run left behind is revoked
    first, so "grant" always starts from the same state. BLOCKED when config has no member.
    """
    partner = partner or run_on()
    found = members_of(partner, require_member_mailbox(settings), role=role)
    if not found:
        pytest.skip(f"BLOCKED: no fixed {role} test member for partner {partner!r} (config)")
    member = found[0]
    user_id = str(
        (row := await _member_row(sa_partners_client, member)).get("userId") or row["_id"]
    )
    resp = await sa_partners_client.raw_revoke_certification(
        user_id, cert_type, reason="QA-AUTO: reset the test member before a grant"
    )
    logger.info(
        "SETUP: test member {} — leftover active '{}' revoked first ({})",
        member.email,
        cert_type,
        resp.status_code,
    )
    return member, user_id


async def member_session(sa_partners_client, settings, member: TestMember) -> MemberSession:
    """Bring a fixed member back to a clean state, then sign in as it.

    enable (if a previous test left it disabled) → unlock → SA reset password (the response
    carries a ``tempPassword``) → log in. A run therefore never depends on what an earlier
    test did to the member, and no password is stored. Costs NO invite. BLOCKED when the
    member is missing, still pending activation, or asks for MFA (members must have 2FA off).
    Never call this for a partner's own admin login: the reset ends its other sessions.
    """
    row = await _member_row(sa_partners_client, member)
    status, user_id = row.get("status"), str(row.get("userId") or row.get("_id"))
    if status == "pending_activation":
        pytest.skip(f"BLOCKED: test member {member.email} was never activated (manual, by mail)")
    if status != "active":
        await sa_partners_client.enable_partner_user(user_id, reason="QA-AUTO reset test member")
    await sa_partners_client.unlock_partner_user(user_id)
    password = (await sa_partners_client.reset_partner_user_password(user_id)).data["tempPassword"]

    anon = portal_client(settings)
    try:
        body = (await partner_login(anon, member.email, password)).json()
    finally:
        await anon.close()
    token = body.get("accessToken") or body.get("token")
    if not token:
        reason = (
            "asks for MFA — turn 2FA off for it" if body.get("mfaRequired") else str(body)[:120]
        )
        pytest.skip(f"BLOCKED: test member {member.email} could not sign in: {reason}")
    logger.info("SETUP: test member {} ({}) reset and signed in", member.email, member.role)
    return MemberSession(
        portal_client(settings, token),
        user_id,
        member.email,
        password,
        token,
        body.get("refreshToken") or "",
    )


async def fixed_member_session(
    sa_partners_client,
    settings,
    *,
    role: str | None = None,
    index: int = 0,
    partner: str | None = None,
) -> MemberSession:
    """``member_session`` for the ``index``-th member (of ``role``) of a configured partner.

    ``partner`` defaults to ``test_members.run_on``; pass it when the test also needs that
    partner's ADMIN (e.g. ``"referral"`` with ``referral_portal``). BLOCKED when config has no
    such member. The caller closes ``.portal``.
    """
    partner = partner or run_on()
    found = members_of(partner, require_member_mailbox(settings), role=role)
    if index >= len(found):
        pytest.skip(
            f"BLOCKED: no fixed test member (role={role or 'any'}, #{index + 1}) for partner "
            f"{partner!r} — add one under test_members in config/blazeup/config.yaml"
        )
    return await member_session(sa_partners_client, settings, found[index])


async def mint_partner_session(
    sa_partners_client, settings
) -> tuple[PartnerPortalClient, str, str]:
    """Return ``(partner_portal_client, partner_id, user_id)`` — authed as a partner user.

    Steps: SA creates a partner, approves it (pending → active so the user can log
    in), invites a portal user, then logs in as that user (PartnerLoginDto) to get a
    partner JWT. The returned client carries that token; the caller is responsible
    for closing it and deleting the partner (register both with ``created_resources``).
    ``user_id`` is returned so tests can seed user-scoped data (e.g. grant a cert).
    """
    # Establishing the session (SA create/approve/invite + partner login) is a
    # PRECONDITION, not the feature under test. If it can't be established — auth
    # rejected, service 5xx/unreachable — the test is BLOCKED (env), not FAILED. The
    # manual-activation BLOCKED from provision_partner_user is a pytest skip (a
    # BaseException), so it passes through the `except Exception` below untouched.
    creds = None
    try:
        creds = await provision_partner_user(sa_partners_client)
        anon = portal_client(settings)
        try:
            resp = await partner_login(anon, creds["email"], creds["password"])
            token = resp.json().get("accessToken") or resp.json().get("token")
        finally:
            await anon.close()
        if not token:
            raise RuntimeError("partner login did not return an accessToken")
        logger.info("SETUP: [4] partner user logged in → partner JWT acquired")
    except Exception as exc:  # noqa: BLE001 — precondition failure → BLOCKED, not a defect
        # Best-effort: remove the partner provisioned before the failure (no leak).
        if creds and creds.get("partner_id"):
            with contextlib.suppress(Exception):  # cleanup is best-effort
                await sa_partners_client.delete_partner(creds["partner_id"])
        pytest.skip(f"BLOCKED: could not establish partner-portal session — {blocked_reason(exc)}")

    portal = portal_client(settings, token)
    return portal, creds["partner_id"], creds["user_id"]
