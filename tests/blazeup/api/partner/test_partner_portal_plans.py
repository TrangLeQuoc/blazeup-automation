"""Partner portal lookups — plans, plans/:planId and countries (sa-partners-api).

Maps to the test plan: PARTNER_API_PARTNER_PORTAL_009 / _010. PRD §4.4.

The three catalogues the deal-registration wizard reads to populate its pickers. All reads,
no writes, no fixtures beyond a portal session — every key used is taken from a list response
at run time.

None of the three is enumerated in PRD §8.5; §4.4 (the wizard) is Confirmed but does not name
its lookups. Scope confirmed 2026-09-24: they implement an approved feature, so they belong
here rather than needing a feature of their own.
"""

import pytest
from loguru import logger

from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session

# getPublishedPlans filters to exactly these — custom/bespoke editions are excluded.
_EDITIONS = ("starter", "pro", "enterprise")
_PUBLISHED = "published"
_REQUIRED_FIELDS = (
    "_id",
    "planId",
    "displayName",
    "edition",
    "billingCycle",
    "currency",
    "basePrice",
    "status",
)
_SENSITIVE = ("password", "token", "secret", "credential")
_GHOST = "000000000000000000000000"
# ISO 3166-1 lists ~250 entries; staging returned exactly 250 on 2026-09-24. The floor is set
# below that so a legitimate catalogue edit does not fail the TC, but a truncated list does.
_MIN_COUNTRIES = 200
_COUNTRY_FIELDS = ("_id", "name", "alpha2Code", "alpha3Code")


