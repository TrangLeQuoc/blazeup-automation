"""Partner's own commission ledger — GET /portal/commissions (service: sa-partners-api).

Maps to the test plan: PARTNER_API_COMMISSIONS_PAYOUTS_020 / _024. PRD §4.7, §5.6.

There are NO commissions anywhere on staging — not for a fresh partner, not SA-wide — because a
row only accrues after a provisioned tenant's first payment (G1), which automation cannot
trigger. So the ledger's contents are out of reach and this pair says so plainly rather than
pretending otherwise.

What is still worth pinning, and would be just as broken with real data:

* Every value of the 8-member `status` enum is wired — a filter that 400s on a legitimate
  status is a defect the empty ledger does not hide.
* The list and its summary agree. An empty ledger with non-zero totals means the summary is
  not derived from the rows, and that check keeps working unchanged once commissions exist.
* `partnerId` is not a parameter on this route and cannot be smuggled in as one.
"""

import pytest
from loguru import logger

from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session

# partner-commission.schema.ts — the spec's own list, echoed back by the 400 on a bad value.
_STATUSES = (
    "earned",
    "accrued",
    "pending_approval",
    "approved",
    "paid",
    "disputed",
    "clawback",
    "cancelled",
)
_TOTALS = ("totalEarnedCents", "totalPendingCents", "totalPaidCents", "clawbackExposureCents")
_SENSITIVE = ("password", "token", "secret", "credential")
_GHOST = "000000000000000000000000"


def _envelope(resp) -> dict:
    body = resp.json()
    assert isinstance(body, dict), f"expected an object envelope, got {type(body).__name__}"
    for key in ("data", "total"):
        assert key in body, f"envelope has no `{key}`: {sorted(body)}"
    assert isinstance(body["data"], list), (
        f"`data` must be a list, got {type(body['data']).__name__}"
    )
    assert isinstance(body["total"], int), f"`total` must be an int, got {body['total']!r}"
    return body


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_020(referral_portal):
    """PARTNER_API_COMMISSIONS_PAYOUTS_020: partner reads own commission ledger - scoped, consistent.

    GET /portal/commissions. An empty ledger is the correct answer for every partner on staging
    (G1), so the assertions are the ones that survive that: the envelope, that all eight status
    values are accepted, that the ledger agrees with its own summary, and that a `partnerId`
    smuggled into the query cannot widen a scope the JWT owns.

    Step 4 is the one that keeps its value once commissions exist — it compares two views of
    the same data rather than checking a constant.

    Precondition: an ACTIVE partner with a portal session.
    """
    async with async_step("[1/5] Setup: the fixed Referral partner's portal session"):
        portal, partner_id, _uid = referral_portal
        logger.info("SETUP: partner={}", partner_id)

    async with async_step(
        "[2/5] GET the ledger → valid envelope; empty is the correct answer"
    ) as s:
        body = _envelope(await portal.list_commissions())
        rows = body["data"]
        s.check(
            "total", f">= page size ({len(rows)})", body["total"], ok=body["total"] >= len(rows)
        )
        s.check("message", "<present>", body.get("message"), ok=bool(body.get("message")))
        leaked = sorted(
            {k for row in rows for k in row if any(w.lower() in k.lower() for w in _SENSITIVE)}
        )
        s.check("credential keys on rows", "<none>", leaked or "<none>", ok=not leaked)

    async with async_step("[3/5] Every status in the enum is accepted") as s:
        # The empty ledger cannot show that a filter NARROWS, but it can show that a legitimate
        # status is not rejected — which is what would break if the enum drifted from the schema.
        for status in _STATUSES:
            page = _envelope(await portal.list_commissions(params={"status": status}))
            wrong = sorted({r.get("status") for r in page["data"] if r.get("status") != status})
            s.check(
                f"status={status}",
                f"accepted, rows all {status}",
                wrong or "accepted",
                ok=not wrong,
            )

    async with async_step("[4/5] The ledger and its summary tell the same story") as s:
        summary = (await portal.get_commissions_summary()).json().get("data") or {}
        missing = [t for t in _TOTALS if t not in summary]
        s.check("summary totals present", "<all four>", missing or "<all four>", ok=not missing)
        totals = {k: summary.get(k) for k in _TOTALS}
        if body["total"] == 0:
            # Non-zero totals on an empty ledger are not derived from the partner's own rows.
            nonzero = {k: v for k, v in totals.items() if v != 0}
            s.check(
                "summary totals (empty ledger)", "<all 0>", nonzero or "<all 0>", ok=not nonzero
            )
        else:
            s.check(
                f"summary totals (ledger has {body['total']} row(s))",
                "<at least one > 0>",
                totals,
                ok=any((v or 0) > 0 for v in totals.values()),
            )

    async with async_step("[5/5] `partnerId` in the query cannot widen the scope") as s:
        # The controller takes partnerId from the JWT twice over and never from the query;
        # sending one must change nothing.
        widened = _envelope(await portal.list_commissions(params={"partnerId": _GHOST}))
        s.check(f"total (partnerId={_GHOST} in query)", body["total"], widened["total"])

    logger.info("RESULT: own commission ledger verified — JWT-scoped and summary-consistent")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_024(referral_portal):
    """PARTNER_API_COMMISSIONS_PAYOUTS_024: own commission ledger invalid input - correct rejection.

    Negative counterpart of _020: a status outside the enum, and nonsensical pagination.

    All cases run and failures are collected.
    """
    async with async_step("[1/3] Setup: the fixed Referral partner's portal session"):
        portal, partner_id, _uid = referral_portal
        logger.info("SETUP: partner={}", partner_id)

    gaps: list[str] = []

    async with async_step(
        "[2/3] A status outside the enum → 400 listing all eight values", soft=gaps
    ) as s:
        resp = await portal.list_commissions(params={"status": "bogus"}, expected_status=None)
        s.check("HTTP status (status=bogus)", 400, resp.status_code)
        if resp.status_code == 400:
            missing = [x for x in _STATUSES if x not in resp.text]
            s.check(
                "allowed statuses listed", "<all eight>", missing or "<all eight>", ok=not missing
            )

    async with async_step("[3/3] Nonsensical pagination must be refused", soft=gaps) as s:
        # limit=-1 IS refused here, so the guard exists and misses these values. Same root
        # cause as BUG-API-025/026/027/028 — BUG-API-030, one shared fix.
        for params in ({"limit": -1}, {"limit": 0}, {"page": "abc"}):
            r = await portal.list_commissions(params=params, expected_status=None)
            actual = (
                f"200 with {len((r.json() or {}).get('data') or [])} row(s)"
                if r.status_code == 200
                else r.status_code
            )
            s.check(
                f"commissions {params}",
                "4xx (refused, not 200, not 5xx)",
                actual,
                ok=r.status_code != 200 and r.status_code < 500,
            )

    assert not gaps, "Gaps on GET /portal/commissions:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: invalid status and page values refused")


