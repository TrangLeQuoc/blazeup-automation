"""SA deal list — GET /v1/sa/deals (service: sa-partners-api).

Maps to the test plan: PARTNER_API_DEAL_REGISTRATION_PIPELINE_035 / _036. PRD §5.2, §8.5
(`GET /internal/deals` in the requirement wording).

The SA-wide view over EVERY partner's deals — 1405 rows on staging 2026-09-17. Nothing may be
assumed about the unfiltered page, so every assertion here either filters down to a deal this
TC registered, or checks a property that must hold for whatever rows come back.
"""

import pytest
from loguru import logger

from utils.data_factory import make_deal, make_prospect
from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session

# Returned in the 400 body when an unknown status is sent — the spec's own list.
_STATUSES = ("registered", "approved", "in_progress", "won", "lost", "expired", "rejected")
_DEAL_TYPES = ("referral", "reseller", "co_sell")
_GHOST = "000000000000000000000000"
_SENSITIVE = ("password", "token", "secret", "credential")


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
async def test_partner_api_deal_registration_pipeline_035(referral_portal, sa_deals_client):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_035: SA lists deals - filters narrow the result.

    Registers one deal, then proves each filter actually narrows: `partnerId` returns only that
    partner's rows, `status` and `dealType` return only matching rows, and `limit` caps the page
    without changing `total`. A filter that is accepted and then ignored is the failure mode
    this is written against — BUG-API-023 is exactly that on a sibling endpoint.

    Precondition: an ACTIVE partner with a portal session and one registered deal.
    """
    async with async_step("[1/7] Setup: the Referral partner registers one deal"):
        portal, partner_id, _uid = referral_portal

        plan_id = await sa_deals_client.pick_billing_plan_id()
        created = (await portal.register_deal(make_deal(None, plan_id, **make_prospect()))).json()
        deal = created.get("data") or {}
        deal_id = deal.get("_id")
        assert deal_id, "precondition: the partner must be able to register a deal"
        logger.info("SETUP: partner={} deal={} status={}", partner_id, deal_id, deal.get("status"))

    async with async_step("[2/7] GET the unfiltered list → a valid, non-empty page") as s:
        body = _envelope(await sa_deals_client.list_deals(params={"limit": 5}))
        s.check("total", "> 0", body["total"], ok=body["total"] > 0)
        s.check("page size", "<= limit 5", len(body["data"]), ok=len(body["data"]) <= 5)

    async with async_step(
        "[3/7] Filter by partnerId → only that partner, and our deal is there"
    ) as s:
        body = _envelope(
            await sa_deals_client.list_deals(params={"partnerId": partner_id, "limit": 50})
        )
        rows = body["data"]
        foreign = [d.get("partnerId") for d in rows if str(d.get("partnerId")) != str(partner_id)]
        s.check("rows", ">= 1", len(rows), ok=bool(rows))
        s.check("partnerId of every row", partner_id, foreign or partner_id, ok=not foreign)
        found = any(d.get("_id") == deal_id for d in rows)
        s.check("registered deal in list", deal_id, deal_id if found else "<absent>", ok=found)
        assert found, "the registered deal must be listed"  # step 4 reads its row

    async with async_step("[4/7] Verify the deal row is well-formed and leaks nothing") as s:
        row = next(d for d in rows if d.get("_id") == deal_id)
        missing = [
            f
            for f in ("_id", "partnerId", "dealType", "status", "prospectName", "createdAt")
            if f not in row
        ]
        s.check("required fields", "<all present>", missing or "<all present>", ok=not missing)
        s.check(
            "status", f"one of {_STATUSES}", row.get("status"), ok=row.get("status") in _STATUSES
        )
        s.check(
            "dealType",
            f"one of {_DEAL_TYPES}",
            row.get("dealType"),
            ok=row.get("dealType") in _DEAL_TYPES,
        )
        leaked = sorted(k for k in row if any(w.lower() in k.lower() for w in _SENSITIVE))
        s.check("credential keys", "<none>", leaked or "<none>", ok=not leaked)

    async with async_step("[5/7] Filter by status → every row carries that status") as s:
        status = row["status"]
        body = _envelope(
            await sa_deals_client.list_deals(params={"partnerId": partner_id, "status": status})
        )
        wrong = sorted({d.get("status") for d in body["data"] if d.get("status") != status})
        s.check(f"status of {len(body['data'])} row(s)", status, wrong or status, ok=not wrong)

    async with async_step("[6/7] Filter by dealType → every row carries that type") as s:
        deal_type = row["dealType"]
        body = _envelope(
            await sa_deals_client.list_deals(
                params={"partnerId": partner_id, "dealType": deal_type}
            )
        )
        wrong = sorted({d.get("dealType") for d in body["data"] if d.get("dealType") != deal_type})
        s.check(
            f"dealType of {len(body['data'])} row(s)", deal_type, wrong or deal_type, ok=not wrong
        )

    async with async_step("[7/7] Pagination caps the page without changing the total") as s:
        full = _envelope(await sa_deals_client.list_deals(params={"limit": 50}))
        one = _envelope(await sa_deals_client.list_deals(params={"limit": 1}))
        s.check("page size (limit=1)", 1, len(one["data"]))
        s.check(
            "total (limit=1)",
            f"== total at limit=50 ({full['total']})",
            one["total"],
            ok=one["total"] == full["total"],
        )

    logger.info("RESULT: SA deal list verified — every filter narrows, nothing leaks")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_036(sa_deals_client):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_036: SA deal list invalid filter - correct rejection.

    Negative counterpart of _035. A value outside an enum, a malformed id and bad pagination
    must be refused with a 4xx that names the problem; a well-formed id that simply matches
    nothing is NOT an error and must answer 200 with an empty page.

    Read-only — no setup, no teardown. All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step(
        "[1/4] Values outside an enum → 400 naming the allowed values", soft=gaps
    ) as s:
        for param, allowed in (("status", _STATUSES), ("dealType", _DEAL_TYPES)):
            resp = await sa_deals_client.list_deals(params={param: "bogus"}, expected_status=None)
            missing = [v for v in allowed if v not in resp.text]
            s.check(
                f"{param}=bogus",
                "400 listing every allowed value",
                resp.status_code if not missing else f"{resp.status_code}, not listing {missing}",
                ok=resp.status_code == 400 and not missing,
            )

    async with async_step("[2/4] Malformed partnerId → 400", soft=gaps) as s:
        resp = await sa_deals_client.list_deals(
            params={"partnerId": "not-an-id"}, expected_status=None
        )
        s.check("HTTP status (partnerId=not-an-id)", 400, resp.status_code)

    async with async_step("[3/4] Bad pagination → 400, never a silent default", soft=gaps) as s:
        # Accepted, these return the WHOLE table in one page; limit=-1 IS refused, so the
        # validation exists and misses these. BUG-API-025, confirm with BE.
        for params in ({"limit": -1}, {"limit": 0}, {"page": "abc"}):
            resp = await sa_deals_client.list_deals(params=params, expected_status=None)
            actual = (
                f"{resp.status_code} with {len(resp.json().get('data') or [])} row(s)"
                if resp.status_code < 400
                else resp.status_code
            )
            s.check(f"{params}", 400, actual, ok=resp.status_code == 400)

    async with async_step(
        "[4/4] A well-formed id that matches nothing → 200, empty page", soft=gaps
    ) as s:
        resp = await sa_deals_client.list_deals(params={"partnerId": _GHOST}, expected_status=None)
        s.check("HTTP status (ghost partnerId)", 200, resp.status_code)
        if resp.status_code == 200:
            body = _envelope(resp)
            s.check("total / rows (ghost partnerId)", (0, 0), (body["total"], len(body["data"])))

    assert not gaps, "Gaps on GET /v1/sa/deals:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid filter refused, empty result distinguished from an error")