def _data(resp):
    body = resp.json()
    assert isinstance(body, dict), f"expected an object envelope, got {type(body).__name__}"
    assert "data" in body, f"envelope has no `data`: {sorted(body)}"
    return body["data"]


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_009(referral_portal):
    """PARTNER_API_PARTNER_PORTAL_009: partner reads the billing plan catalogue - published only.

    GET /portal/plans and GET /portal/plans/{planId}. Asserts the envelope, that EVERY row is a
    published standard edition (the service filters to starter/pro/enterprise and excludes
    custom/bespoke, so a row outside that set means the filter regressed), the row schema, and
    that the detail route returns the same plan the list advertised.

    Precondition: an ACTIVE partner with a portal session. The catalogue must hold at least one
    plan — automation cannot publish one, so an empty catalogue fails the precondition loudly.
    """
    async with async_step("[1/7] Setup: the fixed Referral partner's portal session"):
        portal, partner_id, _uid = referral_portal
        logger.info("SETUP: partner={}", partner_id)

    async with async_step("[2/7] GET the catalogue → a valid, non-empty list") as s:
        plans = _data(await portal.list_plans())
        s.check("data", "<list>", type(plans).__name__, ok=isinstance(plans, list))
        s.check("plans", ">= 1", len(plans or []), ok=bool(plans))
        # Automation cannot publish a plan: an empty catalogue is an environment precondition.
        assert isinstance(plans, list) and plans, "precondition: the catalogue holds a plan"

    async with async_step("[3/7] Every plan is PUBLISHED and a standard edition") as s:
        # An edition outside the set means the custom/bespoke filter regressed.
        bad: list[str] = []
        for plan in plans:
            problems = []
            if missing := [f for f in _REQUIRED_FIELDS if f not in plan]:
                problems.append(f"missing {missing}")
            if plan.get("status") != _PUBLISHED:
                problems.append(f"status={plan.get('status')!r}")
            if plan.get("edition") not in _EDITIONS:
                problems.append(f"edition={plan.get('edition')!r}")
            if leaked := sorted(k for k in plan if any(w.lower() in k.lower() for w in _SENSITIVE)):
                problems.append(f"sensitive keys {leaked}")
            if problems:
                bad.append(f"{plan.get('planId')}: {', '.join(problems)}")
        s.check(
            f"{len(plans)} plan(s)",
            f"<fields present, status={_PUBLISHED}, edition in {_EDITIONS}, no sensitive key>",
            bad or "<all ok>",
            ok=not bad,
        )

    async with async_step("[4/7] Plan keys are unique — the picker cannot show a duplicate") as s:
        ids = [str(p["_id"]) for p in plans]
        slugs = [p["planId"] for p in plans]
        s.check(
            "_id",
            "<unique>",
            f"{len(ids)} rows / {len(set(ids))} distinct",
            ok=len(set(ids)) == len(ids),
        )
        s.check(
            "planId",
            "<unique>",
            f"{len(slugs)} rows / {len(set(slugs))} distinct",
            ok=len(set(slugs)) == len(slugs),
        )

    async with async_step("[5/7] The detail route returns the plan that was asked for") as s:
        wanted = plans[0]
        # Keyed by the `planId` SLUG — the route is `plans/:planId` and its @ApiParam documents
        # a kebab-case slug. The BE used to query { _id: planId } so only `_id` worked
        # (BUG-API-029); it now resolves the slug and answers 404 for `_id` (2026-10-14).
        got = _data(await portal.get_plan(str(wanted["planId"])))
        s.check("_id", str(wanted["_id"]), str(got.get("_id")))
        s.check_echo(
            wanted,
            got,
            ("planId", "displayName", "edition", "billingCycle", "currency"),
            label="detail fields vs list row",
        )
        s.check("status", _PUBLISHED, got.get("status"))

    async with async_step("[6/7] The country lookup is complete and well-formed") as s:
        countries = _data(await portal.list_countries())
        s.check("data", "<list>", type(countries).__name__, ok=isinstance(countries, list))
        assert isinstance(countries, list), "`data` must be a list"  # measured below
        # ~250 ISO 3166-1 countries; fewer means partners cannot register for missing markets.
        s.check(
            "countries", f">= {_MIN_COUNTRIES}", len(countries), ok=len(countries) >= _MIN_COUNTRIES
        )
        bad = []
        for row in countries:
            if missing := [f for f in _COUNTRY_FIELDS if not row.get(f)]:
                bad.append(f"{row.get('_id')}: blank {missing}")
            elif len(row["alpha2Code"]) != 2 or len(row["alpha3Code"]) != 3:
                bad.append(f"{row['_id']}: codes {row['alpha2Code']!r}/{row['alpha3Code']!r}")
            elif row["_id"] != row["alpha2Code"]:
                # The picker submits _id, so it must equal the alpha-2 code.
                bad.append(f"_id {row['_id']!r} != alpha2Code {row['alpha2Code']!r}")
        s.check(
            "country rows",
            "<fields set, alpha2/alpha3 lengths, _id == alpha2>",
            bad or "<all ok>",
            ok=not bad,
        )
        codes = [r.get("alpha2Code") for r in countries]
        s.check(
            "alpha2Code",
            "<unique>",
            f"{len(codes)} rows / {len(set(codes))} distinct",
            ok=len(set(codes)) == len(codes),
        )

    async with async_step("[7/7] The country `search` narrows without being case-sensitive") as s:
        for term in ("viet", "VIET", "Viet"):
            hits = _data(await portal.list_countries(params={"search": term}))
            names = [r["name"] for r in hits]
            ok = (
                bool(hits)
                and all(term.lower() in n.lower() for n in names)
                and len(hits) < len(countries)
            )
            s.check(
                f"search={term!r}",
                f"1..{len(countries) - 1} rows, all containing the term",
                names,
                ok=ok,
            )

    logger.info("RESULT: wizard lookups verified — plans published-only, countries complete")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_010(referral_portal):
    """PARTNER_API_PARTNER_PORTAL_010: plan catalogue invalid key - correct rejection.

    Negative counterpart of _009. A key that does not exist must be refused with a 4xx that
    names what was not found, and a key that is not an id at all must be refused too — never a
    200 carrying some other plan, never a 5xx.

    The step that matters most is the CONTRACT one: the route is declared `plans/:planId` and
    its OpenAPI `@ApiParam` documents a kebab-case slug, so the row's own `planId` must work.
    It used not to (BUG-API-029, closed: the BE now resolves the slug, verified 2026-10-14);
    the step stays as the regression guard.

    All cases run and failures are collected.
    """
    async with async_step("[1/5] Setup: portal session + one plan to borrow keys from"):
        portal, partner_id, _uid = referral_portal
        plans = _data(await portal.list_plans())
        assert plans, "precondition: the catalogue must hold at least one plan"
        sample = plans[0]
        logger.info(
            "SETUP: partner={} sample _id={} planId={!r}",
            partner_id,
            sample["_id"],
            sample.get("planId"),
        )

    gaps: list[str] = []

    async with async_step(
        "[2/5] The documented `planId` slug must resolve the plan", soft=gaps
    ) as s:
        # The route is `plans/:planId` and its @ApiParam documents a kebab-case slug; a client
        # written from the OpenAPI spec fails if the slug is refused (BUG-API-029, closed).
        slug = sample.get("planId")
        resp = await portal.get_plan(str(slug), expected_status=None)
        s.check(f"HTTP status (GET /portal/plans/{slug})", 200, resp.status_code)

    async with async_step(
        "[3/5] A well-formed key that matches nothing → 404 naming it", soft=gaps
    ) as s:
        resp = await portal.get_plan(_GHOST, expected_status=None)
        s.check(
            "HTTP status (ghost key)",
            "4xx (not 200, not 5xx)",
            resp.status_code,
            ok=resp.status_code != 200 and resp.status_code < 500,
        )
        if resp.status_code != 200 and resp.status_code < 500:
            s.check("message", f"names {_GHOST}", resp.text[:120], ok=_GHOST in resp.text)

    async with async_step(
        "[4/5] A key that is not an id at all → 400, and never a 5xx", soft=gaps
    ) as s:
        # No path-traversal case here: `plans/../plans` is normalised to `plans` before the
        # request is even sent, so it would assert URL resolution rather than this endpoint.
        for bad in ("not-a-plan", "%20", "null"):
            resp = await portal.get_plan(bad, expected_status=None)
            s.check(
                f"HTTP status (key={bad!r})",
                "4xx (not 200, not 5xx)",
                resp.status_code,
                ok=resp.status_code != 200 and resp.status_code < 500,
            )

    async with async_step(
        "[5/5] A country search that matches nothing → 200 empty, not an error", soft=gaps
    ) as s:
        resp = await portal.list_countries(
            params={"search": "QA-AUTO no such country"}, expected_status=None
        )
        s.check("HTTP status (unmatched search)", 200, resp.status_code)
        if resp.status_code == 200:
            rows = _data(resp)
            s.check("rows", 0, [r.get("name") for r in rows[:3]] if rows else 0, ok=not rows)

    assert not gaps, "Gaps on the wizard lookups:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid key refused; unmatched search is empty, not an error")
