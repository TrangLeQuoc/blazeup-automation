"""SA remediation: link a provisioned tenant to a stuck WON deal (service: sa-partners-api).

Maps to the test plan: PARTNER_API_DEAL_REGISTRATION_PIPELINE_037. PRD §7.5.

NEGATIVE ONLY, and deliberately so. `POST /v1/sa/deals/:id/link-tenant` exists to rescue a deal
whose tenant never came back from `ms-sa-tenants`, and its success path cannot be reached by
automation:

* Guard 3 calls `tenantExists()` against the real tenants collection, so a fabricated tenantId
  is always a 400 — there is no way to invent an acceptable one.
* Guard 7 allows a tenant to back only ONE won deal, so even a real tenant borrowed from
  staging would be consumed once and would corrupt an existing attribution.

So there is no positive counterpart to pair with (cf. rule 1): every case this route has is a
refusal, and each one is a guard that protects commission attribution. A deal wrongly linked to
the wrong tenant pays the wrong partner.

Every case runs against a deal this TC created itself, and nothing is ever successfully linked.
"""

import pytest
from loguru import logger

from utils.data_factory import make_deal, make_prospect, make_win_intake, unique_email
from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session

# NotEquals(PLATFORM_TENANT_ID) on the DTO — the platform's own tenant must never be linked.
_PLATFORM_TENANT = "blazeup-platform"
_GHOST_TENANT = "qa-auto-no-such-tenant"
_GHOST_DEAL = "000000000000000000000000"
_REASON = "QA-AUTO negative probe for the link-tenant guards; nothing is linked."


