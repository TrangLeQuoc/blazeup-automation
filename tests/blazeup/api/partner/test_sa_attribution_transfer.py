"""Partner attribution transfer and client relationships (API, SA side).

    PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_014 — transfer an ACTIVE attribution (a
        client tenant) to another partner: the two-eye rule, a too-short reason and the
        partner it already has are refused and change nothing; a valid transfer moves the
        client, records the history and re-syncs the client relationships.
    PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_015 — list the client relationships of a
        partner / a client tenant; a list with neither filter, or a page over 100, is refused.

_014 attaches a free ACTIVE staging tenant to a throwaway partner (``assign-tenant``), so no
existing attribution is touched; teardown terminates the attribution while its partner is
still ACTIVE, then deletes both partners (the order ``attributed_client`` documents).
"""

import pytest
import pytest_asyncio
from loguru import logger

from api_clients.blazeup.admin.sa_tenants_client import SaTenantsClient
from utils.log_helper import async_step
from utils.test_members import partner_id_of

_GHOST = "000000000000000000000000"
_TYPES = {"reseller_of_record", "implementation", "referral"}
_STATUSES = {"pending", "active", "ended"}


@pytest_asyncio.fixture
async def sa_tenants_client(settings, api_token):
    client = SaTenantsClient(
        str(settings.api_base_url),
        token=api_token,
        max_response_time_ms=settings.default_response_time_ms * 5,
        app_origin=str(settings.base_url),
    )
    yield client
    await client.close()


async def _free_tenant(sa, tenants) -> str | None:
    """An ACTIVE staging tenant with no attribution yet (discovered, never hard-coded)."""
    rows = (await tenants.list_tenants(params={"limit": 50})).json().get("data") or []
    taken = {
        str(a.get("clientTenantId"))
        for a in (await sa.list_attributions(params={"limit": 100})).json().get("data") or []
    }
    return next(
        (
            str(t["id"])
            for t in rows
            if str(t.get("id")) not in taken and t.get("status") == "ACTIVE"
        ),
        None,
    )


