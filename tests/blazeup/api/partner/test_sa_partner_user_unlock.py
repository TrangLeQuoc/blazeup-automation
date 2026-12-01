"""SA unlock of a partner user — POST /v1/sa/partner-users/:userId/unlock (sa-partners-api).

Maps to the test plan: PARTNER_API_PARTNER_USERS_015 / _016. PRD §5.1.

The SA-side twin of the portal's `/v1/partner/directory/users/:userId/unlock` (covered by
PARTNER_TEAM_005): that one lets a partner admin unlock someone in their own org, this one
lets SA unlock any partner user, and both clear the login AND MFA lockouts together.

Two things shape these TCs:

* **The response code proves nothing.** Measured 2026-09-24: calling unlock on a user who is
  not locked still answers 200. So _015 locks the account first and then shows the login
  works again — the effect, not the status code.
* **The threshold is undocumented.** §9.1 does not mention lockout and §5.1 does not mention
  unlock; 4 consecutive failures / 30 minutes is a MEASURED value, not a specified one, so the
  TC discovers it at run time instead of hard-coding it. Raised as OQ-28.

⚠️ Never the shared partner logins: locking one blocks every other partner test for half an
hour. Both TCs use a FIXED test member (config ``test_members``) — no invite, since staging
caps invites at 50 per caller per 24 h and an invitee signs in only after the e-mailed
activation. A lock a failed run leaves behind is cleared by the next test's reset.
"""

import pytest
from loguru import logger

from utils.log_helper import async_step
from utils.partner_portal import fixed_member_session, partner_login, portal_client

