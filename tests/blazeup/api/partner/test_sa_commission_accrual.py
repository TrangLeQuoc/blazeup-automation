"""Partner commissions — accrual from a (simulated) client payment, then approve and pay.

    PARTNER_API_COMMISSIONS_PAYOUTS_025 — a payment on a won Referral client accrues ONE
        commission (rate × amount); a repeated invoice, a payment outside the 12-month window
        and a payment for a tenant with no won deal accrue nothing; mark-paid needs approval;
        approve → paid.
    PARTNER_API_COMMISSIONS_PAYOUTS_011 — a payment on a won RESELLER client accrues nothing
        (G5 Q8/Q28: resellers earn margin, never commission).
    PARTNER_API_COMMISSIONS_PAYOUTS_010 — the SA claws back a PAID commission (manual); not PAID
        → 400, more than the net → 400, a second clawback → 400.
    PARTNER_API_COMMISSIONS_PAYOUTS_003 — the partner disputes its own ACCRUED commission on the
        portal; again → 409, blank reason → 400, another partner's → not found, PAID → 400.
    PARTNER_API_COMMISSIONS_PAYOUTS_026 — an approver REJECTS a chained commission → disputed
        (only an approver on the chain may); the SA disputes an APPROVED one; again → 409.
    PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_006 — two in-window payments (different
        invoices, different amounts) on the same won client accrue TWO separate ACCRUED rows at
        the SAME flat deal-stamped rate; the first row is not touched by the second payment.

The trigger is the BE's temporary test tool ``POST /v1/sa/admin/test-payment-event`` (since
2026-10-16), which publishes ``payment.gateway.payment.succeeded`` for the accrual consumer.
It accepts only the internal ``x-api-key`` (``SA_INTERNAL_API_KEY``); without it both TCs are
BLOCKED in setup.

The paying client is an EXISTING won Referral deal of the fixed Referral partner (fixture
``won_referral_deal``, rules in its docstring) — nothing is created per run. Since 2026-11-05:
a freshly won deal takes ~20-28 min to be resolved (BUG-API-060), which kept both TCs BLOCKED.
The commissions a run accrues stay on that deal (one PAID + one ACCRUED control per _025 run).

Accrual is asynchronous (Kafka), so an ABSENT row is proven with a control payment: the
negative events are published first, then one valid payment on the same won tenant; once the
control row appears, the earlier events have been consumed. Money fields hold whole units of
the row currency (ADR 029); only ``amountMinorUnits`` on the request is in cents.
"""

import asyncio
import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest
import pytest_asyncio
from loguru import logger

from api_clients.blazeup.admin.partner.sa_commissions_client import SaCommissionsClient
from utils.log_helper import async_step

# 1,200.00 USD — the gateway sends minor units; the commission basis is the whole amount.
_AMOUNT_MINOR = 120_000
_AMOUNT_WHOLE = 1_200
_CURRENCY = "USD"
# The consumer runs behind Kafka; a row has appeared within a few seconds in practice.
_ACCRUAL_TIMEOUT_S = 90
_POLL_S = 3
# COMMISSION_ELIGIBILITY_WINDOW_MONTHS defaults to 12 — 400 days is safely outside it.
_OUTSIDE_WINDOW = timedelta(days=400)


@pytest_asyncio.fixture
async def commissions_approver_client(settings, approver_login):
    """SA Commissions client as the QA approver — the account the approval chain names."""
    if approver_login.blocked_reason:
        pytest.skip(f"BLOCKED: QA approver unavailable — {approver_login.blocked_reason}")
    client = SaCommissionsClient(
        str(settings.api_base_url),
        token=approver_login.token,
        max_response_time_ms=settings.default_response_time_ms * 5,
        app_origin=str(settings.base_url),
    )
    yield client
    await client.close()


def _invoice(tag: str) -> str:
    return f"qa-auto-{tag}-{uuid.uuid4().hex[:10]}"


