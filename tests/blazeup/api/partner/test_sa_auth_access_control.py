"""Partner Auth & Access Control API (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_AUTH_ACCESS_CONTROL_*.

The mandatory auth feature (test-organization §6 rule 5): a valid partner JWT
authorizes; a non-partner / missing token is rejected (401); refresh / logout /
change-password behave correctly. The session belongs to a FIXED test member (config
``test_members``), reset through the SA API before each test, so no user is invited: staging
caps invites at 50 per caller per 24 h and a fresh invitee can only sign in after activating
from the e-mailed link. No billing plan → no sa-plans dependency.

Auth flows are not resource-creates → no duplicate-create idempotency TC; each TC
embeds its own negative aspect (rejection / invalidation).
"""

import asyncio
import time

import pytest
from loguru import logger

from api_clients.blazeup.partner.partner_portal_client import PartnerPortalClient
from utils.data_factory import make_deal, make_prospect
from utils.log_helper import async_step
from utils.partner_portal import fixed_member_session, portal_client
from utils.test_members import partner_id_of
from utils.totp import fresh_totp, used_windows

_NEW_PASSWORD = "QA-Auto-New-9!xZ"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_001(sa_partners_client, settings, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_001: valid partner JWT - a partner-scoped request succeeds.

    Setup (precondition): a fixed test member is reset (SA enable → unlock → reset
    password) and signs in to obtain a partner JWT.
    Steps:
      1. GET /partner/auth/me with the partner JWT.
         → Expected: 200 + the user's identity (userId, email).
    Expected: a valid partner JWT authorizes partner-scoped requests.
    """
    async with async_step("Setup: a fixed test member, reset and signed in"):
        member = await fixed_member_session(sa_partners_client, settings)
        portal = member.portal
        created_resources.add(portal.close)
        logger.info("SETUP: test member {} signed in → partner JWT acquired", member.email)

    async with async_step("[1/1] A partner-scoped request with the JWT succeeds") as s:
        resp = await portal.me()
        body = resp.json()  # /me returns the identity at the top level (no `data` wrapper)
        s.check(
            "/me userId",
            "<authenticated identity>",
            body.get("userId"),
            ok=bool(body.get("userId")),
        )
        s.check(
            "/me email", "<authenticated identity>", body.get("email"), ok=bool(body.get("email"))
        )

    logger.info("RESULT: valid partner JWT authorizes partner-scoped requests")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_002(sa_partners_client, settings, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_002: non-partner / missing token on the partner API - 401.

    The partner API rejects a request with no token and a request bearing a
    non-partner (SA admin) token — both with HTTP 401.
    """
    async with async_step("[1/2] No token → 401") as s:
        anon = portal_client(settings)
        created_resources.add(lambda: anon.close())
        r = await anon.me(expected_status=None)
        s.check("HTTP status (no token)", 401, r.status_code)

    async with async_step("[2/2] Non-partner (SA admin) token → 401") as s:
        r = await sa_partners_client.get(PartnerPortalClient.AUTH_ME_PATH, expected_status=None)
        s.check("HTTP status (SA admin token)", 401, r.status_code)

    logger.info("RESULT: partner API rejects missing / non-partner tokens (401)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_007(sa_partners_client, settings, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_007: valid refresh token - a new access token is issued.

    Refreshing with a valid refreshToken returns a new accessToken (without re-login)
    that authorizes requests; an invalid refresh token is rejected (401).
    """
    async with async_step("Setup: a fixed test member signs in (access + refresh tokens)"):
        member = await fixed_member_session(sa_partners_client, settings)
        created_resources.add(member.portal.close)
        anon = portal_client(settings)
        created_resources.add(anon.close)
        access, refresh = member.access_token, member.refresh_token
        assert access and refresh, "login must return access + refresh tokens"
        logger.info("SETUP: test member {} → access + refresh tokens captured", member.email)

    async with async_step("[1/3] Refresh → a new access token (different from the original)") as s:
        # The access JWT carries only iat (WHOLE seconds), exp, sid and type — no jti — so a
        # token re-issued for the same session within the same second as the login is
        # byte-identical. Measured 2026-10-14: login and refresh <1 s apart produced equal
        # tokens; 1 s apart they differ, and the replaced refresh token is then refused (401).
        # Crossing a second boundary makes "different" a test of the refresh, not of timing.
        await asyncio.sleep(1.1)
        r = await anon.refresh(refresh)
        new_access = r.json().get("accessToken")
        s.check("accessToken", "<returned>", "***" if new_access else None, ok=bool(new_access))
        s.check(
            "new token differs from the original", True, bool(new_access) and new_access != access
        )
        assert new_access, "refresh must return a new accessToken"  # used below

    async with async_step("[2/3] The new access token authorizes a request") as s:
        refreshed = portal_client(settings, new_access)
        created_resources.add(lambda: refreshed.close())
        me = await refreshed.me()
        s.check(
            "/me userId (refreshed token)",
            "<authorized>",
            me.json().get("userId"),
            ok=bool(me.json().get("userId")),
        )

    async with async_step("[3/3] An invalid refresh token is rejected (401)") as s:
        bad = await anon.refresh("not-a-valid-token", expected_status=None)
        s.check("HTTP status (invalid refresh token)", 401, bad.status_code)

    logger.info("RESULT: refresh issues a working new access token; invalid refresh rejected")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_008(sa_partners_client, settings, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_008: logout - the refresh token is invalidated.

    After logout, the previously valid refresh token can no longer mint a new access
    token (401) — the session is invalidated.
    """
    async with async_step("Setup: a fixed test member signs in (capture refresh token)"):
        member = await fixed_member_session(sa_partners_client, settings)
        portal = member.portal
        created_resources.add(portal.close)
        anon = portal_client(settings)
        created_resources.add(anon.close)
        refresh = member.refresh_token
        assert refresh, "login must return access + refresh tokens"
        logger.info("SETUP: test member {} → session active", member.email)

    async with async_step("[1/2] Logout the active session") as s:
        r = await portal.logout()
        # Recorded, not asserted: the refresh in the next step is the proof of logout.
        s.check("logout HTTP status", "<recorded>", r.status_code, ok=True)

    async with async_step("[2/2] The refresh token is now invalidated (401)") as s:
        r = await anon.refresh(refresh, expected_status=None)
        s.check("HTTP status (refresh after logout)", 401, r.status_code)

    logger.info("RESULT: logout invalidates the refresh token")


@pytest.mark.api
@pytest.mark.regression
# BUG-API-045 (login answered 400 instead of 401) — fixed, closed 2026-11-02 (login is 401
# again). The member's changed password is undone by the next test's SA reset.
async def test_partner_api_auth_access_control_009(sa_partners_client, settings, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_009: change password - new credentials work, old fail.

    With a valid session, a wrong currentPassword is rejected; the correct
    currentPassword updates the password (204); afterwards the NEW password logs in
    and the OLD password is rejected (401).
    """
    async with async_step("Setup: a fixed test member, reset and signed in"):
        member = await fixed_member_session(sa_partners_client, settings)
        portal = member.portal
        created_resources.add(portal.close)
        anon = portal_client(settings)
        created_resources.add(anon.close)
        creds = {"email": member.email, "password": member.password}
        logger.info("SETUP: test member {} → session active", member.email)

    async with async_step("[1/4] Wrong currentPassword is rejected") as s:
        r = await portal.change_password("WrongPass-0!xZ", _NEW_PASSWORD, expected_status=None)
        s.check("HTTP status (wrong currentPassword)", 401, r.status_code)

    async with async_step("[2/4] Correct currentPassword updates the password (204)") as s:
        r = await portal.change_password(creds["password"], _NEW_PASSWORD)
        s.check("change-password HTTP status", "<accepted>", r.status_code, ok=True)

    async with async_step("[3/4] The NEW password logs in") as s:
        r = await anon.login(creds["email"], _NEW_PASSWORD, expected_status=None)
        s.check(
            "login HTTP status (new password)",
            "200/201",
            r.status_code,
            ok=r.status_code in (200, 201),
        )
        s.check(
            "accessToken (new password)",
            "<returned>",
            "***" if r.json().get("accessToken") else None,
            ok=bool(r.json().get("accessToken")),
        )

    async with async_step("[4/4] The OLD password is rejected (401)") as s:
        r = await anon.login(creds["email"], creds["password"], expected_status=None)
        s.check("login HTTP status (old password)", 401, r.status_code)

    logger.info("RESULT: change-password updates credentials (new works, old rejected)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_003(
    referral_portal, channel_portal, sa_deals_client
):
    """PARTNER_API_AUTH_ACCESS_CONTROL_003: cross-partner access - a partner cannot read another's deal.

    Setup (precondition): partner A = the fixed Referral partner registers a deal; partner
    B = the fixed Channel partner in its own session (since 2026-11-02 — a minted partner
    can no longer sign in without the emailed activation link).
    Steps:
      1. Partner B requests A's deal by id (GET /partner/portal/deals/{A_deal_id}).
         → Expected: refused with 404 (preferred — hides existence) or 403 — never 400 —
           and A's deal is NOT in the body.
    Expected: a partner cannot access another partner's deal (tenant-isolated).
    Note: BE currently returns 400 (wrong — the request is valid, not malformed). Marked
    be_gap until BE returns 404/403; tenant isolation itself holds (no data leak).
    """
    async with async_step(
        "Setup: partner A (Referral) registers a deal; partner B (Channel) in its own session"
    ):
        portal_a, pid_a, _ = referral_portal
        plan_id = await sa_deals_client.pick_billing_plan_id()
        created_a = await portal_a.register_deal(make_deal(None, plan_id, **make_prospect()))
        a_deal_id = (created_a.json().get("data") or {}).get("_id")
        assert a_deal_id, "precondition: partner A must have a deal"
        logger.info("SETUP: partner A ({}) registered deal {}", pid_a, a_deal_id)

        portal_b, pid_b, _ = channel_portal
        assert pid_a != pid_b, "precondition: two different partners"
        logger.info("SETUP: ready — A={} deal={} ; B={}", pid_a, a_deal_id, pid_b)

    async with async_step("[1/1] Partner B requests partner A's deal → refused, no leak") as s:
        r = await portal_b.get_deal(a_deal_id, expected_status=None)
        data = r.json().get("data") or {}
        # 400 would be wrong: the request is valid, not malformed; confirm with BE.
        s.check(
            "HTTP status (B reads A's deal)",
            "404 (preferred) or 403",
            r.status_code,
            ok=r.status_code in (403, 404),
        )
        s.check(
            "A's deal in the body",
            "<not exposed>",
            data.get("_id") or data.get("id") or "<not exposed>",
            ok=(data.get("_id") or data.get("id")) != a_deal_id,
        )

    logger.info("RESULT: a partner cannot access another partner's deal (tenant-isolated)")


# ── v26 auth hardening (BE guide "Partner Auth Hardening …" §1.2-§1.4, PR #146) ────────
# _012/_013 revoke sessions on purpose, so they run on a fixed test member that the next
# test resets anyway — never on a shared partner login. _014 suspends a PARTNER, which no
# fixed partner can survive (there is no route back from suspended), so it needs a fresh
# partner with an ACTIVATED user — a manual test while activation is by e-mail only.
#
# Refresh tokens are single-use. The BE grades a reuse of a REPLACED refresh token by age:
# within 30 s it is the "losing tab" of a two-tab race and only that call fails; after 30 s
# it looks like token theft and the WHOLE session is revoked. Measured 2026-10-20.
_REUSE_GRACE_S = 30
# The access JWT carries iat in whole seconds and no jti, so a refresh issued in the same
# second as the login returns a byte-identical token (see _007). Crossing a second boundary
# makes "a new pair was issued" a test of the refresh, not of the clock.
_SECOND_BOUNDARY_S = 1.1


async def _login_pair(sa_partners_client, settings, created_resources):
    """A fixed test member, reset and logged in. Returns (anon, access, refresh, member)."""
    member = await fixed_member_session(sa_partners_client, settings)
    created_resources.add(member.portal.close)
    anon = portal_client(settings)
    created_resources.add(anon.close)
    access, refresh = member.access_token, member.refresh_token
    assert access and refresh, "login must return an access + refresh token pair"
    return anon, access, refresh, member


async def _me_status(settings, token, created_resources) -> int:
    client = portal_client(settings, token)
    created_resources.add(client.close)
    return (await client.me(expected_status=None)).status_code


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_012(sa_partners_client, settings, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_012: a replaced refresh token reused within 30s fails alone.

    The two-tab race. Tab A refreshes; tab B, a moment later, refreshes with the token A has
    just replaced. That second call must be refused — refresh tokens are single-use — but it
    must NOT take the session down with it, because the user did nothing wrong: tab A holds a
    perfectly good new pair. If this answered with a full revoke, every user with two tabs
    open would be logged out at random.

    It also pins the in-flight rule: the OLD access token keeps working until it expires, so
    requests already on the wire when the refresh lands do not fail.
    """
    gaps: list[str] = []

    async with async_step("[1/5] Setup: a fixed test member, logged in"):
        anon, a0, r0, member = await _login_pair(sa_partners_client, settings, created_resources)
        logger.info("SETUP: test member {} — login pair captured", member.email)

    async with async_step(
        "[2/5] A refresh returns a NEW pair and retires the old refresh token"
    ) as s:
        await asyncio.sleep(_SECOND_BOUNDARY_S)
        body = (await anon.refresh(r0)).json()
        a1, r1 = body.get("accessToken"), body.get("refreshToken")
        s.check(
            "new access + refresh tokens",
            "<both returned>",
            f"access={bool(a1)}, refresh={bool(r1)}",
            ok=bool(a1 and r1),
        )
        s.check("refresh token rotated", True, bool(r1) and r1 != r0)

    async with async_step("[3/5] Reusing the replaced token at once is refused") as s:
        reuse = await anon.refresh(r0, expected_status=None)
        # Refresh tokens are single-use; otherwise a stolen one replays indefinitely.
        s.check(f"HTTP status (reuse within {_REUSE_GRACE_S}s)", 401, reuse.status_code)

    async with async_step("[4/5] The session SURVIVES the losing tab's reuse", soft=gaps) as s:
        # A two-tab race inside the grace must not log the user out; confirm with BE.
        for label, token in (("new access token", a1), ("old access token (in flight)", a0)):
            code = await _me_status(settings, token, created_resources)
            s.check(f"/me with the {label}", 200, code)

    async with async_step("[5/5] The winning pair keeps refreshing normally", soft=gaps) as s:
        await asyncio.sleep(_SECOND_BOUNDARY_S)
        nxt = await anon.refresh(r1, expected_status=None)
        # A non-200 means the session was revoked when it should have survived.
        s.check("HTTP status (refresh with the winning token)", 200, nxt.status_code)

    assert not gaps, "Refresh-reuse grace gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: a reuse inside the grace window fails alone; the session survives")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_013(sa_partners_client, settings, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_013: a replaced refresh token reused after 30s revokes everything.

    Outside the grace window a reuse is no longer a tab race — the legitimate client had
    plenty of time to store the new pair, so somebody else holds the old token. The BE treats
    that as theft and revokes the WHOLE session: every token minted for that login dies,
    including the "good" new pair, and the user must sign in again. This is the property that
    makes a stolen refresh token detectable instead of silently usable for seven days.

    Waits just over 30 seconds on purpose.
    """
    gaps: list[str] = []

    async with async_step("[1/4] Setup: a fixed test member, logged in"):
        anon, a0, r0, member = await _login_pair(sa_partners_client, settings, created_resources)
        logger.info("SETUP: test member {} — login pair captured", member.email)

    async with async_step("[2/4] Refresh once, then wait past the grace window") as s:
        await asyncio.sleep(_SECOND_BOUNDARY_S)
        body = (await anon.refresh(r0)).json()
        a1, r1 = body.get("accessToken"), body.get("refreshToken")
        s.check(
            "new access + refresh tokens",
            "<both returned>",
            f"access={bool(a1)}, refresh={bool(r1)}",
            ok=bool(a1 and r1),
        )
        assert a1 and r1, "refresh must return a new pair"  # used below
        await asyncio.sleep(_REUSE_GRACE_S + 1)
        logger.info("waited {}s (past the reuse grace)", _REUSE_GRACE_S + 1)

    async with async_step("[3/4] Reusing the replaced token is refused") as s:
        reuse = await anon.refresh(r0, expected_status=None)
        # Otherwise single-use is not enforced.
        s.check(f"HTTP status (reuse after {_REUSE_GRACE_S}s)", 401, reuse.status_code)

    async with async_step("[4/4] …and the WHOLE session is now revoked", soft=gaps) as s:
        # A suspected theft must revoke every token of that login, otherwise the thief keeps
        # the session the real user just lost; confirm with BE.
        for label, token in (("new access token", a1), ("old access token", a0)):
            code = await _me_status(settings, token, created_resources)
            s.check(f"/me with the {label}", 401, code)
        late = await anon.refresh(r1, expected_status=None)
        s.check("HTTP status (refresh with the NEW refresh token)", 401, late.status_code)

    assert not gaps, "Refresh-theft revocation gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: a late reuse of a replaced refresh token revokes the whole session")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_014(sa_partners_client, settings, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_014: suspending a partner ends its users' sessions immediately.

    Before v26, suspending a partner never touched its users, so they kept full access —
    including commissions and bank details — for as long as their tokens lived. Now the
    users' NEXT request must fail, their refresh token must die with it, and they must not be
    able to simply log in again. A repeat suspend is documented as safe and is covered too,
    because "suspend again" is the instruction the FE gives when revocation partly fails.
    """
    # Runs on the FIXED partner kept only for this (test_members.suspend_target): a fresh
    # invitee cannot sign in without the e-mailed activation link, and a suspended partner
    # can be reactivated (POST …/reactivate), so one hand-activated member serves every run.
    # The partner is reactivated in the finally below whatever happens.
    gaps: list[str] = []
    pid = partner_id_of(_SUSPEND_TARGET)
    if not pid:
        pytest.skip(f"BLOCKED: test_members.{_SUSPEND_TARGET} is not configured in config.yaml")
    if (await sa_partners_client.get_partner(pid)).data.get("status") == "suspended":
        # A previous run died before its teardown: start from an active partner.
        await sa_partners_client.reactivate_partner(pid, reason="QA automation: reset (_014)")

    async with async_step("[1/5] Setup: the fixed member of the suspend target, logged in"):
        member = await fixed_member_session(sa_partners_client, settings, partner=_SUSPEND_TARGET)
        created_resources.add(member.portal.close)
        anon = portal_client(settings)
        created_resources.add(anon.close)
        a0, r0 = member.access_token, member.refresh_token
        assert a0 and r0, "login must return an access + refresh token pair"
        assert await _me_status(settings, a0, created_resources) == 200, "session works"
        logger.info("SETUP: partner={} — session works before the suspend", pid)

    try:
        await _suspend_and_check(
            sa_partners_client, settings, created_resources, gaps, pid, anon, member, a0, r0
        )
    finally:
        restored = await sa_partners_client.reactivate_partner(
            pid,
            reason="QA automation: teardown of PARTNER_API_AUTH_ACCESS_CONTROL_014",
            expected_status=None,
        )
        logger.info("TEARDOWN: partner {} reactivated → {}", pid, restored.status_code)

    assert not gaps, "Partner-suspend session gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: suspending a partner ends its users' sessions and blocks re-entry")


_SUSPEND_TARGET = "suspend_target"


async def _suspend_and_check(
    sa_partners_client, settings, created_resources, gaps, pid, anon, member, a0, r0
) -> None:
    """Steps 2–5 of PARTNER_API_AUTH_ACCESS_CONTROL_014 (the caller reactivates after)."""
    async with async_step("[2/5] SA suspends the partner → 201, revocation reported clean") as s:
        resp = await sa_partners_client.deactivate_partner(
            pid, reason="QA automation: PARTNER_API_AUTH_ACCESS_CONTROL_014"
        )
        body = resp.json() or {}
        s.check("partner status", "suspended", (body.get("data") or {}).get("status"))
        # The flag is ABSENT when every session ended; present+true means "suspend again".
        s.check(
            "sessionRevocationFailed",
            "<absent/false>",
            body.get("sessionRevocationFailed", "<absent>"),
            ok=not body.get("sessionRevocationFailed"),
        )

    async with async_step(
        "[3/5] The user's live session is refused on its NEXT request", soft=gaps
    ) as s:
        # A 200 means the suspend did not reach its users — the gap v26 closed.
        code = await _me_status(settings, a0, created_resources)
        s.check("/me with the live access token", 401, code)
        ref = await anon.refresh(r0, expected_status=None)
        # A working refresh token can mint a new session around the suspend.
        s.check("HTTP status (refresh token)", 401, ref.status_code)

    async with async_step("[4/5] The user cannot simply log in again", soft=gaps) as s:
        fresh = await anon.login(member.email, member.password, expected_status=None)
        # The STATUS is the contract. The message currently says "Partner account is
        # inactive", which BE guide §5 plans to make uniform — so it is not asserted here.
        s.check(
            "login HTTP status (suspended partner)",
            "4xx (refused)",
            fresh.status_code,
            ok=fresh.status_code >= 400,
        )

    async with async_step("[5/5] Suspending again is safe", soft=gaps) as s:
        again = await sa_partners_client.deactivate_partner(
            pid, reason="QA automation: repeat suspend", expected_status=None
        )
        # The FE is told to 'suspend again' when revocation partly fails.
        s.check(
            "HTTP status (repeat suspend)",
            "< 400 (accepted)",
            again.status_code,
            ok=again.status_code < 400,
        )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_016(
    sa_partners_client, sa_deals_client, seeded_partner, settings, created_resources
):
    """PARTNER_API_AUTH_ACCESS_CONTROL_016: a deal cannot be registered for a non-active partner.

    A pending partner has not been vetted and a suspended one has been stopped — neither may
    claim a new prospect, because a registered deal is a claim on a future commission. The
    rule lives on the deal route rather than in the token, so it is checked from the SA side,
    which is NOT blocked by the partner's own 401: SA registering on a suspended partner's
    behalf must still be refused.

    Negative by nature; the positive counterpart is every deal TC that registers against an
    ACTIVE partner (e.g. PARTNER_API_DEAL_REGISTRATION_PIPELINE_001).
    """
    gaps: list[str] = []

    async with async_step("[1/3] Setup: a PENDING partner, a SUSPENDED partner and a plan"):
        pending = await seeded_partner()  # never approved → status pending
        # The rule is on the deal route, so the suspended partner needs no user (no invite).
        suspended = await seeded_partner(approve=True)
        await sa_partners_client.deactivate_partner(
            suspended.partner_id, reason="QA automation: PARTNER_API_AUTH_ACCESS_CONTROL_016"
        )
        creds = {"partner_id": suspended.partner_id}
        plan_id = await sa_deals_client.pick_billing_plan_id()
        logger.info(
            "SETUP: pending={} suspended={} plan={}",
            pending.partner_id,
            creds["partner_id"],
            plan_id,
        )

    async with async_step(
        "[2/3] Registering for the PENDING partner is refused 403", soft=gaps
    ) as s:
        resp = await sa_deals_client.raw_register_deal(make_deal(pending.partner_id, plan_id))
        # Otherwise an unvetted partner can claim a prospect; confirm with BE.
        s.check("HTTP status (register for a PENDING partner)", 403, resp.status_code)

    async with async_step(
        "[3/3] Registering for the SUSPENDED partner is refused 403", soft=gaps
    ) as s:
        resp = await sa_deals_client.raw_register_deal(make_deal(creds["partner_id"], plan_id))
        # Otherwise the suspend does not stop new commission claims; confirm with BE.
        s.check("HTTP status (register for a SUSPENDED partner)", 403, resp.status_code)

    assert not gaps, "Non-active partner registration gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: neither a pending nor a suspended partner can register a deal")


def _me(resp) -> dict:
    """/auth/me answers at the top level; tolerate a ``data`` envelope too."""
    body = resp.json()
    return body.get("data", body) if isinstance(body.get("data"), dict) else body


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_auth_access_control_004(settings, sa_partners_client, created_resources):
    """PARTNER_API_AUTH_ACCESS_CONTROL_004: an admin needs the second factor, a non-admin does not.

    MFA is role-based (confirmed with dev 2026-11-01, closing the tier-vs-role question OQ-14):
    a partner ADMIN cannot get a session with its password alone — login answers a 2FA
    challenge, the challenge token is no session, a wrong code is refused and the current code
    opens the session; a non-admin with 2FA off gets its session from the password. Runs on the
    fixed Referral admin (`PARTNER_REFERRAL_*`, TOTP enrolled) and its fixed Viewer test
    member. Read-only; the admin login ends that account's other sessions (the
    ``referral_portal`` fixture signs in again on 401). Never disables the admin's 2FA.
    """
    email, password = settings.partner_referral_email, settings.partner_referral_password
    secret = settings.partner_referral_totp_secret
    if not (email and password and secret):
        pytest.skip("BLOCKED: PARTNER_REFERRAL_EMAIL / _PASSWORD / _TOTP_SECRET are not set")
    anon = portal_client(settings)
    created_resources.add(anon.close)

    async with async_step("[1/5] Admin + right password → a 2FA challenge, no session") as s:
        resp = await anon.login(email, password, expected_status=None)
        body = resp.json()
        s.check("HTTP status", "2xx", resp.status_code, ok=200 <= resp.status_code < 300)
        s.check("mfaRequired", True, body.get("mfaRequired"))
        s.check("method", "totp", body.get("method"))
        challenge = body.get("challengeToken")
        s.check("challengeToken", "<issued>", "***" if challenge else None, ok=bool(challenge))
        s.check(
            "accessToken",
            "<absent>",
            "***" if body.get("accessToken") else "<absent>",
            ok=not body.get("accessToken"),
        )
        assert challenge, "the admin login issued no 2FA challenge"  # read below

    async with async_step("[2/5] The challenge token is not a session (/auth/me → 401)") as s:
        probe = portal_client(settings, challenge)
        created_resources.add(probe.close)
        me = await probe.me(expected_status=None)
        s.check("HTTP status (/auth/me with the challenge token)", 401, me.status_code)

    async with async_step("[3/5] A wrong code is refused (401), no session") as s:
        resp = await anon.mfa_verify(challenge, "000000", expected_status=None)
        s.check("HTTP status (wrong code)", 401, resp.status_code)
        s.check(
            "accessToken",
            "<absent>",
            "***" if (resp.json() or {}).get("accessToken") else "<absent>",
            ok=not (resp.json() or {}).get("accessToken"),
        )

    async with async_step("[4/5] The current code → a session; /auth/me: admin, MFA enrolled") as s:
        # A code is accepted once: skip any window this run already spent on this account.
        code = await fresh_totp(secret, used_windows(secret))
        resp = await anon.mfa_verify(challenge, code, expected_status=None)
        token = (resp.json() or {}).get("accessToken")
        s.check(
            "HTTP status (current code)", "2xx", resp.status_code, ok=200 <= resp.status_code < 300
        )
        assert token, f"the current code opened no session — {resp.status_code}"
        session = portal_client(settings, token)
        created_resources.add(session.close)
        me = _me(await session.me())
        s.check("role", "admin", me.get("role"))
        s.check("mfaEnrolled", True, me.get("mfaEnrolled"))

    async with async_step(
        "[5/5] A non-admin (Viewer, 2FA off) gets a session with the password alone"
    ) as s:
        member = await fixed_member_session(
            sa_partners_client, settings, role="viewer", partner="referral"
        )
        created_resources.add(member.portal.close)
        resp = await anon.login(member.email, member.password, expected_status=None)
        body = resp.json()
        s.check(
            "mfaRequired",
            "<absent / false>",
            body.get("mfaRequired"),
            ok=not body.get("mfaRequired"),
        )
        token = body.get("accessToken")
        s.check("accessToken", "<issued>", "***" if token else None, ok=bool(token))
        if token:
            viewer = portal_client(settings, token)
            created_resources.add(viewer.close)
            me = _me(await viewer.me())
            s.check("role", "viewer", me.get("role"))
            s.check("mfaEnrolled", False, bool(me.get("mfaEnrolled")))

    logger.info("RESULT: the admin is gated by 2FA; a non-admin with 2FA off is not")
