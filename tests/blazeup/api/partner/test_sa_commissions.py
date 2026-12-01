"""SA Commissions API — commission ledger (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_COMMISSIONS_PAYOUTS_*.

``GET /sa-partners-api/v1/sa/commissions`` is a read-only, paginated + filterable
ledger of partner commissions (envelope ``{statusCode, data[], total, message}``).
Read-only — these tests create nothing and need no cleanup. Commission rows are only
created downstream when a deal is *won* (win emits commission events), so on an env
with no won deals the ledger is legitimately empty; the list CONTRACT is still
asserted, and the per-row schema/filter checks WARN-skip on an empty dataset.
"""

import pytest
from loguru import logger

from utils.log_helper import async_step

# Keys that must never appear on a commission entry (no credential material).
_SENSITIVE = ("password", "token", "secret", "pwd", "credential")
# Commission status enum (from the sa-partners-api OpenAPI spec). `accrued` = a row written by
# a client payment (accrual consumer) — every new commission since the per-payment accrual.
_STATUS_ENUM = {
    "earned",
    "accrued",
    "pending_approval",
    "approved",
    "paid",
    "disputed",
    "clawback",
    "cancelled",
}


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_002(sa_commissions_client):
    """PARTNER_API_COMMISSIONS_PAYOUTS_002: GET commission history - partner commission ledger is returned.

    Read-only contract on ``GET /sa-partners-api/v1/sa/commissions``: returns HTTP 200
    with the envelope ``{statusCode, data[], total, message}``, honours pagination
    (page size never exceeds the requested limit), each entry is well-formed with a
    valid status enum and leaks no sensitive field, and a ``status`` filter returns
    only matching rows. Ledger rows are created downstream on deal-win, so on an empty
    env the per-row schema/filter checks WARN-skip (the list contract still holds).
    """
    limit = 5
    async with async_step(f"[1/4] GET /v1/sa/commissions (page=1, limit={limit})") as s:
        resp = await sa_commissions_client.list_commissions(page=1, limit=limit)
        s.check("body statusCode", 200, resp.status_code)
        s.check("data", "<list>", type(resp.data).__name__, ok=isinstance(resp.data, list))
        s.check(
            "total", "<non-negative int>", resp.total, ok=resp.total is not None and resp.total >= 0
        )
        s.check("message", "<present>", resp.message, ok=bool(resp.message))

    async with async_step("[2/4] Verify pagination (page size <= limit)") as s:
        s.check("page size", f"<= limit {limit}", len(resp.data), ok=len(resp.data) <= limit)

    if not resp.data:
        logger.warning(
            "schema/filter SKIPPED: commission ledger is empty on this environment "
            "(no won deals → no commissions; the list contract above still holds)"
        )
        logger.info("RESULT: commission-ledger list contract verified (empty dataset)")
        return

    async with async_step("[3/4] Verify each entry's schema + no sensitive field leaked") as s:
        bad: list[str] = []
        for e in resp.data:
            if not (isinstance(e, dict) and e):
                bad.append("<not a non-empty object>")
                continue
            eid = e.get("_id") or e.get("id")
            problems = [] if eid else ["no id"]
            if e.get("status") not in _STATUS_ENUM:
                problems.append(f"status={e.get('status')!r}")
            if leaked := [k for k in e if any(w in str(k).lower() for w in _SENSITIVE)]:
                problems.append(f"sensitive keys {leaked}")
            if problems:
                bad.append(f"{eid}: {', '.join(problems)}")
        s.check(
            f"{len(resp.data)} entries",
            "<id, status in enum, no sensitive key>",
            bad or "<all ok>",
            ok=not bad,
        )

    async with async_step("[4/4] Verify a status filter returns only matching entries") as s:
        status = resp.data[0].get("status")
        filtered = await sa_commissions_client.list_commissions(limit=20, status=status)
        other = [x.get("status") for x in filtered.data if x.get("status") != status]
        s.check(f"status of {len(filtered.data)} row(s)", status, other or status, ok=not other)

    logger.info(
        "RESULT: commission-ledger list verified (total={}, paginated, filterable)", resp.total
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_017(sa_commissions_client):
    """PARTNER_API_COMMISSIONS_PAYOUTS_017: list commissions invalid filter/pagination - rejected (4xx, never 5xx).

    Negative counterpart of _002. Out-of-enum status, a malformed partnerId, and
    invalid pagination (page 0 / negative, oversized limit) are rejected with 400 + a
    clear message; ``limit=0`` is leniently defaulted (200) — observed, not asserted as
    4xx (never 5xx). All cases run (failures collected) so one gap never hides others.
    """
    # (label, query params, expected_status, message hint) — None status = "observe, just no 5xx"
    cases = [
        ("bad status enum", {"status": "bogus", "limit": 5}, 400, "status must be one of"),
        ("malformed partnerId", {"partnerId": "not-an-id", "limit": 5}, 400, "mongodb id"),
        ("page=0", {"page": 0, "limit": 5}, 400, "must not be less than 1"),
        ("page=-1", {"page": -1, "limit": 5}, 400, "must not be less than 1"),
        ("limit over max", {"limit": 999999}, 400, "must not exceed 100"),
        ("limit=0 (lenient)", {"limit": 0}, None, None),
    ]
    gaps: list[str] = []
    for idx, (label, params, want_status, hint) in enumerate(cases, start=1):
        async with async_step(f"[{idx}/{len(cases)}] Reject invalid list: {label}", soft=gaps) as s:
            r = await sa_commissions_client.raw_list_commissions(expected_status=None, **params)
            body = r.json()
            msg = str(body.get("message") or "")
            if want_status is None:
                s.check(
                    "HTTP status",
                    "< 500 (lenient default ok)",
                    r.status_code,
                    ok=r.status_code < 500,
                )
                continue
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "commission-list negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all invalid commission-list attempts rejected (4xx, never 5xx)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_006(sa_commissions_client, created_resources):
    """PARTNER_API_COMMISSIONS_PAYOUTS_006: upsert a commission rate - new rate stored, prior kept as a version.

    POST /v1/sa/rate-table upserts the rate for a (tier, dealType, commissionType)
    combo IN PLACE: the new rate replaces the old, the prior value is preserved under
    ``previousRate`` (a one-level version trail), and no duplicate row is created.
    There is no DELETE endpoint, so this test only upserts an EXISTING combo and
    RESTORES its original rate in teardown. Repeating the upsert is additive-in-place,
    not a new row (mutating action → no separate duplicate-create idempotency TC). The
    "cached" side (Redis invalidation) is internal / not API-observable (see _014).
    """
    async with async_step(
        "Setup: pick an existing rate-table combo + capture its original rate (restore in teardown)"
    ):
        rows = await sa_commissions_client.list_rate_table()
        assert rows, "precondition: rate table must have at least one row to upsert"
        row = rows[0]
        tier, dt, ct = row["tier"], row["dealType"], row["commissionType"]
        orig_rate = row["rate"]
        orig_claw = row.get("clawbackWindowDays")
        # Register restore FIRST so a later failed assert still puts the original rate back.
        created_resources.add(
            lambda: sa_commissions_client.upsert_rate(
                tier=tier,
                deal_type=dt,
                commission_type=ct,
                rate=orig_rate,
                clawback_window_days=orig_claw,
            )
        )
        new_rate = round(orig_rate + 0.01, 4) if orig_rate <= 0.98 else round(orig_rate - 0.01, 4)
        new_rate2 = round(orig_rate + 0.02, 4) if orig_rate <= 0.97 else round(orig_rate - 0.02, 4)
        logger.info(
            "SETUP: combo {}/{}/{} original rate={} → upsert {} then {} (restore on teardown)",
            tier,
            dt,
            ct,
            orig_rate,
            new_rate,
            new_rate2,
        )

    async with async_step("[1/4] Upsert the SAME combo with a new rate") as s:
        resp = await sa_commissions_client.upsert_rate(
            tier=tier,
            deal_type=dt,
            commission_type=ct,
            rate=new_rate,
            clawback_window_days=orig_claw,
        )
        s.check("body statusCode", 200, resp.status_code)
        s.check("message", "<confirms the upsert>", resp.message, ok=bool(resp.message))

    async with async_step(
        "[2/4] New rate stored + prior value kept under previousRate (version trail)"
    ) as s:
        d = resp.data
        s.check("rate", new_rate, d.get("rate"))
        s.check("previousRate.rate", orig_rate, (d.get("previousRate") or {}).get("rate"))
        s.check(
            "combo (tier/dealType/commissionType)",
            (tier, dt, ct),
            (d.get("tier"), d.get("dealType"), d.get("commissionType")),
        )
        combo_id = d.get("_id")

    async with async_step(
        "[3/4] GET reflects the new rate + still exactly ONE row for the combo (in-place, no duplicate)"
    ) as s:
        rows2 = await sa_commissions_client.list_rate_table()
        mine = [
            r
            for r in rows2
            if r["tier"] == tier and r["dealType"] == dt and r["commissionType"] == ct
        ]
        s.check("rows for the combo", 1, len(mine))
        if mine:
            s.check("rate (GET)", new_rate, mine[0].get("rate"))
            s.check("_id (updated in place)", combo_id, mine[0].get("_id"))

    async with async_step(
        "[4/4] Repeat upsert (2nd new rate) is in-place — no duplicate, previousRate advances"
    ) as s:
        resp2 = await sa_commissions_client.upsert_rate(
            tier=tier,
            deal_type=dt,
            commission_type=ct,
            rate=new_rate2,
            clawback_window_days=orig_claw,
        )
        s.check("rate", new_rate2, resp2.data.get("rate"))
        s.check("previousRate.rate", new_rate, (resp2.data.get("previousRate") or {}).get("rate"))
        rows3 = await sa_commissions_client.list_rate_table()
        mine3 = [
            r
            for r in rows3
            if r["tier"] == tier and r["dealType"] == dt and r["commissionType"] == ct
        ]
        s.check("rows for the combo", 1, len(mine3))

    logger.info(
        "RESULT: rate-table upsert verified (in-place, versioned via previousRate); "
        "original rate restored in teardown"
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_018(sa_commissions_client):
    """PARTNER_API_COMMISSIONS_PAYOUTS_018: upsert commission rate invalid input - rejected with 400 (no write).

    Negative counterpart of _006. Out-of-enum tier/dealType/commissionType, missing
    required fields, and an out-of-range rate (rate must be 0..1) are each rejected
    with HTTP 400 + a field-level message BEFORE any write (so no combo is created or
    mutated — safe, no teardown). All cases run (failures collected).
    """
    base = {
        "tier": "registered",
        "dealType": "referral",
        "commissionType": "referral",
        "rate": 0.05,
        "clawbackWindowDays": 90,
    }

    def without(field: str) -> dict:
        return {k: v for k, v in base.items() if k != field}

    # (label, payload, expected message hint) — all expected 400, none persisted
    cases = [
        ("invalid tier enum", {**base, "tier": "platinum"}, "tier must be one of"),
        ("invalid dealType enum", {**base, "dealType": "wholesale"}, "dealtype must be one of"),
        (
            "invalid commissionType enum",
            {**base, "commissionType": "bogus"},
            "commissiontype must be one of",
        ),
        ("missing tier", without("tier"), "tier must be one of"),
        ("missing dealType", without("dealType"), "dealtype must be one of"),
        ("missing commissionType", without("commissionType"), "commissiontype must be one of"),
        ("missing rate", without("rate"), "rate must"),
        ("negative rate", {**base, "rate": -0.1}, "rate must not be less than 0"),
        ("rate over 1", {**base, "rate": 1.5}, "rate must not be greater than 1"),
        ("non-numeric rate", {**base, "rate": "abc"}, "rate must be a number"),
    ]
    gaps: list[str] = []
    for idx, (label, body, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject invalid upsert: {label}", soft=gaps
        ) as s:
            r = await sa_commissions_client.raw_upsert_rate(body, expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", 400, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "rate-upsert negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all {} invalid rate-upsert attempts rejected with 400", len(cases))