def _payment(
    tenant_id: str,
    invoice_id: str,
    occurred_at: datetime | None = None,
    amount_minor: int = _AMOUNT_MINOR,
) -> dict:
    when = occurred_at or datetime.now(UTC)
    return {
        "tenantId": tenant_id,
        "amountMinorUnits": amount_minor,
        "currency": _CURRENCY,
        "invoiceId": invoice_id,
        "transactionId": f"txn-{invoice_id}",
        "occurredAt": when.isoformat().replace("+00:00", "Z"),
    }


async def _pay(commissions, settings, body: dict) -> int:
    resp = await commissions.simulate_payment_event(body, api_key=settings.sa_internal_api_key)
    return resp.status_code


async def _deal_rows(commissions, deal_id: str) -> list[dict]:
    return (await commissions.list_commissions(deal_id=deal_id, limit=50)).data


async def _wait_invoice(commissions, deal_id: str, invoice_id: str) -> list[dict]:
    """Rows of *deal_id* carrying *invoice_id*, polled until one appears or the timeout."""
    deadline = time.perf_counter() + _ACCRUAL_TIMEOUT_S
    while True:
        rows = [
            r for r in await _deal_rows(commissions, deal_id) if r.get("invoiceId") == invoice_id
        ]
        if rows or time.perf_counter() >= deadline:
            return rows
        await asyncio.sleep(_POLL_S)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_025(
    settings,
    won_referral_deal,
    sa_commissions_client,
    commissions_approver_client,
    approver_user_id,
):
    """PARTNER_API_COMMISSIONS_PAYOUTS_025: a client payment accrues one commission; approve → paid.

    G5 Q16: a referral partner earns a percentage of EACH payment received for the first 12
    months. Positive path plus its counterparts in one run (idempotent invoice, outside the
    window, no won deal, pay before approve) — they all need the same won client, which is an
    existing deal of the Referral partner (``won_referral_deal``), BLOCKED in setup if none fits.
    """
    deal_id, tenant_id = won_referral_deal["deal_id"], won_referral_deal["tenant_id"]
    rate = won_referral_deal["rate"]
    inv_a, inv_c, inv_d, inv_e = (_invoice(t) for t in ("a", "window", "ghost", "control"))

    async with async_step("[1/7] Simulate a 1,200 USD payment on the won client") as s:
        s.check(
            "test-payment-event",
            200,
            await _pay(sa_commissions_client, settings, _payment(tenant_id, inv_a)),
        )

    async with async_step("[2/7] One ACCRUED commission = rate × amount") as s:
        rows = await _wait_invoice(sa_commissions_client, deal_id, inv_a)
        s.check("rows for the invoice", 1, len(rows))
        row = rows[0] if rows else {}
        s.check("status", "accrued", row.get("status"))
        s.check("currency", _CURRENCY, row.get("currency"))
        s.check("basisCents (whole units)", _AMOUNT_WHOLE, row.get("basisCents"))
        s.check("rate (stamped at approval)", rate, row.get("rate"))
        expected_gross = round(_AMOUNT_WHOLE * float(rate or 0))
        s.check("grossAmountCents", expected_gross, row.get("grossAmountCents"))
        commission_id = row.get("_id")
        assert commission_id, "no commission row to continue with"

    async with async_step(
        "[3/7] Re-send the same invoice, a payment outside the window, a payment for a tenant "
        "with no won deal, then a control payment"
    ) as s:
        outside = (
            datetime.fromisoformat(str(won_referral_deal["go_live_at"]).replace("Z", "+00:00"))
            + _OUTSIDE_WINDOW
        )
        sends = {
            "same invoice again": _payment(tenant_id, inv_a),
            "outside the 12-month window": _payment(tenant_id, inv_c, occurred_at=outside),
            "tenant with no won deal": _payment(f"qa-ghost-{uuid.uuid4().hex[:8]}", inv_d),
            "control payment": _payment(tenant_id, inv_e),
        }
        for label, body in sends.items():
            s.check(
                f"test-payment-event ({label})",
                200,
                await _pay(sa_commissions_client, settings, body),
            )

    async with async_step("[4/7] Only the control accrued; nothing else was written") as s:
        control = await _wait_invoice(sa_commissions_client, deal_id, inv_e)
        s.check("control payment accrued", 1, len(control))
        by_invoice = [r.get("invoiceId") for r in await _deal_rows(sa_commissions_client, deal_id)]
        s.check("rows for the repeated invoice", 1, by_invoice.count(inv_a))
        s.check("rows for the out-of-window payment", 0, by_invoice.count(inv_c))
        recent = (await sa_commissions_client.list_commissions(limit=50)).data
        ghost = [r for r in recent if r.get("invoiceId") == inv_d]
        s.check("rows for the tenant with no won deal", 0, len(ghost))

    async with async_step("[5/7] mark-paid before approval is refused") as s:
        resp = await sa_commissions_client.mark_commission_paid(
            commission_id, payment_ref=f"qa-{inv_a}", expected_status=None
        )
        s.check("HTTP status (mark-paid while accrued)", 400, resp.status_code)

    async with async_step("[6/7] The assigned approver approves the commission") as s:
        await sa_commissions_client.set_approval_config(
            commission_id, required_approvers=1, approvers=[approver_user_id]
        )
        resp = await commissions_approver_client.approve_commission(
            commission_id, notes="QA-AUTO approve", expected_status=None
        )
        s.check(
            "HTTP status (approve)",
            "200 | 201",
            resp.status_code,
            ok=resp.status_code in (200, 201),
        )
        current = (await sa_commissions_client.get_commission(commission_id)).json().get(
            "data"
        ) or {}
        s.check("status after approve", "approved", current.get("status"))

    async with async_step("[7/7] mark-paid with a payment reference → paid") as s:
        ref = f"qa-ref-{uuid.uuid4().hex[:8]}"
        resp = await sa_commissions_client.mark_commission_paid(
            commission_id, payment_ref=ref, expected_status=None
        )
        s.check(
            "HTTP status (mark-paid)",
            "200 | 201",
            resp.status_code,
            ok=resp.status_code in (200, 201),
        )
        current = (await sa_commissions_client.get_commission(commission_id)).json().get(
            "data"
        ) or {}
        s.check("status after mark-paid", "paid", current.get("status"))
        s.check("paymentRef", ref, current.get("paymentRef"))

    logger.info(
        "RESULT: commission {} accrued → approved → paid on deal {}", commission_id, deal_id
    )


