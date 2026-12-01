"""SA Partner Users API — SA-side partner-portal user management (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_PARTNER_USERS_*.

``GET /sa-partners-api/v1/sa/partner-users`` lists portal users (envelope
``{statusCode, data[], total, message}``), optionally filtered by ``partnerId``.
No billing plan involved, so no sa-plans dependency.

Only the INVITE TCs (_002, _012, _013, _018) invite: staging caps invites at 50 per caller
per 24 h, and an invitee can sign in only after activating from the e-mailed link. Every
other TC works on a FIXED test member (config ``test_members``) that is reset through the
SA API first, so a disable/reset left behind by one run never leaks into the next.
"""

import pytest
from loguru import logger

from utils.data_factory import make_partner, make_partner_user, unique_email
from utils.log_helper import async_step
from utils.partner_portal import (
    fixed_member_session,
    partner_login,
    portal_client,
    require_member_mailbox,
)
from utils.test_members import pick_member

# A user must never expose credential material in the SA list (the invite response
# carries tempPassword for hand-off, but the list must not).
_SENSITIVE = ("password", "token", "secret", "pwd", "credential")

# A syntactically valid Mongo ObjectId that does not exist — for ghost-FK tests.
_GHOST_ID = "000000000000000000000000"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_001(sa_partners_client, settings):
    """PARTNER_API_PARTNER_USERS_001: SA lists portal users for a partner - users with roles, no secret leak.

    Contract on ``GET /sa-partners-api/v1/sa/partner-users?partnerId=``: returns HTTP
    200 with the envelope ``{statusCode, data[], total, message}``; a known member of the
    partner (the fixed test member) appears carrying role + status; the list is scoped to
    the partner; and no sensitive field (password/tempPassword) is exposed.
    """
    async with async_step("Setup: the fixed test member's partner (no invite)"):
        member = pick_member(require_member_mailbox(settings))
        if member is None:
            pytest.skip("BLOCKED: no fixed test member configured (config test_members)")
        pid = member.partner_id
        logger.info("SETUP: partner {} + test member {}", pid, member.email)

    async with async_step("[1/3] GET partner-users filtered by partnerId") as s:
        resp = await sa_partners_client.list_partner_users(partner_id=pid, limit=20)
        s.check("body statusCode", 200, resp.status_code)
        s.check("data", "<list>", type(resp.data).__name__, ok=isinstance(resp.data, list))
        s.check("message", "<present>", resp.message, ok=bool(resp.message))

    async with async_step(
        "[2/3] The member appears with role + status; list scoped to the partner"
    ) as s:
        users = resp.data
        mine = next(
            (u for u in users if str(u.get("email", "")).lower() == member.email.lower()), None
        )
        s.check(
            f"member {member.email} in the list",
            "<present>",
            "<present>" if mine else "<absent>",
            ok=bool(mine),
        )
        assert mine, "the member must appear in its partner's user list"  # read below
        s.check(
            "role",
            "<non-empty string>",
            mine.get("role"),
            ok=isinstance(mine.get("role"), str) and bool(mine.get("role")),
        )
        s.check(
            "status",
            "<non-empty string>",
            mine.get("status"),
            ok=isinstance(mine.get("status"), str) and bool(mine.get("status")),
        )
        s.check("email", "<present>", mine.get("email"), ok=bool(mine.get("email")))
        foreign = [u for u in users if str(u.get("partnerId")) != str(pid)]
        s.check("rows of another partner", 0, len(foreign))

    async with async_step("[3/3] No sensitive field is leaked (password/tempPassword)") as s:
        leaked = sorted(
            {k for u in users for k in u if any(w in str(k).lower() for w in _SENSITIVE)}
        )
        s.check("sensitive keys in the list", "<none>", leaked or "<none>", ok=not leaked)

    logger.info("RESULT: partner {} user list verified ({} user(s))", pid, len(users))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_011(sa_partners_client):
    """PARTNER_API_PARTNER_USERS_011: list partner-users invalid pagination/filter - graceful, never 5xx.

    Negative counterpart of _001. The server must NEVER 5xx on bad input. Validated
    cases are rejected with 4xx; a ghost (valid-but-nonexistent) partnerId returns
    200 empty.

    Observation (weak validation, confirm with BE): unlike the audit-log list,
    ``limit=0`` / non-numeric ``page`` / unknown ``sort`` are silently defaulted
    (HTTP 200) instead of rejected — logged here, not failed (they don't 5xx).
    """
    # Validated → must be 4xx (and never 5xx).
    robustness = [
        ("page=0", {"page": 0, "limit": 5}, "must not be less than 1"),
        ("page=-1", {"page": -1, "limit": 5}, "must not be less than 1"),
        ("limit over max", {"limit": 999999}, "must not exceed 100"),
        ("malformed partnerId", {"partnerId": "not-an-id", "limit": 5}, "mongodb id"),
    ]
    # Currently lenient (defaulted, 200) — observed, not asserted as 4xx.
    observations = [
        ("limit=0", {"limit": 0}),
        ("page non-numeric", {"page": "abc", "limit": 5}),
        ("unknown sort", {"limit": 5, "sort": "bogus"}),
    ]
    n_steps = len(robustness) + 2
    gaps: list[str] = []

    for idx, (label, params, hint) in enumerate(robustness, start=1):
        async with async_step(f"[{idx}/{n_steps}] Reject invalid: {label}", soft=gaps) as s:
            r = await sa_partners_client.raw_list_partner_users(expected_status=None, **params)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    async with async_step(
        f"[{len(robustness) + 1}/{n_steps}] Ghost partnerId → 200 empty (graceful)", soft=gaps
    ) as s:
        r = await sa_partners_client.raw_list_partner_users(
            partnerId="000000000000000000000000", limit=5
        )
        s.check("HTTP status (ghost partnerId)", 200, r.status_code)
        if r.status_code == 200:
            s.check("rows (ghost partnerId)", 0, len(r.json().get("data") or []))

    async with async_step(
        f"[{n_steps}/{n_steps}] Lenient-default params must still not 5xx", soft=gaps
    ) as s:
        # Currently defaulted (200) rather than rejected — observed, only 5xx is a failure.
        for label, params in observations:
            r = await sa_partners_client.raw_list_partner_users(expected_status=None, **params)
            s.check(
                f"HTTP status ({label})",
                "< 500 (lenient default ok)",
                r.status_code,
                ok=r.status_code < 500,
            )

    assert not gaps, "partner-users list negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info(
        "RESULT: invalid pagination/filter handled gracefully (4xx where validated, never 5xx)"
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_002(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_USERS_002: SA invites a partner-portal user - pending, activation link mailed.

    Contract on ``POST /sa-partners-api/v1/sa/partner-users``: a valid invite
    (partnerId + email + firstName + lastName + role) into an ACTIVE partner returns HTTP
    201, persists the user with a server-assigned userId, echoes the submitted fields, and
    the user is retrievable in the partner's list.

    Since 2026-10-29 (KYB/KYC onboarding, dev 2026-11-02) the user is ``pending_activation``:
    the activation link is mailed (valid 72 h, once) and NO password is handed back — the
    plan's "email sent + PENDING user" model. Activating it needs the mailbox: manual.
    """
    async with async_step("Setup: create a partner"):
        partner = await seeded_partner(approve=True)  # members join only an ACTIVE partner
        pid = partner.partner_id
        payload = make_partner_user(pid, role="sales")
        logger.info(
            "SETUP: partner {}; invite email='{}' role='{}'",
            partner.data.get("code"),
            payload["email"],
            payload["role"],
        )

    async with async_step("[1/4] Invite the portal user") as s:
        resp = await sa_partners_client.invite_partner_user(payload)
        uid = resp.data.get("userId")
        s.check("body statusCode", 200, resp.status_code)
        s.check("userId", "<assigned by server>", uid, ok=bool(uid))

    async with async_step("[2/4] Every submitted field is stored (no silent mutation)") as s:
        s.check_echo(payload, resp.data, ("partnerId", "email", "firstName", "lastName", "role"))

    async with async_step("[3/4] User is pending activation, the link is mailed, no password") as s:
        s.check("status", "pending_activation", resp.data.get("status"))
        s.check("activationEmailSent", True, resp.data.get("activationEmailSent"))
        expires = resp.data.get("invitationExpiresAt")
        s.check("invitationExpiresAt", "<set>", expires, ok=bool(expires))
        s.check("password handed back", None, "***" if resp.data.get("tempPassword") else None)

    async with async_step("[4/4] User is retrievable in the partner's user list") as s:
        listed = await sa_partners_client.list_partner_users(partner_id=pid, limit=50)
        found = any((u.get("userId") or u.get("id")) == uid for u in listed.data)
        s.check(
            f"user {uid} in the partner-users list",
            "<present>",
            "<present>" if found else "<absent>",
            ok=found,
        )

    logger.info("RESULT: partner user {} invited (role='{}')", uid, payload["role"])


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_012(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_USERS_012: invite partner-user invalid/missing fields - rejected with 400.

    Negative counterpart of _002. Each invalid/incomplete payload must be rejected
    with 4xx + a descriptive message. The ghost partnerId is self-proving (the
    endpoint returns "Partner ... not found"). All cases run (failures collected).
    """
    async with async_step("Setup: create a partner (valid baseline)"):
        partner = await seeded_partner()
        pid = partner.partner_id
        base = make_partner_user(pid, role="admin")

    def without(field: str) -> dict:
        return {k: v for k, v in base.items() if k != field}

    cases = [
        ("missing email", without("email"), "email must be an email"),
        ("missing firstName", without("firstName"), "firstname"),
        ("missing lastName", without("lastName"), "lastname"),
        ("missing partnerId", without("partnerId"), "partnerid must be a mongodb id"),
        ("invalid role", {**base, "role": "bogus", "email": unique_email()}, "role must be one of"),
        ("invalid email", {**base, "email": "not-an-email"}, "email must be an email"),
        ("ghost partnerId", {**base, "partnerId": _GHOST_ID, "email": unique_email()}, "not found"),
        (
            "malformed partnerId",
            {**base, "partnerId": "not-an-id", "email": unique_email()},
            "mongodb id",
        ),
    ]
    gaps: list[str] = []
    for idx, (label, body, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject invalid invite: {label}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_invite_partner_user(body, expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "invite negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all {} invalid invite attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_013(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_USERS_013: invite the same email twice - must not create a duplicate user.

    Idempotency/duplicate counterpart of _002. Inviting the SAME email to the SAME
    partner a second time must NOT create a second user — it should be idempotent
    (return the existing user) or rejected (409), since email is the login identity.

    GAP (verified 2026-06-25): the API returns 201 and creates a SECOND user with the
    same email (the partner ends up with two users sharing one login). Step [2/2]
    asserts a single user for that email and therefore FAILS until the BE de-dupes —
    confirm with BE (reject duplicate email or make invite idempotent).
    """
    async with async_step("Setup: create a partner + invite a user"):
        partner = await seeded_partner(approve=True)  # members join only an ACTIVE partner
        pid = partner.partner_id
        payload = make_partner_user(pid, role="sales")
        first = await sa_partners_client.invite_partner_user(payload)
        assert first.data.get("userId"), "precondition: first invite must create a user"
        logger.info(
            "SETUP: partner {} + user {} (email {})",
            pid,
            first.data.get("userId"),
            payload["email"],
        )

    async with async_step("[1/2] Re-invite the SAME email") as s:
        r = await sa_partners_client.raw_invite_partner_user(payload, expected_status=None)
        s.check(
            "HTTP status (re-invite)",
            "200/201 (idempotent) or 409 (reject)",
            r.status_code,
            ok=r.status_code in (200, 201, 409),
        )

    async with async_step("[2/2] The partner must NOT end up with a duplicate-email user") as s:
        listed = await sa_partners_client.list_partner_users(partner_id=pid, limit=100)
        same = [u for u in listed.data if u.get("email") == payload["email"]]
        # The BE creating a second user on re-invite is the gap; confirm with BE.
        s.check(f"users with {payload['email']}", 1, len(same))

    logger.info("RESULT: invite idempotency checked (email {})", payload["email"])


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_003(sa_partners_client, settings, created_resources):
    """PARTNER_API_PARTNER_USERS_003: SA resets a partner-portal user's password - fresh credential, repeatable.

    Contract on ``POST /sa-partners-api/v1/sa/partner-users/{userId}/reset-password``:
    returns HTTP 200 and issues a fresh ``tempPassword`` (different from the previous
    one). Reset is a repeatable mutating action — a second reset also succeeds. Runs on a
    fixed test member: a reset needs an ACTIVATED user (a pending one answers 409).

    Note (TC↔BE): the plan says "a reset LINK is sent to the user", but the BE returns
    a new ``tempPassword`` for SA hand-off (temp-password model, same as invite).
    Confirm with BE which model is intended. Idempotency: reset is NOT a create —
    repeating it is a valid operation (each issues a fresh credential), so there is no
    duplicate-create idempotency TC.
    """
    async with async_step("Setup: a fixed test member (capture its current credential)"):
        member = await fixed_member_session(sa_partners_client, settings)
        created_resources.add(member.portal.close)
        uid, old_temp = member.user_id, member.password
        logger.info("SETUP: test member {} (user {})", member.email, uid)

    async with async_step("[1/3] Reset the user's password") as s:
        resp = await sa_partners_client.reset_partner_user_password(uid)
        s.check("body statusCode", 200, resp.status_code)
        s.check("message", "<confirms the reset>", resp.message, ok=bool(resp.message))
        s.check("userId", uid, resp.data.get("userId") or resp.data.get("id"))

    async with async_step("[2/3] A fresh credential is issued (differs from the last one)") as s:
        new_temp = resp.data.get("tempPassword")
        s.check("tempPassword", "<issued>", "***" if new_temp else None, ok=bool(new_temp))
        s.check(
            "tempPassword differs from the previous one",
            True,
            bool(new_temp) and new_temp != old_temp,
        )

    async with async_step("[3/3] Reset is repeatable (mutating action, not one-shot)") as s:
        again = await sa_partners_client.reset_partner_user_password(uid)
        s.check("body statusCode (second reset)", 200, again.status_code)

    logger.info("RESULT: password reset for user {} (fresh credential, repeatable)", uid)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_014(sa_partners_client):
    """PARTNER_API_PARTNER_USERS_014: reset password with invalid id - rejected with the correct code.

    Negative counterpart of _003. Self-proving (the endpoint returns "not found" /
    "invalid id"):

    * a GHOST userId (well-formed but non-existent) → 404 'not found';
    * a MALFORMED userId → 400 'invalid id'.

    GAP this test surfaces: the ghost userId returns 400 (not 404) — the status
    contradicts its own "not found" message. That case asserts 404 and FAILS until the
    BE returns the correct code (confirm with BE). Same root cause as the deals get-by-id gap.
    """
    # (label, userId, expected_status, message hint)
    cases = [
        ("ghost userId (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed userId", "not-an-id", 400, "invalid id"),
    ]
    gaps: list[str] = []
    for idx, (label, uid, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject reset: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_reset_partner_user_password(uid)
            try:
                msg = str(r.json().get("message") or "")
            except ValueError:
                msg = r.text[:120]
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, (
        "reset-password negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: invalid reset-password attempts rejected (ghost/malformed id)")


# ── SA disable / enable a partner portal user (BE guide §1.4, v26) ───────────────────
_GHOST_USER = "000000000000000000000000"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_017(sa_partners_client, settings, created_resources):
    """PARTNER_API_PARTNER_USERS_017: SA disables a partner user and the session dies at once.

    The lock has to actually lock. Before the v26 auth hardening a revoked user kept working
    until its access token expired, so disabling someone left them up to 15 minutes of
    continued access to commissions and bank details. Now the NEXT request must fail. This
    walks the whole lifecycle on the SA surface: disable (with the mandatory audited reason)
    → the live session is refused → enable → the user is active again but is NOT signed back
    in, so the dead token stays dead and only a fresh login works.
    """
    gaps: list[str] = []

    async with async_step("[1/5] Setup: a fixed test member, logged in"):
        # A non-admin member: disabling it can never leave the org without an admin. If the
        # TC stops before step 4, the next test's reset re-enables it.
        member = await fixed_member_session(sa_partners_client, settings)
        portal, user_id = member.portal, member.user_id
        created_resources.add(portal.close)
        logger.info("SETUP: test member {} (user {}) logged in", member.email, user_id)

    async with async_step("[2/5] Disable with the mandatory reason → 200 + status suspended") as s:
        resp = await sa_partners_client.disable_partner_user(
            user_id, reason="QA automation: PARTNER_API_PARTNER_USERS_017"
        )
        body = (resp.json() or {}).get("data") or {}
        # Otherwise the directory would still show them as usable.
        s.check("user status after disable", "suspended", body.get("status"))

    async with async_step("[3/5] The live session is refused on its NEXT request") as s:
        probe = await portal.get_dashboard(expected_status=None)
        # A 200 means the lock waits for the access token to expire — the gap the v26 auth
        # hardening closed.
        s.check("HTTP status (disabled user's live session)", 401, probe.status_code)

    async with async_step("[4/5] Enable → 200 + the user is active again", soft=gaps) as s:
        resp = await sa_partners_client.enable_partner_user(user_id)
        body = (resp.json() or {}).get("data") or {}
        s.check(
            "user status after enable",
            "<not suspended>",
            body.get("status"),
            ok=body.get("status") != "suspended",
        )

    async with async_step("[5/5] Enabling does NOT sign the user back in", soft=gaps) as s:
        again = await portal.get_dashboard(expected_status=None)
        # A revoked token must stay revoked: re-enabling restores the ACCOUNT, not the session.
        s.check("HTTP status (old session after enable)", 401, again.status_code)
        # ...but a fresh login must work, otherwise "enable" restored nothing usable.
        anon = portal_client(settings)
        try:
            fresh = await partner_login(anon, member.email, member.password, expected=(200, 201))
        finally:
            await anon.close()
        s.check(
            "fresh login HTTP status",
            "200/201",
            fresh.status_code,
            ok=fresh.status_code in (200, 201),
        )

    assert not gaps, "SA disable/enable lifecycle gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: SA disable locks immediately, enable restores the account only")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_users_018(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_USERS_018: SA disable/enable invalid input - rejected with the correct code.

    Negative counterpart of _017. The audited reason is the point of the route — a lock with
    no written justification is not auditable — so every way of omitting it must be refused.
    The id cases carry a second property: a ghost id and a malformed id must be refused
    IDENTICALLY, or the route becomes a way to discover which user ids exist.

    All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step("[1/4] Setup: an active partner + an invited user") as s:
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        invited = await sa_partners_client.invite_partner_user(make_partner_user(pid))
        invited_id = invited.data.get("userId")
        # Step 4 is only meaningful on a user that never activated. Until 2026-10-29 an invite
        # created an ACTIVE user, and BUG-API-052 was raised on that false premise.
        s.check("invited user status", "pending_activation", invited.data.get("status"))
        logger.info("SETUP: partner={} invited user={}", pid, invited_id)

    async with async_step("[2/4] A disable with no usable reason is refused", soft=gaps) as s:
        # The reason is the audit trail for the lock; confirm with BE.
        for label, payload in (
            ("missing reason", {}),
            ("empty reason", {"reason": ""}),
            ("reason over 2000 chars", {"reason": "x" * 2001}),
        ):
            resp = await sa_partners_client.raw_disable_partner_user(invited_id, payload)
            s.check(f"HTTP status (disable with {label})", 400, resp.status_code)

    async with async_step(
        "[3/4] A ghost and a malformed userId are refused identically", soft=gaps
    ) as s:
        codes = {}
        for label, uid in (("ghost", _GHOST_USER), ("malformed", "not-an-id")):
            resp = await sa_partners_client.raw_disable_partner_user(uid, {"reason": "QA probe"})
            codes[label] = resp.status_code
            s.check(
                f"HTTP status (disable {label} userId)",
                "refused (4xx, never 200/5xx)",
                f"200 {resp.text[:80]}" if resp.status_code == 200 else resp.status_code,
                ok=resp.status_code != 200 and resp.status_code < 500,
            )
        # A difference lets a caller tell which user ids exist.
        s.check(
            "ghost vs malformed refusal", "<identical>", codes, ok=len(set(codes.values())) <= 1
        )

    async with async_step("[4/4] An INVITED user cannot be enabled into existence", soft=gaps) as s:
        # Per the BE guide §1.4, enabling a user whose invite has not been accepted is 409 —
        # "enabled" would otherwise claim an account that was never completed.
        resp = await sa_partners_client.enable_partner_user(invited_id, expected_status=None)
        s.check("HTTP status (enable an INVITED user)", 409, resp.status_code)

    assert not gaps, "SA disable/enable validation gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid disable/enable attempt refused with the correct code")
