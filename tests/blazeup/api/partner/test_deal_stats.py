"""Deal-pipeline KPI stats — partner-portal and SA (service: sa-partners-api).

Maps to the test plan:
  * PARTNER_API_DASHBOARD_DATA_002 / _003        GET /v1/partner/portal/deals/stats  (PRD §4.3)
  * PARTNER_API_PIPELINE_MANAGEMENT_012 / _013   GET /v1/sa/deals/stats              (PRD §5.5)

One aggregate, two surfaces, and the difference between them is the point. Both return the
same counters; only the SA route may carry `byProvisioningState`. The service signature makes
that explicit — `stats(query, includeProvisioning = false)`, with "only the SA controller
passes true; the partner-portal stats surface must omit `byProvisioningState` entirely (§2.1)".

The published Swagger example shows the field on BOTH routes because they share one response
DTO, so reading the spec would tell you the opposite of the rule. Measured 2026-09-24: the
implementation is right and the example is misleading — which is exactly why _002 asserts the
absence rather than trusting either.

Neither endpoint appears in PRD §8.5; §4.3 and §5.5 are Confirmed features that do not name
their endpoints. Scope confirmed 2026-09-24.
"""

import pytest
from loguru import logger

from utils.data_factory import make_deal, make_prospect
from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session

_STATUSES = ("registered", "approved", "in_progress", "won", "lost", "expired", "rejected")
_TYPES = ("referral", "reseller", "co_sell", "admin_attach")
_PROVISIONING = ("awaited", "overdue", "resolved", "legacy_unknown")
_SCALARS = ("total", "openCount", "conflictedCount", "wonEstimatedAcvCents")
_CONFLICT_STATUSES = ("none", "flagged", "resolved_for_partner", "resolved_against_partner")
_GHOST = "000000000000000000000000"


def _data(resp) -> dict:
    body = resp.json()
    assert isinstance(body, dict), f"expected an object envelope, got {type(body).__name__}"
    assert "data" in body, f"envelope has no `data`: {sorted(body)}"
    data = body["data"]
    assert isinstance(data, dict), f"`data` must be an object, got {type(data).__name__}"
    return data