# Second payment of _006: a different amount (800.00 USD), so "same rate" cannot be a coincidence
# of the same basis.
_AMOUNT2_MINOR = 80_000
_AMOUNT2_WHOLE = 800
_SENSITIVE = ("password", "token", "secret", "apikey", "api_key")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_tenant_provisioning_attribution_006(
    settings, won_referral_deal, sa_commissions_client
):
    """PARTNER_API_TENANT_PROVISIONING_ATTRIBUTION_006: 2nd in-window payment → 2nd row, same rate.

    Re-scoped 2026-11-30 (v1 has no NN/EN/EE bands — LLD commission-recurring-accrual §13): the
    billing cadence produces one ACCRUED row per payment (§7.1), every row at the ONE flat rate
    stamped on the deal at approval. Two payments with different invoices and amounts on the
    same won Referral client (``won_referral_deal``) → two rows, same rate, each gross = rate ×
    its own payment; the first row is unchanged by the second. Negatives (same invoice again,
    outside the window, no won deal) and the repeat-invoice idempotency are _025's steps 3-4.
    Both rows are left ACCRUED on the shared deal (as _025's control row).
    """
    deal_id, tenant_id = won_referral_deal["deal_id"], won_referral_deal["tenant_id"]
    rate = won_referral_deal["rate"]
    partner_id = won_referral_deal["partner_id"]
    inv_1, inv_2 = _invoice("pay1"), _invoice("pay2")
    gaps: list[str] = []
    logger.info(
        "SETUP: won Referral deal {} → tenant {}, stamped rate {}", deal_id, tenant_id, rate
    )

    async with async_step("[1/5] First payment (1,200 USD) on the won client", soft=gaps) as s:
        s.check(
            "test-payment-event (1st)",
            200,
            await _pay(sa_commissions_client, settings, _payment(tenant_id, inv_1)),
        )

    async with async_step("[2/5] One ACCRUED row for it = rate × 1,200", soft=gaps) as s:
        rows1 = await _wait_invoice(sa_commissions_client, deal_id, inv_1)
        s.check("rows for the 1st invoice", 1, len(rows1))
        first = rows1[0] if rows1 else {}
        s.check("status", "accrued", first.get("status"))
        s.check("rate (deal-stamped)", rate, first.get("rate"))
        s.check("basisCents (whole units)", _AMOUNT_WHOLE, first.get("basisCents"))
        s.check(
            "grossAmountCents",
            round(_AMOUNT_WHOLE * float(rate or 0)),
            first.get("grossAmountCents"),
        )
        assert first.get("_id"), "no commission row for the first payment — cannot continue"

    async with async_step(
        "[3/5] Second payment (800 USD, new invoice) on the same client", soft=gaps
    ) as s:
        s.check(
            "test-payment-event (2nd)",
            200,
            await _pay(
                sa_commissions_client,
                settings,
                _payment(tenant_id, inv_2, amount_minor=_AMOUNT2_MINOR),
            ),
        )

    async with async_step(
        "[4/5] A SEPARATE ACCRUED row at the SAME rate = rate × 800", soft=gaps
    ) as s:
        rows2 = await _wait_invoice(sa_commissions_client, deal_id, inv_2)
        s.check("rows for the 2nd invoice", 1, len(rows2))
        second = rows2[0] if rows2 else {}
        s.check("a new row (_id differs)", True, second.get("_id") not in (None, first.get("_id")))
        s.check("status", "accrued", second.get("status"))
        s.check("rate = the 1st row's rate (flat, no band)", first.get("rate"), second.get("rate"))
        s.check("basisCents (whole units)", _AMOUNT2_WHOLE, second.get("basisCents"))
        s.check(
            "grossAmountCents",
            round(_AMOUNT2_WHOLE * float(rate or 0)),
            second.get("grossAmountCents"),
        )
        for field in ("dealId", "partnerId", "currency"):
            s.check(f"{field} = the 1st row's", first.get(field), second.get(field))
        s.check("dealId", deal_id, str(second.get("dealId")))
        s.check("partnerId", partner_id, str(second.get("partnerId")))
        s.check(
            "grossAmountCents is a number",
            True,
            isinstance(second.get("grossAmountCents"), int | float),
        )
        leaked = [k for k in second if any(x in k.lower() for x in _SENSITIVE)]
        s.check("no sensitive field", [], leaked)

    async with async_step("[5/5] The first row is unchanged by the second payment", soft=gaps) as s:
        again = [
            r
            for r in await _deal_rows(sa_commissions_client, deal_id)
            if r.get("invoiceId") == inv_1
        ]
        s.check("rows for the 1st invoice", 1, len(again))
        now = again[0] if again else {}
        for field in ("_id", "status", "rate", "basisCents", "grossAmountCents"):
            s.check(f"1st row {field}", first.get(field), now.get(field))

    assert not gaps, "\n".join(gaps)
    logger.info(
        "RESULT: deal {} accrued 2 separate rows ({} / {}) at the same rate {}",
        deal_id,
        first.get("_id"),
        second.get("_id"),
        rate,
    )


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_011(
    settings, won_referral_deal, sa_commissions_client, sa_deals_client
):
    """PARTNER_API_COMMISSIONS_PAYOUTS_011: a payment on a won RESELLER client accrues nothing.

    G5 Q8/Q28: a reseller earns the wholesale margin, never a commission. Uses a won reseller
    deal that already exists on staging (the shared Channel partner's E2E wins) — paying on it
    writes nothing, so no extra tenant is provisioned. BLOCKED when none exists yet.
    """
    async with async_step("Setup: a WON reseller deal with a provisioned tenant") as s:
        resp = await sa_deals_client.list_deals(
            params={"status": "won", "dealType": "reseller", "limit": 50}
        )
        reseller = next((d for d in resp.json().get("data") or [] if d.get("wonTenantId")), None)
        if reseller is None:
            pytest.skip("BLOCKED: no WON reseller deal with a tenant on staging to pay for")
        reseller_id, reseller_tenant = reseller["_id"], reseller["wonTenantId"]
        s.check("reseller deal", "<won, tenant>", f"{reseller_id} → {reseller_tenant}", ok=True)

    async with async_step("[1/3] Record the reseller deal's commission rows") as s:
        before = len(await _deal_rows(sa_commissions_client, reseller_id))
        s.check("rows before", "<recorded>", before, ok=True)

    inv_r, inv_k = _invoice("reseller"), _invoice("control")
    async with async_step("[2/3] Pay on the reseller client, then a control payment") as s:
        s.check(
            "test-payment-event (reseller client)",
            200,
            await _pay(sa_commissions_client, settings, _payment(reseller_tenant, inv_r)),
        )
        s.check(
            "test-payment-event (control)",
            200,
            await _pay(
                sa_commissions_client, settings, _payment(won_referral_deal["tenant_id"], inv_k)
            ),
        )

    async with async_step("[3/3] The control accrued; the reseller payment did not") as s:
        control = await _wait_invoice(sa_commissions_client, won_referral_deal["deal_id"], inv_k)
        s.check("control payment accrued", 1, len(control))
        rows = await _deal_rows(sa_commissions_client, reseller_id)
        s.check("reseller deal rows (unchanged)", before, len(rows))
        s.check(
            "rows for the reseller payment",
            0,
            sum(1 for r in rows if r.get("invoiceId") == inv_r),
        )

    logger.info("RESULT: no commission on reseller deal {}", reseller_id)


