"""SA Deals API — deal registration & pipeline (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_DEAL_REGISTRATION_PIPELINE_*.

Registering a deal needs a partner (sa_partners_client) and a published billing
plan (picked via sa_deals_client.pick_billing_plan_id). The deal API has no
delete endpoint, so cleanup removes the parent partner; the QA-AUTO prospect name
keeps the deal identifiable on staging.
"""

import asyncio

import pytest
from loguru import logger

from utils.data_factory import (
    make_custom_plan_deal,
    make_deal,
    make_partner,
    make_prospect,
    make_win_intake,
)
from utils.log_helper import async_step

# A syntactically valid Mongo ObjectId that does not exist — for "not found" tests.
_GHOST_ID = "000000000000000000000000"


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_001(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_001: register a partner deal - deal is created (registered).

    Happy-path deal registration on ``POST /sa-partners-api/v1/sa/deals``: a valid
    payload (partnerId + planId + dealType + prospect + ACV + close date) returns
    HTTP 201, persists the deal with a server-assigned id, starts it in
    ``status = "registered"`` with a protection window (``protectionExpiresAt``),
    and echoes the submitted fields. The registration is confirmed to persist via
    a follow-up GET.
    """
    async with async_step("Setup: create a partner + pick a published billing plan"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        # The deal is denominated in the PLAN's currency. Since 2026-10-20 the payload must
        # not carry `currency` at all when a catalog plan is used (400 "An existing plan
        # already sets the billing cycle and currency"), so it is read here only to assert
        # that the BE took it from the plan — the fix for BUG-API-051.
        plan_currency = await sa_deals_client.get_plan_currency(plan_id)
        payload = make_deal(pid, plan_id, dealType="referral")
        logger.info(
            "SETUP: partner {} + plan '{}' ({}); prospect='{}'",
            partner.data.get("code"),
            plan_id,
            plan_currency,
            payload["prospectName"],
        )

    async with async_step("[1/5] Call API: POST /v1/sa/deals (register the deal)"):
        resp = await sa_deals_client.register_deal(payload)
        deal_id = resp.deal_id

    async with async_step("[2/5] Verify the deal is accepted + persisted") as s:
        s.check("body statusCode", 200, resp.status_code)
        s.check("_id", "<assigned by server>", deal_id, ok=bool(deal_id))
        s.check("message", "<confirms registration>", resp.message, ok=bool(resp.message))

    async with async_step("[3/5] Verify EVERY submitted field is stored (no silent mutation)") as s:
        # Echo-check the sent fields as ONE criterion naming whatever diverged — ten
        # separate checks would push the expect/actual lines past readability.
        echoed = (
            "partnerId",
            "dealType",
            "prospectName",
            "prospectEmail",
            "prospectPhone",
            "prospectCountry",
            "estimatedAcvCents",
            "planId",
            "notes",
        )
        s.check_echo(payload, resp.data, echoed)
        # expectedCloseDate is normalized to an ISO datetime — only the date part survives.
        close_date = str(resp.data.get("expectedCloseDate", ""))
        s.check(
            "expectedCloseDate",
            f"starts with {payload['expectedCloseDate']}",
            close_date,
            ok=close_date.startswith(payload["expectedCloseDate"]),
        )
        # Not sent, so not echoed: the catalog plan decides it (BUG-API-051).
        s.check("currency (decided by the plan)", plan_currency, resp.data.get("currency"))

    async with async_step(
        "[4/5] Verify lifecycle: status 'registered' + protection window opened"
    ) as s:
        s.check("status", "registered", resp.data.get("status"))
        s.check(
            "protectionExpiresAt",
            "<set>",
            resp.data.get("protectionExpiresAt"),
            ok=bool(resp.data.get("protectionExpiresAt")),
        )
        s.check("conflictStatus", "none", resp.data.get("conflictStatus"))

    async with async_step("[5/5] Verify the deal is retrievable via GET /v1/sa/deals/{id}") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        s.check("_id", deal_id, fetched.deal_id)
        s.check("status", "registered", fetched.data.get("status"))

    logger.info("RESULT: deal {} registered for partner {}", deal_id, partner.data.get("code"))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_002(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_002: register reseller deal - billing model 'reseller' is stored.

    Registers a deal with ``dealType="reseller"`` and verifies the reseller billing
    model is persisted (stored ``dealType == "reseller"``) plus the standard
    register contract (field echo + lifecycle), mirroring _001.

    Verified: a reseller deal stores no dedicated billing-model field beyond
    ``dealType`` — the deal record shape matches a referral deal, so
    ``dealType == "reseller"`` IS the stored billing model.
    """
    async with async_step("Setup: create a partner + pick a published billing plan"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        payload = make_deal(pid, plan_id, dealType="reseller")
        logger.info("SETUP: reseller deal payload ready (partner {})", partner.data.get("code"))

    async with async_step("[1/3] Register the reseller deal") as s:
        resp = await sa_deals_client.register_deal(payload)
        deal_id = resp.deal_id
        s.check("body statusCode", 200, resp.status_code)
        s.check("_id", "<assigned by server>", deal_id, ok=bool(deal_id))
        assert deal_id, (
            "registered deal must have a server-assigned id (_id)"
        )  # steps below need it

    async with async_step("[2/3] Verify billing model 'reseller' is stored + fields echoed") as s:
        s.check("dealType", "reseller", resp.data.get("dealType"))
        s.check_echo(
            payload,
            resp.data,
            (
                "partnerId",
                "prospectName",
                "prospectEmail",
                "prospectPhone",
                "prospectCountry",
                "estimatedAcvCents",
                "planId",
                "notes",
            ),
        )
        close_date = str(resp.data.get("expectedCloseDate", ""))
        s.check(
            "expectedCloseDate",
            f"starts with {payload['expectedCloseDate']}",
            close_date,
            ok=close_date.startswith(payload["expectedCloseDate"]),
        )

    async with async_step("[3/3] Verify lifecycle + retrievable (GET by id)") as s:
        s.check("status", "registered", resp.data.get("status"))
        s.check(
            "protectionExpiresAt",
            "<set>",
            resp.data.get("protectionExpiresAt"),
            ok=bool(resp.data.get("protectionExpiresAt")),
        )
        fetched = await sa_deals_client.get_deal(deal_id)
        s.check("dealType after GET", "reseller", fetched.data.get("dealType"))

    logger.info(
        "RESULT: reseller deal {} registered for partner {}", deal_id, partner.data.get("code")
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_003(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_003: register co-sell deal - co-sell metadata is stored.

    Registers a deal with ``dealType="co_sell"`` and verifies the co-sell model is
    persisted (stored ``dealType == "co_sell"``) plus the standard register
    contract (field echo + lifecycle), mirroring _001/_002.

    Verified: at registration a co_sell deal stores no extra co-sell field beyond
    ``dealType`` — the record shape matches a referral deal, so ``dealType ==
    "co_sell"`` IS the stored co-sell metadata. The co-sell *split* (e.g. 70/30) is
    computed downstream and is covered by _011 (Calculate — currently a blocked
    job), out of scope here.
    """
    async with async_step("Setup: create a partner + pick a published billing plan"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        payload = make_deal(pid, plan_id, dealType="co_sell")
        logger.info("SETUP: co-sell deal payload ready (partner {})", partner.data.get("code"))

    async with async_step("[1/3] Register the co-sell deal") as s:
        resp = await sa_deals_client.register_deal(payload)
        deal_id = resp.deal_id
        s.check("body statusCode", 200, resp.status_code)
        s.check("_id", "<assigned by server>", deal_id, ok=bool(deal_id))
        assert deal_id, (
            "registered deal must have a server-assigned id (_id)"
        )  # steps below need it

    async with async_step(
        "[2/3] Verify co-sell metadata (dealType='co_sell') stored + fields echoed"
    ) as s:
        s.check("dealType", "co_sell", resp.data.get("dealType"))
        s.check_echo(
            payload,
            resp.data,
            (
                "partnerId",
                "prospectName",
                "prospectEmail",
                "prospectPhone",
                "prospectCountry",
                "estimatedAcvCents",
                "planId",
                "notes",
            ),
        )
        close_date = str(resp.data.get("expectedCloseDate", ""))
        s.check(
            "expectedCloseDate",
            f"starts with {payload['expectedCloseDate']}",
            close_date,
            ok=close_date.startswith(payload["expectedCloseDate"]),
        )

    async with async_step("[3/3] Verify lifecycle + retrievable (GET by id)") as s:
        s.check("status", "registered", resp.data.get("status"))
        s.check(
            "protectionExpiresAt",
            "<set>",
            resp.data.get("protectionExpiresAt"),
            ok=bool(resp.data.get("protectionExpiresAt")),
        )
        fetched = await sa_deals_client.get_deal(deal_id)
        s.check("dealType after GET", "co_sell", fetched.data.get("dealType"))

    logger.info(
        "RESULT: co-sell deal {} registered for partner {}", deal_id, partner.data.get("code")
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_004(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_004: register deal for an existing prospect - conflict raised.

    Deal protection: when a SECOND partner registers a deal for a prospect that a
    FIRST partner already registered (same prospect identity — name + email), the
    second deal is still accepted (201) but flagged for the deal-conflict queue:
    ``conflictStatus`` becomes "flagged" and ``conflictingDealIds`` includes the
    first deal. (Same partner re-registering the same prospect is a hard 400
    duplicate instead — a separate behavior, not this TC.)
    """
    async with async_step("Setup: two partners + a shared prospect identity"):
        p1 = await seeded_partner(approve=True)
        p2 = await seeded_partner(approve=True)
        assert p1.partner_id and p2.partner_id, "precondition: both partners must be created"
        plan_id = await sa_deals_client.pick_billing_plan_id()
        prospect = make_prospect()  # unique identity, shared by both partners
        logger.info(
            "SETUP: partners {} / {} + shared prospect '{}'",
            p1.data.get("code"),
            p2.data.get("code"),
            prospect["prospectName"],
        )

    async with async_step("[1/3] Partner 1 registers the deal first (no conflict)") as s:
        deal_a = await sa_deals_client.register_deal(make_deal(p1.partner_id, plan_id, **prospect))
        s.check("conflictStatus", "none", deal_a.data.get("conflictStatus"))

    async with async_step("[2/3] Partner 2 registers the SAME prospect → conflict flagged") as s:
        deal_b = await sa_deals_client.register_deal(make_deal(p2.partner_id, plan_id, **prospect))
        conflicting_ids = deal_b.data.get("conflictingDealIds") or []
        s.check("_id", "<created, flagged not rejected>", deal_b.deal_id, ok=bool(deal_b.deal_id))
        s.check("conflictStatus", "flagged", deal_b.data.get("conflictStatus"))
        s.check(
            "conflictingDealIds",
            f"contains deal A {deal_a.deal_id}",
            conflicting_ids,
            ok=deal_a.deal_id in conflicting_ids,
        )
        assert deal_b.deal_id, "second deal must exist for the GET below"

    async with async_step("[3/3] Verify the conflict persisted via GET /v1/sa/deals/{id}") as s:
        fetched = await sa_deals_client.get_deal(deal_b.deal_id)
        s.check("conflictStatus after GET", "flagged", fetched.data.get("conflictStatus"))

    logger.info("RESULT: cross-partner same-prospect deal flagged as conflict")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_022(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_022: duplicate deal by the SAME partner - rejected, no second deal.

    Idempotency / duplicate counterpart of _001 (register). When the SAME partner
    registers the SAME prospect (name + email) a second time, the API does NOT
    create a second deal — it rejects with HTTP 400 ("...already exists..."), a hard
    duplicate. This is distinct from _004 (a DIFFERENT partner registering the same
    prospect → 201 + conflictStatus 'flagged'). Verified 2026-06-22: 400, no deal id
    returned, no conflict path.
    """
    async with async_step("Setup: one partner + a published plan + a unique prospect identity"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        prospect = make_prospect()  # unique identity, reused for both register calls
        logger.info(
            "SETUP: partner {} + prospect '{}'",
            partner.data.get("code"),
            prospect["prospectName"],
        )

    async with async_step("[1/3] First registration by the partner succeeds (registered)") as s:
        first = await sa_deals_client.register_deal(make_deal(pid, plan_id, **prospect))
        s.check("_id", "<assigned by server>", first.deal_id, ok=bool(first.deal_id))
        s.check("conflictStatus", "none", first.data.get("conflictStatus"))
        assert first.deal_id, "precondition: first deal must be created"

    async with async_step("[2/3] SAME partner re-registers the SAME prospect → 400 duplicate") as s:
        r = await sa_deals_client.raw_register_deal(
            make_deal(pid, plan_id, **prospect), expected_status=None
        )
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", 400, r.status_code)
        s.check("message", "contains 'already exists'", msg, ok="already exists" in msg.lower())

    async with async_step(
        "[3/3] No second deal was created (hard reject, not the flagged path)"
    ) as s:
        data = r.json().get("data") or {}
        s.check(
            "deal id in the rejection body",
            "<none>",
            data.get("_id") or data.get("id") or "<none>",
            ok=not (data.get("_id") or data.get("id")),
        )

    logger.info("RESULT: same-partner duplicate deal rejected (400, no second deal created)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_008(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_008: internal deal approve - approved + rate/rate-table version stamped.

    Approving a registered deal (POST /v1/sa/deals/{id}/approve) flips status
    registered → approved and stamps the reviewer (reviewedAt + reviewedBy).

    GAP this test surfaces: the plan also expects the commission ``rate`` + rate
    ``rateTableVersion`` to be stamped, but neither appears in the deal API
    response after approve (no rate field; no commission is created at approve
    either). Step [3/3] asserts they are present and therefore FAILS until the BE
    exposes them — confirm with BE whether the rate is stamped internally
    (not serialized), stamped at a different stage (e.g. deal win), or unimplemented.
    """
    async with async_step("Setup: create partner + register a deal (status 'registered')"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        registered = await sa_deals_client.register_deal(make_deal(pid, plan_id))
        deal_id = registered.deal_id
        assert registered.data.get("status") == "registered", (
            "precondition: deal must be registered"
        )
        logger.info("SETUP: deal {} registered for partner {}", deal_id, partner.data.get("code"))

    async with async_step("[1/3] Approve the registered deal") as s:
        resp = await sa_deals_client.approve_deal(deal_id, review_notes="QA-AUTO approve")
        s.check("body statusCode", 200, resp.status_code)
        s.check("status", "approved", resp.data.get("status"))

    async with async_step("[2/3] Verify the reviewer is stamped (reviewedAt + reviewedBy)") as s:
        s.check(
            "reviewedAt", "<set>", resp.data.get("reviewedAt"), ok=bool(resp.data.get("reviewedAt"))
        )
        s.check(
            "reviewedBy", "<set>", resp.data.get("reviewedBy"), ok=bool(resp.data.get("reviewedBy"))
        )

    async with async_step("[3/3] Verify rate + rate table version are stamped (per plan)") as s:
        # Not in the deal API response — confirm with BE (stamped internally /
        # different stage / unimplemented).
        rate = resp.data.get("rate") or resp.data.get("commissionRate")
        s.check("rate", "<stamped>", rate, ok=rate is not None)
        s.check(
            "rateTableVersion",
            "<stamped>",
            resp.data.get("rateTableVersion"),
            ok=resp.data.get("rateTableVersion") is not None,
        )

    logger.info("RESULT: deal {} approved (reviewer stamped)", deal_id)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_009(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_009: resolve conflict - decision and reasoning are immutable.

    Resolving a flagged deal conflict (POST /v1/sa/deals/{id}/resolve-conflict)
    stamps the SA ``decision`` + ``reasoning`` (under ``conflictResolution``) and
    locks them: a second resolve is rejected (deal no longer FLAGGED), so the
    decision/reasoning cannot be changed — and a re-read confirms they are intact.
    """
    decision = "resolved_for_partner"
    reasoning = "QA-AUTO original reasoning — confirmed partner wins"

    async with async_step("Setup: create a flagged conflict (two partners, same prospect)"):
        p1 = await seeded_partner(approve=True)
        p2 = await seeded_partner(approve=True)
        assert p1.partner_id and p2.partner_id, "precondition: both partners must be created"
        plan_id = await sa_deals_client.pick_billing_plan_id()
        prospect = make_prospect()  # unique identity, shared by both partners
        await sa_deals_client.register_deal(make_deal(p1.partner_id, plan_id, **prospect))
        flagged = await sa_deals_client.register_deal(make_deal(p2.partner_id, plan_id, **prospect))
        assert flagged.data.get("conflictStatus") == "flagged", (
            "precondition: deal B must be flagged"
        )
        deal_id = flagged.deal_id
        logger.info("SETUP: deal {} is flagged (conflict)", deal_id)

    async with async_step("[1/3] Resolve the conflict — decision + reasoning are stamped") as s:
        resp = await sa_deals_client.resolve_conflict(
            deal_id, decision=decision, reasoning=reasoning
        )
        res = resp.data.get("conflictResolution") or {}
        s.check("body statusCode", 200, resp.status_code)
        s.check("conflictStatus", decision, resp.data.get("conflictStatus"))
        s.check("conflictResolution.decision", decision, res.get("decision"))
        s.check("conflictResolution.reasoning", reasoning, res.get("reasoning"))
        s.check(
            "resolvedBy + resolvedAt",
            "<both stamped>",
            f"resolvedBy={res.get('resolvedBy')!r}, resolvedAt={res.get('resolvedAt')!r}",
            ok=bool(res.get("resolvedBy") and res.get("resolvedAt")),
        )

    async with async_step(
        "[2/3] Immutability: a second resolve (different values) is rejected"
    ) as s:
        r = await sa_deals_client.raw_resolve_conflict(
            deal_id,
            decision="resolved_against_partner",
            reasoning="QA-AUTO CHANGED",
            expected_status=None,
        )
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
        s.check(
            "message", "explains the deal is no longer FLAGGED", msg, ok="flagged" in msg.lower()
        )

    async with async_step("[3/3] Re-read confirms decision + reasoning unchanged") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        res2 = fetched.data.get("conflictResolution") or {}
        s.check("decision after GET", decision, res2.get("decision"))
        s.check("reasoning after GET", reasoning, res2.get("reasoning"))

    logger.info("RESULT: conflict resolved ({}) — decision + reasoning immutable", decision)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_010(
    sa_partners_client, sa_deals_client, seeded_partner
):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_010: deal approved event - published (CRM sync is downstream).

    Approving a deal emits a ``partner.deal.approved`` event (recorded in the SA
    audit log with the before/after status). That event is the trigger the CRM
    integration consumes to update the CRM owner + stage.

    Scope: this asserts the API-observable signal — the deal-approved event is
    published. The actual CRM owner/stage update happens in a downstream service
    (connectors / CRM Integration) and is out of scope here (covered by the CRM
    Integration TCs).
    """
    async with async_step("Setup: create partner + register a deal (status 'registered')"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal_id = (await sa_deals_client.register_deal(make_deal(pid, plan_id))).deal_id
        logger.info("SETUP: deal {} registered", deal_id)

    async with async_step("[1/2] Approve the deal") as s:
        resp = await sa_deals_client.approve_deal(deal_id)
        s.check("status", "approved", resp.data.get("status"))

    async with async_step(
        "[2/2] Verify a 'deal approved' event is published to the audit log"
    ) as s:
        found = None
        for attempt in range(1, 4):
            logs = await sa_partners_client.list_audit_logs(limit=50)
            found = next(
                (
                    e
                    for e in logs.data
                    if "deal" in str(e.get("action", "")).lower()
                    and "approv" in str(e.get("action", "")).lower()
                    and deal_id in str(e)
                ),
                None,
            )
            if found:
                break
            logger.info("deal-approved event not visible yet (attempt {}/3), retrying…", attempt)
            await asyncio.sleep(1)
        s.check(
            "deal-approved audit event",
            f"<published for deal {deal_id}>",
            found.get("action") if found else "<not found after 3 attempts>",
            ok=bool(found),
        )
        assert found, "no 'deal approved' event found in audit log for this deal"
        # CRM owner/stage update is downstream (CRM Integration TCs), out of scope here.
        s.check("event.after.status", "approved", (found.get("after") or {}).get("status"))

    logger.info(
        "RESULT: deal {} approved-event published (CRM sync downstream, out of scope)", deal_id
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_013(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_013: resolve conflict (prospect confirmation) - confirmed partner wins.

    When two partners register the same prospect, resolving the FLAGGED deal FOR
    its partner (decision=resolved_for_partner, citing the prospect's confirmation)
    makes that deal the winner (conflictStatus='resolved_for_partner') AND
    automatically flips the other (conflicting) deal to 'resolved_against_partner'
    — the loser. Both deals keep status 'registered'. The decision/reasoning
    immutability is covered by _009; negative resolve inputs by _029.
    """
    async with async_step("Setup: two partners register the SAME prospect (deal B flagged)"):
        p1 = await seeded_partner(approve=True)
        p2 = await seeded_partner(approve=True)
        assert p1.partner_id and p2.partner_id, "precondition: both partners must be created"
        plan_id = await sa_deals_client.pick_billing_plan_id()
        prospect = make_prospect()  # unique identity, shared by both partners
        deal_a = await sa_deals_client.register_deal(make_deal(p1.partner_id, plan_id, **prospect))
        deal_b = await sa_deals_client.register_deal(make_deal(p2.partner_id, plan_id, **prospect))
        assert deal_b.data.get("conflictStatus") == "flagged", (
            "precondition: deal B must be flagged"
        )
        logger.info(
            "SETUP: deal A {} (first) + deal B {} (flagged)", deal_a.deal_id, deal_b.deal_id
        )

    async with async_step(
        "[1/3] Resolve the flagged deal FOR its partner (prospect confirmed)"
    ) as s:
        resp = await sa_deals_client.resolve_conflict(
            deal_b.deal_id,
            decision="resolved_for_partner",
            reasoning="Prospect confirmed this partner is the engaged reseller",
        )
        s.check("deal B conflictStatus", "resolved_for_partner", resp.data.get("conflictStatus"))
        s.check(
            "conflictResolution",
            "<recorded (dict)>",
            type(resp.data.get("conflictResolution")).__name__,
            ok=isinstance(resp.data.get("conflictResolution"), dict),
        )

    async with async_step("[2/3] The conflicting deal is auto-flipped to the loser") as s:
        loser = await sa_deals_client.get_deal(deal_a.deal_id)
        s.check(
            "deal A conflictStatus", "resolved_against_partner", loser.data.get("conflictStatus")
        )

    async with async_step("[3/3] Verify both outcomes persisted via GET") as s:
        winner = await sa_deals_client.get_deal(deal_b.deal_id)
        s.check(
            "winner conflictStatus after GET",
            "resolved_for_partner",
            winner.data.get("conflictStatus"),
        )
        s.check("winner status", "registered", winner.data.get("status"))

    logger.info("RESULT: confirmed partner wins; conflicting deal flipped to loser")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_021(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_021: register deal invalid/missing fields - rejected with 400.

    Negative counterpart of _001 (register). Each invalid or incomplete payload
    must be rejected with 4xx + a descriptive message and create no deal. All
    cases run (failures collected) so one gap never hides the others.

    Known gap this test surfaces: a non-existent ``planId`` is currently accepted
    (HTTP 201) — the API does not validate planId against the plan catalog — so
    that case fails until the BE adds the check (confirm with BE). Any deal
    accidentally created is removed via the parent-partner cleanup.
    """
    async with async_step("Setup: create a partner + pick a published plan (valid baseline)"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        base = make_deal(pid, plan_id, dealType="referral")
        # Prove the fixture ids used in negative cases are genuinely absent, so the
        # "register must reject" assertions are trustworthy (not relying on a guess).
        ghost_plan = "no-such-plan-qa"
        absent_plan = await sa_deals_client.raw_get_billing_plan(ghost_plan)
        assert absent_plan.status_code >= 400, (
            f"test fixture invalid: planId '{ghost_plan}' unexpectedly exists in the catalog"
        )
        logger.info(
            "SETUP: baseline ready; verified ghost planId '{}' is absent (GET → {})",
            ghost_plan,
            absent_plan.status_code,
        )

    def without(field: str) -> dict:
        return {k: v for k, v in base.items() if k != field}

    # (label, payload, expected message hint)
    cases = [
        ("missing partnerId", without("partnerId"), "partner"),
        ("missing dealType", without("dealType"), "dealtype must be one of"),
        ("invalid dealType", {**base, "dealType": "wholesale"}, "dealtype must be one of"),
        ("missing prospectName", without("prospectName"), "prospectname"),
        ("missing prospectCountry", without("prospectCountry"), "prospectcountry"),
        ("invalid prospectEmail", {**base, "prospectEmail": "not-an-email"}, "must be an email"),
        ("missing estimatedAcvCents", without("estimatedAcvCents"), "estimatedacvcents"),
        ("negative ACV", {**base, "estimatedAcvCents": -100}, "must not be less than"),
        ("missing expectedCloseDate", without("expectedCloseDate"), "iso 8601"),
        ("bad date format", {**base, "expectedCloseDate": "31-12-2026"}, "iso 8601"),
        ("ghost partnerId", {**base, "partnerId": _GHOST_ID}, "not found"),
        ("ghost planId (verified absent above)", {**base, "planId": ghost_plan}, "plan"),
    ]
    gaps: list[str] = []
    for idx, (label, body, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject invalid register: {label}", soft=gaps
        ) as s:
            r = await sa_deals_client.raw_register_deal(body)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", "4xx (rejected)", r.status_code, ok=400 <= r.status_code < 500)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, "deal-register negative gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: all {} invalid register attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_028(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_028: approve invalid/illegal-state deal - rejected with the correct code.

    Negative counterpart of _008 (approve). Three distinct rejections, each with its
    own code + a descriptive message (never silently succeed):

    * a GHOST id (well-formed but non-existent) → 404 'not found';
    * a MALFORMED id → 400 'invalid id';
    * an already-approved deal (illegal transition) → 400 'cannot transition'
      (409 Conflict would be more precise, but 400 is accepted).

    GAP this test surfaces: the ghost id returns 400 (not 404) — the status contradicts
    its own "not found" message. That case asserts 404 and FAILS until the BE returns
    the correct code (confirm with BE). Same root cause as the get-by-id gap (_031).
    """
    async with async_step("Setup: create partner + register + approve a deal (now 'approved')"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        approved = await sa_deals_client.register_deal(make_deal(pid, plan_id))
        await sa_deals_client.approve_deal(approved.deal_id)
        logger.info("SETUP: deal {} is now approved", approved.deal_id)

    # (label, id, expected_status, message hint)
    cases = [
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
        ("already-approved deal (illegal transition)", approved.deal_id, 400, "cannot transition"),
    ]
    gaps: list[str] = []
    for idx, (label, deal_id, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject approve: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_deals_client.raw_approve_deal(deal_id)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, (
        "deal-approve negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all {} illegal approve attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_029(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_029: resolve-conflict invalid input - rejected with the correct code.

    Negative counterpart of _009 (resolve conflict). Each invalid input is rejected
    with its own code + a descriptive message:

    * validation errors (out-of-enum decision, missing decision, missing reasoning)
      → 400;
    * a MALFORMED id → 400 'invalid id';
    * a non-FLAGGED deal (illegal state) → 400 'flagged' (409 Conflict would be more
      precise, but 400 is accepted);
    * a GHOST id (well-formed but non-existent) → 404 'not found'.

    GAP this test surfaces: the ghost id returns 400 (not 404) — the status contradicts
    its own "not found" message. That case asserts 404 and FAILS until the BE returns
    the correct code (confirm with BE). Same root cause as the get-by-id gap (_031).
    """
    async with async_step("Setup: create a registered (non-flagged) deal as the target"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal = await sa_deals_client.register_deal(make_deal(pid, plan_id))
        did = deal.deal_id
        assert deal.data.get("conflictStatus") == "none", "precondition: deal must be non-flagged"
        logger.info("SETUP: non-flagged deal {} ready", did)

    # (label, target id, decision, reasoning, expected_status, expected message hint)
    cases = [
        ("invalid decision enum", did, "whatever", "QA", 400, "decision must be one of"),
        ("missing decision", did, None, "QA", 400, "decision must be one of"),
        ("missing reasoning", did, "resolved_for_partner", None, 400, "reasoning"),
        ("malformed id", "not-an-id", "resolved_for_partner", "QA", 400, "invalid id"),
        ("non-flagged deal (illegal state)", did, "resolved_for_partner", "QA", 400, "flagged"),
        (
            "ghost id (well-formed, absent)",
            _GHOST_ID,
            "resolved_for_partner",
            "QA",
            404,
            "not found",
        ),
    ]
    gaps: list[str] = []
    for idx, (label, target, decision, reasoning, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject resolve-conflict: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_deals_client.raw_resolve_conflict(
                target, decision=decision, reasoning=reasoning
            )
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, (
        "resolve-conflict negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all {} invalid resolve-conflict attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_016(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_016: extend deal protection (SA manual action) - window pushed out + reasoning recorded.

    SA manually extends a registered deal's protection window via
    POST /v1/sa/deals/{id}/extend-protection (body ``addedDays`` + ``reasoning``,
    both required). The deal's ``protectionExpiresAt`` moves later, HTTP 201 / body
    statusCode 200, and the deal stays ``registered``. Persistence is confirmed via
    a follow-up GET.

    Note: the plan frames this as "request queued for SA", but the implemented
    endpoint is a DIRECT SA extension (applied immediately) — there is no separate
    partner-initiated "request → queue" endpoint in the spec. Confirm with BE if a
    queued partner-request flow is expected separately.
    """
    from datetime import datetime

    def _parse(ts: object) -> datetime:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))

    async with async_step("Setup: partner + plan + a registered deal (has a protection window)"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal = await sa_deals_client.register_deal(make_deal(pid, plan_id))
        deal_id = deal.deal_id
        old_exp = deal.data.get("protectionExpiresAt")
        assert old_exp, "precondition: registered deal must have a protection window"
        logger.info("SETUP: deal {} protectionExpiresAt={}", deal_id, old_exp)

    added_days = 30
    reasoning = "QA-AUTO manual protection extension"
    async with async_step("[1/3] SA extends the protection window (+30 days)") as s:
        resp = await sa_deals_client.extend_protection(
            deal_id, added_days=added_days, reasoning=reasoning
        )
        s.check("body statusCode", 200, resp.status_code)
        s.check("message", "<confirms the extension>", resp.message, ok=bool(resp.message))

    async with async_step("[2/3] Verify the window moved later by the requested days") as s:
        new_exp = resp.data.get("protectionExpiresAt")
        s.check("protectionExpiresAt", "<returned>", new_exp, ok=bool(new_exp))
        assert new_exp, "response must carry the new protectionExpiresAt"  # parsed below
        delta_days = (_parse(new_exp) - _parse(old_exp)).days
        s.check(
            "window moves later",
            f"later than {old_exp}",
            new_exp,
            ok=_parse(new_exp) > _parse(old_exp),
        )
        s.check("days added", added_days, delta_days)
        s.check("status", "registered", resp.data.get("status"))

    async with async_step("[3/3] Verify the new window persists (GET by id)") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        s.check(
            "protectionExpiresAt after GET",
            new_exp,
            fetched.data.get("protectionExpiresAt"),
            ok=_parse(fetched.data.get("protectionExpiresAt")) == _parse(new_exp),
        )

    logger.info("RESULT: deal {} protection extended by {} days", deal_id, added_days)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_030(sa_deals_client):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_030: extend-protection invalid input - rejected with the correct code.

    Negative counterpart of _016 (extend-protection). Each invalid input is rejected
    with its own code + a descriptive message. The BE validates the body BEFORE the
    deal lookup, so the field-validation cases are self-proving against a ghost id
    (no real deal — hence no sa-plans dependency). Spec constraints: ``addedDays``
    is required and must be 1..180; ``reasoning`` is required + non-empty.

    Codes: body-validation / boundary / format errors → 400; a MALFORMED id → 400
    'invalid id'; a GHOST id with a valid body (reaches the lookup) → 404 'not found'.
    All cases run (failures collected) so one gap never hides the others.

    GAP this test surfaces: the ghost id (valid body) returns 400 (not 404) — the
    status contradicts its own "not found" message. That case asserts 404 and FAILS
    until the BE returns the correct code. Same root cause as the get-by-id gap (_031).
    """
    # (label, deal id, raw_extend_protection kwargs, expected_status, expected message hint)
    cases = [
        ("missing addedDays", _GHOST_ID, {"reasoning": "QA-AUTO"}, 400, "addeddays"),
        ("missing reasoning", _GHOST_ID, {"added_days": 30}, 400, "reasoning"),
        ("addedDays = 0", _GHOST_ID, {"added_days": 0, "reasoning": "QA-AUTO"}, 400, "less than 1"),
        (
            "negative addedDays",
            _GHOST_ID,
            {"added_days": -5, "reasoning": "QA-AUTO"},
            400,
            "less than 1",
        ),
        (
            "addedDays over max (181)",
            _GHOST_ID,
            {"added_days": 181, "reasoning": "QA-AUTO"},
            400,
            "greater than 180",
        ),
        (
            "non-numeric addedDays",
            _GHOST_ID,
            {"added_days": "abc", "reasoning": "QA-AUTO"},
            400,
            "addeddays",
        ),
        (
            "malformed id",
            "not-an-id",
            {"added_days": 30, "reasoning": "QA-AUTO"},
            400,
            "invalid id",
        ),
        (
            "ghost deal id (valid body)",
            _GHOST_ID,
            {"added_days": 30, "reasoning": "QA-AUTO"},
            404,
            "not found",
        ),
    ]
    gaps: list[str] = []
    for idx, (label, did, kwargs, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject extend-protection: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_deals_client.raw_extend_protection(did, expected_status=None, **kwargs)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())

    assert not gaps, (
        "extend-protection negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all {} invalid extend-protection attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_033(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_033: extend-protection repeat is ADDITIVE (idempotency probe).

    Idempotency counterpart of _016. extend-protection is a parameterized mutating
    action (+N days), NOT a resource create — a repeat may legitimately be additive
    OR capped. This probes the real behaviour: calling extend twice (+N, then +N)
    stacks the window from the then-current expiry (additive by design), it is not a
    silent no-op and does not error. If BE ever caps stacking, this test surfaces it.
    """
    from datetime import datetime, timedelta

    def _parse(ts: object) -> datetime:
        return datetime.fromisoformat(str(ts).replace("Z", "+00:00"))

    added_days = 30
    async with async_step("Setup: partner + plan + a registered deal (has a protection window)"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal = await sa_deals_client.register_deal(make_deal(pid, plan_id))
        deal_id = deal.deal_id
        exp0 = deal.data.get("protectionExpiresAt")
        assert exp0, "precondition: registered deal must have a protection window"
        logger.info("SETUP: deal {} protectionExpiresAt={}", deal_id, exp0)

    async with async_step("[1/3] First extend (+30 days)") as s:
        r1 = await sa_deals_client.extend_protection(
            deal_id, added_days=added_days, reasoning="QA-AUTO extend #1"
        )
        exp1 = r1.data.get("protectionExpiresAt")
        s.check(
            "protectionExpiresAt",
            f"{exp0} +{added_days}d",
            exp1,
            ok=_parse(exp1) == _parse(exp0) + timedelta(days=added_days),
        )

    async with async_step("[2/3] Second extend (+30 days) — repeat behaviour") as s:
        r2 = await sa_deals_client.extend_protection(
            deal_id, added_days=added_days, reasoning="QA-AUTO extend #2"
        )
        exp2 = r2.data.get("protectionExpiresAt")
        s.check("body statusCode", 200, r2.status_code)
        s.check(
            "protectionExpiresAt (additive, stacks from current expiry)",
            f"{exp1} +{added_days}d",
            exp2,
            ok=_parse(exp2) == _parse(exp1) + timedelta(days=added_days),
        )
        s.check("status", "registered", r2.data.get("status"))

    async with async_step("[3/3] Total window == exp0 + 2*N persists (GET by id)") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        s.check(
            "protectionExpiresAt after GET",
            f"{exp0} +{2 * added_days}d (original + 2x addedDays)",
            fetched.data.get("protectionExpiresAt"),
            ok=_parse(fetched.data.get("protectionExpiresAt"))
            == _parse(exp0) + timedelta(days=2 * added_days),
        )

    logger.info("RESULT: extend-protection repeat is additive (not idempotent no-op, not capped)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_020(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_020: SA retrieves a single deal by id - full record returned.

    GET /v1/sa/deals/{id} returns the full deal record (id matches, required fields
    present, status 'registered', protection window + conflictStatus).
    """
    async with async_step("Setup: partner + plan + a registered deal"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal = await sa_deals_client.register_deal(make_deal(pid, plan_id))
        deal_id = deal.deal_id
        logger.info("SETUP: deal {} registered", deal_id)

    async with async_step("[1/2] GET the deal by id") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        s.check("body statusCode", 200, fetched.status_code)
        s.check("_id", deal_id, fetched.deal_id)

    async with async_step("[2/2] Full record: required fields + status") as s:
        d = fetched.data
        required = (
            "partnerId",
            "dealType",
            "prospectName",
            "prospectCountry",
            "estimatedAcvCents",
            "status",
            "protectionExpiresAt",
            "conflictStatus",
        )
        missing = [f for f in required if d.get(f) is None]
        s.check(
            f"{len(required)} required fields",
            "<all present>",
            f"missing: {missing}" if missing else "<all present>",
            ok=not missing,
        )
        s.check("status", "registered", d.get("status"))
        leaked = [k for k in d if any(w in k.lower() for w in ("password", "token", "secret"))]
        s.check(
            "sensitive fields",
            "<none leaked>",
            leaked or "<none leaked>",
            ok=not leaked,
        )

    logger.info("RESULT: deal {} retrieved by id (full record)", deal_id)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_031(sa_deals_client):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_031: get deal by invalid id - rejected (correct 4xx, never 5xx).

    Negative counterpart of _020. Two distinct rejection semantics (self-proving,
    GET → no idempotency concern):

    * a MALFORMED id (bad ObjectId format) is a bad request → 400 'invalid id';
    * a GHOST id (well-formed but non-existent) is a missing resource → 404 'not found'.

    GAP this test surfaces: the ghost id currently returns 400 (not 404) — the status
    contradicts its own "not found" message. Step [1/2] asserts 404 and therefore
    FAILS until the BE returns the correct code (confirm with BE).
    """
    # (label, id, expected_status, message hint)
    cases = [
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
    ]
    gaps: list[str] = []
    for idx, (label, did, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject get deal: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_deals_client.get_deal(did, expected_status=None)
            msg = str(r.message or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())
    assert not gaps, (
        "get-deal negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: invalid get-deal-by-id rejected (ghost/malformed)")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_019(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_019: SA marks an approved deal as lost - status 'lost'.

    Losing requires the deal to be ``approved`` first. POST /v1/sa/deals/{id}/lose
    flips ``approved`` → ``lost`` (partner notification is downstream, out of scope).
    """
    async with async_step("Setup: partner + plan + register + approve a deal"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal = await sa_deals_client.register_deal(make_deal(pid, plan_id))
        deal_id = deal.deal_id
        await sa_deals_client.approve_deal(deal_id)
        logger.info("SETUP: deal {} approved", deal_id)

    async with async_step("[1/2] Mark the deal as lost") as s:
        resp = await sa_deals_client.lose_deal(
            deal_id, notes="QA-AUTO lost — prospect chose a competitor"
        )
        s.check("body statusCode", 200, resp.status_code)
        s.check("status", "lost", resp.data.get("status"))

    async with async_step("[2/2] The lost status persists (GET by id)") as s:
        # The lose response already reads 'lost' while the write lands ~1 s later
        # (run_20261027_000201: GET at +0.3 s read 'approved', closedAt stamped at +0.95 s),
        # so the read-back polls instead of trusting the first GET. Accepted as eventual
        # consistency (QA decision 2026-10-27), not filed as a bug.
        for attempt in range(1, 6):
            fetched = await sa_deals_client.get_deal(deal_id)
            if fetched.data.get("status") == "lost":
                break
            logger.info(
                "status still {!r} (attempt {}/5), retrying…", fetched.data.get("status"), attempt
            )
            await asyncio.sleep(1)
        s.check("status after GET", "lost", fetched.data.get("status"))

    logger.info("RESULT: deal {} marked lost", deal_id)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_032(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_032: lose deal invalid/illegal-state - rejected (correct 4xx).

    Negative counterpart of _019. Three distinct rejections, each with its own code:

    * an illegal transition (a fresh ``registered`` deal, lose requires ``approved``)
      → 400 'cannot transition' (409 Conflict would be more precise, but 400 is accepted);
    * a MALFORMED id → 400 'invalid id';
    * a GHOST id (well-formed but non-existent) → 404 'not found'.

    GAP this test surfaces: the ghost id returns 400 (not 404) — the status contradicts
    its own "not found" message. That case asserts 404 and therefore FAILS until the BE
    returns the correct code (confirm with BE). Same root cause as the get-by-id gap (_031).
    """
    async with async_step("Setup: a registered (not approved) deal"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        did = (await sa_deals_client.register_deal(make_deal(pid, plan_id))).deal_id
        logger.info("SETUP: registered (non-approved) deal {}", did)

    # (label, id, expected_status, message hint)
    cases = [
        ("registered deal (illegal transition)", did, 400, "cannot transition"),
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
    ]
    gaps: list[str] = []
    for idx, (label, target, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject lose: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_deals_client.raw_lose_deal(target, notes="QA", expected_status=None)
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())
    assert not gaps, (
        "lose-deal negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all {} invalid/illegal lose attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_approval_queue_001(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_APPROVAL_QUEUE_001: SA rejects a registered deal - rejection persisted.

    POST /v1/sa/deals/{id}/reject (body ReviewDealDto{reviewNotes}) flips a
    ``registered`` deal to ``rejected``; the status persists via a follow-up GET.
    """
    async with async_step("Setup: partner + plan + a registered deal"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal_id = (await sa_deals_client.register_deal(make_deal(pid, plan_id))).deal_id
        logger.info("SETUP: deal {} registered", deal_id)

    async with async_step("[1/2] Reject the deal with a reason") as s:
        resp = await sa_deals_client.reject_deal(
            deal_id, review_notes="QA-AUTO reject — duplicate prospect"
        )
        s.check("body statusCode", 200, resp.status_code)
        s.check("status", "rejected", resp.data.get("status"))

    async with async_step("[2/2] The rejection persists (GET by id)") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        s.check("status after GET", "rejected", fetched.data.get("status"))

    logger.info("RESULT: deal {} rejected", deal_id)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_approval_queue_011(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_APPROVAL_QUEUE_011: reject invalid/illegal-state deal - rejected with the correct code.

    Negative counterpart of _001. Three distinct rejections, each with its own code:

    * a GHOST id (well-formed but non-existent) → 404 'not found';
    * a MALFORMED id → 400 'invalid id';
    * re-rejecting an already-rejected deal (illegal transition) → 400 'cannot
      transition' (409 Conflict would be more precise, but 400 is accepted).

    GAP this test surfaces: the ghost id returns 400 (not 404) — the status contradicts
    its own "not found" message. That case asserts 404 and FAILS until the BE returns
    the correct code (confirm with BE). Same root cause as the get-by-id gap (_031).
    """
    async with async_step("Setup: register + reject a deal (now 'rejected')"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        did = (await sa_deals_client.register_deal(make_deal(pid, plan_id))).deal_id
        await sa_deals_client.reject_deal(did, review_notes="QA-AUTO first reject")
        logger.info("SETUP: deal {} is now rejected", did)

    # (label, id, expected_status, message hint)
    cases = [
        ("ghost id (well-formed, absent)", _GHOST_ID, 404, "not found"),
        ("malformed id", "not-an-id", 400, "invalid id"),
        ("already-rejected deal (illegal transition)", did, 400, "cannot transition"),
    ]
    gaps: list[str] = []
    for idx, (label, target, want_status, hint) in enumerate(cases, start=1):
        async with async_step(
            f"[{idx}/{len(cases)}] Reject reject: {label} → {want_status}", soft=gaps
        ) as s:
            r = await sa_deals_client.raw_reject_deal(
                target, review_notes="QA", expected_status=None
            )
            msg = str(r.json().get("message") or "")
            s.check("HTTP status", want_status, r.status_code)
            s.check("message", f"contains {hint!r}", msg, ok=hint.lower() in msg.lower())
    assert not gaps, (
        "reject-deal negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(a well-formed but non-existent id should be 404 Not Found, not 400 — confirm with BE)"
    )
    logger.info("RESULT: all {} invalid/illegal reject attempts rejected", len(cases))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_018(
    sa_partners_client, sa_deals_client, seeded_partner
):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_018: SA marks an approved deal as won - status 'won' + provisioning/commission events emitted.

    Winning requires the deal to be ``approved`` first. POST /v1/sa/deals/{id}/win
    (WinDealDto: tenant-provisioning intake) flips ``approved`` -> ``won``, stores
    ``actualAcvCents`` + the intake fields, and kicks off tenant provisioning. The
    API-observable signal that provisioning + commission are triggered is the
    ``partner.deal.won`` audit event; the actual tenant provisioning and the commission
    record are DOWNSTREAM (async - the commission does not appear synchronously in
    /v1/sa/commissions), out of scope here (cf. DEAL_010 pattern).
    """
    async with async_step("Setup: partner + plan + register + approve a deal (status 'approved')"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        reg_payload = make_deal(pid, plan_id, dealType="referral")
        deal = await sa_deals_client.register_deal(reg_payload)
        deal_id = deal.deal_id
        approved = await sa_deals_client.approve_deal(deal_id, plan_id=plan_id)
        assert approved.data.get("status") == "approved", "precondition: deal must be approved"
        win_intake = make_win_intake(
            plan_id,
            tenant_domain=reg_payload["tenantDomain"],
            industry_id=await sa_deals_client.pick_industry_id(),
        )
        logger.info(
            "SETUP: deal {} approved; winning with actualAcvCents={}",
            deal_id,
            win_intake["actualAcvCents"],
        )

    async with async_step(
        "[1/4] Mark the approved deal as won (capture tenant-provisioning intake)"
    ) as s:
        resp = await sa_deals_client.win_deal(deal_id, win_intake=win_intake)
        s.check("body statusCode", 200, resp.status_code)
        s.check("status", "won", resp.data.get("status"))
        s.check("message", "<confirms the win>", resp.message, ok=bool(resp.message))

    async with async_step(
        "[2/4] Won deal stores actualAcvCents + the submitted intake fields"
    ) as s:
        s.check("actualAcvCents", win_intake["actualAcvCents"], resp.data.get("actualAcvCents"))
        s.check_echo(
            win_intake,
            resp.data,
            (
                "companyWebsite",
                "industry",
                "adminFirstName",
                "adminLastName",
                "tenantDomain",
            ),
            label="5 intake fields",
        )

    async with async_step(
        "[3/4] A 'partner.deal.won' audit event is emitted (approved → won)"
    ) as s:
        found = None
        for attempt in range(1, 4):
            logs = await sa_partners_client.list_audit_logs(limit=50)
            found = next(
                (
                    e
                    for e in logs.data
                    if "deal" in str(e.get("action", "")).lower()
                    and "won" in str(e.get("action", "")).lower()
                    and deal_id in str(e)
                ),
                None,
            )
            if found:
                break
            logger.info("deal-won event not visible yet (attempt {}/3), retrying…", attempt)
            await asyncio.sleep(1)
        # Tenant provisioning + commission are downstream (async), out of scope here.
        s.check(
            "partner.deal.won audit event",
            f"<published for deal {deal_id}>",
            found.get("action") if found else "<not found after 3 attempts>",
            ok=bool(found),
        )
        assert found, "no 'partner.deal.won' event found in the audit log for this deal"
        s.check("event.after.status", "won", (found.get("after") or {}).get("status"))

    async with async_step("[4/4] Verify the won status persists (GET by id)") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        s.check("status after GET", "won", fetched.data.get("status"))
        s.check(
            "actualAcvCents after GET",
            win_intake["actualAcvCents"],
            fetched.data.get("actualAcvCents"),
        )

    logger.info(
        "RESULT: deal {} won (actualAcvCents stored, won-event emitted; provisioning/commission downstream)",
        deal_id,
    )


@pytest.mark.api
@pytest.mark.regression
# NOT be_gap: BUG-API-020 (required win-intake fields unenforced) is CLOSED — steps
# [1/8]-[4/8] now return 400 as specified. The TC still fails at [8/8], which has to win
# a deal first, and /win is uncallable while BUG-API-043 (billingCycle case mismatch) is
# open. That defect is tracked on its own TC (2061602), so this TC gets no row of its own
# — triage reports it as KNOWN OPEN under BUG-API-043 via the cause group.
async def test_partner_api_deal_registration_pipeline_034(sa_deals_client, seeded_partner):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_034: win invalid/illegal-state - rejected with the correct code.

    Negative counterpart of _018 (win). Illegal transitions and bad ids are rejected
    correctly; the DTO's required fields SHOULD be enforced too. All cases run
    (failures collected).

    GAP this test surfaces (verified 2026-07-22): WinDealDto declares companyWebsite,
    industry, adminFirstName, adminLastName as required, but the BE accepts a win with
    any/all of them missing (even an empty body -> 201, deal won). Cases 1-4 assert a
    400 and therefore FAIL until the BE enforces the required intake - confirm with BE.
    The id/state cases (5-8) are correct: winning a non-approved deal -> 400 'cannot
    transition'; a ghost id -> 404; a malformed id -> 400; re-winning a won deal -> 400
    (mutating action, repeat rejected - not a create).
    """
    async with async_step("Setup: partner + plan (fresh approved deals are built per case)"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        full = {
            "companyWebsite": "https://qa-auto.example.com",
            # Catalog id, not a label — a bogus value here would make every "missing field"
            # case fail for the wrong reason.
            "industry": await sa_deals_client.pick_industry_id(),
            "adminFirstName": "QA",
            "adminLastName": "Auto",
            "actualAcvCents": 100_000,
            "region": "asia-southeast1",
            "billingCycle": "annual",
        }
        logger.info("SETUP: partner {} + plan '{}'", partner.data.get("code"), plan_id)

    async def _approved_deal() -> str:
        did = (
            await sa_deals_client.register_deal(make_deal(pid, plan_id, dealType="referral"))
        ).deal_id
        await sa_deals_client.approve_deal(did, plan_id=plan_id)
        return did

    def without(field: str) -> dict:
        return {k: v for k, v in full.items() if k != field}

    gaps: list[str] = []

    # Cases 1-4: required-field validation (SHOULD reject; BE currently accepts -> be_gap).
    for idx, field in enumerate(
        ("companyWebsite", "industry", "adminFirstName", "adminLastName"), start=1
    ):
        async with async_step(
            f"[{idx}/8] Win with missing {field} → expect 400 (required)", soft=gaps
        ) as s:
            did = await _approved_deal()
            r = await sa_deals_client.raw_win_deal(
                did, win_intake=without(field), expected_status=None
            )
            s.check(
                f"HTTP status (missing {field})",
                "4xx (required field enforced)",
                r.status_code,
                ok=400 <= r.status_code < 500,
            )

    async with async_step(
        "[5/8] Win a non-approved (registered) deal → 400 illegal transition", soft=gaps
    ) as s:
        did_reg = (
            await sa_deals_client.register_deal(make_deal(pid, plan_id, dealType="referral"))
        ).deal_id
        r = await sa_deals_client.raw_win_deal(did_reg, win_intake=full, expected_status=None)
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", 400, r.status_code)
        s.check(
            "message",
            "contains 'cannot transition'",
            msg,
            ok="cannot transition" in msg.lower(),
        )

    async with async_step("[6/8] Win a ghost deal id → 404 not found", soft=gaps) as s:
        r = await sa_deals_client.raw_win_deal(_GHOST_ID, win_intake=full, expected_status=None)
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", 404, r.status_code)
        s.check("message", "contains 'not found'", msg, ok="not found" in msg.lower())

    async with async_step("[7/8] Win a malformed deal id → 400 invalid id", soft=gaps) as s:
        r = await sa_deals_client.raw_win_deal("not-an-id", win_intake=full, expected_status=None)
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", 400, r.status_code)
        s.check("message", "contains 'invalid id'", msg, ok="invalid id" in msg.lower())

    async with async_step(
        "[8/8] Re-win an already-won deal → 400 illegal transition (repeat rejected)", soft=gaps
    ) as s:
        did_won = await _approved_deal()
        await sa_deals_client.win_deal(did_won, win_intake=full)
        r = await sa_deals_client.raw_win_deal(did_won, win_intake=full, expected_status=None)
        msg = str(r.json().get("message") or "")
        s.check("HTTP status", 400, r.status_code)
        s.check(
            "message",
            "contains 'cannot transition'",
            msg,
            ok="cannot transition" in msg.lower(),
        )

    assert not gaps, (
        "win negative gaps:\n  - "
        + "\n  - ".join(gaps)
        + "\n(WinDealDto required fields are not enforced by the BE — confirm with BE)"
    )
    logger.info("RESULT: all win invalid/illegal-state attempts rejected")


# ── Deal currency (PR #148, live on staging 2026-10-15) ──────────────────────────────
# Until PR #148 the BE accepted `currency` and threw it away, so every amount was read as
# US dollars — a VND 2.4bn deal counted as $2.4bn and pushed the partner to the top tier.
# The code is now STORED on the deal. Measured on staging: "USD"/"vnd"/" usd " are trimmed
# and upper-cased; a code that is not exactly three letters is DROPPED SILENTLY (201, and
# the key is absent — not null); an empty string is the one value refused with 400.
# Contract change deployed 2026-10-20 (11:24-16:02): with a catalog plan (`planId`) the PLAN
# decides the deal currency and a client-sent `currency` is REFUSED 400 "An existing plan
# already sets the billing cycle and currency" — it used to be silently ignored. `currency`
# is now only accepted on a CUSTOM plan (`isCustomPlan: true`), so that is where the
# validation of the code itself (_039) has to be measured.
_CURRENCY_POOL = ("USD", "VND", "INR")
_PLAN_OWNS_CURRENCY = "existing plan already sets the billing cycle and currency"
_CURRENCY_MALFORMED = ("US", "usd1", "$", "U$D", "USDD")
# Three letters, but no such currency. `CreateDealDto` documents the field as "Currency of
# the deal (ISO 4217)", so the shape check alone is not the contract.
_CURRENCY_NOT_ISO = ("ABC", "XYZ", "QQQ")


@pytest.mark.api
@pytest.mark.regression
# NOT be_gap: BUG-API-051 (the client's currency stored instead of the plan's) is CLOSED —
# since 2026-10-20 the catalog plan decides the deal currency and a client-sent one is refused.
async def test_partner_api_deal_registration_pipeline_038(
    sa_deals_client, seeded_partner, created_resources
):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_038: the deal is stored in its plan's currency.

    The point of PR #148. Before it, `currency` was accepted and discarded, so every
    `estimatedAcvCents` was read as US dollars. BUG-API-051 then found the opposite: the
    client's currency was stored instead of the plan's. Since 2026-10-20 the PLAN decides —
    a catalog-plan deal is registered with no `currency` at all and takes the plan's, and a
    `currency` sent alongside a `planId` is refused outright, whether it matches the plan or
    not, so the client can no longer override the plan either way. Checked on the create
    response, by id and in the list, because a value that is correct on create but wrong on
    read is just as broken for the UI. All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step("[1/5] Setup: an active partner + a published plan + its currency"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        plan_currency = await sa_deals_client.get_plan_currency(plan_id)
        attempts = (plan_currency, f" {plan_currency.lower()} ") + tuple(
            c for c in _CURRENCY_POOL if c != plan_currency
        )
        logger.info("SETUP: partner={} plan={} currency={}", pid, plan_id, plan_currency)

    created: list[str] = []  # deal ids — every one expects plan_currency

    async with async_step(
        "[2/5] A deal on a catalog plan is stored in the PLAN's currency", soft=gaps
    ) as s:
        deal = (await sa_deals_client.register_deal(make_deal(pid, plan_id))).data
        deal_id = deal.get("_id")
        created_resources.add(lambda: sa_deals_client.raw_update_deal(deal_id, {"status": "lost"}))
        created.append(deal_id)
        # The catalog plan must decide the deal currency (BUG-API-051).
        s.check("currency (no currency sent)", plan_currency, deal.get("currency"))

    async with async_step(
        "[3/5] A currency sent with a catalog plan is refused, matching or not", soft=gaps
    ) as s:
        for sent in attempts:
            resp = await sa_deals_client.raw_register_deal(
                make_deal(pid, plan_id, currency=sent), expected_status=None
            )
            if resp.status_code < 300:
                data = (resp.json() or {}).get("data") or {}
                if data.get("_id"):
                    created_resources.add(
                        lambda d=data["_id"]: sa_deals_client.raw_update_deal(d, {"status": "lost"})
                    )
            s.check(
                f"currency={sent!r} with a catalog plan priced in {plan_currency!r}",
                f"400 '{_PLAN_OWNS_CURRENCY}'",
                f"{resp.status_code} {resp.text[:90]}",
                ok=resp.status_code == 400 and _PLAN_OWNS_CURRENCY in resp.text,
            )

    async with async_step(
        "[4/5] The same code is there when the deal is read back", soft=gaps
    ) as s:
        for deal_id in created:
            read = (await sa_deals_client.get_deal(deal_id)).data
            s.check(f"GET deal {deal_id} currency", plan_currency, read.get("currency"))

    async with async_step("[5/5] The list surface carries it too", soft=gaps) as s:
        rows = (await sa_deals_client.list_deals(params={"partnerId": pid, "limit": 50})).json()
        by_id = {str(r.get("_id")): r for r in (rows.get("data") or [])}
        for deal_id in created:
            row = by_id.get(str(deal_id))
            s.check(
                f"deal {deal_id} in the deal list",
                "<present>",
                "<present>" if row is not None else "<missing (readable by id)>",
                ok=row is not None,
            )
            if row is not None:
                s.check(f"list deal {deal_id} currency", plan_currency, row.get("currency"))

    assert not gaps, "Deal currency vs plan currency gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every deal is stored in its plan's currency, whatever the client sent")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_039(
    sa_deals_client, seeded_partner, created_resources
):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_039: an invalid currency is dropped silently - 201 with no code.

    Negative counterpart of _038, now the regression guard for two fixed defects. Measured
    on a CUSTOM plan: since 2026-10-20 that is the only path that still accepts a
    `currency` at all - on a catalog plan every code is refused because the plan owns the
    currency, which would make this TC pass for the wrong reason.

    A code that is not exactly three letters used to be dropped silently - 201 and a deal
    with NO currency (BUG-API-048). A code that IS three letters used to be taken at face
    value, so `ABC` became a currency (BUG-API-049) although `CreateDealDto` documents ISO
    4217. Both are fixed (PR #205, verified 2026-11-02): each is refused 400 "currency must
    be a valid ISO 4217 currency code".

    Two facts here ARE correct and are asserted as such: the key is ABSENT rather than null
    (so the UI can tell "unknown" from "none"), and an empty string is properly refused 400.
    All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step("[1/5] Setup: an active partner + a plan module (custom plan)"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        # `currency` is only accepted on a CUSTOM plan since 2026-10-20 - on a catalog
        # plan every value is refused for a different reason, which would hide 048/049.
        module = await sa_deals_client.pick_plan_module()
        logger.info("SETUP: partner={} module={}", pid, module["name"])

    async with async_step("[2/5] A malformed code must not be accepted", soft=gaps) as s:
        # A malformed code dropped silently leaves the amount with no unit to render
        # against (BE guide §4.1 says the BE may return 400 for these later).
        for value in _CURRENCY_MALFORMED:
            resp = await sa_deals_client.raw_register_deal(
                make_custom_plan_deal(pid, module, currency=value), expected_status=None
            )
            data = (resp.json() or {}).get("data") or {} if resp.status_code < 300 else {}
            if data.get("_id"):
                created_resources.add(
                    lambda d=data["_id"]: sa_deals_client.raw_update_deal(d, {"status": "lost"})
                )
            s.check(
                f"currency={value!r} (malformed)",
                "400 (refused)",
                f"{resp.status_code}"
                + (f", stored currency={data.get('currency')!r}" if data else ""),
                ok=resp.status_code == 400,
            )

    async with async_step("[3/5] Three letters is not the same as a real currency", soft=gaps) as s:
        # The shape check (exactly three letters) is not the documented contract — the DTO
        # calls the field ISO 4217. Without a real lookup, XYZ and QQQ become currencies and
        # every downstream total silently carries a unit nobody can convert or format.
        for value in _CURRENCY_NOT_ISO:
            resp = await sa_deals_client.raw_register_deal(
                make_custom_plan_deal(pid, module, currency=value), expected_status=None
            )
            data = (resp.json() or {}).get("data") or {} if resp.status_code < 300 else {}
            if data.get("_id"):
                created_resources.add(
                    lambda d=data["_id"]: sa_deals_client.raw_update_deal(d, {"status": "lost"})
                )
            s.check(
                f"currency={value!r} (three letters, not ISO 4217)",
                "400 (refused)",
                f"{resp.status_code}"
                + (f", stored currency={data.get('currency')!r}" if data else ""),
                ok=resp.status_code == 400,
            )

    async with async_step("[4/5] When dropped, the key is ABSENT, never null") as s:
        resp = await sa_deals_client.raw_register_deal(
            make_custom_plan_deal(pid, module, currency="US"), expected_status=None
        )
        if resp.status_code < 300:
            data = (resp.json() or {}).get("data") or {}
            deal_id = data.get("_id")
            if deal_id:
                created_resources.add(
                    lambda d=deal_id: sa_deals_client.raw_update_deal(d, {"status": "lost"})
                )
            # Absent, not null: a null would be formatted as a currency by anything
            # doing a simple truthiness check, so the UI cannot tell "unknown" apart.
            s.check(
                "currency key when dropped",
                "<absent from the record>",
                f"currency={data.get('currency')!r}" if "currency" in data else "<absent>",
                ok="currency" not in data,
            )
        else:
            logger.info(
                "the BE now refuses 'US' ({}) — the drop path no longer exists", resp.status_code
            )

    async with async_step("[5/5] An empty currency is refused outright") as s:
        resp = await sa_deals_client.raw_register_deal(
            make_custom_plan_deal(pid, module, currency=""), expected_status=None
        )
        # `currency` is a required field of CreateDealDto.
        s.check("HTTP status (currency='')", 400, resp.status_code)

    assert not gaps, "Deal currency validation gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every malformed currency code is refused rather than silently dropped")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_registration_pipeline_040(
    sa_deals_client, seeded_partner, created_resources
):
    """PARTNER_API_DEAL_REGISTRATION_PIPELINE_040: the deal currency is immutable after registration.

    The currency decides what every amount on the deal MEANS, so letting it change later
    would silently re-denominate a signed contract — the same ₫/$ confusion PR #148 set out
    to end. `UpdateDealDto` therefore has no `currency` field at all: a body carrying only
    that is refused "No editable fields provided", and the stored code must be untouched
    afterwards. Proving the value did not move matters more than the status code: a request
    can be refused and still have written something.
    """
    gaps: list[str] = []

    async with async_step("[1/4] Setup: a deal registered in its plan's currency"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        stored = await sa_deals_client.get_plan_currency(plan_id)
        other = next(c for c in _CURRENCY_POOL if c != stored)
        # No `currency` in the payload: the catalog plan decides it (2026-10-20 contract).
        deal = (await sa_deals_client.register_deal(make_deal(pid, plan_id))).data
        deal_id = deal["_id"]
        created_resources.add(lambda: sa_deals_client.raw_update_deal(deal_id, {"status": "lost"}))
        assert deal.get("currency") == stored, (
            f"setup stored {deal.get('currency')!r}, not {stored}"
        )
        logger.info("SETUP: deal={} currency={} (PATCH will try {})", deal_id, stored, other)

    async with async_step("[2/4] A body of only `currency` is refused", soft=gaps) as s:
        # The currency is documented as immutable after registration.
        for value in (other, other.lower()):
            resp = await sa_deals_client.raw_update_deal(
                deal_id, {"currency": value}, expected_status=None
            )
            s.check(
                f"PATCH currency={value!r}",
                "4xx (refused)",
                resp.status_code,
                ok=300 <= resp.status_code < 500,
            )

    async with async_step("[3/4] The stored currency is unchanged") as s:
        read = (await sa_deals_client.get_deal(deal_id)).data
        # Rejected request but a moved value would re-denominate the contract.
        s.check("stored currency after the refused PATCH", stored, read.get("currency"))

    async with async_step(
        "[4/4] Currency does not ride along with an editable field", soft=gaps
    ) as s:
        # A PATCH that IS valid must not smuggle the currency through alongside it —
        # the unrecognised field must be stripped, not applied.
        resp = await sa_deals_client.raw_update_deal(
            deal_id,
            {"notes": "QA-AUTO immutability probe", "currency": other},
            expected_status=None,
        )
        after = (await sa_deals_client.get_deal(deal_id)).data
        s.check(
            f"stored currency after a mixed PATCH (HTTP {resp.status_code})",
            stored,
            after.get("currency"),
        )

    assert not gaps, "Deal currency immutability gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the deal currency cannot be changed after registration")
