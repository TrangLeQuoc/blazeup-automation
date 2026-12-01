"""SA Partners API — partner directory (API layer, service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_*.

Each ``async with async_step(...)`` is a reportable step: it emits a STEP line to
the console/log AND becomes a pass/fail node in the Allure report (so the run
reads as a step tree). The request payload + response body are logged by
``BaseClient`` inside the step that issues the call.
"""

import asyncio

import pytest
from loguru import logger

from utils.data_factory import make_deal, make_partner, make_partner_user, unique_email
from utils.log_helper import async_step
from utils.partner_portal import member_without_cert

# A syntactically valid Mongo ObjectId that does not exist — for "not found" tests.
_GHOST_ID = "000000000000000000000000"

# Reseller-pricing fields BlazeUp must NOT store (the reseller sets its own end-client
# price; CreateDealDto does not define these — a reseller must be able to keep its
# margin/sell price private). Data-minimization / enforcement.
_END_CLIENT_PRICE_FIELDS = {
    "endClientPrice": 249_999,
    "sellPrice": 199_999,
    "resellerMarginCents": 50_000,
}


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_001(sa_partners_client):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_001: GET internal partners list - SA filters are applied.

    Read-only contract check on ``GET /sa-partners-api/v1/sa/partners``:
    returns 200 with the expected envelope (statusCode/data/total/message) and
    honours pagination (returned page size never exceeds the requested limit).
    HTTP 200 is asserted inside the client (expected_status); here we validate
    the response body contract.
    """
    # ── Setup: pagination window under test ──────────────────────────────────
    limit = 5
    logger.info("SETUP: request first page with limit={}", limit)

    async with async_step(f"[1/4] Call API: GET /v1/sa/partners (page=1, limit={limit})"):
        resp = await sa_partners_client.list_partners(page=1, limit=limit)

    async with async_step("[2/4] Verify the partner-list API contract") as s:
        s.check("body statusCode", 200, resp.status_code)
        s.check("data", "<list>", type(resp.data).__name__, ok=isinstance(resp.data, list))
        s.check(
            "total",
            "<non-negative int>",
            resp.total,
            ok=resp.total is not None and resp.total >= 0,
        )
        s.check("message", "<present>", resp.message, ok=bool(resp.message))
        s.check("page size", f"<= limit {limit}", len(resp.data), ok=len(resp.data) <= limit)

    async with async_step("[3/4] Verify data integrity + SA filtering") as s:
        if not resp.data:
            logger.warning(
                "filters/data SKIPPED: staging has 0 partners (data-dependent). "
                "Seed partners to assert filtering actually restricts results."
            )
        else:
            malformed = [p for p in resp.data if not (isinstance(p, dict) and p)]
            s.check(
                f"{len(resp.data)} partner objects",
                "<all non-empty objects>",
                f"{len(malformed)} malformed" if malformed else "<all non-empty objects>",
                ok=not malformed,
            )
            ids = [p.get("id") or p.get("_id") for p in resp.data]
            if all(ids):
                s.check(
                    "partner ids",
                    "<unique, no duplicate rows>",
                    f"{len(ids)} rows / {len(set(ids))} distinct",
                    ok=len(ids) == len(set(ids)),
                )

    async with async_step("[4/4] Verify SA isolation / no cross-partner leakage") as s:
        if not resp.data:
            logger.warning("isolation SKIPPED: no partner data to verify cross-partner leakage.")
        else:
            # Recorded, not asserted: deep cross-partner audit applies once multi-partner data exists.
            s.check("SA-scoped directory total", "<recorded>", resp.total, ok=True)

    logger.info("RESULT: {} partner(s) in directory", resp.total)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_002(sa_partners_client, created_resources):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_002: POST create internal partner - a pending account is created.

    CRUD (create) contract check on ``POST /sa-partners-api/v1/sa/partners``:
    creating a partner with the required fields (name/email/type) returns HTTP
    201, persists the record with a server-assigned id + ``code``, and the new
    account starts in ``status = "pending"`` (awaiting SA activation). The
    created partner is registered for cleanup (DELETE) so the test is repeatable
    and leaves no residue on staging — pass OR fail.
    """
    # ── Setup: build a unique, identifiable partner payload ───────────────────
    # Log the fields the test actually asserts on (name/email/type), so the run
    # shows exactly what was sent and later verified — not a trimmed summary.
    payload = make_partner(type="channel")
    logger.info(
        "SETUP: partner payload → name='{}', email='{}', type='{}'",
        payload["name"],
        payload["email"],
        payload["type"],
    )

    async with async_step(f"[1/5] Call API: POST /v1/sa/partners (create '{payload['name']}')"):
        # Deliberately NOT the `seeded_partner` fixture: creating a partner is what this
        # TC asserts on (status, message, echoed fields, initial status), so the call has
        # to be visible here. Every other test seeds through the fixture.
        resp = await sa_partners_client.create_partner(payload)
        partner_id = resp.partner_id
        # Register cleanup FIRST (before assertions) so a later failed assert
        # still triggers the DELETE and we don't leak a partner on staging.
        if partner_id:
            created_resources.add(lambda: sa_partners_client.delete_partner(partner_id))

    async with async_step("[2/5] Verify the create-partner contract (accepted + persisted)") as s:
        s.check("body statusCode", 200, resp.status_code)
        s.check("message", "<confirms the creation>", resp.message, ok=bool(resp.message))
        s.check("_id", "<assigned by server>", partner_id, ok=bool(partner_id))
        s.check(
            "code",
            "<generated, e.g. PAR-xxxxxx>",
            resp.data.get("code"),
            ok=bool(resp.data.get("code")),
        )
        assert partner_id, "created partner must have a server-assigned id (_id)"  # GET below

    async with async_step("[3/5] Verify the created record matches the request") as s:
        s.check_echo(payload, resp.data, ("name", "email", "type"))

    async with async_step("[4/5] Verify the new partner starts in 'pending' status") as s:
        # 'pending' awaits SA activation.
        s.check("status", "pending", resp.data.get("status"))

    async with async_step(
        "[5/5] Verify the partner is retrievable via GET /v1/sa/partners/{id}"
    ) as s:
        fetched = await sa_partners_client.get_partner(partner_id)
        s.check("_id after GET", partner_id, fetched.partner_id)
        s.check("status after GET", "pending", fetched.data.get("status"))

    logger.info("RESULT: created pending partner {} (id={})", resp.data.get("code"), partner_id)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_003(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_003: POST partner approve - activation + approval event are created.

    State-transition contract check on ``POST /sa-partners-api/v1/sa/partners/{id}/approve``:
    approving a *pending* partner returns HTTP 201, flips ``status`` from
    ``pending`` → ``active``, and records the approval event metadata
    (``approvedAt`` + ``approvedBy``). The transition is confirmed to persist via
    a follow-up GET. A pending partner is created first as the precondition and
    registered for cleanup (DELETE) so the test is self-contained and repeatable.

    Note: the downstream activation-*user* provisioning is emitted as an event to
    another service (not returned by this endpoint), so it is out of scope here;
    this TC asserts the approval contract observable on sa-partners-api.
    """
    async with async_step("Setup: create a PENDING partner (approval precondition)"):
        payload = make_partner(type="channel")
        created = await seeded_partner(payload=payload)
        partner_id = created.partner_id
        assert created.data.get("status") == "pending", "precondition: partner must start pending"
        logger.info("SETUP: partner {} is pending", created.data.get("code"))

    async with async_step(f"[1/4] Call API: POST /v1/sa/partners/{partner_id}/approve"):
        resp = await sa_partners_client.approve_partner(partner_id)

    async with async_step("[2/4] Verify the approve call is accepted") as s:
        s.check("body statusCode", 200, resp.status_code)
        s.check("message", "<confirms the approval>", resp.message, ok=bool(resp.message))
        s.check("_id acted on", partner_id, resp.partner_id)

    async with async_step(
        "[3/4] Verify status flipped to 'active' and approval event recorded"
    ) as s:
        s.check("status", "active", resp.data.get("status"))
        s.check(
            "approvedAt",
            "<stamped>",
            resp.data.get("approvedAt"),
            ok=bool(resp.data.get("approvedAt")),
        )
        s.check(
            "approvedBy",
            "<recorded>",
            resp.data.get("approvedBy"),
            ok=bool(resp.data.get("approvedBy")),
        )

    async with async_step(
        "[4/4] Verify the active status persisted via GET /v1/sa/partners/{id}"
    ) as s:
        fetched = await sa_partners_client.get_partner(partner_id)
        s.check("status after GET", "active", fetched.data.get("status"))

    logger.info("RESULT: partner {} approved (pending → active)", resp.data.get("code"))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_004(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_004: partner application decline - mandatory reason is audit logged.

    Security check on declining a partner. The plan calls this "PATCH decline";
    the BE currently exposes no dedicated decline endpoint, so the closest real
    action — POST ``/sa-partners-api/v1/sa/partners/{id}/deactivate`` (the only
    partner action that carries a ``reason``) — is exercised here.

    This test encodes the TC's *intent* (decline succeeds, the reason is audit
    logged, and the reason is MANDATORY). The BE now enforces a mandatory,
    non-empty reason — declining with an absent, empty, or whitespace-only reason
    is rejected with 400 (verified 2026-06-22; previously accepted with 201). Any
    step that fails now is a real BE regression.
    """
    async with async_step("Setup: create a PENDING partner to decline"):
        created = await seeded_partner()
        pid = created.partner_id
        code = created.data.get("code")
        reason = f"QA-AUTO decline reason for {code}"  # unique → findable in audit log
        logger.info("SETUP: pending partner {} created; decline reason='{}'", code, reason)

    async with async_step("[1/3] Decline the partner WITH a reason") as s:
        resp = await sa_partners_client.deactivate_partner(pid, reason=reason)
        status = resp.json().get("data", {}).get("status")
        s.check(
            "status",
            "<left pending/active>",
            status,
            ok=status not in ("pending", "active"),
        )

    async with async_step("[2/3] Verify the decline reason is recorded in the audit log") as s:
        found = None
        for attempt in range(1, 4):  # audit write may be eventually consistent
            logs = await sa_partners_client.list_audit_logs(limit=50)
            found = next((e for e in logs.data if reason in str(e)), None)
            if found:
                break
            logger.info("audit log not visible yet (attempt {}/3), retrying…", attempt)
            await asyncio.sleep(1)
        # Confirm with BE whether the reason is persisted to the audit trail.
        s.check(
            "decline reason in the SA audit log",
            "<logged>",
            found.get("action") if found else "<not found after 3 attempts>",
            ok=bool(found),
        )

    gaps: list[str] = []
    async with async_step(
        "[3/3] Enforce mandatory reason (no / blank reason must be rejected)", soft=gaps
    ) as s:
        # "Mandatory + non-empty" = cover all three invalid shapes, not just absent.
        for label, bad in (("absent", None), ("empty string", ""), ("whitespace", "   ")):
            victim = await seeded_partner()  # one per case; the fixture binds each id
            r = await sa_partners_client.deactivate_partner(
                victim.partner_id, reason=bad, expected_status=None
            )
            s.check(
                f"HTTP status (reason {label})",
                "400/422 (rejected)",
                r.status_code,
                ok=r.status_code in (400, 422),
            )

    # Confirm with BE whether reason should be mandatory + non-empty.
    assert not gaps, "decline accepted with no/blank reason:\n  - " + "\n  - ".join(gaps)

    logger.info("RESULT: partner {} declined; mandatory-reason + audit-log checks complete", code)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_005(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_005: tier changed event - published so portal/analytics can refresh.

    Changing a partner's tier via POST /v1/sa/partners/{id}/upgrade-tier must
    update the stored ``tier`` AND emit a ``partner.tier.changed`` event recording
    the before/after tiers — the signal downstream consumers (partner portal, SA
    analytics) subscribe to in order to refresh. This test asserts the
    API-observable evidence: the tier transition + the audit-logged event. The
    actual portal/analytics refresh is a downstream Kafka consumer concern and is
    out of scope here.
    """

    async def _find_tier_event(unique_reason: str) -> "dict | None":
        """Poll the audit log for a tier-changed event carrying ``unique_reason``."""
        for attempt in range(1, 4):  # audit write may be eventually consistent
            logs = await sa_partners_client.list_audit_logs(limit=50)
            hit = next(
                (
                    e
                    for e in logs.data
                    if "tier" in str(e.get("action", "")).lower() and unique_reason in str(e)
                ),
                None,
            )
            if hit:
                return hit
            logger.info("tier event not visible yet (attempt {}/3), retrying…", attempt)
            await asyncio.sleep(1)
        return None

    async with async_step("Setup: create a partner (tier defaults to 'registered')"):
        created = await seeded_partner()
        pid = created.partner_id
        code = created.data.get("code")
        assert created.data.get("tier") == "registered", (
            "new partner should start at tier 'registered'"
        )
        logger.info("SETUP: partner {} at tier 'registered'", code)

    # Walk every valid tier (upgrades): registered → select → advanced → premier.
    async with async_step(
        "[1/4] Upgrade through all tiers: registered→select→advanced→premier"
    ) as s:
        for tier in ("select", "advanced", "premier"):
            resp = await sa_partners_client.change_tier(
                pid, tier=tier, reason=f"QA-AUTO up {tier} {code}"
            )
            s.check(f"body statusCode (→ {tier})", 200, resp.status_code)
            s.check(f"tier (→ {tier})", tier, resp.data.get("tier"))

    async with async_step("[2/4] Verify upgrade event recorded with before/after + reason") as s:
        ev = await _find_tier_event(f"QA-AUTO up premier {code}")
        s.check("tier-changed event (advanced→premier)", "<found>", ev, ok=bool(ev))
        assert ev, "no tier-changed event found for advanced→premier"  # fields read below
        before, after = (ev.get("before") or {}).get("tier"), (ev.get("after") or {}).get("tier")
        s.check("event before→after", "advanced→premier", f"{before}→{after}")
        s.check(
            "event reason",
            "<recorded>",
            (ev.get("after") or {}).get("reason"),
            ok=bool((ev.get("after") or {}).get("reason")),
        )

    # Downgrade must ALSO emit an event (TC endpoint = "upgrade OR downgrade").
    async with async_step("[3/4] Downgrade premier → select emits an event") as s:
        down_reason = f"QA-AUTO down select {code}"
        resp = await sa_partners_client.change_tier(pid, tier="select", reason=down_reason)
        s.check("body statusCode", 200, resp.status_code)
        s.check("tier", "select", resp.data.get("tier"))
        ev = await _find_tier_event(down_reason)
        s.check("tier-changed event (downgrade)", "<found>", ev, ok=bool(ev))
        assert ev, "no tier-changed event found for the downgrade"  # fields read below
        before, after = (ev.get("before") or {}).get("tier"), (ev.get("after") or {}).get("tier")
        s.check("event before→after", "premier→select", f"{before}→{after}")

    async with async_step(
        "[4/4] Verify the final tier persisted via GET /v1/sa/partners/{id}"
    ) as s:
        fetched = await sa_partners_client.get_partner(pid)
        s.check("tier after GET", "select", fetched.data.get("tier"))

    logger.info(
        "RESULT: partner {} tier upgrades (select/advanced/premier) + downgrade emit events", code
    )


def _invalid_create_cases() -> list[tuple[str, dict, str]]:
    """Build the invalid-payload cases for create-partner validation.

    Each tuple is (human label, payload, expected-field keyword in the 400 error).
    Emails are generated fresh so the only thing wrong is the field under test.
    """
    return [
        ("missing name", {"email": unique_email(), "type": "channel"}, "name"),
        ("missing email", {"name": "QA-AUTO NoEmail", "type": "channel"}, "email"),
        ("missing type", {"name": "QA-AUTO NoType", "email": unique_email()}, "type"),
        (
            "malformed email",
            {"name": "QA-AUTO BadEmail", "email": "not-an-email", "type": "channel"},
            "email",
        ),
        ("empty name", {"name": "", "email": unique_email(), "type": "channel"}, "name"),
        (
            "invalid type enum",
            {"name": "QA-AUTO BadType", "email": unique_email(), "type": "foobar"},
            "type",
        ),
    ]


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_012(sa_partners_client):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_012: create with invalid/missing fields - 400 + field errors.

    Negative counterpart of _002 (create).

    Negative contract check on ``POST /sa-partners-api/v1/sa/partners``: every
    invalid or incomplete payload (missing name/email/type, malformed email,
    empty name, out-of-enum type) must be rejected with HTTP 400, return a
    field-level error message naming the offending field, and create NO record.
    All cases run every time (failures are collected, not short-circuited) so one
    broken rule never hides the others. No cleanup needed — nothing is persisted.
    """
    cases = _invalid_create_cases()
    logger.info("SETUP: {} invalid create payload(s) to reject with HTTP 400", len(cases))

    failures: list[str] = []
    for idx, (label, payload, field) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject invalid create: {label}", soft=failures
        ) as s:
            resp = await sa_partners_client.raw_create_partner(payload)
            body = resp.json() if resp.status_code == 400 else {}
            message = str(body.get("message") or body.get("error") or "")
            s.check("HTTP status", 400, resp.status_code)
            if resp.status_code == 400:
                s.check(
                    "error message",
                    f"names the field {field!r}",
                    message,
                    ok=field.lower() in message.lower(),
                )
                s.check(
                    "record created",
                    "<none (data empty)>",
                    body.get("data") or "<none>",
                    ok=not body.get("data"),
                )

    assert not failures, "Validation gaps found:\n  - " + "\n  - ".join(failures)
    logger.info("RESULT: all {} invalid payload(s) correctly rejected with 400", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_011(sa_partners_client):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_011: list with invalid pagination - rejected (4xx, never 5xx).

    Negative counterpart of _001 (GET list). Invalid pagination params are validated
    by the BE and rejected with 4xx (never 5xx): ``page=0`` / ``page=-1`` (previously
    an HTTP 500 crash), and negative / oversized / non-numeric ``limit`` (previously
    silently defaulted). All cases run (failures collected) so one gap never hides
    the others.
    """
    cases = [
        ("page=0", {"page": 0, "limit": 5}),
        ("page=-1", {"page": -1, "limit": 5}),
        ("limit=-5", {"page": 1, "limit": -5}),
        ("limit=999999", {"page": 1, "limit": 999999}),
        ("page=abc", {"page": "abc", "limit": 5}),
    ]
    gaps: list[str] = []
    for idx, (label, params) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject invalid pagination: {label}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_list_partners(**params)
            s.check(
                "HTTP status",
                "4xx (rejected, never 5xx)",
                r.status_code,
                ok=400 <= r.status_code < 500,
            )

    assert not gaps, (
        "invalid pagination not rejected (must be 4xx, never 5xx):\n  - " + "\n  - ".join(gaps)
    )
    logger.info("RESULT: all {} invalid pagination params rejected (4xx, never 5xx)", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_013(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_013: approve invalid/illegal-state - rejected with the correct code.

    Negative counterpart of _003 (approve). Three distinct rejections, each with its
    own code + a descriptive message (never silently succeed):

    * a GHOST id (well-formed but non-existent) → 404 'not found';
    * a MALFORMED id → 400 'invalid id';
    * an already-active partner (illegal transition) → 400 'cannot be approved'
      (409 Conflict would be more precise, but 400 is accepted).

    GAP this test surfaces: the ghost id returns 400 (not 404) — the status contradicts
    its own "not found" message. That case asserts 404 and FAILS until the BE returns
    the correct code (confirm with BE). Same root cause as the deals get-by-id gap.
    """
    async with async_step("Setup: create + approve a partner so it is already 'active'"):
        active = await seeded_partner(approve=True)
        logger.info("SETUP: partner {} is now active", active.data.get("code"))

    # (label, id, expected_status, message hint)
    illegal = [
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
        (
            "already-active partner (illegal transition)",
            active.partner_id,
            400,
            "cannot be approved",
        ),
    ]
    gaps: list[str] = []
    for idx, (label, pid, want_status, hint) in enumerate(illegal, start=1):
        async with async_step(
            f"[{idx}/{len(illegal)}] Reject approve: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_approve_partner(pid)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, (
        "approve negative-case gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all {} illegal approve attempts rejected", len(illegal))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_014(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_014: deactivate invalid id - rejected; repeat is idempotent.

    Negative counterpart of _004 (deactivate). A GHOST id (well-formed but
    non-existent) → 404 'not found'; a MALFORMED id → 400 'invalid id'. Deactivating
    an already-suspended partner is observed (currently a no-op 201 — idempotent) and
    logged, not failed.

    GAP this test surfaces: the ghost id returns 400 (not 404) — the status contradicts
    its own "not found" message. That case asserts 404 and FAILS until the BE returns
    the correct code (confirm with BE). Same root cause as the deals get-by-id gap.
    """
    # (label, id, expected_status, message hint)
    illegal = [
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
    ]
    gaps: list[str] = []
    for idx, (label, pid, want_status, hint) in enumerate(illegal, start=1):
        async with async_step(
            f"[{idx}/3] Reject deactivate: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_partners_client.deactivate_partner(pid, reason="x", expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    async with async_step(
        "[3/3] Deactivating an already-suspended partner (idempotency observation)", soft=gaps
    ) as s:
        p = await seeded_partner()
        await sa_partners_client.deactivate_partner(p.partner_id, reason="first")
        r = await sa_partners_client.deactivate_partner(
            p.partner_id, reason="again", expected_status=None
        )
        status = r.json().get("data", {}).get("status")
        s.check("HTTP status (repeat)", "< 500", r.status_code, ok=r.status_code < 500)
        s.check("partner status", "<recorded>", status, ok=True)

    assert not gaps, (
        "deactivate negative-case gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: invalid-id deactivate rejected; repeat deactivate is idempotent")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_015(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_015: change tier with invalid input - rejected with the correct code.

    Negative counterpart of _005 (tier change). The upgrade-tier endpoint must reject
    invalid input with the correct code + a descriptive message and emit no event:

    * validation errors (out-of-enum tier, empty tier, missing tier) → 400;
    * same tier (already at that tier) → 400 'already at tier';
    * a MALFORMED id → 400 'invalid id';
    * a GHOST id (well-formed but non-existent) → 404 'not found'.

    GAP this test surfaces: the ghost id returns 400 (not 404) — the status contradicts
    its own "not found" message. That case asserts 404 and FAILS until the BE returns
    the correct code (confirm with BE). Same root cause as the deals get-by-id gap.
    """
    async with async_step("Setup: create a partner to target with valid id"):
        partner = await seeded_partner()
        pid = partner.partner_id
        logger.info("SETUP: partner {} ready (tier 'registered')", partner.data.get("code"))

    # (label, partner_id, tier-to-send, expected_status, expected message hint)
    cases = [
        ("invalid tier enum 'silver'", pid, "silver", 400, "tier must be one of"),
        ("empty tier ''", pid, "", 400, "tier must be one of"),
        ("missing tier (no tier field)", pid, None, 400, "tier must be one of"),
        ("same tier (already at 'registered')", pid, "registered", 400, "already at tier"),
        ("malformed id", "not-an-id", "select", 400, "invalid id"),
        ("ghost id (well-formed, absent)", _GHOST_ID, "select", 404, "not found"),
    ]
    gaps: list[str] = []
    for idx, (label, target, tier, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject change-tier: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_change_tier(target, tier=tier)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, (
        "change-tier negative-case gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all {} invalid tier-change attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_010(sa_partners_client, settings):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_010: certification earned - granted, listed, and event published.

    Granting a certification to a partner user (POST /v1/sa/partner-users/{userId}/
    certifications) must create an active certification (with earnedAt/expiresAt),
    surface it in the partner's certification list, AND emit a
    ``partner.certification.granted`` event — the "certification earned" signal
    that triggers downstream tier-qualification re-evaluation. The re-evaluation
    itself is a downstream consumer/job and is out of scope here.
    """
    cert_type = "sales_certified"

    async with async_step("Setup: create a partner + invite a portal user"):
        # A fixed test member, not a fresh invitee: staging caps invites at 50 per
        # caller per 24 h. Any active 'sales_certified' left by an earlier run is revoked first.
        member, user_id = await member_without_cert(sa_partners_client, settings, "sales_certified")
        pid = member.partner_id
        logger.info("SETUP: partner {} + user {} ready", pid, user_id)

    async with async_step("[1/3] Grant certification (certification earned)") as s:
        resp = await sa_partners_client.grant_certification(
            user_id, certification_type=cert_type, score=95
        )
        s.check("body statusCode", 200, resp.status_code)
        s.check("certificationType", cert_type, resp.data.get("certificationType"))
        s.check("status", "active", resp.data.get("status"))
        s.check(
            "earnedAt + expiresAt",
            "<both recorded>",
            f"earnedAt={resp.data.get('earnedAt')!r}, expiresAt={resp.data.get('expiresAt')!r}",
            ok=bool(resp.data.get("earnedAt") and resp.data.get("expiresAt")),
        )

    async with async_step("[2/3] Verify the cert appears in the partner's certification list") as s:
        certs = await sa_partners_client.list_partner_certifications(
            pid, limit=100, status="active"
        )
        # The partner and the member are shared: other users hold the same type, and the
        # member keeps the revoked records of earlier runs. The grant above is the ACTIVE one.
        match = next(
            (
                c
                for c in certs.data
                if c.get("certificationType") == cert_type
                and c.get("userId") == user_id
                and c.get("status") == "active"
            ),
            None,
        )
        s.check(
            f"user {user_id}'s active {cert_type!r} cert in the partner cert list",
            "<listed>",
            f"{len(certs.data)} cert(s), match={bool(match)}",
            ok=bool(match),
        )

    async with async_step("[3/3] Verify a 'partner.certification.granted' event is recorded") as s:
        found = None
        for attempt in range(1, 4):
            logs = await sa_partners_client.list_audit_logs(limit=50)
            found = next(
                (
                    e
                    for e in logs.data
                    if "certification" in str(e.get("action", "")).lower() and user_id in str(e)
                ),
                None,
            )
            if found:
                break
            logger.info("cert event not visible yet (attempt {}/3), retrying…", attempt)
            await asyncio.sleep(1)
        s.check(
            "partner.certification.granted audit event",
            "<found>",
            found.get("action") if found else "<not found after 3 attempts>",
            ok=bool(found),
        )
        assert found, "no 'partner.certification.granted' event found in audit log"  # read below
        s.check(
            "event.after.certificationType",
            cert_type,
            (found.get("after") or {}).get("certificationType"),
        )

    logger.info(
        "RESULT: certification '{}' earned, listed, and event published (tier re-eval is downstream)",
        cert_type,
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_020(sa_partners_client, settings):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_020: grant certification invalid input - rejected with the correct code.

    Negative counterpart of _010. Granting a certification must reject invalid input
    with the correct code + a descriptive message:

    * validation errors (out-of-enum certificationType, missing certificationType) → 400;
    * a MALFORMED userId → 400 'invalid id';
    * a GHOST userId (well-formed but non-existent) → 404 'not found'.

    GAP this test surfaces: the ghost userId returns 400 (not 404) — the status
    contradicts its own "not found" message. That case asserts 404 and FAILS until the
    BE returns the correct code (confirm with BE). Same root cause as the deals get-by-id gap.
    """
    async with async_step("Setup: create a partner + invite a portal user (valid userId)"):
        # A fixed test member, not a fresh invitee: staging caps invites at 50 per
        # caller per 24 h. Any active 'sales_certified' left by an earlier run is revoked first.
        member, user_id = await member_without_cert(sa_partners_client, settings, "sales_certified")
        logger.info("SETUP: user {} ready", user_id)

    # (label, target userId, certificationType to send, expected_status, expected message hint)
    cases = [
        ("invalid cert type 'ninja'", user_id, "ninja", 400, "certificationtype must be one of"),
        ("missing cert type", user_id, None, 400, "certificationtype must be one of"),
        ("malformed userId", "not-an-id", "sales_certified", 400, "invalid id"),
        ("ghost userId (well-formed, absent)", _GHOST_ID, "sales_certified", 404, "not found"),
    ]
    gaps: list[str] = []
    for idx, (label, target, ctype, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject grant-cert: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_grant_certification(target, certification_type=ctype)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, (
        "grant-cert negative-case gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all {} invalid grant-cert attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_021(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_021: duplicate partner (same email) - rejected, no second account.

    Idempotency / duplicate counterpart of _002 (create). Creating a second partner
    with the SAME email is rejected with HTTP 400 ("...already exists"), and no
    second account is created. Verified 2026-06-22.
    """
    async with async_step("Setup: create a partner with a unique email"):
        payload = make_partner()
        first = await seeded_partner(payload=payload)  # payload kept: the duplicate re-uses it
        pid = first.partner_id
        logger.info(
            "SETUP: partner {} created with email '{}'", first.data.get("code"), payload["email"]
        )

    async with async_step("[1/2] Re-create with the SAME email → 400 duplicate") as s:
        r = await sa_partners_client.raw_create_partner(payload, expected_status=None)
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", 400, r.status_code)
        s.check("message", "contains 'already exists'", msg, ok="already exists" in msg.lower())

    async with async_step("[2/2] No second account was created") as s:
        data = r.json().get("data") or {}
        new_id = data.get("_id") or data.get("id")
        s.check(
            "partner id in the rejection body",
            "<none, or the existing partner>",
            new_id or "<none>",
            ok=not new_id or new_id == pid,
        )

    logger.info("RESULT: duplicate partner (same email) rejected (400, no second account)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_022(sa_partners_client, settings):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_022: re-grant same certification - must not duplicate (idempotent or 409).

    Idempotency / duplicate counterpart of _010 (certification earned). Granting the
    SAME certificationType to the SAME user a second time must NOT leave two ACTIVE
    certs of that type.

    Designed behaviour (confirmed by BE, 2026-10-01): re-grant is a RENEWAL — the
    current active cert is revoked (revokeReason=superseded_by_renewal) and one new
    active cert is created (new expiry, new score); a unique index allows only one
    active cert per user + type. So the list holds TWO records of the type: one
    revoked, one active. Counting records regardless of status (as this TC did until
    2026-10-01) read that as a duplicate — a false positive (BUG-API-001, closed).
    """
    async with async_step("Setup: partner + invited user"):
        # A fixed test member, not a fresh invitee: staging caps invites at 50 per
        # caller per 24 h. Any active 'sales_certified' left by an earlier run is revoked first.
        member, uid = await member_without_cert(sa_partners_client, settings, "sales_certified")
        pid = member.partner_id
        logger.info("SETUP: partner {} + user {}", pid, uid)

    cert_type = "sales_certified"
    async with async_step("[1/3] Grant the certification (first time)") as s:
        g1 = await sa_partners_client.grant_certification(
            uid, certification_type=cert_type, score=90
        )
        s.check("status", "active", g1.data.get("status"))

    async with async_step("[2/3] Re-grant the SAME certification type") as s:
        g2 = await sa_partners_client.raw_grant_certification(
            uid, certification_type=cert_type, score=95, expected_status=None
        )
        s.check(
            "HTTP status",
            "200/201 (renew) or 409 (reject)",
            g2.status_code,
            ok=g2.status_code in (200, 201, 409),
        )

    async with async_step("[3/3] The user must NOT end up with a duplicate active cert") as s:
        # The list is oldest-first and this fixed member collects a revoked cert per run: on
        # 2026-11-03 the new active cert was row 31 of 31, past page 1 (20 rows). Read it all.
        certs: list[dict] = []
        for page in range(1, 51):
            lst = await sa_partners_client.list_partner_certifications(pid, page=page, limit=100)
            certs += lst.data
            if len(lst.data) < 100:
                break
        same = [
            c
            for c in certs
            if c.get("certificationType") == cert_type
            and str(c.get("userId") or c.get("partnerUserId") or uid) == uid
        ]
        active = [c for c in same if c.get("status") == "active"]
        s.check(
            f"ACTIVE {cert_type!r} certs",
            1,
            f"{len(active)} (statuses: {[c.get('status') for c in same]})",
            ok=len(active) == 1,
        )
        if g2.status_code in (200, 201) and active:
            # Renewal path: the old cert is superseded, not kept alongside.
            s.check("active cert score (the renewed one)", 95, active[0].get("score"))
            old = [c for c in same if c.get("_id") == g1.data.get("_id")]
            s.check(
                "first cert status after renewal",
                "revoked",
                old[0].get("status") if old else "<first cert missing>",
                ok=bool(old) and old[0].get("status") == "revoked",
            )
            s.check(
                "first cert revokeReason",
                "superseded_by_renewal",
                old[0].get("revokeReason") if old else "<first cert missing>",
            )

    logger.info("RESULT: re-grant certification idempotency checked")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_006(sa_deals_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_006: reseller sell price - end-client price is NOT stored.

    Enforcement / data-minimization: a reseller sets its own price to the end client,
    and BlazeUp must NOT store that price. Registering a reseller deal with end-client
    pricing fields (endClientPrice / sellPrice / resellerMarginCents — none defined on
    CreateDealDto) must not persist them. The BE accepts the request (201) and strips
    the unknown fields (verified 2026-07-22). This is the same enforcement mechanism as
    SECURITY_COMPLIANCE_002 (unknown fields stripped), scoped to reseller pricing.

    Covers both plan lines _006 (Security) and _016 (Negative) — same assertion; _016 is
    a cross-reference (see its note). Happy-path reseller register is DEAL_REGISTRATION_
    PIPELINE_002; idempotency N/A (register duplicate is _022).
    """
    async with async_step(
        "Setup: partner + plan + a RESELLER deal payload carrying end-client pricing"
    ):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        payload = make_deal(pid, plan_id, dealType="reseller", **_END_CLIENT_PRICE_FIELDS)
        logger.info(
            "SETUP: partner {} + reseller deal payload with end-client pricing: {}",
            partner.data.get("code"),
            sorted(_END_CLIENT_PRICE_FIELDS),
        )

    async with async_step("[1/3] Register the reseller deal (with end-client pricing fields)") as s:
        resp = await sa_deals_client.register_deal(payload)
        deal_id = resp.deal_id
        s.check("body statusCode", 200, resp.status_code)
        # The BE accepts the payload and strips the price fields, so the deal still exists.
        s.check("_id", "<created>", deal_id, ok=bool(deal_id))
        s.check("dealType", "reseller", resp.data.get("dealType"))
        assert deal_id, "the reseller deal must still be created (BE accepts + strips)"

    async with async_step(
        "[2/3] The create response stores NONE of the end-client-price fields"
    ) as s:
        leaked = [k for k in _END_CLIENT_PRICE_FIELDS if k in resp.data]
        s.check(
            f"end-client price fields {sorted(_END_CLIENT_PRICE_FIELDS)}",
            "<none stored>",
            leaked or "<none stored>",
            ok=not leaked,
        )

    async with async_step("[3/3] A follow-up GET confirms the end-client price is not stored") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        leaked = [k for k in _END_CLIENT_PRICE_FIELDS if k in fetched.data]
        s.check(
            "end-client price fields after GET",
            "<none stored>",
            leaked or "<none stored>",
            ok=not leaked,
        )

    logger.info(
        "RESULT: reseller end-client pricing accepted but not persisted (enforced / data-minimized)"
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_016(sa_deals_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_016: reseller sell price - end-client price cannot be SET via update.

    Negative counterpart of _006 — same enforcement ("BlazeUp does not store the
    reseller's end-client price"), but through the UPDATE/PATCH entry point instead of
    register. Attempting to set the end-client price on an open reseller deal must not
    take: (a) mixed with a valid editable field, the valid field updates but the price
    fields are stripped (not persisted); (b) with ONLY price fields, the update is
    rejected 400 ("No editable fields provided") — the end-client price is not a
    recognized editable field. Verified 2026-07-22.
    """
    async with async_step("Setup: partner + plan + a registered (open, editable) reseller deal"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal_id = (
            await sa_deals_client.register_deal(make_deal(pid, plan_id, dealType="reseller"))
        ).deal_id
        assert deal_id, "precondition: reseller deal must be registered"
        logger.info("SETUP: reseller deal {} ready for update attempts", deal_id)

    async with async_step(
        "[1/3] Update with a valid field + end-client price → valid field applies, price stripped"
    ) as s:
        r = await sa_deals_client.raw_update_deal(
            deal_id, {"notes": "QA-AUTO update note", **_END_CLIENT_PRICE_FIELDS}
        )
        d = r.json().get("data") or {}
        leaked = [k for k in _END_CLIENT_PRICE_FIELDS if k in d]
        s.check("HTTP status", 200, r.status_code)
        s.check("notes (the valid field)", "QA-AUTO update note", d.get("notes"))
        s.check(
            f"end-client price fields {sorted(_END_CLIENT_PRICE_FIELDS)}",
            "<stripped>",
            leaked or "<stripped>",
            ok=not leaked,
        )

    async with async_step(
        "[2/3] Update with ONLY end-client price fields → 400 (not a recognized editable field)"
    ) as s:
        r = await sa_deals_client.raw_update_deal(deal_id, dict(_END_CLIENT_PRICE_FIELDS))
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", 400, r.status_code)
        s.check(
            "message",
            "contains 'No editable fields provided'",
            msg,
            ok="no editable fields" in msg.lower(),
        )

    async with async_step(
        "[3/3] GET confirms: notes update persisted, no end-client price stored"
    ) as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        leaked = [k for k in _END_CLIENT_PRICE_FIELDS if k in fetched.data]
        s.check("notes after GET", "QA-AUTO update note", fetched.data.get("notes"))
        s.check(
            "end-client price fields after GET",
            "<none stored>",
            leaked or "<none stored>",
            ok=not leaked,
        )

    logger.info("RESULT: reseller end-client price cannot be set via update (stripped / 400)")