def _is_count(v: object) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _check_core_shape(s, data: dict, where: str) -> None:
    """The counters both surfaces share, zero-filled and correctly typed.

    Zero-filled is the contract: an absent bucket key would render a blank instead of 0.
    """
    problems = [f"{k}={data.get(k, '<missing>')!r}" for k in _SCALARS if not _is_count(data.get(k))]
    for bucket, members in (("byStatus", _STATUSES), ("byType", _TYPES)):
        got = data.get(bucket)
        if not isinstance(got, dict):
            problems.append(f"{bucket} not an object")
            continue
        if missing := [m for m in members if m not in got]:
            problems.append(f"{bucket} missing {missing}")
        problems += [f"{bucket}.{m}={c!r}" for m, c in got.items() if not _is_count(c)]
    s.check(
        f"{where} shape",
        "<scalars + zero-filled byStatus/byType, ints >= 0>",
        problems or "<ok>",
        ok=not problems,
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_002(sa_deals_client, referral_portal):
    """PARTNER_API_DASHBOARD_DATA_002: partner reads own pipeline KPIs - scoped, no SA-only fields.

    GET /v1/partner/portal/deals/stats. The partner reads its aggregate, registers one deal,
    and the counters must move by exactly one — that is what proves the aggregate is computed
    rather than stubbed, and it is reachable here because the partner owns the data it is
    counting.

    The other half is a leak check: `byProvisioningState` is SA-only (§2.1) and must not be on
    this surface, no matter what the shared Swagger example shows.

    Precondition: the fixed Referral partner's portal session (its deals accumulate — the
    counts are compared before / after, never against a constant).
    """
    async with async_step("[1/5] Setup: the fixed Referral partner's portal session"):
        portal, partner_id, _uid = referral_portal
        logger.info("SETUP: partner={}", partner_id)

    async with async_step("[2/5] The partner reads a zero-filled aggregate that adds up") as s:
        before = _data(await portal.get_deal_stats())
        _check_core_shape(s, before, "portal stats")
        before_status = before.get("byStatus") or {}
        s.check(
            "sum(byStatus)",
            f"== total ({before.get('total')})",
            sum(before_status.values()),
            ok=sum(before_status.values()) == before.get("total"),
        )

    async with async_step("[3/5] `byProvisioningState` must NOT be on the partner surface") as s:
        # SA-only (AC-19/AC-20, §2.1) — the shared Swagger example shows it on both routes.
        s.check(
            "byProvisioningState",
            "<absent>",
            before.get("byProvisioningState", "<absent>"),
            ok="byProvisioningState" not in before,
        )

    async with async_step("[4/5] Registering one deal moves the counters by exactly one") as s:
        plan_id = await sa_deals_client.pick_billing_plan_id()
        created = (await portal.register_deal(make_deal(None, plan_id, **make_prospect()))).json()
        deal = created.get("data") or {}
        status, deal_type = deal.get("status"), deal.get("dealType")
        assert deal.get("_id"), "precondition: the partner must be able to register a deal"

        after = _data(await portal.get_deal_stats())
        by_status = after.get("byStatus") or {}
        _check_core_shape(s, after, "portal stats")
        s.check("total", before["total"] + 1, after.get("total"))
        s.check(f"byStatus[{status}]", before_status.get(status, 0) + 1, by_status.get(status))
        s.check(
            f"byType[{deal_type}]",
            (before.get("byType") or {}).get(deal_type, 0) + 1,
            (after.get("byType") or {}).get(deal_type),
        )
        s.check(
            "sum(byStatus)",
            f"== total ({after.get('total')})",
            sum(by_status.values()),
            ok=sum(by_status.values()) == after.get("total"),
        )

    async with async_step("[5/5] The `status` filter narrows the aggregate") as s:
        matching = _data(await portal.get_deal_stats(params={"status": status}))
        s.check(f"total (status={status})", by_status.get(status), matching.get("total"))

        other = next(x for x in _STATUSES if x != status)
        narrowed = _data(await portal.get_deal_stats(params={"status": other}))
        s.check(f"total (status={other})", by_status.get(other, 0), narrowed.get("total"))

    logger.info("RESULT: portal pipeline KPIs verified — scoped, counted, no SA-only field")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_003(referral_portal):
    """PARTNER_API_DASHBOARD_DATA_003: partner pipeline KPIs invalid filter - correct rejection.

    Negative counterpart of _002. A status outside the enum must be refused with a 400 naming
    the allowed values, and a `search` term that matches nothing is a zeroed aggregate rather
    than an error — a dashboard must be able to tell "no results" from "request failed".

    All cases run and failures are collected.
    """
    async with async_step("[1/3] Setup: the fixed Referral partner's portal session"):
        portal, partner_id, _uid = referral_portal
        logger.info("SETUP: partner={}", partner_id)

    gaps: list[str] = []

    async with async_step(
        "[2/3] A status outside the enum → 400 listing the allowed values", soft=gaps
    ) as s:
        resp = await portal.get_deal_stats(params={"status": "bogus"}, expected_status=None)
        s.check("HTTP status (status=bogus)", 400, resp.status_code)
        if resp.status_code == 400:
            missing = [x for x in _STATUSES if x not in resp.text]
            s.check("allowed statuses listed", "<all>", missing or "<all>", ok=not missing)

    async with async_step(
        "[3/3] A search matching nothing → 200 zeroed, never an error", soft=gaps
    ) as s:
        resp = await portal.get_deal_stats(
            params={"search": "QA-AUTO no such prospect"}, expected_status=None
        )
        s.check("HTTP status (unmatched search)", 200, resp.status_code)
        if resp.status_code == 200:
            data = _data(resp)
            s.check("total", 0, data.get("total"))
            s.check(
                "byStatus",
                "<present (zero-filled)>",
                "byStatus" in data or "<missing>",
                ok="byStatus" in data,
            )

    assert not gaps, "Gaps on the portal deal stats:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: invalid filters refused, empty result distinguished from an error")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_pipeline_management_012(sa_deals_client, referral_portal):
    """PARTNER_API_PIPELINE_MANAGEMENT_012: SA reads pipeline KPIs across all partners.

    GET /v1/sa/deals/stats. The SA-wide twin of DASHBOARD_DATA_002: same counters plus
    `byProvisioningState`, which belongs HERE and only here.

    Two properties beyond the shape. First, the aggregate must agree with the list endpoint it
    summarises — `total` against `GET /v1/sa/deals`, which is what catches a stats query that
    drifts from the list query. Second, `partnerId` must narrow: an SA figure that ignores the
    filter would silently report platform-wide numbers on a single partner's page.

    Read-only apart from one deal registered to give the filter something to find.
    """
    async with async_step("[1/5] GET the SA aggregate → correctly shaped, SA-wide") as s:
        overall = _data(await sa_deals_client.get_deal_stats())
        _check_core_shape(s, overall, "SA stats")
        total = overall.get("total")
        s.check("total (SA-wide)", "> 0", total, ok=isinstance(total, int) and total > 0)

    async with async_step("[2/5] `byProvisioningState` is present and zero-filled HERE") as s:
        bucket = overall.get("byProvisioningState")
        s.check(
            "byProvisioningState",
            "<present>",
            "<present>" if bucket is not None else "<absent>",
            ok=bucket is not None,
        )
        assert isinstance(bucket, dict), "byProvisioningState must be an object"  # read below
        missing = [x for x in _PROVISIONING if x not in bucket]
        s.check(
            "byProvisioningState keys", "<all states>", missing or "<all states>", ok=not missing
        )
        bad = {k: v for k, v in bucket.items() if not (isinstance(v, int) and v >= 0)}
        s.check("byProvisioningState counts", "<ints >= 0>", bad or bucket, ok=not bad)

    async with async_step("[3/5] The aggregate agrees with the list it summarises") as s:
        listed = (await sa_deals_client.list_deals(params={"limit": 1})).json()
        s.check(
            "GET /sa/deals total",
            f"== stats total ({overall.get('total')})",
            listed.get("total"),
            ok=listed.get("total") == overall.get("total"),
        )
        by_status_sum = sum((overall.get("byStatus") or {}).values())
        s.check(
            "sum(byStatus)",
            f"== stats total ({overall.get('total')})",
            by_status_sum,
            ok=by_status_sum == overall.get("total"),
        )

    async with async_step("[4/5] Setup: the Referral partner registers one more deal"):
        portal, partner_id, _uid = referral_portal
        plan_id = await sa_deals_client.pick_billing_plan_id()
        created = (await portal.register_deal(make_deal(None, plan_id, **make_prospect()))).json()
        deal = created.get("data") or {}
        assert deal.get("_id"), "precondition: the partner must be able to register a deal"
        own = _data(await portal.get_deal_stats())  # the partner's own view of its deals
        logger.info("SETUP: partner={} deal status={}", partner_id, deal.get("status"))

    async with async_step("[5/5] `partnerId` narrows the aggregate to that partner alone") as s:
        scoped = _data(await sa_deals_client.get_deal_stats(params={"partnerId": partner_id}))
        _check_core_shape(s, scoped, "SA stats (scoped)")
        # total == platform total would mean the filter is accepted and ignored; the SA view of
        # one partner must equal that partner's own view.
        s.check(
            f"total (partnerId, platform={overall.get('total')})",
            f"== the partner's own total ({own.get('total')})",
            scoped.get("total"),
            ok=scoped.get("total") == own.get("total") and scoped.get("total") < overall["total"],
        )
        s.check(
            f"byStatus[{deal['status']}] (scoped)",
            (own.get("byStatus") or {}).get(deal["status"]),
            (scoped.get("byStatus") or {}).get(deal["status"]),
        )
        empty = _data(await sa_deals_client.get_deal_stats(params={"partnerId": _GHOST}))
        s.check("total (ghost partnerId)", 0, empty.get("total"))

    logger.info(
        "RESULT: SA pipeline KPIs verified — SA-wide, watchdog block present, filters narrow"
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_pipeline_management_013(sa_deals_client):
    """PARTNER_API_PIPELINE_MANAGEMENT_013: SA pipeline KPIs invalid filter - correct rejection.

    Negative counterpart of _012. Every filter this endpoint shares with the deal list must
    reject a value outside its enum, a malformed id must be refused, and a well-formed id that
    matches nothing must answer a zeroed aggregate rather than an error.

    Read-only — no setup, no teardown. All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step(
        "[1/3] Every enum filter refuses a value outside the spec", soft=gaps
    ) as s:
        for param, allowed in (
            ("status", _STATUSES),
            ("dealType", _TYPES),
            ("conflictStatus", _CONFLICT_STATUSES),
            ("provisioningState", _PROVISIONING),
        ):
            resp = await sa_deals_client.get_deal_stats(
                params={param: "bogus"}, expected_status=None
            )
            missing = [v for v in allowed if v not in resp.text]
            s.check(
                f"{param}=bogus",
                "400 listing every allowed value",
                resp.status_code if not missing else f"{resp.status_code}, not listing {missing}",
                ok=resp.status_code == 400 and not missing,
            )

    async with async_step("[2/3] A malformed partnerId → 400", soft=gaps) as s:
        resp = await sa_deals_client.get_deal_stats(
            params={"partnerId": "not-an-id"}, expected_status=None
        )
        s.check("HTTP status (partnerId=not-an-id)", 400, resp.status_code)

    async with async_step(
        "[3/3] A ghost partnerId → 200 zeroed, still fully filled", soft=gaps
    ) as s:
        resp = await sa_deals_client.get_deal_stats(
            params={"partnerId": _GHOST}, expected_status=None
        )
        s.check("HTTP status (ghost partnerId)", 200, resp.status_code)
        if resp.status_code == 200:
            data = _data(resp)
            s.check("total", 0, data.get("total"))
            dropped = [b for b in ("byStatus", "byType", "byProvisioningState") if b not in data]
            s.check("buckets", "<all present>", dropped or "<all present>", ok=not dropped)

    assert not gaps, "Gaps on GET /v1/sa/deals/stats:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid filter refused, empty result distinguished from an error")
