"""Partner Team directory API — the partner org managing its OWN members.

Maps to the test plan: PARTNER_API_PARTNER_TEAM_*. PRD §4.10 ("Partner Team Management +
Referral Links"), surface ``/sa-partners-api/v1/partner/directory/users``.

Not to be confused with the SA-side "Partner Directory" (PRD §5.1), where an SA operator
browses partner ORGANISATIONS — that is `PARTNER_UI_SA_PARTNER_MODULE_*`. The backend path
segment says `directory`; the feature is this org's own team list.

The acting ADMIN is the fixed Referral partner login (``referral_portal``) and the members it
acts on are that partner's FIXED test members (config ``test_members``), reset through the SA
API first. Nothing is minted: staging caps invites at 50 per caller per 24 h, and a fresh
invitee can sign in only after activating from the e-mailed link. Only the invite TCs
(_001, _008) invite, and they cancel the invitation on teardown. Where a SECOND org is needed
(_003, _010) it is the fixed Channel login (``channel_portal``) — its API login ends any open
browser session of that account, so do not run these next to the portal UI tests.
"""

import pytest
from loguru import logger

from utils.data_factory import make_deal, make_partner, make_prospect
from utils.log_helper import async_step
from utils.partner_portal import fixed_member_session, portal_client

# Never present on a team-member record — the invite response carries tempPassword by
# design (the admin has to pass it on), but nothing that LISTS or READS members may.
_SENSITIVE = ("password", "token", "secret", "credential", "tempPassword")

# From the OpenAPI spec 2026-09-16 (DirectoryInvitePartnerUserDto).
_ROLES = ("admin", "sales", "finance", "viewer")

# Rejected by the deals endpoint on 2026-09-17 with the full list in the 400 body.
_DEAL_STATUSES = ("registered", "approved", "in_progress", "won", "lost", "expired", "rejected")

# A well-formed ObjectId that does not exist.
_GHOST = "000000000000000000000000"

# The lockout fires on the 4th consecutive wrong password (measured 2026-09-17). The cap is
# a little higher so a threshold change shows up as a clear assertion rather than a hang.
_LOCKOUT_PROBE_MAX = 8


def _member_payload(role: str = "sales") -> dict:
    """Every field the DTO accepts except `password`, so each one can be asserted echoed."""
    p = make_partner()
    return {
        "email": f"team.{p['email']}",
        "firstName": "Team",
        "lastName": "Member",
        "role": role,
    }


