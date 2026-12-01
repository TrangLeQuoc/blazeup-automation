"""Plan selection and catalog rules — requirement §13 (sa-plans-api + partner portal).

    PARTNER_API_PARTNER_PORTAL_014 — 13.1: the portal offers exactly the published standard
                                     plans, and a deal cannot be registered on a draft or
                                     archived plan.
    PARTNER_API_PLAN_CATALOG_001   — 13.4 (+ D7): one published plan per standard edition
                                     and country.

Read-only on the catalog: automation never publishes or archives a standard plan here — on
the shared staging that would replace the live plan every partner registers on. (Custom
plans cannot be published through the catalog API at all: 400 "Custom plans cannot be
published", probed 2026-11-04 — they activate through the custom-plan request flow, 13.2/13.5.)
"""

from collections import Counter

import pytest
from loguru import logger

from utils.e2e_data import e2e_seats, make_e2e_deal, run_token
from utils.log_helper import async_step

_STANDARD = ("starter", "pro", "enterprise")


def _items(resp) -> list[dict]:
    data = resp.json().get("data")
    return data.get("items", []) if isinstance(data, dict) else data or []


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_014(
    sa_deals_client, referral_portal, settings, created_resources
):
    """PARTNER_API_PARTNER_PORTAL_014: the partner picks only from the published standard plans.

    Requirement 13.1 (Published Plan Selection): the plan list the partner chooses from is
    exactly the catalog's published starter / pro / enterprise plans — none missing, none
    extra — and a deal registered on a draft or an archived plan is refused. Steps 2–3
    soft-collect; a deal created by mistake is rejected in teardown.
    """
    portal, _, _ = referral_portal
    gaps: list[str] = []

    async with async_step("Setup: the SA catalog — published standard, draft and archived plans"):
        published = [
            p
            for p in await sa_deals_client.list_billing_plans(status="published")
            if p.get("edition") in _STANDARD
        ]
        draft = await sa_deals_client.list_billing_plans(status="draft", edition="starter")
        archived = await sa_deals_client.list_billing_plans(status="archived", edition="starter")
        assert published, "precondition: the catalog holds a published standard plan"
        logger.info(
            "SETUP: {} published standard, {} draft, {} archived starter plan(s)",
            len(published),
            len(draft),
            len(archived),
        )

    async with async_step("[1/3] The portal lists exactly the published standard plans") as s:
        offered = _items(await portal.list_plans())
        want = sorted(str(p["_id"]) for p in published)
        got = sorted(str(p.get("_id")) for p in offered)
        s.check("plan ids (portal vs SA catalog)", want, got)

    for idx, (label, rows) in enumerate((("draft", draft), ("archived", archived)), start=2):
        async with async_step(
            f"[{idx}/3] Registering a deal on a {label} plan is refused", soft=gaps
        ) as s:
            if not rows:
                s.check(f"a {label} starter plan", "<exists>", "<none in the catalog>", ok=True)
                continue
            plan = rows[0]
            body = make_e2e_deal(
                plan["_id"], run_token(), settings, deal_type="referral", seats=e2e_seats(plan)
            )
            r = await portal.register_deal(body, expected_status=None)
            if r.status_code < 300:
                deal_id = (r.json().get("data") or {}).get("_id")
                created_resources.add(
                    lambda deal_id=deal_id: sa_deals_client.reject_deal(
                        deal_id, review_notes="QA-AUTO plan rule test", expected_status=None
                    )
                )
            msg = str(r.json().get("message") or "")
            s.check(
                f"register on {label} plan {plan.get('planId')}",
                "4xx — no available billing plan",
                f"{r.status_code} {msg[:120]}",
                ok=400 <= r.status_code < 500,
            )

    assert not gaps, "plan-selection gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: only published standard plans can be picked")


def _edition_country(plan: dict) -> str:
    """``"starter/VN"`` — a plan without ``country`` is Global (SA shows "Global")."""
    return f"{plan.get('edition')}/{plan.get('country') or 'Global'}"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_plan_catalog_001(sa_deals_client, referral_portal):
    """PARTNER_API_PLAN_CATALOG_001: one published plan per standard edition PER COUNTRY.

    Requirement 13.4 says "only 1 active plan per edition at a time"; QA decision 2026-11-26
    (docs/blazeup/PRD_CHANGES_vi.md D7): the rule is per edition AND country — each country
    has its own rules, so a country may publish its own Starter / Pro / Enterprise. A plan
    without ``country`` counts as Global. Custom plans are not checked. Read-only — publishing
    a second plan is not exercised (it would replace the live plan on shared staging).
    """
    portal, _, _ = referral_portal

    async with async_step(
        "[1/2] SA catalog: at most one published plan per standard edition and country"
    ) as s:
        published = [
            p
            for p in await sa_deals_client.list_billing_plans(status="published")
            if p.get("edition") in _STANDARD
        ]
        per_key = Counter(_edition_country(p) for p in published)
        s.check(
            "published per edition/country",
            "<= 1 each",
            dict(per_key),
            ok=all(n <= 1 for n in per_key.values()),
        )
        s.check("standard plans present", "<at least one>", sorted(per_key), ok=bool(per_key))

    async with async_step(
        "[2/2] Portal: at most one plan per standard edition and country offered"
    ) as s:
        # The portal row may not carry ``country``; take it from the SA catalog by id.
        catalog = {str(p.get("_id")): p for p in published}
        offered = Counter(
            _edition_country(catalog.get(str(p.get("_id")), p))
            for p in _items(await portal.list_plans())
            if p.get("edition") in _STANDARD
        )
        s.check(
            "portal plans per edition/country",
            "<= 1 each",
            dict(offered),
            ok=all(n <= 1 for n in offered.values()),
        )
    logger.info("RESULT: one published plan per standard edition and country")
