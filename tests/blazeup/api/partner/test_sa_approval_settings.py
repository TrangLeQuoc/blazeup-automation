"""SA approval settings — the platform-wide approval-chain defaults (API).

    PARTNER_API_DEAL_APPROVAL_QUEUE_012 — GET the defaults (partner / deal / commission); a
        PUT whose default-approver list does not match its count, or asks for more than 10
        approvers, is refused and changes nothing; a valid PUT is stored and a partner created
        afterwards carries the new default chain. The settings read first are put back.

The settings are GLOBAL — every partner, deal and commission created while the test runs gets
them — so the test changes only the partner rule, never sets 0 approvers (that would let a
creator approve its own record), and restores the snapshot in a finally.
"""

import copy

import pytest
from loguru import logger

from utils.log_helper import async_step

RULES = ("partner", "deal", "commission")


def _body(settings: dict) -> dict:
    """A PUT body from a GET payload (the rules only — updatedBy / updatedAt are server-side)."""
    return {k: copy.deepcopy(settings[k]) for k in RULES}


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_deal_approval_queue_012(
    sa_partners_client, approver_user_id, sa_user_id, seeded_partner
):
    """PARTNER_API_DEAL_APPROVAL_QUEUE_012: approval settings — read, refuse bad input, change.

    Positive + negative + effect in one run; the snapshot is restored in a finally.
    """
    if not (approver_user_id and sa_user_id):
        pytest.skip("BLOCKED: the SA / QA approver user ids could not be read")
    sa = sa_partners_client

    async with async_step("Setup: snapshot the current approval settings"):
        snapshot = (await sa.get_approval_settings()).json().get("data") or {}
        assert all(k in snapshot for k in RULES), f"unexpected settings shape: {snapshot}"
        logger.info("SETUP: snapshot {}", {k: snapshot[k] for k in RULES})
    try:
        async with async_step("[1/5] GET: each rule's default approvers match its count") as s:
            for rule in RULES:
                r = snapshot[rule]
                n, ids = r.get("requiredApprovers"), r.get("defaultApprovers") or []
                s.check(f"{rule}.requiredApprovers in 0..10", "0..10", n, ok=0 <= int(n) <= 10)
                s.check(f"{rule}: defaultApprovers count", n, len(ids))
            deal = snapshot["deal"]
            s.check(
                "deal.conflictResolver",
                "<present>",
                deal.get("conflictResolver"),
                ok="conflictResolver" in deal,
            )
            s.check(
                "deal.markWonApprover",
                "<present>",
                deal.get("markWonApprover"),
                ok="markWonApprover" in deal,
            )

        async with async_step(
            "[2/5] A default-approver list that does not match its count → 400"
        ) as s:
            body = _body(snapshot)
            body["partner"] = {"requiredApprovers": 2, "defaultApprovers": [approver_user_id]}
            resp = await sa.put_approval_settings(body)
            s.check("HTTP status (2 required, 1 given)", 400, resp.status_code)
            now = (await sa.get_approval_settings()).json().get("data") or {}
            s.check("partner rule unchanged", snapshot["partner"], now.get("partner"))

        async with async_step("[3/5] More than 10 required approvers → 400") as s:
            body = _body(snapshot)
            body["partner"] = {"requiredApprovers": 11, "defaultApprovers": [approver_user_id]}
            resp = await sa.put_approval_settings(body)
            s.check("HTTP status (11 required)", 400, resp.status_code)
            now = (await sa.get_approval_settings()).json().get("data") or {}
            s.check("partner rule unchanged", snapshot["partner"], now.get("partner"))

        new_default = approver_user_id
        if (snapshot["partner"].get("defaultApprovers") or [None])[0] == approver_user_id:
            new_default = sa_user_id  # make it a real change either way
        async with async_step(
            "[4/5] A valid change of the partner default approver is stored"
        ) as s:
            body = _body(snapshot)
            body["partner"] = {"requiredApprovers": 1, "defaultApprovers": [new_default]}
            resp = await sa.put_approval_settings(body)
            s.check("HTTP status", "200 | 201", resp.status_code, ok=resp.status_code in (200, 201))
            now = (await sa.get_approval_settings()).json().get("data") or {}
            s.check(
                "partner.defaultApprovers",
                [new_default],
                (now.get("partner") or {}).get("defaultApprovers"),
            )
            s.check("deal rule untouched", snapshot["deal"], now.get("deal"))
            s.check("commission rule untouched", snapshot["commission"], now.get("commission"))
            s.check("updatedBy", sa_user_id, now.get("updatedBy"))

        async with async_step("[5/5] A partner created now carries the new default chain") as s:
            # NOT approved: seeded_partner(approve=False) pins no chain of its own.
            pid = (await seeded_partner()).partner_id
            chain = (await sa.get_partner(pid)).data.get("approvalChain") or []
            approvers = [step.get("approverId") for step in chain]
            s.check("new partner's chain", [new_default], approvers)
    finally:
        resp = await sa.put_approval_settings(_body(snapshot))
        restored = (await sa.get_approval_settings()).json().get("data") or {}
        logger.info(
            "TEARDOWN: settings restored ({}) — equal: {}",
            resp.status_code,
            {k: restored.get(k) for k in RULES} == {k: snapshot[k] for k in RULES},
        )

    logger.info("RESULT: approval settings validated and restored")
