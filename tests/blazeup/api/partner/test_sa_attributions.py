"""SA tenant<->partner attribution ledger — GET /v1/sa/partner-attributions (sa-partners-api).

Maps to the test plan: PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_002 (PRD §7.1 provision
leg) / _012 / _013 (PRD §7.5 ledger).

The SA-wide counterpart of the partner portal's "My Clients". Same underlying collection, two
deliberately different scopes: the portal's `findByIdScoped(id, partnerId)` refuses a row that
is not the caller's, while this controller calls `findByIdScoped(id)` with no scope at all, so
an SA operator reads every partner's row. Proving that contrast is the point of _012 — it is
the same property CLIENT_HEALTH_MSP_010 proves from the other side.

A row is written only once a won deal's tenant is provisioned. The ledger TCs (_012/_013)
therefore READ rows that already exist and never create one; every id is discovered at run time
and nothing is written. The ONE exception is _002, which drives register→approve→win itself and
asserts the provisioning that *would* write such a row actually completes (it currently fails —
BUG-API-033 — and is the regression guard for when BE's provisioning worker runs on staging).
"""

import asyncio
import uuid

import pytest
from loguru import logger

from pytest_support.seeding import seed_partner
from utils.data_factory import make_deal
from utils.log_helper import async_step

# Provisioning is async with no published SLA (BE: "indeterminate"); 117 deals sit 'overdue' on
# staging, so a generous bound still fails fast enough for CI while giving a healthy BE time to
# resolve. Revisit once BE confirms the expected provisioning completion time.
_PROVISION_POLL_TIMEOUT_S = 90
_PROVISION_POLL_INTERVAL_S = 10

# From partner-tenant-attribution.schema.ts — the spec's own enums, not guesses.
_STATUSES = ("active", "terminated")
_LIFECYCLE = ("active", "suspended", "churned")
# QueryAttributionsDto: partnerId (mongo id), status, clientLifecycleState, clientTenantId.
_REQUIRED_FIELDS = (
    "_id",
    "partnerId",
    "partnerName",
    "clientTenantId",
    "status",
    "clientLifecycleState",
    "source",
    "arrCents",
    "currency",
    "attachedAt",
)
_SENSITIVE = ("password", "token", "secret", "credential")
_GHOST = "000000000000000000000000"


def _plus_address(email: str, tag: str) -> str:
    """you@co.com -> you+<tag>@co.com: a unique admin per tenant, same real inbox."""
    local, _, domain = email.partition("@")
    return f"{local.split('+', 1)[0]}+{tag}@{domain}"


