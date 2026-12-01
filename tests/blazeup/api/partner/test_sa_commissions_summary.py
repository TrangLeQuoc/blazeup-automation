"""SA commission summary + detail — GET /v1/sa/commissions/{summary,:id} (sa-partners-api).

Maps to the test plan: PARTNER_API_COMMISSIONS_PAYOUTS_019 / _023. PRD §4.7, §5.6.

`summary` returns four SA-wide cents totals over every partner. `:id` returns one commission
row. Automation cannot create a commission — a row only accrues once the provisioned tenant's
first payment succeeds (G1) — so the detail route is reachable through its refusals only, and
the summary is asserted on its shape and internal consistency rather than on a specific figure.

That is not a weak test: a summary that returns the wrong TYPE, a negative total, or totals
that contradict each other is broken regardless of what the numbers happen to be, and those
are exactly the failures a zeroed staging ledger would otherwise hide.
"""

import pytest
from loguru import logger

from utils.log_helper import async_step

# Returned by the summary route — all four are cents, so all four are integers.
_TOTALS = (
    "totalEarnedCents",
    "totalPendingCents",
    "totalPaidCents",
    "clawbackExposureCents",
)
_SENSITIVE = ("password", "token", "secret", "credential")
_GHOST = "000000000000000000000000"


def _data(resp):
    body = resp.json()
    assert isinstance(body, dict), f"expected an object envelope, got {type(body).__name__}"
    assert "data" in body, f"envelope has no `data`: {sorted(body)}"
    return body["data"]


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_019(sa_commissions_client):
    """PARTNER_API_COMMISSIONS_PAYOUTS_019: SA commission summary - well-formed, self-consistent totals.

    GET /v1/sa/commissions/summary. Asserts the envelope, that all four totals are present and
    are integers (cents, never floats — a float here is a rounding bug waiting to happen), that
    none is negative, and that the totals do not contradict the ledger they summarise.

    The cross-check against GET /v1/sa/commissions is the part that would catch a genuinely
    wrong summary: if the ledger holds rows, the totals cannot all be zero.

    Read-only — no setup, no teardown.
    """
    async with async_step("[1/4] GET the summary → a valid envelope with all four totals") as s:
        resp = await sa_commissions_client.get_summary()
        data = _data(resp)
        s.check("data", "<object>", type(data).__name__, ok=isinstance(data, dict))
        assert isinstance(data, dict), "`data` must be an object"  # read below
        missing = [t for t in _TOTALS if t not in data]
        s.check("totals present", "<all four>", missing or "<all four>", ok=not missing)
        message = resp.json().get("message")
        s.check("message", "<present>", message, ok=bool(message))

    async with async_step("[2/4] Every total is an integer number of cents, never negative") as s:
        # A float would accumulate rounding error; clawback exposure is a positive magnitude.
        for key in _TOTALS:
            value = data.get(key)
            s.check(
                key,
                "<int cents >= 0>",
                value,
                ok=isinstance(value, int) and not isinstance(value, bool) and value >= 0,
            )

    async with async_step("[3/4] No credential material on the summary") as s:
        leaked = sorted(k for k in data if any(w.lower() in k.lower() for w in _SENSITIVE))
        s.check("credential keys", "<none>", leaked or "<none>", ok=not leaked)

    async with async_step("[4/4] The summary does not contradict the ledger it summarises") as s:
        ledger = await sa_commissions_client.list_commissions(limit=1)
        rows = ledger.total or 0
        totals = {k: data.get(k) for k in _TOTALS}
        if rows == 0:
            # Every total must then be zero: a figure with no rows behind it is invented.
            nonzero = {k: v for k, v in totals.items() if v != 0}
            s.check("totals (ledger empty)", "<all 0>", nonzero or "<all 0>", ok=not nonzero)
        else:
            s.check(
                f"totals (ledger has {rows} row(s))",
                "<at least one > 0>",
                totals,
                ok=any((v or 0) > 0 for v in totals.values()),
            )
            earned, paid = data.get("totalEarnedCents") or 0, data.get("totalPaidCents") or 0
            s.check("totalPaidCents", f"<= totalEarnedCents ({earned})", paid, ok=earned >= paid)

    logger.info("RESULT: SA commission summary verified — typed, non-negative, ledger-consistent")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_023(sa_commissions_client):
    """PARTNER_API_COMMISSIONS_PAYOUTS_023: SA commission detail and filters invalid input - refused.

    Negative counterpart of _019, and where GET /v1/sa/commissions/{id} is covered. A
    commission cannot be created by automation (G1), so every case this route has is a
    refusal: an id that does not exist, an id that is not an id, and a filter value outside
    the spec. A well-formed id that simply matches nothing on the LIST is not an error and
    must answer 200 with an empty page.

    `summary` is also requested as a literal id to prove the route order is right — the
    `summary` path must never be swallowed by `:id`.

    Read-only. All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step(
        "[1/4] A well-formed commission id that does not exist → 4xx", soft=gaps
    ) as s:
        resp = await sa_commissions_client.get_commission(_GHOST, expected_status=None)
        s.check(
            "HTTP status (ghost id)",
            "4xx (not 200, not 5xx)",
            resp.status_code,
            ok=resp.status_code != 200 and resp.status_code < 500,
        )

    async with async_step("[2/4] An id that is not an id at all → 400", soft=gaps) as s:
        resp = await sa_commissions_client.get_commission("not-an-id", expected_status=None)
        s.check("HTTP status (id=not-an-id)", 400, resp.status_code)

    async with async_step(
        "[3/4] `summary` must stay a route, not be read as an id", soft=gaps
    ) as s:
        # /summary is declared before /:id; if that order ever flips, this returns a
        # "not found" for an id literally called "summary" instead of the totals.
        resp = await sa_commissions_client.get_summary(expected_status=None)
        s.check("HTTP status (/summary)", 200, resp.status_code)
        if resp.status_code == 200:
            s.check(
                "body",
                "contains totalEarnedCents",
                resp.text[:80],
                ok="totalEarnedCents" in resp.text,
            )

    async with async_step(
        "[4/4] Ledger filters: bad status → 400, ghost partnerId → 200 empty", soft=gaps
    ) as s:
        resp = await sa_commissions_client.raw_list_commissions(status="bogus")
        s.check("HTTP status (status=bogus)", 400, resp.status_code)

        resp = await sa_commissions_client.raw_list_commissions(partnerId="not-an-id")
        s.check("HTTP status (partnerId=not-an-id)", 400, resp.status_code)

        resp = await sa_commissions_client.raw_list_commissions(partnerId=_GHOST)
        s.check("HTTP status (ghost partnerId)", 200, resp.status_code)
        if resp.status_code == 200:
            s.check("total (ghost partnerId)", 0, (resp.json() or {}).get("total"))

    assert not gaps, "Gaps on GET /v1/sa/commissions:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: commission detail and filters refuse every invalid input")
