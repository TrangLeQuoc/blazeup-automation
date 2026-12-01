"""SA Territories API — SA-side partner territory assignment (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_TERRITORIES_*.

``POST /sa-partners-api/v1/sa/territories`` assigns a territory; GET lists / gets by
id; DELETE removes an assignment. No billing plan involved, so no sa-plans dependency.
"""

import asyncio

import pytest
from loguru import logger

from utils.data_factory import make_partner, make_territory
from utils.e2e_data import e2e_seats, make_e2e_deal, run_token
from utils.log_helper import async_step

# A syntactically valid Mongo ObjectId that does not exist — for ghost-FK tests.
_GHOST_ID = "000000000000000000000000"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_001(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_001: SA assigns a territory to a partner - saved with fields + effective dates.

    Contract on ``POST /sa-partners-api/v1/sa/territories``: a valid assignment
    (partnerId + label + countries + exclusivity + effective dates) returns HTTP 201,
    persists a server-assigned id, echoes the submitted fields (incl. the effective
    dates), and is retrievable via GET by id.
    """
    async with async_step("Setup: create a partner"):
        partner = await seeded_partner()
        pid = partner.partner_id
        payload = make_territory(pid, countries=["US", "CA"], exclusivityType="preferred")
        logger.info(
            "SETUP: partner {}; territory label='{}'", partner.data.get("code"), payload["label"]
        )

    async with async_step("[1/3] Assign the territory") as s:
        resp = await sa_partners_client.assign_territory(payload)
        tid = resp.data.get("_id") or resp.data.get("id")
        if tid:
            created_resources.add(lambda: sa_partners_client.delete_territory(tid))
        s.check("body statusCode", "200/201", resp.status_code, ok=resp.status_code in (200, 201))
        s.check("_id", "<assigned by server>", tid, ok=bool(tid))
        s.check("message", "<confirms the assignment>", resp.message, ok=bool(resp.message))

    async with async_step("[2/3] Submitted fields stored (incl. effective dates)") as s:
        d = resp.data
        s.check_echo(payload, d, ("partnerId", "label", "countries", "exclusivityType"))
        for key in ("exclusivityStartDate", "exclusivityEndDate"):
            stored = str(d.get(key, ""))
            s.check(key, f"starts with {payload[key]}", stored, ok=stored.startswith(payload[key]))

    async with async_step("[3/3] Retrievable via GET by id") as s:
        fetched = await sa_partners_client.get_territory(tid)
        s.check("_id after GET", tid, fetched.data.get("_id") or fetched.data.get("id"))

    logger.info("RESULT: territory {} assigned to partner {}", tid, partner.data.get("code"))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_011(sa_partners_client, seeded_partner):
    """PARTNER_API_TERRITORIES_011: assign territory invalid/missing fields - rejected with 400.

    Negative counterpart of _001. Each invalid/incomplete payload must be rejected
    with 4xx + a descriptive message. The ghost partnerId is self-proving (the
    endpoint returns "Partner ... not found"). All cases run (failures collected).
    """
    async with async_step("Setup: create a partner (valid baseline)"):
        partner = await seeded_partner()
        pid = partner.partner_id
        base = make_territory(pid)

    def without(field: str) -> dict:
        return {k: v for k, v in base.items() if k != field}

    cases = [
        ("missing partnerId", without("partnerId"), "partnerid must be a mongodb id"),
        ("missing label", without("label"), "label"),
        ("missing countries", without("countries"), "countries"),
        (
            "invalid exclusivityType",
            {**base, "exclusivityType": "bogus"},
            "exclusivitytype must be one of",
        ),
        ("invalid country code", {**base, "countries": ["ZZ"]}, "iso31661"),
        ("bad start date", {**base, "exclusivityStartDate": "31-12-2026"}, "iso 8601"),
        ("ghost partnerId", {**base, "partnerId": _GHOST_ID}, "not found"),
        ("malformed partnerId", {**base, "partnerId": "not-an-id"}, "mongodb id"),
    ]
    gaps: list[str] = []
    for idx, (label, body, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject invalid assign: {label}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_assign_territory(body, expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "territory-assign negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all {} invalid territory-assign attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_012(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_012: exclusive territory conflict - a 2nd partner can't take a held exclusive country.

    Duplicate/conflict counterpart of _001 (assign). When one partner holds an
    EXCLUSIVE territory for a country, a DIFFERENT partner registering an exclusive
    territory for the same country is rejected (4xx "Exclusive territory conflict")
    and no territory is created. (Same-partner overlap is allowed by design.)
    """
    country = "IS"  # uncommon ISO code to minimise collisions with leftover data
    async with async_step("Setup: two partners"):
        p1 = await seeded_partner()
        p2 = await seeded_partner()
        assert p1.partner_id and p2.partner_id, "precondition: both partners must be created"

    async with async_step(f"[1/3] Partner 1 takes an EXCLUSIVE territory on {country}") as s:
        first = await sa_partners_client.assign_territory(
            make_territory(p1.partner_id, countries=[country], exclusivityType="exclusive")
        )
        tid = first.data.get("_id") or first.data.get("id")
        if tid:
            created_resources.add(lambda: sa_partners_client.delete_territory(tid))
        # Precondition: the country must be free for partner 1.
        s.check(f"partner 1 exclusive territory on {country}", "<created>", tid, ok=bool(tid))

    async with async_step(
        f"[2/3] Partner 2 cannot take the SAME exclusive {country} → conflict"
    ) as s:
        r = await sa_partners_client.raw_assign_territory(
            make_territory(p2.partner_id, countries=[country], exclusivityType="exclusive"),
            expected_status=None,
        )
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
        s.check(
            "message",
            "explains the exclusive conflict",
            msg,
            ok="exclusive" in msg.lower() and "conflict" in msg.lower(),
        )

    async with async_step("[3/3] No territory created for partner 2 on conflict") as s:
        data = r.json().get("data") or {}
        s.check(
            "territory id in the rejection body",
            "<none>",
            data.get("_id") or data.get("id") or "<none>",
            ok=not (data.get("_id") or data.get("id")),
        )

    logger.info("RESULT: cross-partner exclusive overlap on {} rejected", country)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_002(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_002: SA lists territories with filters - paginated, scoped, filterable.

    Contract on ``GET /sa-partners-api/v1/sa/territories``: returns 200 with the
    envelope; the assigned territory appears scoped to its partner with the right
    schema; and the exclusivityType filter returns only matching rows.
    """
    async with async_step("Setup: partner + an assigned territory"):
        partner = await seeded_partner()
        pid = partner.partner_id
        terr = await sa_partners_client.assign_territory(
            make_territory(pid, countries=["US"], exclusivityType="preferred")
        )
        tid = terr.data.get("_id") or terr.data.get("id")
        if tid:
            created_resources.add(lambda: sa_partners_client.delete_territory(tid))
        logger.info("SETUP: partner {} + territory {}", partner.data.get("code"), tid)

    async with async_step("[1/3] GET territories filtered by partnerId") as s:
        resp = await sa_partners_client.list_territories(partner_id=pid, limit=20)
        s.check("body statusCode", 200, resp.status_code)
        s.check("data", "<list>", type(resp.data).__name__, ok=isinstance(resp.data, list))
        # The territory list envelope is {statusCode, data, total} — no `message` field.
        s.check(
            "total", "<non-negative int>", resp.total, ok=resp.total is not None and resp.total >= 0
        )

    async with async_step("[2/3] Assigned territory appears, scoped, with schema") as s:
        terrs = resp.data
        mine = next((t for t in terrs if (t.get("_id") or t.get("id")) == tid), None)
        s.check(
            f"territory {tid} in the list",
            "<present>",
            "<present>" if mine else "<absent>",
            ok=bool(mine),
        )
        assert mine, "assigned territory must appear in the list"  # read below
        s.check("label", "<present>", mine.get("label"), ok=bool(mine.get("label")))
        s.check(
            "countries",
            "<non-empty list>",
            mine.get("countries"),
            ok=isinstance(mine.get("countries"), list) and bool(mine.get("countries")),
        )
        s.check(
            "exclusivityType",
            "<present>",
            mine.get("exclusivityType"),
            ok=bool(mine.get("exclusivityType")),
        )
        foreign = [t for t in terrs if str(t.get("partnerId")) != str(pid)]
        s.check("rows of another partner", 0, len(foreign))

    async with async_step("[3/3] exclusivityType filter returns only matching") as s:
        filtered = await sa_partners_client.list_territories(
            partner_id=pid, limit=20, exclusivityType="preferred"
        )
        other = [
            t.get("exclusivityType")
            for t in filtered.data
            if t.get("exclusivityType") != "preferred"
        ]
        s.check(
            f"rows with exclusivityType=preferred filter ({len(filtered.data)})",
            "<all preferred>",
            other or "<all preferred>",
            ok=not other,
        )

    logger.info("RESULT: partner {} territory list verified", partner.data.get("code"))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_013(sa_partners_client):
    """PARTNER_API_TERRITORIES_013: list territories invalid filter/pagination - rejected (4xx, never 5xx).

    Negative counterpart of _002. Out-of-enum exclusivityType, invalid country,
    oversized limit, page=0, and a malformed partnerId must all be rejected with 4xx
    + a clear message (this endpoint validates strictly). All cases run.
    """
    cases = [
        ("bad exclusivityType", {"exclusivityType": "bogus"}, "exclusivitytype must be one of"),
        ("bad country", {"country": "ZZ"}, "iso31661"),
        ("limit over max", {"limit": 999999}, "must not exceed"),
        ("page=0", {"page": 0, "limit": 5}, "must not be less than 1"),
        ("malformed partnerId", {"partnerId": "not-an-id"}, "mongodb id"),
    ]
    gaps: list[str] = []
    for idx, (label, params, hint) in enumerate(cases, start=1):
        async with async_step(f"[{idx}/{len(cases)}] Reject invalid list: {label}", soft=gaps) as s:
            r = await sa_partners_client.raw_list_territories(expected_status=None, **params)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "territory-list negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all {} invalid territory-list attempts rejected (never 5xx)", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_003(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_003: SA retrieves a single territory by id - full detail.

    Contract on ``GET /sa-partners-api/v1/sa/territories/{id}``: returns 200 with the
    full territory (id matches; partnerId/label/countries/exclusivityType present).
    """
    async with async_step("Setup: partner + an assigned territory"):
        partner = await seeded_partner()
        pid = partner.partner_id
        terr = await sa_partners_client.assign_territory(make_territory(pid, countries=["US"]))
        tid = terr.data.get("_id") or terr.data.get("id")
        if tid:
            created_resources.add(lambda: sa_partners_client.delete_territory(tid))
        assert tid, "precondition: territory must be created"
        logger.info("SETUP: territory {}", tid)

    async with async_step("[1/1] GET territory by id returns the full record") as s:
        resp = await sa_partners_client.get_territory(tid)
        d = resp.data
        s.check("body statusCode", 200, resp.status_code)
        s.check("_id", tid, d.get("_id") or d.get("id"))
        missing = [
            f for f in ("partnerId", "label", "countries", "exclusivityType") if not d.get(f)
        ]
        s.check("required fields", "<all present>", missing or "<all present>", ok=not missing)

    logger.info("RESULT: territory {} retrieved by id", tid)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_014(sa_partners_client):
    """PARTNER_API_TERRITORIES_014: get territory with invalid id - rejected with the correct code.

    Negative counterpart of _003. Self-proving:

    * a GHOST id (well-formed but non-existent) → 404 'not found';
    * a MALFORMED id → 400 'invalid id'.

    GAP this test surfaces: the ghost id returns 400 (not 404) — the status contradicts
    its own "not found" message. That case asserts 404 and FAILS until the BE returns
    the correct code (confirm with BE). Same root cause as the deals get-by-id gap.
    """
    # (label, id, expected_status, message hint)
    cases = [
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
    ]
    gaps: list[str] = []
    for idx, (label, tid, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject get-by-id: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_get_territory(tid)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, (
        "territory get-by-id negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: invalid territory get-by-id rejected (ghost/malformed)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_004(sa_partners_client, seeded_partner):
    """PARTNER_API_TERRITORIES_004: SA removes a territory assignment - removed and no longer retrievable.

    Contract on ``DELETE /sa-partners-api/v1/sa/territories/{id}``: removing a
    territory returns HTTP 200 and the territory is no longer retrievable (GET by id
    → 4xx not-found).
    """
    async with async_step("Setup: partner + an assigned territory"):
        partner = await seeded_partner()
        pid = partner.partner_id
        terr = await sa_partners_client.assign_territory(make_territory(pid, countries=["US"]))
        tid = terr.data.get("_id") or terr.data.get("id")
        assert tid, "precondition: territory must be created"
        logger.info("SETUP: territory {}", tid)

    async with async_step("[1/2] Delete the territory") as s:
        r = await sa_partners_client.delete_territory(tid)
        s.check("HTTP status (delete)", "200/204", r.status_code, ok=r.status_code in (200, 204))

    async with async_step("[2/2] The territory is no longer retrievable") as s:
        g = await sa_partners_client.raw_get_territory(tid)
        s.check(
            "HTTP status (GET removed territory)",
            "4xx (not found)",
            g.status_code,
            ok=400 <= g.status_code < 500,
        )

    logger.info("RESULT: territory {} removed", tid)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_015(sa_partners_client, seeded_partner):
    """PARTNER_API_TERRITORIES_015: delete territory invalid/already-removed - rejected with the correct code.

    Negative counterpart of _004. A GHOST id (well-formed but non-existent) and an
    already-removed territory both target a resource that does not exist → 404
    'not found'; a MALFORMED id → 400 'invalid id'. The already-removed case documents
    delete's repeat behavior (mutating action, not a duplicate-create, so no separate
    idempotency TC).

    GAP this test surfaces: the not-found targets return 400 (not 404) — the status
    contradicts the "not found" message. Those cases assert 404 and FAIL until the BE
    returns the correct code (confirm with BE). Same root cause as the deals get-by-id gap.
    """
    async with async_step("Setup: partner + a territory to delete"):
        partner = await seeded_partner()
        pid = partner.partner_id
        terr = await sa_partners_client.assign_territory(make_territory(pid, countries=["US"]))
        tid = terr.data.get("_id") or terr.data.get("id")
        assert tid, "precondition: territory must be created"

    # (label, id, expected_status, message hint)
    cases = [
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
    ]
    n_steps = len(cases) + 1
    gaps: list[str] = []
    for idx, (label, did, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{n_steps}] Reject delete: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_partners_client.delete_territory(did, expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    async with async_step(
        f"[{n_steps}/{n_steps}] Re-delete an already-removed territory → 404 not found", soft=gaps
    ) as s:
        await sa_partners_client.delete_territory(tid)
        r = await sa_partners_client.delete_territory(tid, expected_status=None)
        msg = str(r.json().get("message") or "")
        s.check("HTTP status (re-delete)", 404, r.status_code)
        s.check("message", "contains 'not found'", msg, ok="not found" in msg.lower())

    assert not gaps, (
        "territory-delete negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all invalid/illegal territory-delete attempts rejected")


# ── Territory rules (PRD §5.4) — TERRITORY_TC_BACKLOG_vi.md A1–A7, probed 2026-11-04 ──────
# Rarely-used countries, so a rule test never meets an exclusive held by someone else's data:
# each test takes the first one nobody holds exclusively (``_free_country``).
_RULE_COUNTRIES = ("MT", "LU", "LI", "MC", "SM", "AD", "FO", "GI", "IM", "JE", "GG", "VA")


async def _free_country(client) -> str:
    """The first of ``_RULE_COUNTRIES`` that no partner holds exclusively right now."""
    for code in _RULE_COUNTRIES:
        held = await client.list_territories(country=code, exclusivityType="exclusive", limit=1)
        if not held.data:
            return code
    pytest.skip(f"BLOCKED: every rule country {_RULE_COUNTRIES} is held exclusively on staging")


async def _assign(client, created_resources, body: dict):
    """POST a territory (raw); register its removal when one was created → the response."""
    r = await client.raw_assign_territory(body, expected_status=None)
    data = (r.json().get("data") or {}) if r.status_code < 300 else {}
    tid = data.get("_id") or data.get("id")
    if tid:
        created_resources.add(lambda: client.delete_territory(tid, expected_status=None))
    return r


def _msg(r) -> str:
    try:
        return str(r.json().get("message") or "")
    except Exception:  # noqa: BLE001 — non-JSON body
        return r.text[:200]


def _items(resp) -> list[dict]:
    data = resp.json().get("data")
    return data.get("items", []) if isinstance(data, dict) else data or []


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_005(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_005: assigning the SAME territory twice creates no duplicate.

    Idempotency counterpart of _001 (rule 8): the second identical POST must answer 409 or
    return the first record — never a second record with the same partner + label + countries.
    """
    async with async_step("Setup: a partner and one territory payload"):
        partner = await seeded_partner()
        body = make_territory(partner.partner_id, countries=["IS"], exclusivityType="preferred")

    async with async_step("[1/3] First POST creates the territory") as s:
        first = await _assign(sa_partners_client, created_resources, body)
        first_id = (first.json().get("data") or {}).get("_id")
        s.check("HTTP status", 201, first.status_code)

    async with async_step("[2/3] The identical POST again → 409 or the same record") as s:
        second = await _assign(sa_partners_client, created_resources, body)
        second_id = (
            (second.json().get("data") or {}).get("_id") if second.status_code < 300 else None
        )
        s.check(
            "second POST",
            "409, or 2xx with the first _id",
            f"{second.status_code} id={second_id}",
            ok=second.status_code == 409 or (second.status_code < 300 and second_id == first_id),
        )

    async with async_step("[3/3] The partner holds the label once") as s:
        listed = (await sa_partners_client.list_territories(partner_id=partner.partner_id)).data
        same = [t for t in listed or [] if t.get("label") == body["label"]]
        s.check("territories with this label", 1, len(same))
    logger.info("RESULT: a repeated territory assignment created no duplicate")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_006(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_006: PREFERRED is not exclusive — two partners share a country.

    PRD §5.4: "Preferred: multiple partners may operate in this space". Positive counterpart
    of _012 (an exclusive country cannot be shared).
    """
    async with async_step("Setup: two partners"):
        p1, p2 = await seeded_partner(), await seeded_partner()
        country = await _free_country(sa_partners_client)

    async with async_step(f"[1/2] Both take a PREFERRED territory on {country}") as s:
        for n, p in ((1, p1), (2, p2)):
            r = await _assign(
                sa_partners_client,
                created_resources,
                make_territory(p.partner_id, countries=[country], exclusivityType="preferred"),
            )
            s.check(f"partner {n}", 201, f"{r.status_code} {_msg(r)}", ok=r.status_code == 201)

    async with async_step(f"[2/2] Both are listed on {country} as preferred") as s:
        listed = await sa_partners_client.list_territories(
            country=country, exclusivityType="preferred", limit=100
        )
        owners = {t.get("partnerId") for t in listed.data or []}
        both = {p1.partner_id, p2.partner_id}
        s.check("partners listed", "<both>", sorted(owners & both), ok=both <= owners)
    logger.info("RESULT: two partners share preferred {}", country)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_007(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_007: exclusivity covers a country + VERTICAL pair, not the whole country.

    PRD §5.4: "Exclusive: only this partner may register deals in this region/vertical
    combination" (example "Exclusive (HR vertical)"). Partner 1 holds <country> exclusive for
    hr; partner 2 is refused hr there but may take payroll. Steps soft-collect.
    """
    gaps: list[str] = []
    async with async_step("Setup: two partners; partner 1 exclusive on <country> for hr"):
        p1, p2 = await seeded_partner(), await seeded_partner()
        country = await _free_country(sa_partners_client)
        r = await _assign(
            sa_partners_client,
            created_resources,
            make_territory(
                p1.partner_id, countries=[country], verticals=["hr"], exclusivityType="exclusive"
            ),
        )
        assert r.status_code == 201, (
            f"precondition: partner 1 exclusive — {r.status_code} {_msg(r)}"
        )

    async with async_step(
        f"[1/2] Partner 2, exclusive {country} for hr → conflict", soft=gaps
    ) as s:
        r = await _assign(
            sa_partners_client,
            created_resources,
            make_territory(
                p2.partner_id, countries=[country], verticals=["hr"], exclusivityType="exclusive"
            ),
        )
        s.check("HTTP status", 400, r.status_code)
        s.check("message", "<exclusive conflict>", _msg(r), ok="conflict" in _msg(r).lower())

    async with async_step(
        f"[2/2] Partner 2, exclusive {country} for payroll → allowed (other vertical)", soft=gaps
    ) as s:
        r = await _assign(
            sa_partners_client,
            created_resources,
            make_territory(
                p2.partner_id,
                countries=[country],
                verticals=["payroll"],
                exclusivityType="exclusive",
            ),
        )
        s.check("HTTP status", 201, f"{r.status_code} {_msg(r)}", ok=r.status_code == 201)

    assert not gaps, (
        "exclusive-by-vertical gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(the BE treats exclusivity per country, ignoring verticals — confirm with BE)"
    )
    logger.info("RESULT: exclusivity is scoped to country + vertical")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_008(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_008: an EXPIRED exclusive territory no longer blocks the country.

    The data model carries effective dates (PRD ``partner_territories.effectiveFrom/To``;
    API ``exclusivityStartDate/EndDate``): once the end date has passed, another partner can
    take the country exclusively.
    """
    async with async_step("Setup: partner 1 held <country> exclusively in 2025 (expired)"):
        p1, p2 = await seeded_partner(), await seeded_partner()
        country = await _free_country(sa_partners_client)
        r = await _assign(
            sa_partners_client,
            created_resources,
            make_territory(
                p1.partner_id,
                countries=[country],
                verticals=[],
                exclusivityType="exclusive",
                exclusivityStartDate="2025-01-01",
                exclusivityEndDate="2025-06-30",
            ),
        )
        assert r.status_code == 201, f"precondition: expired exclusive — {r.status_code} {_msg(r)}"

    async with async_step(f"[1/1] Partner 2 takes {country} exclusively now → allowed") as s:
        r = await _assign(
            sa_partners_client,
            created_resources,
            make_territory(
                p2.partner_id, countries=[country], verticals=[], exclusivityType="exclusive"
            ),
        )
        s.check(
            "HTTP status",
            "201 (the 2025 window has ended) — confirm with BE",
            f"{r.status_code} {_msg(r)}",
            ok=r.status_code == 201,
        )
    logger.info("RESULT: an expired exclusive territory freed {}", country)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_009(
    sa_partners_client, seeded_partner, referral_portal, created_resources
):
    """PARTNER_API_TERRITORIES_009: a partner sees only ITS OWN territories on the portal.

    ``GET /partner/portal/territories`` as the fixed Referral partner: its own territory is
    listed, another partner's territory on the same country is not. Both are removed after.
    """
    portal, own_pid, _ = referral_portal
    async with async_step("Setup: a territory for the Referral partner and one for another"):
        other = await seeded_partner()
        own = make_territory(own_pid, countries=["IS"], exclusivityType="preferred")
        foreign = make_territory(other.partner_id, countries=["IS"], exclusivityType="preferred")
        for body in (own, foreign):
            r = await _assign(sa_partners_client, created_resources, body)
            assert r.status_code == 201, f"precondition: territory — {r.status_code} {_msg(r)}"

    async with async_step("[1/1] The portal lists the own territory only") as s:
        rows = _items(await portal.get_territories())
        labels = {t.get("label") for t in rows}
        s.check(
            "own territory",
            own["label"],
            own["label"] if own["label"] in labels else "<absent>",
        )
        s.check(
            "other partner's territory",
            "<absent>",
            foreign["label"] if foreign["label"] in labels else "<absent>",
        )
        owners = {t.get("partnerId") for t in rows if t.get("partnerId")}
        s.check("partnerIds listed", [own_pid], sorted(owners), ok=owners <= {own_pid})
    logger.info("RESULT: the portal shows only the partner's own territories")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_010(
    sa_partners_client, seeded_partner, sa_user_id, created_resources
):
    """PARTNER_API_TERRITORIES_010: assigning and removing a territory is audited.

    PRD §12: "Territory assignment changes" are audited. Expected rows
    ``partner.territory.assigned`` / ``partner.territory.removed`` (category SA_AUDIT_PARTNER)
    on resource ``partner_territory`` <id>, actor = the SA user. Polled — written async.
    """
    gaps: list[str] = []
    async with async_step("Setup: a partner"):
        partner = await seeded_partner()
        body = make_territory(partner.partner_id, countries=["IS"], exclusivityType="preferred")

    async with async_step("[1/3] Assign, then remove the territory") as s:
        r = await sa_partners_client.raw_assign_territory(body, expected_status=None)
        tid = (r.json().get("data") or {}).get("_id")
        s.check("assign", 201, r.status_code)
        d = await sa_partners_client.delete_territory(tid, expected_status=None)
        s.check("remove", "2xx", d.status_code, ok=d.status_code < 300)

    async def rows_for(action: str) -> list[dict]:
        for _ in range(12):  # ≤ 60 s: the log is written asynchronously
            rows = (
                await sa_partners_client.list_audit_logs(limit=50, search=body["label"])
            ).data or []
            hits = [
                x
                for x in rows
                if x.get("action") == action and (x.get("resource") or {}).get("id") == tid
            ]
            if hits:
                return hits
            await asyncio.sleep(5)
        return []

    steps = (("partner.territory.assigned", True), ("partner.territory.removed", False))
    for idx, (action, has_after) in enumerate(steps, start=2):
        async with async_step(f"[{idx}/3] Audit row {action}", soft=gaps) as s:
            hits = await rows_for(action)
            s.check("rows", ">= 1", len(hits), ok=bool(hits))
            if not hits:
                continue
            row, actor = hits[0], hits[0].get("actor") or {}
            s.check("category", "SA_AUDIT_PARTNER", row.get("category"))
            s.check("resource.type", "partner_territory", (row.get("resource") or {}).get("type"))
            s.check("actor", sa_user_id, actor.get("userId") or actor.get("saUserId"))
            if has_after:
                s.check("after.countries", ["IS"], (row.get("after") or {}).get("countries"))

    assert not gaps, "territory audit gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: territory assign + remove are in the audit log")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_016(
    sa_partners_client,
    sa_deals_client,
    seeded_partner,
    referral_portal,
    settings,
    created_resources,
):
    """PARTNER_API_TERRITORIES_016: an EXCLUSIVE territory is enforced when another partner registers a deal.

    PRD §5.4: "Exclusive: only this partner may register deals in this region/vertical
    combination. Conflicts auto-routed to this partner." A throwaway partner holds <country>
    exclusively; the fixed Referral partner registers a deal for a prospect in <country> →
    refused, or flagged as a conflict — never a plain registration. A created deal is
    rejected in teardown.
    """
    portal, _, _ = referral_portal
    async with async_step("Setup: another partner holds <country> exclusively"):
        holder = await seeded_partner()
        country = await _free_country(sa_partners_client)
        r = await _assign(
            sa_partners_client,
            created_resources,
            make_territory(
                holder.partner_id, countries=[country], verticals=[], exclusivityType="exclusive"
            ),
        )
        assert r.status_code == 201, (
            f"precondition: exclusive territory — {r.status_code} {_msg(r)}"
        )
        plans = _items(await portal.list_plans())
        assert plans, "precondition: the portal offers no plan to register a deal on"

    async with async_step(f"[1/1] The Referral partner registers a deal in {country}") as s:
        body = make_e2e_deal(
            plans[0]["_id"], run_token(), settings, deal_type="referral", seats=e2e_seats(plans[0])
        )
        body["prospectCountry"] = country
        r = await portal.register_deal(body, expected_status=None)
        deal = (r.json().get("data") or {}) if r.status_code < 300 else {}
        if deal.get("_id"):
            deal_id = deal["_id"]
            created_resources.add(
                lambda: sa_deals_client.reject_deal(
                    deal_id, review_notes="QA-AUTO territory rule test", expected_status=None
                )
            )
        conflict = deal.get("conflictStatus")
        s.check(
            "registration",
            "refused, or conflictStatus != none — confirm with BE",
            f"{r.status_code} conflictStatus={conflict} {_msg(r) if r.status_code >= 400 else ''}",
            ok=r.status_code >= 400 or conflict not in (None, "none"),
        )
    logger.info("RESULT: the exclusive territory on {} was enforced at deal registration", country)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_territories_017(sa_partners_client, seeded_partner, created_resources):
    """PARTNER_API_TERRITORIES_017: an end date before the start date is rejected.

    Negative counterpart of _001 for the effective dates: an exclusivityEndDate earlier than
    the exclusivityStartDate must be refused with 400, nothing stored.
    """
    async with async_step("Setup: a partner"):
        partner = await seeded_partner()
        body = make_territory(
            partner.partner_id,
            countries=["IS"],
            exclusivityType="preferred",
            exclusivityStartDate="2026-12-01",
            exclusivityEndDate="2026-01-01",
        )

    async with async_step("[1/1] POST with end 2026-01-01 before start 2026-12-01 → 400") as s:
        r = await _assign(sa_partners_client, created_resources, body)
        s.check(
            "HTTP status",
            "400 — confirm with BE",
            f"{r.status_code} {_msg(r)}",
            ok=r.status_code == 400,
        )
    logger.info("RESULT: an inverted date range was rejected")