def _keep(_cleanup) -> None:
    """Deliberately DROP the cleanup: a won deal is handed to another team's provisioning
    service, which works asynchronously; deleting the partner mid-flight cuts that flow and
    leaves nothing for the PO to check. The ids are logged instead (see _002)."""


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
async def test_partner_api_tenant_provisioning_attribution_012(sa_partners_client):
    """PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_012: SA reads the attribution ledger - all partners, filters narrow.

    GET /v1/sa/partner-attributions and GET /v1/sa/partner-attributions/{id}. Asserts the
    envelope, the row schema, that the `partnerId` filter actually NARROWS (a filter accepted
    and then ignored is the failure mode this is written against — BUG-API-023 is exactly that
    on a sibling endpoint), and that the detail route returns the row that was asked for.

    The load-bearing assertion is the scope contrast: this SA route must return rows belonging
    to MORE THAN ONE partner, because the partner-portal twin returns only the caller's own.
    Together with CLIENT_HEALTH_MSP_010 that pins both halves of the boundary.

    Read-only: no setup, no teardown, nothing written. Precondition: the ledger holds at least
    one row — automation cannot create one, so an empty ledger fails the precondition loudly
    rather than passing on an empty set.
    """
    async with async_step("[1/6] GET the ledger → a valid, non-empty page") as s:
        body = _envelope(await sa_partners_client.list_attributions(params={"limit": 50}))
        rows = body["data"]
        s.check("total", "> 0 (TC reads rows it cannot create)", body["total"], ok=bool(rows))
        s.check("message", "<present>", body.get("message"), ok=bool(body.get("message")))
        # An empty ledger is not an endpoint defect: re-run once any partner has a provisioned
        # client (see G1/G2 in ENDPOINT_BUILD_LIST.md). Later steps index rows[0].
        assert rows, "precondition: the attribution ledger holds at least one row"

    async with async_step("[2/6] Every row is well-formed, typed, and leaks nothing") as s:
        bad: list[str] = []
        for row in rows:
            problems = []
            if missing := [f for f in _REQUIRED_FIELDS if f not in row]:
                problems.append(f"missing {missing}")
            if row.get("status") not in _STATUSES:
                problems.append(f"status={row.get('status')!r}")
            if row.get("clientLifecycleState") not in _LIFECYCLE:
                problems.append(f"clientLifecycleState={row.get('clientLifecycleState')!r}")
            if not isinstance(row.get("arrCents"), int):
                problems.append(f"arrCents={row.get('arrCents')!r}")
            if leaked := sorted(k for k in row if any(w.lower() in k.lower() for w in _SENSITIVE)):
                problems.append(f"sensitive keys {leaked}")
            if problems:
                bad.append(f"{row.get('_id')}: {', '.join(problems)}")
        s.check(
            f"{len(rows)} row(s)",
            "<required fields, enums valid, arrCents int, no sensitive key>",
            bad or "<all ok>",
            ok=not bad,
        )

    async with async_step("[3/6] The SA view spans MORE THAN ONE partner") as s:
        # One owner means either portal scoping leaked into the SA route, or staging happens to
        # hold one partner's rows only — check `total` before reading it as a defect.
        owners = {str(r["partnerId"]) for r in rows}
        s.check("distinct partners on page", "> 1", len(owners), ok=len(owners) > 1)

    async with async_step("[4/6] The `partnerId` filter narrows to exactly that partner") as s:
        target = str(rows[0]["partnerId"])
        filtered = _envelope(
            await sa_partners_client.list_attributions(params={"partnerId": target, "limit": 50})
        )
        s.check(
            f"rows (partnerId={target})", ">= 1", len(filtered["data"]), ok=bool(filtered["data"])
        )
        foreign = [
            r.get("partnerId") for r in filtered["data"] if str(r.get("partnerId")) != target
        ]
        s.check("partnerId of every row", target, foreign or target, ok=not foreign)
        s.check(
            "total (filtered)",
            f"< unfiltered total ({body['total']})",
            filtered["total"],
            ok=filtered["total"] < body["total"] or len(owners) == 1,
        )

    async with async_step("[5/6] The `status` filter returns only matching rows") as s:
        status = rows[0]["status"]
        by_status = _envelope(
            await sa_partners_client.list_attributions(params={"status": status, "limit": 50})
        )
        wrong = sorted({r.get("status") for r in by_status["data"] if r.get("status") != status})
        s.check(f"status of {len(by_status['data'])} row(s)", status, wrong or status, ok=not wrong)

    async with async_step("[6/6] The detail route returns the row that was asked for") as s:
        wanted = rows[0]
        detail = (await sa_partners_client.get_attribution(str(wanted["_id"]))).json()
        got = detail.get("data") or {}
        # A different _id means the path parameter is ignored (BUG-API-022 on a sibling route).
        s.check("_id", str(wanted["_id"]), str(got.get("_id")))
        s.check("partnerId", str(wanted["partnerId"]), str(got.get("partnerId")))

    logger.info("RESULT: SA attribution ledger verified — SA-wide, filters narrow, detail exact")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_tenant_provisioning_attribution_013(sa_partners_client):
    """PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_013: SA attribution ledger invalid input - correct rejection.

    Negative counterpart of _012. Values outside an enum and a malformed id must be refused
    with a 400 that names the problem; a well-formed id that simply matches nothing is NOT an
    error and must answer 200 with an empty page; nonsensical pagination must be refused rather
    than silently ignored.

    Read-only — no setup, no teardown. All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step(
        "[1/4] Values outside an enum → 400 naming the allowed values", soft=gaps
    ) as s:
        for param, allowed in (("status", _STATUSES), ("clientLifecycleState", _LIFECYCLE)):
            resp = await sa_partners_client.list_attributions(
                params={param: "bogus"}, expected_status=None
            )
            missing = [v for v in allowed if v not in resp.text]
            s.check(
                f"{param}=bogus",
                "400 listing every allowed value",
                resp.status_code if not missing else f"{resp.status_code}, not listing {missing}",
                ok=resp.status_code == 400 and not missing,
            )

    async with async_step(
        "[2/4] A malformed id → 400, on the filter and on the path", soft=gaps
    ) as s:
        resp = await sa_partners_client.list_attributions(
            params={"partnerId": "not-an-id"}, expected_status=None
        )
        s.check("HTTP status (partnerId=not-an-id)", 400, resp.status_code)

        detail = await sa_partners_client.get_attribution("not-an-id", expected_status=None)
        s.check("HTTP status (GET /not-an-id)", 400, detail.status_code)

    async with async_step("[3/4] A well-formed id that matches nothing", soft=gaps) as s:
        resp = await sa_partners_client.list_attributions(
            params={"partnerId": _GHOST}, expected_status=None
        )
        s.check("HTTP status (ghost partnerId)", 200, resp.status_code)
        if resp.status_code == 200:
            s.check("total (ghost partnerId)", 0, _envelope(resp)["total"])

        detail = await sa_partners_client.get_attribution(_GHOST, expected_status=None)
        s.check(
            "HTTP status (GET ghost id)",
            "4xx (not 200, not 5xx)",
            detail.status_code,
            ok=detail.status_code != 200 and detail.status_code < 500,
        )

    async with async_step(
        "[4/4] Nonsensical pagination must not dump the whole ledger", soft=gaps
    ) as s:
        # limit=-1 IS refused here, so the guard exists and misses these values. Same root
        # cause as BUG-API-025 (/v1/sa/deals), -026 (/portal/modules), -027 (/portal/clients)
        # — BUG-API-028, one shared fix, confirm with BE.
        for params in ({"limit": -1}, {"limit": 0}, {"page": "abc"}):
            r = await sa_partners_client.list_attributions(params=params, expected_status=None)
            actual = (
                f"200 with {len((r.json() or {}).get('data') or [])} row(s)"
                if r.status_code == 200
                else r.status_code
            )
            s.check(
                f"{params}",
                "4xx (refused, not 200, not 5xx)",
                actual,
                ok=400 <= r.status_code < 500,
            )

    assert not gaps, "Gaps on GET /v1/sa/partner-attributions:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid filter and id refused, empty distinguished from an error")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_tenant_provisioning_attribution_002(
    sa_deals_client, sa_partners_client, sa_approver_client, settings
):
    """PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_002: win an approved deal -> tenant provisioning completes.

    Provision leg of the close->provision->commission chain (PRD v1.8 §7.1). Scope
    is ONLY the provisioning outcome: a WON deal's tenant actually provisions —
    ``wonTenantId`` + ``goLiveAt`` get stamped and ``provisioningState`` reaches
    ``resolved`` within a bounded time. ``goLiveAt`` anchors the commission
    eligibility window, so this is the gate everything downstream depends on.

    NOT covered here: the commission leg (accrues later from
    ``payment.gateway.payment.succeeded``; stays blocked on _005/_006 behind
    ``COMMISSION_ACCRUAL_ENABLED`` + a payment event) and the win-endpoint
    negatives/idempotency (those belong to the deal-pipeline win TC, not to this
    outcome check).

    Currently FAILS by design — it reproduces BUG-API-033 (staging: 0 of the WON
    deals ever reach ``resolved``; ``wonTenantId``/``goLiveAt`` never stamped). It
    turns green the moment BE's provisioning worker runs on staging, so it is the
    regression guard for §7.1.

    Real data, nothing deleted (agreed with BE 2026-10-02): provisioning mails the new
    tenant's admin login / confirmation, so the admin is a REAL mailbox from .env
    (PROVISION_ADMIN_*), plus-addressed per run; and the partner/deal/tenant are KEPT
    whatever the outcome — the hand-off to the provisioning service is asynchronous, and
    deleting mid-flight both breaks it and removes what the PO needs to check.
    """
    if not settings.provision_admin_email:
        # A plain SKIP, NOT "BLOCKED:" — the runner maps "blocked:" to an env outage and
        # exits 3, which would turn every CI run red just because this opt-in TC is off.
        pytest.skip(
            "NOT CONFIGURED (opt-in): set PROVISION_ADMIN_EMAIL in config/blazeup/.env (or the "
            "GitHub secret) to run it — provisioning mails the tenant's admin credentials, so "
            "it needs a real mailbox, not a throwaway"
        )

    async with async_step(
        "Setup: partner + plan + register + approve a referral deal (status 'approved')"
    ):
        # approve=True: registering a deal now requires an ACTIVE partner (the BE refuses a
        # pending one with 403 "Partner account is not active"). Approved by the SECOND SA
        # actor, since the approval chain forbids the creator from approving its own record.
        partner = await seed_partner(  # NOT deleted — see docstring
            sa_partners_client, _keep, approve=True, approver_client=sa_approver_client
        )
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        # ONE per-run identity, used for BOTH the registration and the win so the two never
        # disagree (BE falls back `dto.tenantDomain ?? deal.tenantDomain` at win). Everything
        # a uniqueness check could look at carries the run suffix — partner, deal, domain,
        # company name, admin email — so repeated runs never collide; only the real person's
        # name/phone/country repeat, which no BE index keys on.
        suffix = uuid.uuid4().hex[:8]
        country = settings.provision_admin_country  # ISO alpha-2, e.g. 'VN'
        admin_email = _plus_address(settings.provision_admin_email, f"prov-{suffix}")
        admin_phone = {
            # countryCode is ISO alpha-2 (same `country`), NOT a dial code; the number stays
            # in national format. The fallback is BE's own DTO example (a VN number).
            "number": settings.provision_admin_phone or "0987654321",
            "countryCode": country,
        }
        # A bare subdomain LABEL (letters, digits, hyphens — no dots), the same rule the
        # register wizard's Domain field enforces; a dotted value is not a valid tenant slug.
        tenant_domain = f"qa-auto-prov-{suffix}"
        deal = await sa_deals_client.register_deal(
            make_deal(
                pid,
                plan_id,
                dealType="referral",
                tenantDomain=tenant_domain,
                prospectEmail=admin_email,
                prospectPhone=admin_phone,
                prospectCountry=country,
            )
        )
        deal_id = deal.deal_id
        approved = await sa_deals_client.approve_deal(deal_id, plan_id=plan_id)
        assert approved.data.get("status") == "approved", "precondition: deal must be approved"
        logger.info(
            "SETUP: deal {} approved (plan locked, tenantDomain={})", deal_id, tenant_domain
        )

    async with async_step(
        "[1/4] Mark the approved deal as won (win intake incl. required adminPhoneNumber) -> status 'won'"
    ) as s:
        industry_id = await sa_deals_client.pick_industry_id()
        win_intake = {
            # Per-run and never a real company: PRD §4/§5.2 treat a domain that is already a
            # BlazeUp tenant (or another party's deal) as a conflict, so a fixed website — worse,
            # blazeup.ai itself — risks every run colliding. `.example.com` is reserved (RFC 2606).
            "companyWebsite": f"https://{tenant_domain}.example.com",
            # An id from the SA industry catalog, not a label: the DTO says "Industry id
            # from sa catalog". "Technology" is not in the catalog and the BE answers a
            # misleading 422 [PARTNER_NOT_ACTIVE] for it (2026-10-19).
            "industry": industry_id,
            "adminFirstName": settings.provision_admin_first_name or "QA",
            "adminLastName": settings.provision_admin_last_name or "Automation",
            "adminEmail": admin_email,
            "companyName": f"QA-AUTO Provision Co {suffix}",
            "tenantDomain": tenant_domain,
            "planId": plan_id,
            # Lowercase is the value WinDealDto itself documents/accepts (monthly|annual).
            # The BE then rejects it downstream because the provisioning intake enum is
            # UPPERCASE (MONTHLY|ANNUAL) — and sending "ANNUAL" is refused by WinDealDto
            # first, so NO value satisfies both. Keep the DTO-valid value so the failure
            # lands on the BE's own case mismatch. Verified 2026-10-06 (see the win bug).
            "billingCycle": "annual",
            "numberOfEmployee": 42,
            "region": "asia-southeast1",
            "country": country,
            "actualAcvCents": 7_500_000,
            # Required: the UI's "reuse prospect phone" fallback does not fire, so send it.
            "adminPhoneNumber": admin_phone,
            "notes": "QA-AUTO provision-leg",
        }
        logger.info(
            "KEPT for provisioning follow-up (not deleted): partner={} deal={} tenantDomain={} "
            "adminEmail={}",
            pid,
            deal_id,
            tenant_domain,
            admin_email,
        )
        won = await sa_deals_client.win_deal(deal_id, win_intake=win_intake)
        s.check("status", "won", won.data.get("status"))
        s.check("provisioningState", "<recorded>", won.data.get("provisioningState"), ok=True)

    async with async_step(
        f"[2/4] Poll <={_PROVISION_POLL_TIMEOUT_S}s until provisioning completes "
        "(wonTenantId + goLiveAt stamped)"
    ):
        deadline = asyncio.get_event_loop().time() + _PROVISION_POLL_TIMEOUT_S
        d = won.data
        while True:
            d = (await sa_deals_client.get_deal(deal_id)).data
            if d.get("wonTenantId") and d.get("goLiveAt"):
                break
            if asyncio.get_event_loop().time() >= deadline:
                break
            await asyncio.sleep(_PROVISION_POLL_INTERVAL_S)
        logger.info(
            "POLL end: provisioningState={} wonTenantId={} goLiveAt={}",
            d.get("provisioningState"),
            d.get("wonTenantId"),
            d.get("goLiveAt"),
        )

    async with async_step(
        "[3/4] The WON deal has wonTenantId + goLiveAt stamped (attribution + commission-window anchor)"
    ) as s:
        # Unstamped = tenant never provisioned / commission window cannot start (BUG-API-033).
        for f in ("wonTenantId", "goLiveAt"):
            s.check(
                f"{f} (after {_PROVISION_POLL_TIMEOUT_S}s)",
                "<stamped>",
                d.get(f),
                ok=bool(d.get(f)),
            )

    async with async_step(
        "[4/4] provisioningState reached 'resolved' (deal no longer awaiting/overdue)"
    ) as s:
        s.check("provisioningState", "resolved", d.get("provisioningState"))
        logger.info(
            "RESULT: provision leg complete — tenant provisioned, commission window can begin"
        )
