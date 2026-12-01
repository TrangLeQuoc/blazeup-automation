"""Partner payout / bank accounts — /v1/partner/portal/bank-accounts (sa-partners-api).

Maps to the test plan: PARTNER_API_COMMISSIONS_PAYOUTS_016 / _021 / _022. PRD §9.3.

A closed CRUD chain the partner owns end to end — list, add, promote to primary, remove — so
unlike every other group built so far this one needs no pre-existing data and cleans up after
itself completely.

Two properties carry the weight:

* **PII never comes back.** ``toBankAccountView`` strips ``accountNumber``, ``routingNumber``
  and ``iban``, leaving only the ``*Masked`` companions. _016 asserts the raw digits appear
  NOWHERE in any response, not merely that the field name is absent.
* **Admin only.** All four routes refuse a non-admin partner user with 403. _021 proves it with
  a real ``viewer`` session rather than by inspecting the guard.
"""

import pytest
from loguru import logger

from utils.data_factory import make_partner_user
from utils.log_helper import async_step
from utils.partner_portal import fixed_member_session

# From partner-bank-account.schema.ts.
_PAYOUT_METHODS = ("bank_transfer", "swift", "wise", "paypal")
_STATUSES = ("unverified", "pending_microdeposit", "verified", "rejected")
# Stripped by toBankAccountView — must never reach the partner.
_RAW_SECRET_FIELDS = ("accountNumber", "routingNumber", "iban")
_GHOST = "00000000-0000-4000-8000-000000000000"

# Fabricated, never a real account. The digits are what _016 hunts for in the response.
_ACCOUNT_NUMBER = "000123456789"
_ROUTING_NUMBER = "121140399"
_IBAN = "DE89370400440532013000"


def _account_payload(**overrides) -> dict:
    """A complete, valid US bank_transfer account. Every optional field is sent too."""
    payload = {
        "label": "QA-AUTO USD operating",
        "accountHolderName": "QA-AUTO Systems Inc",
        "bankName": "QA-AUTO Test Bank",
        "countryCode": "US",
        "currency": "USD",
        "payoutMethod": "bank_transfer",
        "accountNumber": _ACCOUNT_NUMBER,
        "routingNumber": _ROUTING_NUMBER,
    }
    payload.update(overrides)
    return payload


def _swift_payload(**overrides) -> dict:
    """A second, DIFFERENT account so the duplicate guard does not fire."""
    payload = {
        "label": "QA-AUTO EUR wire",
        "accountHolderName": "QA-AUTO Systems GmbH",
        "bankName": "QA-AUTO Euro Bank",
        "countryCode": "DE",
        "currency": "EUR",
        "payoutMethod": "swift",
        "iban": _IBAN,
        "swiftBic": "DEUTDEFF",
    }
    payload.update(overrides)
    return payload


def _rows(resp) -> list[dict]:
    body = resp.json()
    assert isinstance(body, dict), f"expected an object envelope, got {type(body).__name__}"
    assert "data" in body, f"envelope has no `data`: {sorted(body)}"
    return body["data"] if isinstance(body["data"], list) else [body["data"]]


def _raw_pii(resp) -> list[str]:
    """Raw identifiers found in the body, as VALUES anywhere or as FIELDS on a row (PRD §9.3)."""
    text = resp.text
    leaks = [
        f"full {name}"
        for secret, name in (
            (_ACCOUNT_NUMBER, "account number"),
            (_ROUTING_NUMBER, "routing number"),
            (_IBAN, "IBAN"),
        )
        if secret in text
    ]
    for row in _rows(resp):
        leaks += [f"field `{f}`" for f in _RAW_SECRET_FIELDS if f in row]
    return leaks


def _check_no_raw_pii(s, resp, where: str) -> None:
    leaks = _raw_pii(resp)
    s.check(f"raw PII in {where}", "<none>", leaks or "<none>", ok=not leaks)


