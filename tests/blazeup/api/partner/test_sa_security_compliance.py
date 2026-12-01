"""SA Security & Compliance — audit-trail governance (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_SECURITY_COMPLIANCE_*.

Every SA action must write a well-formed, correlated audit entry. These tests drive a
real SA action and assert the resulting ``GET /v1/sa/audit-logs`` entry. No new client
is needed — the SA action + audit read both live on ``sa_partners_client``.
"""

import asyncio
import re

import pytest
from loguru import logger

from utils.data_factory import make_deal, make_partner
from utils.log_helper import async_step

# Keys that must never appear on an audit entry (no credential material in the trail).
_SENSITIVE = ("password", "token", "secret", "pwd", "credential")
_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE
)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_security_compliance_001(sa_partners_client, seeded_partner):
    """PARTNER_API_SECURITY_COMPLIANCE_001: SA action is audited - entry carries actor, action, reasoning, correlation ID.

    Every SA action must write a well-formed, correlated audit entry. This performs a
    reason-carrying SA action (a tier change with a reason) and asserts the resulting
    audit-log entry captures the four governance fields the requirement names — actor,
    action, reasoning, and a correlation ID — plus a resource reference back to the
    acted-on entity, and leaks no sensitive field.
    """
    async with async_step("Setup: create a partner (the SA action target)"):
        partner = await seeded_partner()
        pid = partner.partner_id
        code = partner.data.get("code")
        reason = f"QA-AUTO SECURITY_COMPLIANCE_001 tier-change reason for {code}"
        logger.info("SETUP: partner {} created; will change tier with reason='{}'", code, reason)

    async with async_step(
        "[1/3] Perform a reason-carrying SA action (change tier with a reason)"
    ) as s:
        resp = await sa_partners_client.change_tier(pid, tier="select", reason=reason)
        s.check("body statusCode", 200, resp.status_code)
        s.check("tier", "select", resp.data.get("tier"))

    async with async_step(
        "[2/3] The action wrote an audit entry (find it, retry for eventual consistency)"
    ) as s:
        entry = None
        for attempt in range(1, 4):
            logs = await sa_partners_client.list_audit_logs(limit=50)
            entry = next(
                (
                    e
                    for e in logs.data
                    if "tier" in str(e.get("action", "")).lower() and pid in str(e)
                ),
                None,
            )
            if entry:
                break
            logger.info("audit entry not visible yet (attempt {}/3), retrying…", attempt)
            await asyncio.sleep(1)
        s.check(
            "audit entry (tier action on partner)",
            "<found within 3 attempts>",
            entry.get("action") if entry else None,
            ok=bool(entry),
        )
        assert entry, "the SA action must write an audit-log entry"  # step 3 reads it

    async with async_step(
        "[3/3] Entry carries actor + action + reasoning + correlationId (+ resource, no leak)"
    ) as s:
        actor = entry.get("actor")
        s.check(
            "actor.type",
            "<present>",
            actor.get("type") if isinstance(actor, dict) else actor,
            ok=isinstance(actor, dict) and bool(actor.get("type")),
        )
        action = entry.get("action")
        s.check("action", "<non-empty string>", action, ok=isinstance(action, str) and bool(action))
        cid = entry.get("correlationId")
        s.check(
            "correlationId", "<UUID>", cid, ok=isinstance(cid, str) and bool(_UUID_RE.match(cid))
        )
        s.check("after.reason", reason, (entry.get("after") or {}).get("reason"))
        s.check("resource.id", str(pid), str((entry.get("resource") or {}).get("id")))
        leaked = [k for k in entry if any(w in str(k).lower() for w in _SENSITIVE)]
        s.check("sensitive keys", "<none>", leaked or "<none>", ok=not leaked)

    logger.info("RESULT: SA action audited with actor/action/reasoning/correlationId")


# Unnecessary / sensitive PII fields the deal-registration DTO does NOT define — a
# data-minimization control must not persist them.
_UNNECESSARY_PII = {
    "prospectSsn": "123-45-6789",
    "prospectDateOfBirth": "1990-01-01",
    "prospectNationalId": "NID-999888777",
    "prospectPassportNumber": "X1234567",
}


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_security_compliance_002(sa_deals_client, seeded_partner):
    """PARTNER_API_SECURITY_COMPLIANCE_002: prospect data minimization - unnecessary PII is not persisted.

    Data-minimization control: registering a deal with extra, unnecessary PII fields
    that the CreateDealDto does not define (SSN, date of birth, national id, passport)
    must NOT persist them. The BE accepts the request (201) and strips the unknown
    fields (verified 2026-07-22) — the "not persisted" branch of the requirement
    ("unnecessary PII is rejected OR not persisted"). This test asserts none of the
    injected PII fields survive on the stored deal (in the create response AND a
    follow-up GET). No invalid-input negative counterpart (this security check IS the
    unwanted-input scenario; the happy-path register is DEAL_REGISTRATION_PIPELINE_001).
    Idempotency N/A (duplicate register is _022).
    """
    async with async_step("Setup: partner + plan + a deal payload carrying unnecessary PII"):
        partner = await seeded_partner(approve=True)
        pid = partner.partner_id
        plan_id = await sa_deals_client.pick_billing_plan_id()
        payload = make_deal(pid, plan_id, dealType="referral", **_UNNECESSARY_PII)
        logger.info(
            "SETUP: partner {} + deal payload with unnecessary PII: {}",
            partner.data.get("code"),
            sorted(_UNNECESSARY_PII),
        )

    async with async_step("[1/3] Register the deal (with the unnecessary PII fields)") as s:
        resp = await sa_deals_client.register_deal(payload)
        deal_id = resp.deal_id
        s.check("body statusCode", 200, resp.status_code)
        # BE accepts + strips (not rejects), so the deal must still be created.
        s.check("_id", "<assigned by server>", deal_id, ok=bool(deal_id))

    async with async_step(
        "[2/3] The create response persists NONE of the unnecessary PII fields"
    ) as s:
        leaked = [k for k in _UNNECESSARY_PII if k in resp.data]
        s.check("PII fields in create response", "<none>", leaked or "<none>", ok=not leaked)

    async with async_step("[3/3] A follow-up GET confirms the PII is not stored") as s:
        fetched = await sa_deals_client.get_deal(deal_id)
        leaked = [k for k in _UNNECESSARY_PII if k in fetched.data]
        s.check("PII fields on GET", "<none>", leaked or "<none>", ok=not leaked)

    logger.info(
        "RESULT: data minimization verified — {} unnecessary PII field(s) accepted but not persisted",
        len(_UNNECESSARY_PII),
    )