# ── Status transitions on accrued commissions (_010 / _003 / _026) ──────────────────────────
# Each TC accrues its own commission(s) on the won Referral client, then drives them through
# the SA / portal transition endpoints. Transition rules (BE 2026-11-04, origin/v26):
# approve from earned/accrued/pending_approval; mark-paid from approved; clawback from paid;
# dispute from earned/accrued/pending_approval/approved/clawback; reject → disputed.

_OK = (200, 201)
# Well-formed ObjectId that names no commission.
_GHOST_COMMISSION_ID = "000000000000000000000000"


async def _accrue(commissions, settings, won: dict, tag: str) -> dict:
    """Pay once on the won client and return the ACCRUED commission row it produced."""
    inv = _invoice(tag)
    code = await _pay(commissions, settings, _payment(won["tenant_id"], inv))
    assert code == 200, f"test-payment-event answered {code}"
    rows = await _wait_invoice(commissions, won["deal_id"], inv)
    assert len(rows) == 1 and rows[0].get("status") == "accrued", (
        f"no single ACCRUED row for invoice {inv}: {[r.get('status') for r in rows]}"
    )
    return rows[0]


async def _status(commissions, commission_id: str) -> dict:
    return (await commissions.get_commission(commission_id)).json().get("data") or {}


async def _approve(commissions, approver, approver_user_id: str, commission_id: str) -> int:
    """Pin a 1-approver chain (the QA approver) and let that approver approve."""
    await commissions.set_approval_config(
        commission_id, required_approvers=1, approvers=[approver_user_id]
    )
    resp = await approver.approve_commission(
        commission_id, notes="QA-AUTO approve", expected_status=None
    )
    return resp.status_code


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_010(
    settings,
    won_referral_deal,
    sa_commissions_client,
    commissions_approver_client,
    approver_user_id,
):
    """PARTNER_API_COMMISSIONS_PAYOUTS_010: the SA claws back a PAID commission.

    Re-scoped 2026-11-05 to the MANUAL clawback (``POST /v1/sa/commissions/{id}/clawback``): the
    v1 automatic clawback is refund-driven and the BE's test tool publishes no refund. Positive
    path plus its counterparts on the same commission: not PAID yet → 400, more than the net
    amount → 400, a second clawback → 400 (it is no longer PAID).
    """
    commissions = sa_commissions_client
    async with async_step("Setup: one ACCRUED commission on the won Referral client"):
        row = await _accrue(commissions, settings, won_referral_deal, "claw")
        cid, net = row["_id"], row.get("netAmountCents")
        logger.info("SETUP: commission {} accrued, net {} {}", cid, net, row.get("currency"))

    async with async_step("[1/5] Clawback while ACCRUED (not paid) is refused") as s:
        resp = await commissions.clawback_commission(cid, reason="QA-AUTO clawback too early")
        s.check("HTTP status (clawback an accrued row)", 400, resp.status_code)
        s.check("status unchanged", "accrued", (await _status(commissions, cid)).get("status"))

    async with async_step("[2/5] Approve, then mark paid → PAID") as s:
        code = await _approve(commissions, commissions_approver_client, approver_user_id, cid)
        s.check("HTTP status (approve)", "200 | 201", code, ok=code in _OK)
        resp = await commissions.mark_commission_paid(
            cid, payment_ref=f"qa-ref-{uuid.uuid4().hex[:8]}", expected_status=None
        )
        s.check(
            "HTTP status (mark-paid)", "200 | 201", resp.status_code, ok=resp.status_code in _OK
        )
        s.check("status", "paid", (await _status(commissions, cid)).get("status"))

    async with async_step("[3/5] Clawback more than the net amount is refused") as s:
        resp = await commissions.clawback_commission(
            cid, reason="QA-AUTO clawback over the net", clawback_amount=int(net or 0) + 1
        )
        s.check("HTTP status (amount > net)", 400, resp.status_code)
        s.check("status unchanged", "paid", (await _status(commissions, cid)).get("status"))

    async with async_step("[4/5] Clawback with a reason → CLAWBACK, the whole net amount") as s:
        reason = f"QA-AUTO clawback {uuid.uuid4().hex[:6]}"
        resp = await commissions.clawback_commission(cid, reason=reason)
        s.check("HTTP status (clawback)", "200 | 201", resp.status_code, ok=resp.status_code in _OK)
        after = await _status(commissions, cid)
        s.check("status", "clawback", after.get("status"))
        s.check("clawbackAmountCents (whole units)", net, after.get("clawbackAmountCents"))
        s.check("clawbackReason", reason, after.get("clawbackReason"))

    async with async_step("[5/5] A second clawback is refused (no longer PAID)") as s:
        # 400, not 409: the BE checks "is it PAID" before the swap; its 409 is only for two
        # clawbacks racing each other (CLAWBACK_CONFLICT_FROM, origin/v26 2026-11-04).
        resp = await commissions.clawback_commission(cid, reason="QA-AUTO clawback again")
        s.check("HTTP status (clawback twice)", 400, resp.status_code)
        msg = str(resp.json().get("message") or "")
        s.check("message", "<names PAID>", msg, ok="PAID" in msg)
        s.check("status unchanged", "clawback", (await _status(commissions, cid)).get("status"))

    logger.info("RESULT: commission {} paid → clawed back ({})", cid, net)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_003(
    settings,
    won_referral_deal,
    referral_portal,
    sa_commissions_client,
    commissions_approver_client,
    approver_user_id,
):
    """PARTNER_API_COMMISSIONS_PAYOUTS_003: the partner disputes its own commission on the portal.

    Unblocked 2026-11-05: a real commission now accrues through the BE's test tool. Positive
    path plus counterparts: a second dispute → 409, a blank reason → 400, another partner's
    commission → not found (and untouched), a PAID commission → 400. Step 4 soft-collects.
    """
    portal, portal_partner_id, _uid = referral_portal
    commissions = sa_commissions_client
    if str(portal_partner_id) != str(won_referral_deal["partner_id"]):
        pytest.skip(
            f"BLOCKED: the Referral login belongs to partner {portal_partner_id}, not to "
            f"test_members.referral.partner_id {won_referral_deal['partner_id']} — fix config.yaml"
        )

    async with async_step("Setup: two ACCRUED commissions and one PAID on the won client"):
        target = (await _accrue(commissions, settings, won_referral_deal, "dispute"))["_id"]
        blank = (await _accrue(commissions, settings, won_referral_deal, "blank"))["_id"]
        paid = (await _accrue(commissions, settings, won_referral_deal, "paid"))["_id"]
        code = await _approve(commissions, commissions_approver_client, approver_user_id, paid)
        assert code in _OK, f"approve answered {code}"
        await commissions.mark_commission_paid(
            paid, payment_ref=f"qa-ref-{uuid.uuid4().hex[:8]}", expected_status=_OK
        )
        logger.info("SETUP: accrued {} + {}, paid {}", target, blank, paid)

    async with async_step("[1/5] The partner disputes its ACCRUED commission → DISPUTED") as s:
        reason = f"QA-AUTO portal dispute {uuid.uuid4().hex[:6]}"
        resp = await portal.dispute_commission(target, reason=reason)
        s.check("HTTP status (dispute)", "200 | 201", resp.status_code, ok=resp.status_code in _OK)
        s.check("status in the response", "disputed", (resp.json().get("data") or {}).get("status"))
        after = await _status(commissions, target)
        s.check("status (SA read)", "disputed", after.get("status"))
        s.check("disputeReason", reason, after.get("disputeReason"))

    async with async_step("[2/5] Disputing it again is a conflict") as s:
        resp = await portal.dispute_commission(target, reason="QA-AUTO dispute again")
        s.check("HTTP status (dispute twice)", 409, resp.status_code)

    async with async_step("[3/5] A blank reason is refused, the commission untouched") as s:
        resp = await portal.dispute_commission(blank, reason="   ")
        s.check("HTTP status (blank reason)", 400, resp.status_code)
        s.check("status unchanged", "accrued", (await _status(commissions, blank)).get("status"))

    gaps: list[str] = []
    async with async_step(
        "[4/5] Another partner's commission is not found and untouched", soft=gaps
    ) as s:
        recent = (await commissions.list_commissions(limit=50)).data
        foreign = next(
            (
                r
                for r in recent
                if str(r.get("partnerId")) != str(portal_partner_id)
                and r.get("status") in ("accrued", "approved")
            ),
            None,
        )
        ghost = await portal.dispute_commission(_GHOST_COMMISSION_ID, reason="QA-AUTO ghost")
        s.check("HTTP status (an id that does not exist)", 404, ghost.status_code)
        if foreign is None:
            s.check("another partner's open commission", "<found>", "<none on staging>", ok=True)
        else:
            resp = await portal.dispute_commission(foreign["_id"], reason="QA-AUTO cross-partner")
            s.check("HTTP status (another partner's)", 404, resp.status_code)
            s.check(
                "same answer as a ghost id (no existence oracle)",
                ghost.status_code,
                resp.status_code,
            )
            s.check(
                "its status unchanged",
                foreign.get("status"),
                (await _status(commissions, foreign["_id"])).get("status"),
            )

    async with async_step("[5/5] A PAID commission cannot be disputed") as s:
        resp = await portal.dispute_commission(paid, reason="QA-AUTO dispute a paid row")
        s.check("HTTP status (dispute paid)", 400, resp.status_code)
        s.check("status unchanged", "paid", (await _status(commissions, paid)).get("status"))

    assert not gaps, "Portal dispute gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: partner disputed commission {}", target)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_026(
    settings,
    won_referral_deal,
    sa_commissions_client,
    commissions_approver_client,
    approver_user_id,
):
    """PARTNER_API_COMMISSIONS_PAYOUTS_026: an approver rejects a commission; the SA disputes one.

    Reject has no status of its own: it moves a chained commission to DISPUTED, and only an
    approver on the chain may do it (anyone else → 403). The SA can also dispute an APPROVED
    commission; a second dispute → 409. "Reject without a chain → 400" is not covered: every
    commission is born with a chain from the global approval rule.
    """
    commissions = sa_commissions_client
    async with async_step("Setup: two ACCRUED commissions on the won Referral client"):
        rejected = (await _accrue(commissions, settings, won_referral_deal, "reject"))["_id"]
        disputed = (await _accrue(commissions, settings, won_referral_deal, "sadispute"))["_id"]
        logger.info("SETUP: accrued {} + {}", rejected, disputed)

    async with async_step(
        "[1/5] With a chain of the QA approver, another SA user may not reject"
    ) as s:
        # Every commission is born with a 1-approver chain from the global approval rule (the
        # automation's SA user on 2026-11-05), so "reject without a chain → 400" cannot be set
        # up on staging; the chain is re-pinned to the QA approver instead.
        await commissions.set_approval_config(
            rejected, required_approvers=1, approvers=[approver_user_id]
        )
        resp = await commissions.reject_commission(rejected, reason="QA-AUTO reject not mine")
        s.check("HTTP status (not on the chain)", 403, resp.status_code)
        s.check("status unchanged", "accrued", (await _status(commissions, rejected)).get("status"))

    async with async_step("[2/5] The approver rejects with a reason → DISPUTED") as s:
        reason = f"QA-AUTO reject {uuid.uuid4().hex[:6]}"
        resp = await commissions_approver_client.reject_commission(rejected, reason=reason)
        s.check("HTTP status (reject)", "200 | 201", resp.status_code, ok=resp.status_code in _OK)
        after = await _status(commissions, rejected)
        s.check("status", "disputed", after.get("status"))
        s.check("disputeReason", reason, after.get("disputeReason"))
        steps = [st.get("decision") for st in after.get("approvalChain") or []]
        s.check("chain decision", "rejected", steps, ok="rejected" in steps)

    async with async_step("[3/5] The other commission is approved → APPROVED") as s:
        code = await _approve(commissions, commissions_approver_client, approver_user_id, disputed)
        s.check("HTTP status (approve)", "200 | 201", code, ok=code in _OK)
        s.check("status", "approved", (await _status(commissions, disputed)).get("status"))

    async with async_step("[4/5] The SA disputes the APPROVED commission → DISPUTED") as s:
        reason = f"QA-AUTO SA dispute {uuid.uuid4().hex[:6]}"
        resp = await commissions.dispute_commission(disputed, reason=reason)
        s.check("HTTP status (dispute)", "200 | 201", resp.status_code, ok=resp.status_code in _OK)
        after = await _status(commissions, disputed)
        s.check("status", "disputed", after.get("status"))
        s.check("disputeReason", reason, after.get("disputeReason"))

    async with async_step("[5/5] Disputing it again is a conflict") as s:
        resp = await commissions.dispute_commission(disputed, reason="QA-AUTO SA dispute again")
        s.check("HTTP status (dispute twice)", 409, resp.status_code)

    logger.info("RESULT: {} rejected → disputed; {} approved → disputed", rejected, disputed)
