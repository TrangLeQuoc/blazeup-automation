"""SA Audit Log API — read-only audit trail (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_AUDIT_LOG_*.

``GET /sa-partners-api/v1/sa/audit-logs`` returns the SA audit trail envelope
``{statusCode, data[], total, page, limit, message}``. Read-only — these tests
create nothing and need no cleanup (and no billing plan, so no sa-plans dependency).
"""

import pytest
from loguru import logger

from utils.log_helper import async_step

# Keys that must never appear on an audit entry (no credential material in the trail).
_SENSITIVE = ("password", "token", "secret", "pwd", "credential")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_audit_log_001(sa_partners_client):
    """PARTNER_API_AUDIT_LOG_001: SA lists audit log entries - paginated, filterable, well-formed.

    Read-only contract on ``GET /sa-partners-api/v1/sa/audit-logs``: returns HTTP
    200 with the envelope ``{statusCode, data[], total, message}``, honours
    pagination (page size never exceeds the requested limit), each entry carries the
    required audit fields with the right types (id/action/category/severity/createdAt
    plus actor/resource objects), leaks no sensitive field, and a ``category`` filter
    returns only matching entries.
    """
    limit = 5
    async with async_step(f"[1/4] GET /v1/sa/audit-logs (page=1, limit={limit})") as s:
        resp = await sa_partners_client.list_audit_logs(limit=limit, page=1)
        s.check("body statusCode", 200, resp.status_code)
        s.check("data", "<list>", type(resp.data).__name__, ok=isinstance(resp.data, list))
        s.check(
            "total", "<non-negative int>", resp.total, ok=resp.total is not None and resp.total >= 0
        )
        s.check("message", "<present>", resp.message, ok=bool(resp.message))

    async with async_step("[2/4] Verify pagination (page size <= limit)") as s:
        s.check("page size", f"<= limit {limit}", len(resp.data), ok=len(resp.data) <= limit)

    if not resp.data:
        logger.warning("schema/filter SKIPPED: audit log is empty on this environment")
        logger.info("RESULT: audit-log list contract verified (empty dataset)")
        return

    async with async_step("[3/4] Verify each entry's schema + no sensitive field leaked") as s:
        bad: list[str] = []
        for e in resp.data:
            eid = e.get("_id") or e.get("id") if isinstance(e, dict) else None
            problems = []
            if not (isinstance(e, dict) and e):
                problems.append("not a non-empty object")
            else:
                if not eid:
                    problems.append("no id")
                for f in ("action", "category", "severity"):
                    if not (isinstance(e.get(f), str) and e.get(f)):
                        problems.append(f"{f} not a non-empty string")
                if not e.get("createdAt"):
                    problems.append("no createdAt")
                for f in ("actor", "resource"):
                    if not isinstance(e.get(f), dict):
                        problems.append(f"{f} not an object")
                leaked = [k for k in e if any(w in str(k).lower() for w in _SENSITIVE)]
                if leaked:
                    problems.append(f"sensitive keys {leaked}")
            if problems:
                bad.append(f"{eid}: {', '.join(problems)}")
        s.check(
            f"{len(resp.data)} entries",
            "<all well-formed, no sensitive key>",
            bad or "<all ok>",
            ok=not bad,
        )

    async with async_step("[4/4] Verify a category filter returns only matching entries") as s:
        category = resp.data[0].get("category")
        filtered = await sa_partners_client.list_audit_logs(limit=10, category=category)
        s.check("body statusCode (filtered)", 200, filtered.status_code)
        other = [x.get("category") for x in filtered.data if x.get("category") != category]
        s.check(
            f"rows with category={category!r} ({len(filtered.data)})",
            "<all matching>",
            other or "<all matching>",
            ok=not other,
        )

    logger.info("RESULT: audit-log list verified (total={}, paginated, filterable)", resp.total)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_audit_log_005(sa_partners_client):
    """PARTNER_API_AUDIT_LOG_005: list audit logs with invalid pagination/filter - graceful 4xx, never 5xx.

    Negative counterpart of _001. Invalid pagination and out-of-enum / bad-format
    filters must be rejected with 4xx (never 5xx) + a clear message. A logically
    valid but empty range (dateFrom > dateTo) is handled gracefully (200, empty) —
    not an error. All cases run (failures collected) so one gap never hides others.
    """
    # (label, query params, expected message hint)
    cases = [
        ("page=0", {"page": 0, "limit": 5}, "page must not be less than 1"),
        ("page=-1", {"page": -1, "limit": 5}, "page must not be less than 1"),
        ("limit=0", {"limit": 0}, "limit must not be less than 1"),
        ("limit=-5", {"limit": -5}, "limit must not be less than 1"),
        ("limit over max", {"limit": 999999}, "limit must not be greater than 100"),
        ("page non-numeric", {"page": "abc", "limit": 5}, "page must be an integer"),
        ("invalid severity", {"limit": 5, "severity": "bogus"}, "severity must be one of"),
        ("invalid category", {"limit": 5, "category": "bogus"}, "category must be one of"),
        ("invalid actorType", {"limit": 5, "actorType": "bogus"}, "actortype must be one of"),
        ("bad dateFrom", {"limit": 5, "dateFrom": "31-12-2026"}, "datefrom must be a valid iso"),
        ("bad dateTo", {"limit": 5, "dateTo": "not-a-date"}, "dateto must be a valid iso"),
    ]
    total_steps = len(cases) + 1
    gaps: list[str] = []
    for idx, (label, params, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{total_steps}] Reject invalid list: {label}", soft=gaps
        ) as s:
            r = await sa_partners_client.raw_list_audit_logs(expected_status=None, **params)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    async with async_step(
        f"[{total_steps}/{total_steps}] Empty-but-valid range is graceful", soft=gaps
    ) as s:
        r = await sa_partners_client.raw_list_audit_logs(
            limit=5, dateFrom="2026-12-31", dateTo="2026-01-01"
        )
        s.check(
            "HTTP status (dateFrom > dateTo)",
            "< 500 (graceful)",
            r.status_code,
            ok=r.status_code < 500,
        )

    assert not gaps, "audit-log list negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all invalid audit-log list attempts rejected (4xx, never 5xx)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_audit_log_002(sa_partners_client):
    """PARTNER_API_AUDIT_LOG_002: SA retrieves audit-log KPI stats - 24h counts + chain integrity.

    Read-only contract on ``GET /sa-partners-api/v1/sa/audit-logs/stats``: returns
    HTTP 200 with the envelope ``{statusCode, data{}, message}`` where ``data``
    carries the 24h KPI counters (totalEvents24h, criticalEvents24h, warnings24h,
    uniqueActors24h) as non-negative ints plus ``chainIntegrityPct`` as a 0..100
    percentage. Counters are internally consistent (critical/warnings/uniqueActors
    never exceed the total). The endpoint takes no params, so there is no
    invalid-input negative counterpart.
    """
    counters = ("totalEvents24h", "criticalEvents24h", "warnings24h", "uniqueActors24h")

    async with async_step("[1/3] GET /v1/sa/audit-logs/stats") as s:
        resp = await sa_partners_client.get_audit_log_stats()
        s.check("body statusCode", 200, resp.status_code)
        s.check("message", "<present>", resp.message, ok=bool(resp.message))
        s.check(
            "data",
            "<non-empty object>",
            sorted(resp.data) if isinstance(resp.data, dict) else type(resp.data).__name__,
            ok=isinstance(resp.data, dict) and bool(resp.data),
        )

    async with async_step("[2/3] Verify KPI fields present with correct types") as s:
        d = resp.data
        for f in counters:
            v = d.get(f)
            s.check(
                f,
                "<non-negative int>",
                v,
                ok=isinstance(v, int) and not isinstance(v, bool) and v >= 0,
            )
        pct = d.get("chainIntegrityPct")
        s.check(
            "chainIntegrityPct",
            "number in 0..100",
            pct,
            ok=isinstance(pct, (int, float)) and not isinstance(pct, bool) and 0 <= pct <= 100,
        )

    async with async_step("[3/3] Verify the counters are internally consistent") as s:
        d = resp.data
        total = d["totalEvents24h"]
        for f in ("criticalEvents24h", "warnings24h", "uniqueActors24h"):
            s.check(f, f"<= totalEvents24h ({total})", d[f], ok=d[f] <= total)

    logger.info("RESULT: audit-log stats verified ({} events in 24h)", resp.data["totalEvents24h"])


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_audit_log_003(sa_partners_client):
    """PARTNER_API_AUDIT_LOG_003: SA exports the audit log as JSON or CSV (within the 10k-row cap).

    Read-only contract on ``GET /sa-partners-api/v1/sa/audit-logs/export``: returns
    HTTP 200 with a downloadable file — ``format=json`` yields an
    ``application/json`` array of audit entries, ``format=csv`` yields ``text/csv``
    with an audit-column header, and no ``format`` defaults to CSV. The export is
    capped at 10000 rows.
    """
    async with async_step("[1/3] Export as JSON") as s:
        r = await sa_partners_client.export_audit_logs(format="json")
        ctype = r.headers.get("content-type", "").lower()
        s.check("HTTP status", 200, r.status_code)
        s.check("content-type", "application/json", ctype, ok="application/json" in ctype)
        rows = r.json()
        s.check("body", "<list>", type(rows).__name__, ok=isinstance(rows, list))
        assert isinstance(rows, list), "JSON export body must be a list"  # measured below
        s.check("rows", "<= 10000 (export cap)", len(rows), ok=len(rows) <= 10000)
        if rows:
            missing = [
                f
                for f in ("_id", "action", "category", "severity", "createdAt")
                if f not in rows[0]
            ]
            s.check("row fields", "<all present>", missing or "<all present>", ok=not missing)

    async with async_step("[2/3] Export as CSV") as s:
        r = await sa_partners_client.export_audit_logs(format="csv")
        ctype = r.headers.get("content-type", "").lower()
        s.check("HTTP status", 200, r.status_code)
        s.check("content-type", "text/csv", ctype, ok="text/csv" in ctype)
        header = r.text.splitlines()[0] if r.text else ""
        missing = [
            c for c in ("_id", "createdAt", "category", "severity", "action") if c not in header
        ]
        s.check("CSV header columns", "<all present>", missing or "<all present>", ok=not missing)

    async with async_step("[3/3] No format defaults to CSV") as s:
        r = await sa_partners_client.export_audit_logs()
        ctype = r.headers.get("content-type", "").lower()
        s.check("HTTP status", 200, r.status_code)
        s.check("content-type (no format)", "text/csv", ctype, ok="text/csv" in ctype)

    logger.info("RESULT: audit-log export verified (json + csv, <=10000 rows)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_audit_log_006(sa_partners_client):
    """PARTNER_API_AUDIT_LOG_006: export with invalid format/filter - rejected (4xx, never 5xx).

    Negative counterpart of _003. An out-of-enum ``format`` or filter
    (severity/category/actorType/retentionClass) and a bad-format date must be
    rejected with 4xx (never 5xx) + a clear message. All cases run (failures
    collected) so one gap never hides others.
    """
    # (label, params, expected message hint)
    cases = [
        ("bogus format", {"format": "bogus"}, "format must be one of"),
        ("invalid severity", {"format": "json", "severity": "bogus"}, "severity must be one of"),
        ("invalid category", {"format": "json", "category": "bogus"}, "category must be one of"),
        ("invalid actorType", {"format": "json", "actorType": "bogus"}, "actortype must be one of"),
        (
            "invalid retentionClass",
            {"format": "json", "retentionClass": "bogus"},
            "retentionclass must be one of",
        ),
        (
            "bad dateFrom",
            {"format": "json", "dateFrom": "31-12-2026"},
            "datefrom must be a valid iso",
        ),
        ("bad dateTo", {"format": "json", "dateTo": "not-a-date"}, "dateto must be a valid iso"),
    ]
    gaps: list[str] = []
    for idx, (label, params, hint) in enumerate(cases, start=1):
        async with async_step(f"[{idx}/{len(cases)}] Reject export: {label}", soft=gaps) as s:
            r = await sa_partners_client.export_audit_logs(expected_status=None, **params)
            try:
                msg = str(r.json().get("message") or "")
            except ValueError:
                msg = r.text[:120]
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "audit-log export negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all {} invalid export attempts rejected (4xx, never 5xx)", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_audit_log_004(sa_partners_client):
    """PARTNER_API_AUDIT_LOG_004: SA retrieves a single audit-log entry by id - full detail.

    Read-only contract on ``GET /sa-partners-api/v1/sa/audit-logs/{id}``: fetching a
    real entry id (taken from the list) returns HTTP 200 with the envelope and the
    FULL entry in ``data`` (id matches; action/category/severity/createdAt present;
    actor/resource objects), leaking no sensitive field.
    """
    async with async_step("[1/2] Pick a real entry id from the list") as s:
        listed = await sa_partners_client.list_audit_logs(limit=1)
        if not listed.data:
            pytest.skip("audit log is empty on this environment — no entry to fetch by id")
        log_id = listed.data[0].get("_id") or listed.data[0].get("id")
        s.check("first entry id", "<present>", log_id, ok=bool(log_id))
        assert log_id, "list entry must carry an id"  # step 2 fetches it

    async with async_step("[2/2] GET by id returns the full entry") as s:
        resp = await sa_partners_client.get_audit_log(log_id)
        d = resp.data
        s.check("body statusCode", 200, resp.status_code)
        s.check("data", "<non-empty object>", type(d).__name__, ok=isinstance(d, dict) and bool(d))
        assert isinstance(d, dict) and d, "`data` must be a non-empty object"  # read below
        s.check("_id", log_id, d.get("_id") or d.get("id"))
        missing = [f for f in ("action", "category", "severity", "createdAt") if not d.get(f)]
        s.check("entry fields", "<all present>", missing or "<all present>", ok=not missing)
        for f in ("actor", "resource"):
            s.check(f, "<object>", type(d.get(f)).__name__, ok=isinstance(d.get(f), dict))
        leaked = [k for k in d if any(w in str(k).lower() for w in _SENSITIVE)]
        s.check("sensitive keys", "<none>", leaked or "<none>", ok=not leaked)

    logger.info("RESULT: audit entry {} retrieved by id (full detail)", log_id)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_audit_log_007(sa_partners_client):
    """PARTNER_API_AUDIT_LOG_007: get audit entry with invalid id - rejected (4xx, never 5xx).

    Negative counterpart of _004. A non-existent (ghost) id returns 404 ('not
    found') and a malformed id returns 400 ('Invalid id') — self-proving, no real
    entry needed. All cases run (failures collected) so one gap never hides others.
    """
    # (label, id, expected status, expected message hint)
    cases = [
        ("ghost id", "000000000000000000000000", 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
    ]
    gaps: list[str] = []
    for idx, (label, log_id, expected, hint) in enumerate(cases, start=1):
        async with async_step(f"[{idx}/{len(cases)}] Reject get-by-id: {label}", soft=gaps) as s:
            r = await sa_partners_client.raw_get_audit_log(log_id)
            try:
                msg = str(r.json().get("message") or "")
            except ValueError:
                msg = r.text[:120]
            s.check("HTTP status", expected, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "audit get-by-id negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: invalid get-by-id rejected (404 ghost / 400 malformed)")