async def _attribution(sa, attribution_id: str) -> dict:
    rows = (await sa.list_attributions(params={"limit": 100})).json().get("data") or []
    return next((a for a in rows if a.get("_id") == attribution_id), {})


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_tenant_provisioning_attribution_014(
    sa_partners_client,
    sa_deals_client,
    sa_tenants_client,
    seeded_partner,
    approver_user_id,
    sa_user_id,
):
    """PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_014: transfer a client to another partner."""
    if not (approver_user_id and sa_user_id):
        pytest.skip("BLOCKED: the SA / QA approver ids are unknown — the two-eye check needs both")
    sa = sa_partners_client
    attribution_id = None

    async with async_step("Setup: partners A and B; a free tenant attached to A"):
        a = (await seeded_partner(approve=True)).partner_id
        b = (await seeded_partner(approve=True)).partner_id
        tenant = await _free_tenant(sa, sa_tenants_client)
        if tenant is None:
            pytest.skip("BLOCKED: every ACTIVE staging tenant is already attributed")
        plan_id = await sa_deals_client.pick_billing_plan_id()
        await sa_deals_client.assign_tenant(
            {
                "partnerId": a,
                "tenantId": tenant,
                "dealType": "referral",
                "actualAcvCents": 1_200,
                "prospectName": "QA-AUTO Transfer",
                "prospectCountry": "VN",
                "planId": plan_id,
            }
        )
        rows = (await sa.list_attributions(params={"partnerId": a, "limit": 5})).json().get(
            "data"
        ) or []
        assert rows, f"assign-tenant wrote no attribution for partner {a}"
        attribution_id = rows[0]["_id"]
        logger.info(
            "SETUP: tenant {} attributed to A={} (attribution {}); B={}",
            tenant,
            a,
            attribution_id,
            b,
        )
    try:
        async with async_step("[1/5] approvedBy = the caller itself (two-eye) is refused") as s:
            resp = await sa.transfer_attribution(
                attribution_id,
                target_partner_id=b,
                reason="QA-AUTO two-eye check",
                approved_by=sa_user_id,
            )
            s.check(
                "HTTP status (approvedBy = caller)",
                "4xx",
                resp.status_code,
                ok=400 <= resp.status_code < 500,
            )
            s.check("still partner A", a, (await _attribution(sa, attribution_id)).get("partnerId"))

        async with async_step("[2/5] A reason under 10 characters is refused") as s:
            resp = await sa.transfer_attribution(
                attribution_id,
                target_partner_id=b,
                reason="too short",
                approved_by=approver_user_id,
            )
            s.check("HTTP status (9-char reason)", 400, resp.status_code)
            s.check("still partner A", a, (await _attribution(sa, attribution_id)).get("partnerId"))

        async with async_step("[3/5] Transferring to the partner it already has is refused") as s:
            resp = await sa.transfer_attribution(
                attribution_id,
                target_partner_id=a,
                reason="QA-AUTO same partner",
                approved_by=approver_user_id,
            )
            s.check("HTTP status (same partner)", 400, resp.status_code)

        async with async_step("[4/5] A valid transfer moves the client to B and records it") as s:
            resp = await sa.transfer_attribution(
                attribution_id,
                target_partner_id=b,
                reason="QA-AUTO transfer to partner B",
                approved_by=approver_user_id,
            )
            s.check("HTTP status", "200 | 201", resp.status_code, ok=resp.status_code in (200, 201))
            after = await _attribution(sa, attribution_id)
            s.check("partnerId", b, after.get("partnerId"))
            s.check("status", "active", str(after.get("status")).lower())
            s.check("dealId dropped", None, after.get("dealId"))
            history = [str(h.get("partnerId")) for h in after.get("attributionHistory") or []]
            s.check(
                "history ends with B, after A",
                f"[…, {a}, {b}]",
                history,
                ok=len(history) >= 2 and history[-1] == b and a in history[:-1],
            )

        async with async_step("[5/5] The client relationships follow: A ended, B active") as s:
            rels = (
                await sa.list_client_relationships(params={"clientTenantId": tenant, "limit": 100})
            ).json().get("data") or []
            by_partner = {str(r.get("partnerId")): r for r in rels}
            ra, rb = by_partner.get(a, {}), by_partner.get(b, {})
            s.check("A's relationship", "ended", ra.get("status"))
            s.check("A's end reason", "attribution_transferred", ra.get("endReason"))
            s.check("B's relationship", "active", rb.get("status"))
    finally:
        if attribution_id:
            resp = await sa.terminate_attribution(
                attribution_id,
                reason="QA automation teardown — transfer TC",
                approved_by=approver_user_id,
                expected_status=None,
            )
            logger.info("TEARDOWN: terminate attribution → {}", resp.status_code)

    logger.info("RESULT: attribution {} transferred A → B", attribution_id)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_tenant_provisioning_attribution_015(sa_partners_client):
    """PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_015: list client relationships (SA)."""
    sa = sa_partners_client
    partner = partner_id_of("referral")
    if not partner:
        pytest.skip("BLOCKED: test_members.referral.partner_id is not set in config.yaml")

    gaps: list[str] = []
    async with async_step("Setup: one ACTIVE client of that partner (attribution ledger)"):
        ledger = (
            await sa.list_attributions(
                params={"partnerId": partner, "status": "active", "limit": 5}
            )
        ).json().get("data") or []
        tenant = str(ledger[0]["clientTenantId"]) if ledger else None
        logger.info("SETUP: partner {} active client {}", partner, tenant)

    async with async_step(
        "[1/4] By partner: only that partner's rows, known types / statuses", soft=gaps
    ) as s:
        resp = await sa.list_client_relationships(params={"partnerId": partner, "limit": 100})
        rows = resp.json().get("data") or []
        s.check("rows (the partner has active clients)", ">= 1", len(rows), ok=len(rows) >= 1)
        s.check("all of that partner", True, all(str(r.get("partnerId")) == partner for r in rows))
        s.check(
            "relationshipType known", True, all(r.get("relationshipType") in _TYPES for r in rows)
        )
        s.check("status known", True, all(r.get("status") in _STATUSES for r in rows))

    async with async_step(
        "[2/4] By client tenant: the partner is among its relationships", soft=gaps
    ) as s:
        if tenant is None:
            s.check("an active client of the partner", "<found>", "<none>", ok=False)
        else:
            resp = await sa.list_client_relationships(
                params={"clientTenantId": tenant, "limit": 100}
            )
            partners = {str(r.get("partnerId")) for r in resp.json().get("data") or []}
            s.check(
                f"partner listed for client {tenant}",
                partner,
                sorted(partners),
                ok=partner in partners,
            )

    async with async_step("[3/4] Neither filter → 400 relationship_filter_required") as s:
        resp = await sa.list_client_relationships(params={"limit": 10}, expected_status=None)
        s.check("HTTP status", 400, resp.status_code)
        s.check("error", "relationship_filter_required", resp.json().get("error"))

    async with async_step(
        "[4/4] Invalid paging / ids are refused; a ghost partner lists nothing"
    ) as s:
        resp = await sa.list_client_relationships(
            params={"partnerId": partner, "limit": 101}, expected_status=None
        )
        s.check("HTTP status (limit 101)", 400, resp.status_code)
        resp = await sa.list_client_relationships(
            params={"partnerId": "not-an-id"}, expected_status=None
        )
        s.check("HTTP status (malformed partnerId)", 400, resp.status_code)
        resp = await sa.list_client_relationships(params={"partnerId": _GHOST})
        s.check("ghost partner rows", 0, len(resp.json().get("data") or []))

    assert not gaps, "Client relationship gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: client relationships listed and filtered for partner {}", partner)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_tenant_provisioning_attribution_008(
    sa_deals_client, sa_partners_client, sa_tenants_client
):
    """PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_008: a provisioned tenant carries its partner, permanently.

    Read-only, on the newest WON referral deal of the fixed Referral partner whose tenant is
    provisioned (provisioningState resolved). The tenant record names the partner, the
    attribution ledger holds the client with the deal that won it, and the three — deal, tenant,
    attribution — agree on the partner. BLOCKED when that partner has no such deal.
    """
    partner_id = partner_id_of("referral")
    if not partner_id:
        pytest.skip("BLOCKED: test_members.referral.partner_id is not set in config.yaml")

    async with async_step(
        "Setup: the Referral partner's newest won deal with a provisioned tenant"
    ):
        won = (
            await sa_deals_client.list_deals(
                params={"status": "won", "partnerId": partner_id, "limit": 100}
            )
        ).json().get("data") or []
        deals = sorted(
            (d for d in won if d.get("provisioningState") == "resolved" and d.get("wonTenantId")),
            key=lambda d: str(d.get("closedAt")),
            reverse=True,
        )
        if not deals:
            pytest.skip(f"BLOCKED: partner {partner_id} has no won deal with a provisioned tenant")
        deal = deals[0]
        tenant_id = str(deal["wonTenantId"])
        partner = (await sa_partners_client.get_partner(partner_id)).data
        logger.info(
            "SETUP: deal {} → tenant {} (partner {})", deal["_id"], tenant_id, partner.get("code")
        )

    async with async_step("[1/3] The tenant record names the partner (id, name, code)") as s:
        rows = (
            await sa_tenants_client.list_tenants(params={"search": tenant_id, "limit": 5})
        ).json().get("data") or []
        tenant = next((t for t in rows if str(t.get("id")) == tenant_id), {})
        assert tenant, f"tenant {tenant_id} is not in the tenant list"  # read below
        block = tenant.get("partner") or {}
        s.check("tenant.partner._id", partner_id, str(block.get("_id")))
        s.check("tenant.partner.name", partner.get("name"), block.get("name"))
        s.check("tenant.partner.code", partner.get("code"), block.get("code"))

    async with async_step(
        "[2/3] The attribution ledger holds the client with the deal that won it"
    ) as s:
        rows = (
            await sa_partners_client.list_attributions(
                params={"clientTenantId": tenant_id, "limit": 50}
            )
        ).json().get("data") or []
        mine = [a for a in rows if str(a.get("clientTenantId")) == tenant_id]
        s.check("attribution rows for the tenant", ">= 1", len(mine), ok=bool(mine))
        attribution = next((a for a in mine if str(a.get("dealId")) == deal["_id"]), {})
        s.check("row of the winning deal", deal["_id"], str(attribution.get("dealId")) or "<none>")
        for field in ("source", "billingModel", "attachedAt", "goLiveAt", "status"):
            s.check(field, "<set>", attribution.get(field), ok=bool(attribution.get(field)))
        s.check(
            "attributionHistory",
            "<list>",
            type(attribution.get("attributionHistory")).__name__,
            ok=isinstance(attribution.get("attributionHistory"), list),
        )

    async with async_step("[3/3] Deal, tenant and attribution agree on the partner") as s:
        s.check("deal.partnerId", partner_id, str(deal.get("partnerId")))
        s.check("attribution.partnerId", partner_id, str(attribution.get("partnerId")))
        s.check("attribution.goLiveAt", deal.get("goLiveAt"), attribution.get("goLiveAt"))

    logger.info(
        "RESULT: tenant {} carries partner {} on its record and attribution",
        tenant_id,
        partner.get("code"),
    )