def _body(**overrides) -> dict:
    """A payload that is valid in SHAPE, so each case fails on the guard it targets."""
    payload = {
        "tenantId": _GHOST_TENANT,
        "goLiveAt": "2026-09-20T00:00:00.000Z",
        "reason": _REASON,
    }
    payload.update(overrides)
    return payload


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_037(referral_portal, sa_deals_client):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_037: link-tenant guards - every invalid link refused.

    Walks the guards in the order the service applies them, each with a payload that is valid in
    every other respect so the refusal can only come from the guard under test: a deal that is
    not WON, a tenant that does not exist, the platform's own tenant, a `goLiveAt` outside its
    bounds, a `reason` below the minimum length, and a deal id that is not a deal.

    There is no positive case: a successful link needs a real, unclaimed, provisioned tenant,
    which automation cannot create (Guard 3) and must not borrow (Guard 7).

    Precondition: one partner with a REGISTERED deal (for the wrong-state case) and one with a
    WON deal (for the guards past it). All cases run and failures are collected.
    """
    async with async_step("[1/7] Setup: a registered deal and a won deal"):
        portal, partner_id, _uid = referral_portal

        plan_id = await sa_deals_client.pick_billing_plan_id()
        registered = (
            await portal.register_deal(make_deal(None, plan_id, **make_prospect()))
        ).json()
        registered_id = (registered.get("data") or {}).get("_id")
        assert registered_id, "precondition: the partner must be able to register a deal"

        won_payload = make_deal(None, plan_id, **make_prospect())
        won = (await portal.register_deal(won_payload)).json()
        won_id = (won.get("data") or {}).get("_id")
        assert won_id, "precondition: a second deal is needed to drive to WON"
        await sa_deals_client.approve_deal(won_id, plan_id=plan_id)
        # The shared factory, not a hand-written body: this one built
        # "qa-auto-link-<id>.example.com", and the BE refuses any dotted tenantDomain with 400
        # "lowercase letters, numbers and hyphens only" (since 2026-10-08) — so the setup died
        # before the win was even attempted. make_win_intake keeps the deal's OWN bare label and
        # sends the required adminPhoneNumber.
        win_result = await sa_deals_client.win_deal(
            won_id,
            win_intake=make_win_intake(
                plan_id,
                tenant_domain=won_payload["tenantDomain"],
                industry_id=await sa_deals_client.pick_industry_id(),
                companyWebsite="https://qa-auto-link-tenant.example.com",
                adminLastName="LinkTenant",
                # Unique per run: the win provisions a real tenant, and a repeated admin email
                # is refused 409 [EMAIL_CONFLICT] (run_20261020_163527).
                adminEmail=unique_email(),
                companyName="QA-AUTO LinkTenant Co",
                numberOfEmployee=10,
                actualAcvCents=1_000_000,
            ),
        )
        assert win_result.data.get("status") == "won", "precondition: the deal must reach WON"
        closed_at = win_result.data.get("closedAt")
        # The baseline every refused call is measured against. Since 2026-10-20 the win
        # provisions the tenant itself, inside the /win call: run_20261020_160508 created
        # tenant 000371 "QA-AUTO LinkTenant Co" (this TC's companyName) at 16:07:37, before
        # /win returned and before the first link attempt. So a won deal may already carry a
        # wonTenantId here — what matters is that the refused links do not CHANGE it.
        baseline = (await sa_deals_client.get_deal(won_id)).data
        before = (baseline.get("wonTenantId"), baseline.get("provisioningState"))
        logger.info(
            "SETUP: partner={} registered={} won={} closedAt={} wonTenantId={} provisioning={}",
            partner_id,
            registered_id,
            won_id,
            closed_at,
            before[0],
            before[1],
        )

    gaps: list[str] = []

    def _refused(s, label: str, resp) -> bool:
        """4xx = refused; a 2xx would link it, a 5xx is a crash."""
        ok = 400 <= resp.status_code < 500
        s.check(label, "4xx (refused, not 2xx, not 5xx)", resp.status_code, ok=ok)
        return ok

    async with async_step("[2/7] Guard 2: a deal that is not WON cannot be linked", soft=gaps) as s:
        # Only a won deal has a tenant; linking a registered one attributes a never-closed deal.
        resp = await sa_deals_client.link_tenant(registered_id, _body(), expected_status=None)
        _refused(s, "HTTP status (REGISTERED deal)", resp)

    async with async_step("[3/7] Guard 3: a tenant that does not exist is refused", soft=gaps) as s:
        # Accepted would point the deal (and its commission) at a tenant that does not exist.
        resp = await sa_deals_client.link_tenant(won_id, _body(), expected_status=None)
        if _refused(s, f"HTTP status (tenantId={_GHOST_TENANT!r})", resp):
            names_it = "not exist" in resp.text.lower() or _GHOST_TENANT in resp.text
            s.check("message", "says the tenant is unknown", resp.text[:120], ok=names_it)

    async with async_step(
        "[4/7] DTO: the platform tenant and a too-short reason are refused", soft=gaps
    ) as s:
        # @NotEquals(PLATFORM_TENANT_ID): BlazeUp itself must never be a partner's client.
        resp = await sa_deals_client.link_tenant(
            won_id, _body(tenantId=_PLATFORM_TENANT), expected_status=None
        )
        s.check(f"HTTP status (tenantId={_PLATFORM_TENANT!r})", 400, resp.status_code)

        # The DTO requires 10-500 chars so a remediation always carries an auditable why.
        resp = await sa_deals_client.link_tenant(
            won_id, _body(reason="too short"), expected_status=None
        )
        s.check("HTTP status (9-char reason)", 400, resp.status_code)

    async with async_step(
        "[5/7] Guard 6: goLiveAt must sit between closedAt and now", soft=gaps
    ) as s:
        # goLiveAt is the commission-eligibility anchor: out of bounds moves when earning starts.
        for label, value in (
            ("in the future", "2099-01-01T00:00:00.000Z"),
            ("before closedAt", "2020-01-01T00:00:00.000Z"),
            ("not a date", "yesterday"),
        ):
            resp = await sa_deals_client.link_tenant(
                won_id, _body(goLiveAt=value), expected_status=None
            )
            s.check(f"HTTP status (goLiveAt {label})", 400, resp.status_code)

    async with async_step("[6/7] A deal id that is not a deal", soft=gaps) as s:
        for label, deal_id in (("ghost", _GHOST_DEAL), ("malformed", "not-an-id")):
            resp = await sa_deals_client.link_tenant(deal_id, _body(), expected_status=None)
            _refused(s, f"HTTP status ({label} deal id)", resp)

    async with async_step("[7/7] Nothing was linked by any of the refused calls", soft=gaps) as s:
        deal = (await sa_deals_client.get_deal(won_id)).data
        after = (deal.get("wonTenantId"), deal.get("provisioningState"))
        s.check("(wonTenantId, provisioningState)", before, after)

    assert not gaps, "Gaps on POST /v1/sa/deals/:id/link-tenant:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every link-tenant guard refuses correctly and writes nothing")
