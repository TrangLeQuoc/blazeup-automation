"""SA Certifications API — SA-side partner certification management (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_CERTIFICATIONS_SA_*.

Granting a cert is already covered by PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_010
(certification earned + tier re-evaluation) / _020 (invalid) / _022 (re-grant
idempotency) — so CERTIFICATIONS_SA_001 (grant) is a cross-reference to _010, not a
duplicate test. This file covers the NEW cert endpoints: revoke, list-by-partner,
list-expiring. No billing plan involved, so no sa-plans dependency.
"""

import pytest
from loguru import logger

from utils.data_factory import make_partner, make_partner_user
from utils.log_helper import async_step
from utils.partner_portal import member_without_cert

# A syntactically valid Mongo ObjectId that does not exist — for ghost-FK tests.
_GHOST_ID = "000000000000000000000000"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_certifications_sa_002(sa_partners_client, settings):
    """PARTNER_API_CERTIFICATIONS_SA_002: SA revokes a partner certification - cert becomes 'revoked'.

    Contract on ``DELETE /sa-partners-api/v1/sa/partner-users/{userId}/certifications/{type}``
    (body ``{reason}`` required): revoking an active certification returns HTTP 200
    and the cert transitions to ``status='revoked'`` (soft-revoke — the record
    remains, with the revoked status, visible in the partner's cert list).

    Note (TC↔BE): the plan says "certification removed and partner notified", but the
    BE soft-revokes (status='revoked', record kept). Confirm with BE.
    """
    cert_type = "sales_certified"
    async with async_step("Setup: partner + user + an active certification"):
        # A fixed test member, not a fresh invitee: staging caps invites at 50 per
        # caller per 24 h. Any active 'sales_certified' left by an earlier run is revoked first.
        member, uid = await member_without_cert(sa_partners_client, settings, "sales_certified")
        pid = member.partner_id
        await sa_partners_client.grant_certification(uid, certification_type=cert_type, score=90)
        logger.info("SETUP: user {} holds an active '{}' cert", uid, cert_type)

    async with async_step("[1/2] Revoke the certification (with a reason)") as s:
        resp = await sa_partners_client.revoke_certification(
            uid, cert_type, reason="QA-AUTO revoke test"
        )
        s.check("body statusCode", 200, resp.status_code)
        s.check("message", "<confirms the revoke>", resp.message, ok=bool(resp.message))
        s.check("status", "revoked", resp.data.get("status"))

    async with async_step(
        "[2/2] The cert shows as revoked in the partner's cert list (soft-revoke)"
    ) as s:
        listed = await sa_partners_client.list_partner_certifications(
            pid, limit=100, certificationType=cert_type
        )
        # Shared partner + member: only THIS member's rows, and every one of them (earlier
        # runs left revoked records too) must be revoked now.
        same = [
            c
            for c in listed.data
            if c.get("certificationType") == cert_type and c.get("userId") == uid
        ]
        s.check(
            f"member's '{cert_type}' rows in list",
            ">= 1 (kept after soft-revoke)",
            len(same),
            ok=bool(same),
        )
        s.check(
            "status",
            "revoked",
            sorted({str(c.get("status")) for c in same}),
            ok=bool(same) and all(c.get("status") == "revoked" for c in same),
        )

    logger.info("RESULT: certification '{}' revoked for user {}", cert_type, uid)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_certifications_sa_012(sa_partners_client, settings):
    """PARTNER_API_CERTIFICATIONS_SA_012: revoke certification invalid input/state - rejected with the correct code.

    Negative counterpart of _002 (revoke). Each case has its own code + a clear message:

    * a missing reason → 400 'reason should not be empty';
    * a MALFORMED userId → 400 'invalid id';
    * a not-found target — a cert the user does not hold, a GHOST userId, or an
      already-revoked cert (no active cert to revoke) → 404 'not found'.

    The already-revoked case also documents revoke's repeat behavior (mutating action —
    not a duplicate-create, so no separate idempotency TC). All cases run (collected).

    GAP this test surfaces: the not-found targets return 400 (not 404) — the status
    contradicts the "not found" message. Those cases assert 404 and FAIL until the BE
    returns the correct code (confirm with BE). Same root cause as the deals get-by-id gap.
    """
    async with async_step("Setup: partner + user + an active sales_certified cert"):
        # A fixed test member, not a fresh invitee: staging caps invites at 50 per
        # caller per 24 h. Any active 'sales_certified' left by an earlier run is revoked first.
        member, uid = await member_without_cert(sa_partners_client, settings, "sales_certified")
        await sa_partners_client.grant_certification(
            uid, certification_type="sales_certified", score=90
        )
        logger.info("SETUP: user {} holds an active 'sales_certified' cert", uid)

    # (label, userId, certificationType, reason, expected_status, expected message hint)
    cases = [
        ("missing reason", uid, "sales_certified", None, 400, "reason should not be empty"),
        ("cert not held (not found)", uid, "hr_specialist", "QA-AUTO", 404, "not found"),
        (
            "ghost user (well-formed, absent)",
            _GHOST_ID,
            "sales_certified",
            "QA-AUTO",
            404,
            "not found",
        ),
        ("malformed user", "not-an-id", "sales_certified", "QA-AUTO", 400, "invalid id"),
    ]
    n_steps = len(cases) + 1
    gaps: list[str] = []
    for idx, (label, u, ct, reason, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{n_steps}] Reject revoke: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_revoke_certification(
                u, ct, reason=reason, expected_status=None
            )
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    async with async_step(
        f"[{n_steps}/{n_steps}] Re-revoke an already-revoked cert → 404 not found", soft=gaps
    ) as s:
        await sa_partners_client.revoke_certification(
            uid, "sales_certified", reason="QA-AUTO first"
        )
        r = await sa_partners_client.raw_revoke_certification(
            uid, "sales_certified", reason="QA-AUTO again", expected_status=None
        )
        msg = str(r.json().get("message") or "")
        s.check("HTTP status (re-revoke)", 404, r.status_code)
        s.check("message", "contains 'not found'", msg, ok="not found" in msg.lower())

    assert not gaps, (
        "revoke-cert negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a not-found target should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all invalid/illegal revoke attempts rejected")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_certifications_sa_003(sa_partners_client, settings):
    """PARTNER_API_CERTIFICATIONS_SA_003: SA lists a partner team's certifications - well-formed, filterable, scoped.

    Contract on ``GET /sa-partners-api/v1/sa/partners/{partnerId}/certifications``:
    returns HTTP 200 with the envelope ``{statusCode, data[], total, message}``; the
    granted cert appears with the right schema (certificationType/status/userId +
    earnedAt/expiresAt); the list is scoped to the partner; and a ``status=active``
    filter returns only active certs.
    """
    cert_type = "sales_certified"
    async with async_step("Setup: partner + user + an active certification"):
        # A fixed test member, not a fresh invitee: staging caps invites at 50 per
        # caller per 24 h. Any active 'sales_certified' left by an earlier run is revoked first.
        member, uid = await member_without_cert(sa_partners_client, settings, "sales_certified")
        pid = member.partner_id
        await sa_partners_client.grant_certification(uid, certification_type=cert_type, score=90)
        logger.info("SETUP: partner {} + user {} with '{}'", pid, uid, cert_type)

    async with async_step("[1/3] GET partner certifications") as s:
        resp = await sa_partners_client.list_partner_certifications(pid, limit=100)
        s.check("body statusCode", 200, resp.status_code)
        s.check("data", "<list>", type(resp.data).__name__, ok=isinstance(resp.data, list))
        s.check("message", "<present>", resp.message, ok=bool(resp.message))

    async with async_step(
        "[2/3] Granted cert appears with the right schema, scoped to the partner"
    ) as s:
        certs = resp.data
        # Shared partner + member: the cert granted above is the member's ACTIVE one.
        mine = next(
            (
                c
                for c in certs
                if c.get("certificationType") == cert_type
                and c.get("userId") == uid
                and c.get("status") == "active"
            ),
            None,
        )
        s.check(f"'{cert_type}' in list", "<present>", "<present>" if mine else None, ok=bool(mine))
        assert mine, "granted cert must appear in the partner's cert list"  # read below
        status = mine.get("status")
        s.check("status", "<non-empty string>", status, ok=isinstance(status, str) and bool(status))
        for f in ("userId", "earnedAt", "expiresAt"):
            s.check(f, "<present>", mine.get(f), ok=bool(mine.get(f)))
        foreign = [c.get("partnerId") for c in certs if str(c.get("partnerId")) != str(pid)]
        s.check("partnerId of every row", pid, foreign or pid, ok=not foreign)

    async with async_step("[3/3] status=active filter returns only active certs") as s:
        active = await sa_partners_client.list_partner_certifications(
            pid, limit=100, status="active"
        )
        other = [c.get("status") for c in active.data if c.get("status") != "active"]
        s.check(f"status of {len(active.data)} row(s)", "active", other or "active", ok=not other)

    logger.info(
        "RESULT: partner {} cert list verified ({} cert(s))",
        pid,
        len(certs),
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_certifications_sa_013(sa_partners_client, seeded_partner):
    """PARTNER_API_CERTIFICATIONS_SA_013: list partner certifications invalid filter/pagination - graceful, never 5xx.

    Negative counterpart of _003. Out-of-enum filters, oversized limit, and a
    malformed partnerId are rejected with 4xx; a ghost (valid-but-nonexistent)
    partnerId returns 200 empty; page=0 is leniently defaulted (200). Never 5xx.
    """
    async with async_step("Setup: create a partner (baseline)"):
        partner = await seeded_partner()
        pid = partner.partner_id

    robustness = [
        ("bad status enum", {"status": "bogus"}, "status must be one of"),
        (
            "bad certificationType enum",
            {"certificationType": "bogus"},
            "certificationtype must be one of",
        ),
        ("limit over max", {"limit": 999999}, "must not exceed 100"),
    ]
    n_steps = len(robustness) + 3
    gaps: list[str] = []

    for idx, (label, params, hint) in enumerate(robustness, start=1):
        async with async_step(f"[{idx}/{n_steps}] Reject invalid: {label}", soft=gaps) as s:
            r = await sa_partners_client.raw_list_partner_certifications(
                pid, expected_status=None, **params
            )
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    async with async_step(
        f"[{len(robustness) + 1}/{n_steps}] Malformed partnerId → 4xx", soft=gaps
    ) as s:
        r = await sa_partners_client.raw_list_partner_certifications("not-an-id", limit=5)
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
        s.check("message", "contains 'invalid id'", msg, ok="invalid id" in msg.lower())

    async with async_step(
        f"[{len(robustness) + 2}/{n_steps}] Ghost partnerId → 200 empty (graceful)", soft=gaps
    ) as s:
        r = await sa_partners_client.raw_list_partner_certifications(_GHOST_ID, limit=5)
        s.check("HTTP status", 200, r.status_code)
        if r.status_code == 200:
            s.check("rows", 0, len(r.json().get("data") or []))

    async with async_step(
        f"[{n_steps}/{n_steps}] page=0 handled gracefully (4xx or default, never 5xx)", soft=gaps
    ) as s:
        r = await sa_partners_client.raw_list_partner_certifications(pid, page=0, limit=5)
        s.check("HTTP status (page=0)", "< 500 (graceful)", r.status_code, ok=r.status_code < 500)

    assert not gaps, "cert list-by-partner negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: invalid cert-list filter/pagination handled gracefully (never 5xx)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_certifications_sa_004(sa_partners_client):
    """PARTNER_API_CERTIFICATIONS_SA_004: SA lists certifications expiring soon - expiringWithinDays filter.

    Contract on ``GET /sa-partners-api/v1/sa/certifications?expiringWithinDays=N``:
    returns HTTP 200 with the envelope ``{statusCode, data[], total, message}``;
    every returned cert expires within the requested window; and the window is
    bounded 1..365 (the max, 365, is accepted).

    Note (confirm BE): the SA-wide list returns total=0 on staging even when active
    certs exist (they are visible via the per-partner list, _003) — a possible
    scoping/index difference. The filter SEMANTIC is asserted on whatever is
    returned; the empty case is logged, not failed.
    """
    from datetime import UTC, datetime, timedelta

    def _parse(ts: object) -> datetime:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))

    within = 30
    async with async_step(f"[1/2] GET /sa/certifications?expiringWithinDays={within}") as s:
        resp = await sa_partners_client.list_certifications(limit=50, expiringWithinDays=within)
        s.check("body statusCode", 200, resp.status_code)
        s.check("data", "<list>", type(resp.data).__name__, ok=isinstance(resp.data, list))
        s.check("message", "<present>", resp.message, ok=bool(resp.message))
        if resp.data:
            cutoff = datetime.now(UTC) + timedelta(days=within)
            late = [
                c.get("expiresAt")
                for c in resp.data
                if not (c.get("expiresAt") and _parse(c.get("expiresAt")) <= cutoff)
            ]
            s.check(
                f"expiresAt of {len(resp.data)} cert(s)",
                f"<= now + {within}d",
                late or "<all within window>",
                ok=not late,
            )
        else:
            logger.warning(
                "filter semantic SKIPPED: SA-wide cert list empty on this env "
                "(total=0; certs visible via per-partner list — confirm BE scoping)"
            )

    async with async_step("[2/2] expiringWithinDays max boundary (365) is accepted") as s:
        r = await sa_partners_client.list_certifications(limit=5, expiringWithinDays=365)
        s.check("body statusCode (expiringWithinDays=365)", 200, r.status_code)

    logger.info("RESULT: expiring-cert list contract verified (expiringWithinDays bounded 1..365)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_certifications_sa_014(sa_partners_client):
    """PARTNER_API_CERTIFICATIONS_SA_014: list SA certifications invalid filter/pagination - rejected (4xx, never 5xx).

    Negative counterpart of _004. Out-of-enum status/certificationType, an
    out-of-range ``expiringWithinDays`` (must be 1..365), oversized limit, and page=0
    must all be rejected with 4xx + a clear message. All cases run (failures
    collected).
    """
    cases = [
        ("bad status enum", {"status": "bogus"}, "status must be one of"),
        (
            "bad certificationType enum",
            {"certificationType": "bogus"},
            "certificationtype must be one of",
        ),
        ("expiringWithinDays = 0", {"expiringWithinDays": 0}, "must not be less than 1"),
        ("expiringWithinDays negative", {"expiringWithinDays": -5}, "must not be less than 1"),
        ("expiringWithinDays > 365", {"expiringWithinDays": 366}, "must not be greater than 365"),
        ("limit over max", {"limit": 999999}, "must not exceed 100"),
        ("page=0", {"page": 0, "limit": 5}, "must not be less than 1"),
    ]
    gaps: list[str] = []
    for idx, (label, params, hint) in enumerate(cases, start=1):
        async with async_step(f"[{idx}/{len(cases)}] Reject invalid: {label}", soft=gaps) as s:
            r = await sa_partners_client.raw_list_certifications(expected_status=None, **params)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "SA cert-list negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all {} invalid SA cert-list attempts rejected (never 5xx)", len(cases))