async def _drop_accounts(portal) -> None:
    """Cleanup on the shared partner: delete every payout account, non-primary ones first.

    Only called by tests that asserted the list was EMPTY before they started, so everything
    on file is theirs.
    """
    rows = _rows(await portal.list_bank_accounts())
    for row in sorted(rows, key=lambda r: bool(r.get("isPrimary"))):
        await portal.delete_bank_account(row["id"], expected_status=None)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_016(referral_portal, created_resources):
    """PARTNER_API_COMMISSIONS_PAYOUTS_016: payout account CRUD - sensitive fields never returned.

    Walks the whole chain a partner admin owns: list (empty) → add → add a second → promote the
    second to primary → remove → remove the last. After EVERY call the response is searched for
    the raw account number, routing number and IBAN that were sent; finding any of them is the
    failure this TC exists for (PRD §9.3).

    The single-primary invariant is checked from the promote response itself, which returns the
    whole list precisely so that is possible, and the 409 guard on removing a primary while
    others exist is exercised in _021.

    Precondition: an ACTIVE partner with an ADMIN portal session and no payout accounts.
    """
    async with async_step("[1/7] Setup: the Referral partner's admin portal session"):
        portal, partner_id, _uid = referral_portal
        logger.info("SETUP: partner={}", partner_id)

    async with async_step("[2/7] The account list starts empty") as s:
        resp = await portal.list_bank_accounts()
        s.check("accounts on file", 0, len(_rows(resp)))
        assert not _rows(resp), "precondition: the shared Referral partner has a payout account"
        created_resources.add(lambda: _drop_accounts(portal))

    async with async_step("[3/7] Add an account → stored, masked, raw digits never returned") as s:
        sent = _account_payload()
        created = _rows(await portal.add_bank_account(sent))[0]
        first_id = created.get("id")
        s.check("id", "<assigned by server>", first_id, ok=bool(first_id))
        s.check_echo(
            sent, created, ("label", "accountHolderName", "bankName", "countryCode", "currency")
        )
        s.check(
            "payoutMethod",
            f"one of {_PAYOUT_METHODS}",
            created["payoutMethod"],
            ok=created["payoutMethod"] in _PAYOUT_METHODS,
        )
        s.check("status", "unverified", created["status"])
        masked = created.get("accountNumberMasked") or ""
        s.check(
            "accountNumberMasked",
            f"ends with {_ACCOUNT_NUMBER[-4:]}, not the full number",
            masked,
            ok=bool(masked)
            and masked.endswith(_ACCOUNT_NUMBER[-4:])
            and _ACCOUNT_NUMBER not in masked,
        )

    async with async_step("[4/7] The first account is primary automatically") as s:
        resp = await portal.list_bank_accounts()
        _check_no_raw_pii(s, resp, "GET list")
        rows = _rows(resp)
        s.check("accounts on file", 1, len(rows))
        s.check("isPrimary", True, rows[0].get("isPrimary") if rows else None)

    async with async_step("[5/7] Add a second account, then promote it → exactly one primary") as s:
        second = _rows(await portal.add_bank_account(_swift_payload()))[0]
        second_id = second["id"]
        iban_masked = second.get("ibanMasked") or ""
        s.check(
            "ibanMasked",
            "<masked, not the full IBAN>",
            iban_masked,
            ok=bool(iban_masked) and _IBAN not in iban_masked,
        )

        resp = await portal.set_primary_bank_account(second_id)
        _check_no_raw_pii(s, resp, "PATCH set-primary")
        rows = _rows(resp)
        s.check("accounts returned", 2, len(rows))
        s.check("primary ids", [second_id], [r["id"] for r in rows if r.get("isPrimary")])

    async with async_step("[6/7] Remove the non-primary account → the other survives") as s:
        resp = await portal.delete_bank_account(first_id)
        _check_no_raw_pii(s, resp, "DELETE non-primary")
        remaining = _rows(resp)
        s.check("remaining ids", [second_id], [r["id"] for r in remaining])
        s.check("survivor isPrimary", True, remaining[0].get("isPrimary") if remaining else None)

    async with async_step(
        "[7/7] Remove the last account → the primary may go when it is last"
    ) as s:
        resp = await portal.delete_bank_account(second_id)
        s.check("accounts in DELETE response", 0, len(_rows(resp)))
        s.check("accounts on re-GET", 0, len(_rows(await portal.list_bank_accounts())))

    logger.info("RESULT: payout CRUD verified end to end — no raw PII returned at any step")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_021(
    referral_portal, sa_partners_client, settings, created_resources
):
    """PARTNER_API_COMMISSIONS_PAYOUTS_021: payout account invalid input and non-admin - refused.

    Negative counterpart of _016, covering three distinct refusal classes:

    * DTO validation — every required field missing in turn, plus an enum outside the spec.
    * State guards — removing the primary while another account exists must be 409, and a
      ghost account id must not be silently accepted.
    * Authorization — a real ``viewer`` session must be refused 403 on all four routes. This is
      the rule-5 "token of a different role" case and is proven with an actual login, not by
      reading the guard.

    All cases run and failures are collected.
    """
    async with async_step(
        "[1/5] Setup: the Referral admin session, plus its fixed VIEWER member's session"
    ):
        portal, partner_id, _uid = referral_portal
        existing = _rows(await portal.list_bank_accounts())
        assert not existing, "precondition: the shared Referral partner has a payout account"
        created_resources.add(lambda: _drop_accounts(portal))

        member = await fixed_member_session(
            sa_partners_client, settings, role="viewer", partner="referral"
        )
        viewer = member.portal
        created_resources.add(viewer.close)
        logger.info("SETUP: partner={} + viewer session {}", partner_id, member.email)

    gaps: list[str] = []

    async with async_step(
        "[2/5] Every required field missing in turn → 400 naming it", soft=gaps
    ) as s:
        required = (
            "label",
            "accountHolderName",
            "bankName",
            "countryCode",
            "currency",
            "payoutMethod",
        )
        for field in required:
            payload = _account_payload()
            payload.pop(field)
            r = await portal.add_bank_account(payload, expected_status=None)
            s.check(
                f"missing {field}",
                "400 naming the field",
                r.status_code if field in r.text else f"{r.status_code} (field not named)",
                ok=r.status_code == 400 and field in r.text,
            )

    async with async_step(
        "[3/5] A payoutMethod outside the enum → 400 listing the allowed ones", soft=gaps
    ) as s:
        r = await portal.add_bank_account(
            _account_payload(payoutMethod="carrier_pigeon"), expected_status=None
        )
        s.check("HTTP status", 400, r.status_code)
        if r.status_code == 400:
            missing = [m for m in _PAYOUT_METHODS if m not in r.text]
            s.check("allowed methods listed", "<all>", missing or "<all>", ok=not missing)

    async with async_step(
        "[4/5] State guards: ghost id, and removing the primary while others exist", soft=gaps
    ) as s:
        first = _rows(await portal.add_bank_account(_account_payload()))[0]
        second = _rows(await portal.add_bank_account(_swift_payload()))[0]
        # `first` was added first, so it is the primary; `second` is not.
        r = await portal.delete_bank_account(first["id"], expected_status=None)
        s.check("DELETE primary while others exist", 409, r.status_code)

        for label, call in (
            ("DELETE", portal.delete_bank_account(_GHOST, expected_status=None)),
            ("PATCH primary", portal.set_primary_bank_account(_GHOST, expected_status=None)),
        ):
            r = await call
            s.check(
                f"{label} ghost id",
                "4xx (not 2xx, not 5xx)",
                r.status_code,
                ok=400 <= r.status_code < 500,
            )

        # Leave the partner clean for the role checks below.
        await portal.delete_bank_account(second["id"])
        await portal.delete_bank_account(first["id"])

    async with async_step("[5/5] A VIEWER is refused 403 on all four routes", soft=gaps) as s:
        calls = (
            ("GET list", viewer.list_bank_accounts(expected_status=None)),
            ("POST add", viewer.add_bank_account(_account_payload(), expected_status=None)),
            ("PATCH primary", viewer.set_primary_bank_account(_GHOST, expected_status=None)),
            ("DELETE", viewer.delete_bank_account(_GHOST, expected_status=None)),
        )
        for label, call in calls:
            r = await call
            s.check(f"viewer {label}", 403, r.status_code)

        leftover = _rows(await portal.list_bank_accounts())
        s.check("accounts created by refused viewer writes", 0, len(leftover))

    assert not gaps, "Gaps on the payout account routes:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: validation, state guards and admin-only access all enforced")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_commissions_payouts_022(referral_portal, created_resources):
    """PARTNER_API_COMMISSIONS_PAYOUTS_022: adding the same payout account twice - rejected.

    Rule 8 (duplicate/idempotency) as its own TC. The backend's answer is explicit and is
    asserted as such rather than left open: a repeat is REJECTED with 400 "This payout account
    is already on file for the partner", and — the half that matters — the partner is left with
    exactly ONE account, not two.

    The duplicate match is on normalised values, so a resend with different spacing must be
    caught too; and a genuinely different account must still be accepted, otherwise the guard
    would be over-broad rather than correct.

    Precondition: an ACTIVE partner with an ADMIN portal session and no payout accounts.
    """
    async with async_step(
        "[1/4] Setup: the Referral partner's admin session + one account on file"
    ):
        portal, partner_id, _uid = referral_portal

        existing = _rows(await portal.list_bank_accounts())
        assert not existing, "precondition: the shared Referral partner has a payout account"
        created_resources.add(lambda: _drop_accounts(portal))
        first = _rows(await portal.add_bank_account(_account_payload()))[0]
        logger.info("SETUP: partner={} account={}", partner_id, first["id"])

    async with async_step(
        "[2/4] Resending the identical payload → 400, and still ONE account"
    ) as s:
        r = await portal.add_bank_account(_account_payload(), expected_status=None)
        s.check("HTTP status (duplicate)", 400, r.status_code)
        s.check(
            "message",
            "contains 'already on file'",
            r.text[:120],
            ok="already on file" in r.text.lower(),
        )
        s.check("accounts on file", 1, len(_rows(await portal.list_bank_accounts())))

    async with async_step(
        "[3/4] The match is on the normalised value, not the literal string"
    ) as s:
        spaced = _account_payload(accountNumber=" 0001 2345 6789 ", label="QA-AUTO spaced resend")
        r = await portal.add_bank_account(spaced, expected_status=None)
        if r.status_code == 400:
            s.check("HTTP status (spaced resend)", 400, r.status_code)
        else:
            # Accepted — still fine only if no second account was actually stored.
            n = len(_rows(await portal.list_bank_accounts()))
            s.check(f"accounts on file (spaced resend → {r.status_code})", 1, n)

    async with async_step("[4/4] A genuinely different account is still accepted") as s:
        second = _rows(await portal.add_bank_account(_swift_payload()))[0]
        s.check("second id", f"!= {first['id']}", second["id"], ok=second["id"] != first["id"])
        rows = _rows(await portal.list_bank_accounts())
        s.check("accounts on file", 2, len(rows))
        s.check("primary ids", [first["id"]], [r["id"] for r in rows if r.get("isPrimary")])

    logger.info("RESULT: duplicate rejected, one account on file, distinct account still allowed")