# Cap on the discovery loop: high enough to find a threshold well above the measured 4,
# low enough that an unthrottled endpoint fails fast instead of hammering staging.
_LOCKOUT_PROBE_MAX = 8
_WRONG_PASSWORD = "QA-AUTO WrongPassword!123"
_GHOST = "000000000000000000000000"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_015(sa_partners_client, settings, created_resources):
    """PARTNER_API_PARTNER_USERS_015: SA unlocks a locked partner user - login works again.

    Proves the unlock by EFFECT, end to end: a throwaway user logs in, is locked out by
    repeated wrong passwords, is refused even with the CORRECT password while locked, and can
    log in again only after SA calls unlock. Asserting the 200 alone would pass against an
    endpoint that does nothing, because unlock answers 200 on an unlocked user too.

    The lockout threshold is discovered rather than assumed — it is not specified anywhere
    (OQ-28), so the TC reports the number it measured instead of pinning one.

    Precondition: a fixed test member, reset first — never a shared partner login.
    """
    async with async_step("[1/6] Setup: a fixed test member with a known password"):
        member = await fixed_member_session(sa_partners_client, settings)
        created_resources.add(member.portal.close)
        email, password, user_id = member.email, member.password, member.user_id
        anon = portal_client(settings)
        created_resources.add(anon.close)
        logger.info("SETUP: test member {} (user {})", email, user_id)

    async with async_step("[2/6] Baseline: the test member can log in") as s:
        # A failure here means the fixture is broken, not the endpoint under test.
        resp = await partner_login(anon, email, password)
        s.check("HTTP status (login, tempPassword)", 200, resp.status_code)

    async with async_step("[3/6] Wrong passwords lock the account — measure the threshold") as s:
        # The policy is unspecified (OQ-28): no lock means login is unthrottled against brute
        # force and there is nothing for unlock to clear.
        locked_at = None
        for attempt in range(1, _LOCKOUT_PROBE_MAX + 1):
            resp = await partner_login(anon, email, _WRONG_PASSWORD)
            if "too many failed" in resp.text.lower():
                locked_at = attempt
                break
        s.check(
            "locked after N wrong passwords",
            f"N <= {_LOCKOUT_PROBE_MAX} ('too many failed')",
            locked_at or f"not locked after {_LOCKOUT_PROBE_MAX}",
            ok=bool(locked_at),
        )

    async with async_step("[4/6] While locked, even the CORRECT password is refused") as s:
        resp = await partner_login(anon, email, password)
        s.check(
            "HTTP status (login, correct password)",
            "!= 200 (locked)",
            resp.status_code,
            ok=resp.status_code != 200,
        )

    async with async_step("[5/6] SA unlocks the user") as s:
        resp = await sa_partners_client.unlock_partner_user(user_id)
        body = resp.json()
        s.check("userId", user_id, (body.get("data") or {}).get("userId"))
        s.check("message", "<present>", body.get("message"), ok=bool(body.get("message")))

    async with async_step("[6/6] The user can log in again — the effect, not the status code") as s:
        # The assertion the TC exists for: unlock answers 200 even when it clears nothing.
        resp = await partner_login(anon, email, password)
        s.check("HTTP status (login after unlock)", 200, resp.status_code)

    logger.info(
        "RESULT: SA unlock verified by effect — locked at {} attempts, cleared, login restored",
        locked_at,
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_016(sa_partners_client, settings, created_resources):
    """PARTNER_API_PARTNER_USERS_016: SA unlock invalid target and repeat call - correct handling.

    Negative counterpart of _015: a user id that does not exist, one that is not an id at all,
    and the repeat case.

    The repeat is the interesting one. Unlock is a mutating action rather than a create, so
    rule 8's 409-or-idempotent formula does not apply blindly — the question is what the BE
    intends when there is nothing to clear. Measured 2026-09-24: it answers 200. That is
    asserted as the documented behaviour, together with the property that matters more than
    the code — a redundant unlock must not leave the account in a worse state than it found it.

    All cases run and failures are collected.
    """
    async with async_step("[1/4] Setup: a fixed test member"):
        member = await fixed_member_session(sa_partners_client, settings)
        created_resources.add(member.portal.close)
        email, password, user_id = member.email, member.password, member.user_id
        anon = portal_client(settings)
        created_resources.add(anon.close)
        logger.info("SETUP: test member {} (user {})", email, user_id)

    gaps: list[str] = []

    async with async_step(
        "[2/4] A well-formed user id that does not exist → 4xx naming it", soft=gaps
    ) as s:
        # A no-op success on an id that cannot exist hides typos from the SA operator.
        resp = await sa_partners_client.unlock_partner_user(_GHOST, expected_status=None)
        s.check(
            "HTTP status (ghost userId)",
            "4xx (not 2xx, not 5xx)",
            resp.status_code,
            ok=400 <= resp.status_code < 500,
        )
        if 400 <= resp.status_code < 500:
            names_it = _GHOST in resp.text or "not found" in resp.text.lower()
            s.check("message", "names the id or 'not found'", resp.text[:120], ok=names_it)

    async with async_step("[3/4] A user id that is not an id at all → 400", soft=gaps) as s:
        resp = await sa_partners_client.unlock_partner_user("not-an-id", expected_status=None)
        s.check("HTTP status (userId=not-an-id)", 400, resp.status_code)

    async with async_step(
        "[4/4] Unlocking a user who is NOT locked is a harmless no-op", soft=gaps
    ) as s:
        # Measured behaviour is 200 (a no-op); a different code is a contract change.
        first = await sa_partners_client.unlock_partner_user(user_id, expected_status=None)
        s.check("HTTP status (1st unlock, not locked)", 200, first.status_code)
        second = await sa_partners_client.unlock_partner_user(user_id, expected_status=None)
        s.check(
            "HTTP status (2nd unlock)",
            f"== 1st ({first.status_code})",
            second.status_code,
            ok=second.status_code == first.status_code,
        )
        # The property that matters more than the status code: a redundant unlock must not
        # damage an account that was fine to begin with.
        resp = await partner_login(anon, email, password)
        s.check("HTTP status (login after redundant unlocks)", 200, resp.status_code)

    assert not gaps, "Gaps on SA unlock:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: invalid targets refused, redundant unlock harmless and idempotent")