async def _portal_ledger(portal) -> list[dict]:
    """Every row of a partner's own commission ledger (portal API, 100 a page)."""
    rows: list[dict] = []
    for page in range(1, 21):
        body = _envelope(await portal.list_commissions(params={"page": page, "limit": 100}))
        rows += body["data"]
        if len(rows) >= body["total"] or not body["data"]:
            break
    return rows


async def _sa_ledger(sa_commissions_client, partner_id: str) -> list[dict]:
    """Every row the SA ledger lists for *partner_id* (100 a page)."""
    rows: list[dict] = []
    for page in range(1, 21):
        body = await sa_commissions_client.list_commissions(
            partner_id=partner_id, page=page, limit=100
        )
        rows += body.data or []
        if len(rows) >= (body.total or 0) or not body.data:
            break
    return rows


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_015(
    referral_portal, channel_portal, sa_commissions_client
):
    """PARTNER_API_COMMISSIONS_PAYOUTS_015: two partners' commission ledgers stay separate.

    The plan names "Pack vs Channel"; staging has no Pack partner type, so the two fixed
    partners of different types stand in: Referral (`PARTNER_REFERRAL_*`) and Channel
    (`PARTNER_CHANNEL_*`). Each portal ledger holds only its own partner's rows, no row is in
    both, and the SA ledger filtered by each partner lists exactly that partner's portal rows.
    Read-only. BLOCKED when either partner has no commission yet.
    """
    referral, referral_id, _ = referral_portal
    channel, channel_id, _ = channel_portal

    async with async_step("Setup: both partners hold commissions (portal ledgers)"):
        ledgers = {
            referral_id: await _portal_ledger(referral),
            channel_id: await _portal_ledger(channel),
        }
        empty = [pid for pid, rows in ledgers.items() if not rows]
        if empty:
            pytest.skip(f"BLOCKED: no commission yet for partner(s) {empty}")
        logger.info(
            "SETUP: {} Referral row(s), {} Channel row(s)",
            len(ledgers[referral_id]),
            len(ledgers[channel_id]),
        )

    async with async_step("[1/3] Each portal ledger holds only its own partner's rows") as s:
        for pid, rows in ledgers.items():
            foreign = sorted(
                {str(r.get("partnerId")) for r in rows if str(r.get("partnerId")) != pid}
            )
            s.check(f"partnerId of every row ({pid})", pid, foreign or pid, ok=not foreign)

    async with async_step("[2/3] No commission is in both ledgers") as s:
        shared = sorted(
            {r["_id"] for r in ledgers[referral_id]} & {r["_id"] for r in ledgers[channel_id]}
        )
        s.check("rows in both", "<none>", shared or "<none>", ok=not shared)

    async with async_step("[3/3] The SA ledger per partner lists exactly that partner's rows") as s:
        for pid, rows in ledgers.items():
            sa_rows = await _sa_ledger(sa_commissions_client, pid)
            portal_ids, sa_ids = {r["_id"] for r in rows}, {r["_id"] for r in sa_rows}
            s.check(
                f"SA rows for {pid}",
                f"== the portal's {len(portal_ids)}",
                f"{len(sa_ids)} (only SA: {sorted(sa_ids - portal_ids)[:3]}, "
                f"only portal: {sorted(portal_ids - sa_ids)[:3]})",
                ok=sa_ids == portal_ids,
            )

    logger.info("RESULT: the Referral and Channel commission ledgers are fully separate")