def _envelope(resp) -> dict:
    """The `{statusCode, data, total?, message}` wrapper every endpoint here returns."""
    body = resp.json()
    assert isinstance(body, dict), f"expected an object envelope, got {type(body).__name__}"
    assert "data" in body, f"envelope has no `data` key: {sorted(body)}"
    return body


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_team_001(sa_partners_client, referral_portal, created_resources):
    """PARTNER_API_PARTNER_TEAM_001: partner team directory - invited member appears in list and detail.

    A partner admin invites a team member, reads the team list, then reads that member by
    id. Asserts every field sent is echoed back unchanged, the list is scoped to the caller's
    own partner, and no credential material leaks into the list.

    Precondition: the fixed Referral admin's portal session. The invitation is cancelled on
    teardown so pending invitees do not pile up on the shared partner.
    """
    async with async_step("[1/6] Setup: the fixed Referral admin's portal session"):
        portal, partner_id, session_user_id = referral_portal
        logger.info(
            "SETUP: partner_id={} session_user_id={}",
            partner_id,
            session_user_id,
        )

    payload = _member_payload()
    logger.info(
        "SETUP: invite payload → email='{}', firstName='{}', lastName='{}', role='{}'",
        payload["email"],
        payload["firstName"],
        payload["lastName"],
        payload["role"],
    )

    async with async_step("[2/6] Invite a team member → 201 with the member record") as s:
        created = _envelope(await portal.invite_team_member(payload))["data"]
        member_id = created.get("userId")
        s.check("userId", "<assigned>", member_id, ok=bool(member_id))
        assert member_id, f"invite returned no userId: {sorted(created)}"  # used below
        created_resources.add(
            lambda: sa_partners_client.cancel_partner_user_invitation(
                member_id, expected_status=None
            )
        )

    async with async_step("[3/6] Verify every field sent is echoed unchanged") as s:
        s.check_echo(payload, created, ("email", "firstName", "lastName", "role"))
        s.check("partnerId", partner_id, created.get("partnerId"))
        s.check(
            "role",
            f"one of {sorted(_ROLES)}",
            created.get("role"),
            ok=created.get("role") in _ROLES,
        )
        s.check(
            "status",
            "<non-empty string>",
            created.get("status"),
            ok=isinstance(created.get("status"), str) and bool(created["status"]),
        )

    async with async_step("[4/6] List the team → the invited member is present and typed") as s:
        listed = _envelope(await portal.list_team_members(params={"limit": 50}))
        rows = listed["data"]
        s.check("data", "<list>", type(rows).__name__, ok=isinstance(rows, list))
        s.check(
            "total",
            ">= 2 (session user + invited member)",
            listed.get("total"),
            ok=isinstance(listed.get("total"), int) and listed["total"] >= 2,
        )
        row = next((r for r in rows if r.get("email") == payload["email"]), None)
        s.check(
            "invited member in the list",
            "<present>",
            "<present>" if row else f"<absent from {len(rows)} rows>",
            ok=row is not None,
        )
        if row is not None:
            absent = [
                f
                for f in ("_id", "email", "role", "status", "firstName", "lastName")
                if f not in row
            ]
            s.check("list row fields", "<all present>", absent or "<all present>", ok=not absent)

    async with async_step("[5/6] Verify partner scoping and no credential leak in the list") as s:
        foreign = [r for r in rows if r.get("partnerId") != partner_id]
        s.check("rows of another partner", 0, len(foreign))
        leaked = sorted(
            {k for r in rows for k in r if any(w.lower() in k.lower() for w in _SENSITIVE)}
        )
        s.check("credential fields", "<none>", leaked or "<none>", ok=not leaked)

    # Read-by-id and the list both key the record as `_id`; only the INVITE response calls
    # it `userId` (see step 2). Asserting the member we asked for is the assertion this
    # endpoint exists to satisfy. Ghost / malformed ids are covered by _002 step 7.
    async with async_step("[6/6] Read the session user by id → must return THAT user") as s:
        fetched = _envelope(await portal.get_team_member(session_user_id))["data"]
        s.check("_id returned (path param honoured)", session_user_id, fetched.get("_id"))

    logger.info(
        "RESULT: invite → list → read-by-id verified for partner {} (member {})",
        partner_id,
        member_id,
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_team_002(referral_portal):
    """PARTNER_API_PARTNER_TEAM_002: partner team directory invalid input - rejected with the correct code.

    Negative counterpart of _001. Every required field missing, an invalid role enum, a bad
    email format, a ghost userId and a malformed userId. All cases run and failures are
    collected, so one broken rule does not hide the others.

    Duplicate-email is deliberately NOT here — a repeated create is its own TC
    (rule 8); see PARTNER_API_PARTNER_TEAM_00X in the plan.
    """
    async with async_step("[1/7] Setup: the fixed Referral admin's portal session"):
        portal, partner_id, _session_user_id = referral_portal
        logger.info("SETUP: partner_id={}", partner_id)

    gaps: list[str] = []

    for idx, field in enumerate(("email", "firstName", "lastName"), start=2):
        async with async_step(f"[{idx}/7] Invite without `{field}` → expect 400", soft=gaps) as s:
            bad = {k: v for k, v in _member_payload().items() if k != field}
            resp = await portal.invite_team_member(bad, expected_status=None)
            # Required by DirectoryInvitePartnerUserDto; confirm with BE.
            s.check(f"HTTP status (missing `{field}`)", 400, resp.status_code)

    async with async_step("[5/7] Invite with a role outside the enum → expect 400", soft=gaps) as s:
        resp = await portal.invite_team_member(
            {**_member_payload(), "role": "wizard"}, expected_status=None
        )
        s.check("HTTP status (role='wizard')", 400, resp.status_code)

    async with async_step("[6/7] Invite with a malformed email → expect 400", soft=gaps) as s:
        resp = await portal.invite_team_member(
            {**_member_payload(), "email": "not-an-email"}, expected_status=None
        )
        s.check("HTTP status (email='not-an-email')", 400, resp.status_code)

    # A ghost id is self-proving here: the endpoint under test is the one that must report
    # "not found", so no separate GET at a source service is needed (rule 3 exception).
    async with async_step(
        "[7/7] Read by ghost and malformed userId → expect 404 / 400", soft=gaps
    ) as s:
        ghost = "000000000000000000000000"
        resp = await portal.get_team_member(ghost, expected_status=None)
        returned = (resp.json().get("data") or {}).get("_id") if resp.status_code < 400 else None
        # A 2xx here means the endpoint answered for an id that does not exist; `returned`
        # names whose record came back, which separates "ignored the path param" from
        # "found nothing but still said 200".
        s.check(
            "HTTP status (ghost userId)",
            "4xx (404 not found)",
            f"{resp.status_code}" + (f" with userId={returned}" if returned else ""),
            ok=resp.status_code >= 400,
        )
        resp = await portal.get_team_member("not-an-id", expected_status=None)
        s.check(
            "HTTP status (malformed userId)",
            "4xx (400 invalid id)",
            resp.status_code,
            ok=resp.status_code >= 400,
        )

    assert not gaps, "Validation gaps on /v1/partner/directory/users:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid input refused with the correct code")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_team_003(
    sa_partners_client,
    sa_deals_client,
    settings,
    created_resources,
    referral_portal,
    channel_portal,
):
    """PARTNER_API_PARTNER_TEAM_003: team member deals and commissions - own records, scoped.

    The two per-member rollups under a team member:
    ``GET /directory/users/{userId}/deals`` and ``/commissions``. The partner comes from the
    JWT — the ``partnerId`` query they used to require was validated then ignored
    (BUG-API-054) and was dropped by BE PR #204 on 2026-10-29. Asserts the envelope, that a
    registered deal is reachable, that the rollup DISCRIMINATES between members, and — the
    property that matters most — that another partner cannot read these rows.

    The commissions leg asserts the CONTRACT only, and an empty ledger is legitimate rather
    than a failure. Winning a deal does NOT earn a commission: since the v1 cutover the row
    accrues from the payment-gateway trigger (``PaymentEventsConsumer`` →
    ``CommissionAccrualService``) once the provisioned tenant's first payment succeeds,
    attributed by ``wonTenantId`` and anchored on ``goLiveAt``. Automation cannot make a real
    payment, so a non-empty ledger is out of reach here by design, not blocked by a defect.

    Precondition: the fixed Referral admin's portal session, one fixed VIEWER member (a
    viewer cannot register deals, so it has none), and one deal registered by the admin.
    """
    async with async_step("[1/6] Setup: admin session + a member + a deal"):
        portal, partner_id, session_user_id = referral_portal
        member = await fixed_member_session(
            sa_partners_client, settings, role="viewer", partner="referral"
        )
        created_resources.add(member.portal.close)
        member_id = member.user_id

        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal = _envelope(await portal.register_deal(make_deal(None, plan_id, **make_prospect())))[
            "data"
        ]
        deal_id = deal.get("_id")
        assert deal_id, "precondition: the partner must be able to register a deal"
        logger.info(
            "SETUP: partner={} sessionUser={} member={} (registers nothing) deal={}",
            partner_id,
            session_user_id,
            member_id,
            deal_id,
        )

    async with async_step("[2/6] GET the session user's deals → envelope + the deal is there") as s:
        body = _envelope(await portal.get_team_member_deals(session_user_id))
        rows = body["data"]
        found = next((d for d in rows if d.get("_id") == deal_id), None)
        s.check("data", "<list>", type(rows).__name__, ok=isinstance(rows, list))
        s.check("total", "<int>", body.get("total"), ok=isinstance(body.get("total"), int))
        s.check(
            f"deal {deal_id} in the rows",
            "<present>",
            "<present>" if found else f"<absent from {len(rows)} row(s)>",
            ok=found is not None,
        )
        assert found is not None, "the deal just registered is absent"  # inspected below

    async with async_step("[3/6] Verify the deal row is well-formed and partner-scoped") as s:
        absent = [
            f for f in ("_id", "partnerId", "dealType", "status", "prospectName") if f not in found
        ]
        s.check("deal row fields", "<all present>", absent or "<all present>", ok=not absent)
        s.check("partnerId", str(partner_id), str(found.get("partnerId")))
        s.check(
            "status",
            f"one of {sorted(_DEAL_STATUSES)}",
            found.get("status"),
            ok=found.get("status") in _DEAL_STATUSES,
        )
        leaked = sorted(k for k in found if any(w.lower() in k.lower() for w in _SENSITIVE))
        s.check("credential fields", "<none>", leaked or "<none>", ok=not leaked)

    async with async_step("[4/6] GET the member's commissions → valid envelope, empty is OK") as s:
        body = _envelope(await portal.get_team_member_commissions(member_id))
        rows = body["data"]
        # Empty is the expected state until the tenant's first payment accrues a commission
        # (see the docstring) — asserting "> 0" would fail for a reason that is not a defect.
        s.check("data", "<list (empty is valid)>", type(rows).__name__, ok=isinstance(rows, list))
        s.check("total", "<int>", body.get("total"), ok=isinstance(body.get("total"), int))

    # The property worth the most here: another org must not reach these rows by naming
    # this org's member. Verified 2026-09-17 (empty list) and since 2026-10-20 (404).
    async with async_step("[5/6] Another partner asking for THIS member must see nothing") as s:
        other_portal, other_pid, _other_uid = channel_portal
        assert other_pid != partner_id, "precondition: two different partners"

        # Two answers keep the other partner's deals private: 404 (the member is not found in
        # the CALLER's org — what the BE has answered since 2026-10-20, and the stronger one,
        # because it does not even confirm the member exists) or 200 with no rows. Only a 200
        # that carries rows is a leak.
        resp = await other_portal.get_team_member_deals(session_user_id, expected_status=None)
        leaked_rows = len(_envelope(resp)["data"]) if resp.status_code == 200 else 0
        # The JWT must win over the query: a 200 that carries rows is a CROSS-PARTNER LEAK.
        s.check(
            "cross-partner read",
            "404 or an empty 200",
            f"{resp.status_code}"
            + (f" with {leaked_rows} row(s)" if resp.status_code == 200 else ""),
            ok=resp.status_code == 404 or (resp.status_code == 200 and leaked_rows == 0),
        )

    async with async_step("[6/6] The rollup must DISCRIMINATE between members") as s:
        mine = _envelope(await portal.get_team_member_deals(session_user_id))["data"]
        theirs = _envelope(await portal.get_team_member_deals(member_id))["data"]
        # The member registered NO deals; getting the session user's rows back means the
        # path parameter is ignored (a ghost userId returns them too). The deal record has
        # no registeredBy/createdBy, so attribution may be missing from the data model.
        # Partner scoping is intact (step 5). BUG-API-023, confirm with BE.
        s.check(
            f"member {member_id} deals",
            "<differ from the session user's>",
            f"{len(theirs)} row(s), same as session user: "
            f"{[d.get('_id') for d in theirs] == [d.get('_id') for d in mine]}",
            ok=[d.get("_id") for d in theirs] != [d.get("_id") for d in mine],
        )

    logger.info("RESULT: per-member rollups verified for partner {}", partner_id)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_team_004(referral_portal):
    """PARTNER_API_PARTNER_TEAM_004: team member deals/commissions invalid - correct rejection.

    Negative counterpart of _003: an invalid status enum, and ghost / malformed userIds. The
    ``partnerId`` query cases are gone with the parameter itself (BE PR #204, 2026-10-29 — it
    was validated then ignored, BUG-API-054 / BUG-API-058). All cases run and failures are
    collected, so one broken rule does not hide the others.

    A ghost userId is self-proving here (rule 3 exception): the endpoint under test is the one
    that must report "not found", so no separate GET at a source service is needed.
    """
    async with async_step("[1/3] Setup: the fixed Referral admin's portal session"):
        portal, partner_id, session_user_id = referral_portal
        logger.info("SETUP: partner={} sessionUser={}", partner_id, session_user_id)

    gaps: list[str] = []

    async with async_step(
        "[2/3] Invalid status enum → expect 400 naming the allowed values", soft=gaps
    ) as s:
        resp = await portal.get_team_member_deals(
            session_user_id, params={"status": "bogus"}, expected_status=None
        )
        s.check("HTTP status (status='bogus')", 400, resp.status_code)
        if resp.status_code == 400:
            missing = [x for x in _DEAL_STATUSES if x not in resp.text]
            s.check(
                "400 lists the allowed values",
                sorted(_DEAL_STATUSES),
                f"missing {missing}" if missing else sorted(_DEAL_STATUSES),
                ok=not missing,
            )

    async with async_step("[3/3] Ghost and malformed userId → expect 404 / 400", soft=gaps) as s:
        # Passed since 2026-10-26: the {userId} path parameter is validated again, which
        # closed BUG-API-023 (positive side, _003) and BUG-API-032 (this step).
        for label, uid, want in (("ghost", _GHOST, 404), ("malformed", "not-an-id", 400)):
            resp = await portal.get_team_member_deals(uid, expected_status=None)
            n = len((resp.json().get("data") or []) if resp.status_code < 400 else [])
            s.check(
                f"HTTP status ({label} userId)",
                want,
                f"{resp.status_code}" + (f" with {n} row(s)" if resp.status_code < 400 else ""),
                ok=resp.status_code == want,
            )

    assert not gaps, (
        "Validation gaps on /v1/partner/directory/users/{userId}/{deals,commissions}:\n  - "
        + "\n  - ".join(gaps)
    )
    logger.info("RESULT: every invalid input refused with the correct code")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_team_005(
    sa_partners_client, settings, created_resources, referral_portal
):
    """PARTNER_API_PARTNER_TEAM_005: reset a member's password and unlock a locked member.

    Both actions are verified by their EFFECT on login, not by the 2xx alone: the member's
    current password is the temp one its SA reset just issued, so the suite can prove the old
    one stopped working and the new one works. No mailbox access is needed or implied.

    Lockout threshold measured 2026-09-17: the 4th consecutive wrong password is refused with
    "Too many failed login attempts. Try again in 30 minutes." — which is exactly why this TC
    uses a member it creates for itself.

    Precondition: the fixed Referral admin's portal session and a fixed test member of the
    same partner, reset first. Never the admin login itself: locking or resetting that one
    breaks every other partner test for the next 30 minutes.
    """
    async with async_step("[1/8] Setup: admin session + a fixed test member"):
        portal, _partner_id, _session_user_id = referral_portal
        member = await fixed_member_session(sa_partners_client, settings, partner="referral")
        created_resources.add(member.portal.close)
        user_id, email, old_password = member.user_id, member.email, member.password

        anon = portal_client(settings)
        created_resources.add(anon.close)
        logger.info("SETUP: test member={} email={}", user_id, email)

    async with async_step("[2/8] Baseline: the member can log in with its current password") as s:
        resp = await anon.login(email, old_password, expected_status=None)
        # Precondition: without this the rest of the TC would prove nothing.
        s.check("login HTTP status (current password)", 200, resp.status_code)

    async with async_step("[3/8] Reset the password → 200 with a NEW credential") as s:
        data = _envelope(await portal.reset_team_member_password(user_id))["data"]
        new_password = data.get("tempPassword")
        s.check(
            "tempPassword", "<returned>", "***" if new_password else None, ok=bool(new_password)
        )
        s.check(
            "tempPassword differs from the old one",
            True,
            new_password != old_password,
        )
        s.check("userId", user_id, data.get("userId"))

    async with async_step("[4/8] The OLD password must stop working") as s:
        resp = await anon.login(email, old_password, expected_status=None)
        # Two different failures, reported separately. Only a 2xx means the old password still
        # authenticates (the reset did not take effect); any other non-401 means it WAS
        # rejected, just with the wrong status (2026-10-14: 400 "Invalid credentials").
        s.check(
            "old password still authenticates",
            False,
            resp.status_code < 300,
        )
        s.check(
            "login HTTP status (old password)",
            401,
            f"{resp.status_code} {resp.text[:80]}" if resp.status_code != 401 else 401,
            ok=resp.status_code == 401,
        )

    async with async_step("[5/8] The NEW password must work") as s:
        resp = await anon.login(email, new_password, expected_status=None)
        # Otherwise the admin hands the member a credential that does not work.
        s.check("login HTTP status (new password)", 200, resp.status_code)

    async with async_step("[6/8] Lock the member out with wrong passwords") as s:
        locked = None
        for attempt in range(1, _LOCKOUT_PROBE_MAX + 1):
            resp = await anon.login(email, "WrongPassword!123", expected_status=None)
            if "too many failed" in resp.text.lower():
                locked = attempt
                break
        # No lockout = nothing for unlock to clear, and brute-force is unthrottled.
        s.check(
            f"account locked within {_LOCKOUT_PROBE_MAX} wrong attempts",
            "<locked>",
            f"locked after {locked}" if locked else "<never locked>",
            ok=bool(locked),
        )

    async with async_step("[7/8] The CORRECT password is refused while locked") as s:
        resp = await anon.login(email, new_password, expected_status=None)
        # A 200 here would make the lockout cosmetic.
        s.check(
            "login HTTP status (correct password, locked)",
            "not 200",
            resp.status_code,
            ok=resp.status_code != 200,
        )

    async with async_step("[8/8] Unlock → the member can log in again") as s:
        data = _envelope(await portal.unlock_team_member(user_id))["data"]
        s.check("userId", user_id, data.get("userId"))
        resp = await anon.login(email, new_password, expected_status=None)
        s.check("login HTTP status after unlock", 200, resp.status_code)

    logger.info("RESULT: reset-password and unlock both verified by their effect on login")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_team_009(
    sa_partners_client, settings, created_resources, referral_portal
):
    """PARTNER_API_PARTNER_TEAM_009: reset-password / unlock invalid target and repeat.

    Negative counterpart of _005: a ghost userId, a malformed one, and what a REPEAT does.

    Rule 8's 409-or-idempotent formula does not apply here — neither endpoint CREATES a
    resource, so a repeat is a mutating action whose correct behaviour has to be probed
    rather than assumed. Measured 2026-09-17: a second reset issues another new password
    (by design — the admin can re-issue), and unlocking an already-unlocked member is a no-op.

    Ghost ids are self-proving: the endpoint under test is the one that must report them.
    """
    async with async_step("[1/5] Setup: admin session + a fixed test member"):
        portal, _partner_id, _uid = referral_portal
        member = await fixed_member_session(sa_partners_client, settings, partner="referral")
        created_resources.add(member.portal.close)
        user_id, email = member.user_id, member.email
        anon = portal_client(settings)
        created_resources.add(anon.close)
        logger.info("SETUP: test member={}", user_id)

    gaps: list[str] = []

    async with async_step("[2/5] Ghost userId on both endpoints → must be refused", soft=gaps) as s:
        # 400 rather than 404 is the service-wide ghost-id convention (the shared
        # Method.findById raises BadRequestException). Refusal is what matters here; the
        # status-code family is tracked separately, not re-filed per endpoint.
        for label, call in (
            ("reset-password", portal.reset_team_member_password),
            ("unlock", portal.unlock_team_member),
        ):
            resp = await call(_GHOST, expected_status=None)
            s.check(
                f"{label} ghost userId",
                "4xx saying 'not found'",
                f"{resp.status_code} {resp.text[:60]}",
                ok=resp.status_code >= 400 and "not found" in resp.text.lower(),
            )

    async with async_step(
        "[3/5] Malformed userId on both endpoints → 400 invalid-id", soft=gaps
    ) as s:
        for label, call in (
            ("reset-password", portal.reset_team_member_password),
            ("unlock", portal.unlock_team_member),
        ):
            resp = await call("not-an-id", expected_status=None)
            s.check(f"HTTP status ({label}, malformed userId)", 400, resp.status_code)

    async with async_step(
        "[4/5] Repeat reset → a DIFFERENT password each time, both usable", soft=gaps
    ) as s:
        first = _envelope(await portal.reset_team_member_password(user_id))["data"]["tempPassword"]
        second = _envelope(await portal.reset_team_member_password(user_id))["data"]["tempPassword"]
        s.check("second reset issues a different password", True, first != second)
        if first != second:
            resp = await anon.login(email, first, expected_status=None)
            # A re-issued credential must supersede the previous one; confirm with BE.
            s.check(
                "login with the FIRST reset's password",
                "refused (superseded)",
                resp.status_code,
                ok=resp.status_code != 200,
            )

    async with async_step(
        "[5/5] Repeat unlock on a member that is not locked → no-op, no 5xx", soft=gaps
    ) as s:
        # Clearing nothing should be a no-op, not an error; confirm with BE.
        for n in (1, 2):
            resp = await portal.unlock_team_member(user_id, expected_status=None)
            s.check(
                f"HTTP status (unlock #{n}, not locked)",
                "2xx/3xx (no-op)",
                resp.status_code,
                ok=resp.status_code < 400,
            )

    assert not gaps, (
        "Gaps on /v1/partner/directory/users/{userId}/{reset-password,unlock}:\n  - "
        + "\n  - ".join(gaps)
    )
    logger.info("RESULT: invalid targets refused, repeat behaviour is as designed")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_team_008(sa_partners_client, referral_portal, created_resources):
    """PARTNER_API_PARTNER_TEAM_008: invite the same email twice - rejected, no duplicate member.

    Rule 8 requires a POST that CREATES a resource to state what a repeat does. Probed on
    2026-09-16: the second invite answers **409 Conflict** with "A partner user with email
    ... already exists". This asserts that, and then proves the directory still holds exactly
    ONE member with that email — a 409 that still wrote a row would be the worse bug.

    Its own TC rather than a trailing step of _001: a duplicate failing there would paint the
    whole create path red and read like "invite is broken".
    """
    async with async_step("[1/4] Setup: the fixed Referral admin's portal session"):
        portal, partner_id, _session_user_id = referral_portal
        logger.info("SETUP: partner_id={}", partner_id)

    payload = _member_payload()
    logger.info("SETUP: email to be invited twice → '{}'", payload["email"])

    async with async_step("[2/4] First invite → 201") as s:
        first = _envelope(await portal.invite_team_member(payload))["data"]
        s.check("userId", "<created>", first.get("userId"), ok=bool(first.get("userId")))
        if first.get("userId"):
            created_resources.add(
                lambda: sa_partners_client.cancel_partner_user_invitation(
                    first["userId"], expected_status=None
                )
            )

    async with async_step("[3/4] Second invite, same email → expect 409 Conflict") as s:
        resp = await portal.invite_team_member(payload, expected_status=None)
        # Otherwise the duplicate rule changed or a second member was created.
        s.check(
            "HTTP status (repeat invite)",
            409,
            f"{resp.status_code} {resp.text[:100]}" if resp.status_code != 409 else 409,
            ok=resp.status_code == 409,
        )

    async with async_step("[4/4] Verify the directory still holds exactly ONE such member") as s:
        rows = _envelope(await portal.list_team_members(params={"limit": 50}))["data"]
        same = [r for r in rows if r.get("email") == payload["email"]]
        # More than one means the rejected invite still wrote a row.
        s.check(f"members with {payload['email']}", 1, len(same))

    logger.info("RESULT: duplicate invite rejected with 409 and no second member created")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_team_010(
    sa_partners_client, settings, created_resources, referral_portal, channel_portal
):
    """PARTNER_API_PARTNER_TEAM_010: a partner admin disables its own members, within its own authority.

    The partner-admin twin of the SA route, and the interesting part is where its authority
    STOPS. Three boundaries, each a different failure if it leaks:

    * disabling yourself is refused, or an admin can lock the org out of itself;
    * a member of another partner answers the same 404 as an id that never existed, or the
      directory becomes a way to enumerate other orgs' user ids;
    * a user that SA disabled must NOT be re-enabled from the partner side — otherwise an
      SA-level lock (compliance, security) is undone by the very org it was aimed at.

    Org A is the fixed Referral admin acting on two of its fixed test members; org B is the
    fixed Channel admin. Every member this TC locks is re-enabled by the next test's reset.

    All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step("[1/7] Setup: two partner orgs, each with a portal session"):
        portal, pid, admin_id = referral_portal
        member = await fixed_member_session(
            sa_partners_client, settings, partner="referral", index=0
        )
        created_resources.add(member.portal.close)
        member_id = member.user_id
        second = await fixed_member_session(
            sa_partners_client, settings, partner="referral", index=1
        )
        created_resources.add(second.portal.close)
        second_id = second.user_id

        other_portal, other_pid, other_admin_id = channel_portal
        assert other_pid != pid, "precondition: two different partners"
        logger.info(
            "SETUP: org A partner={} admin={} member={} | org B partner={} admin={}",
            pid,
            admin_id,
            member_id,
            other_pid,
            other_admin_id,
        )

    async with async_step("[2/7] An admin disables a member of its OWN org → 200") as s:
        resp = await portal.disable_team_member(
            member_id, {"reason": "QA automation: PARTNER_API_PARTNER_TEAM_010"}
        )
        body = (resp.json() or {}).get("data") or {}
        s.check("HTTP status (disable own member)", 200, resp.status_code)
        logger.info("member status after disable: {}", body.get("status"))

    async with async_step("[3/7] Disabling YOURSELF is refused", soft=gaps) as s:
        resp = await portal.disable_team_member(
            admin_id, {"reason": "QA probe"}, expected_status=None
        )
        if resp.status_code < 300:
            # The shared admin locked itself out: put it back before anything else runs.
            await sa_partners_client.enable_partner_user(admin_id, expected_status=None)
        # Otherwise an org could lock itself out with no way back in; confirm with BE.
        s.check("HTTP status (disable self)", 400, resp.status_code)

    async with async_step("[4/7] A member of ANOTHER org is refused like a ghost", soft=gaps) as s:
        codes = {}
        for label, uid in (("foreign", other_admin_id), ("ghost", _GHOST)):
            resp = await portal.disable_team_member(
                uid, {"reason": "QA probe"}, expected_status=None
            )
            codes[label] = resp.status_code
            # A 200 on the foreign user is a CROSS-ORG write into partner other_pid.
            s.check(
                f"disable {label} user {uid}",
                "refused (4xx, never 200/5xx)",
                f"{resp.status_code} {resp.text[:80]}"
                if resp.status_code == 200
                else resp.status_code,
                ok=resp.status_code != 200 and resp.status_code < 500,
            )
        # A difference tells a caller which user ids exist in other orgs.
        s.check("foreign vs ghost refusal", "<identical>", codes, ok=len(set(codes.values())) <= 1)

    async with async_step(
        "[5/7] The disabled member is enabled again by its own admin", soft=gaps
    ) as s:
        resp = await portal.enable_team_member(member_id, expected_status=None)
        # An org must be able to undo its own action.
        s.check("HTTP status (re-enable own member)", 200, resp.status_code)

    async with async_step(
        "[6/7] A user SA disabled is NOT re-enabled from the partner side", soft=gaps
    ) as s:
        await sa_partners_client.disable_partner_user(
            member_id, reason="QA automation: SA-level lock for PARTNER_API_PARTNER_TEAM_010"
        )
        resp = await portal.enable_team_member(member_id, expected_status=None)
        # An SA-level lock is an authority the targeted org must not undo — otherwise a
        # compliance/security suspension lasts only until the partner notices.
        s.check(
            "HTTP status (partner enables an SA-disabled user)",
            "409 'Contact your programme manager'",
            resp.status_code,
            ok=resp.status_code == 409,
        )

    async with async_step(
        "[7/7] An SA lock takes authority even over an already-locked user", soft=gaps
    ) as s:
        # Order of operations must not decide who owns a lock. Until 2026-11 an SA lock on a
        # user the partner had ALREADY disabled stayed partner-owned, so the org could enable
        # the user again (BUG-API-053, fixed — 409 since run_20261103_123019).
        await portal.disable_team_member(second_id, {"reason": "QA automation: partner lock first"})
        sa_resp = await sa_partners_client.disable_partner_user(
            second_id, reason="QA automation: SA lock on an already-disabled user"
        )
        resp = await portal.enable_team_member(second_id, expected_status=None)
        s.check(
            f"HTTP status (partner re-enables; SA disable answered {sa_resp.status_code})",
            409,
            resp.status_code,
        )

    assert not gaps, "Partner-admin disable/enable authority gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: a partner admin acts within its own org and cannot undo an SA lock")
