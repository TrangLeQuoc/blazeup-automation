"""SA partner update — PATCH /v1/sa/partners/:id (service: sa-partners-api).

Maps to the test plan: PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_023 / _024. PRD §8.5
(`PATCH /internal/partners/:id` in the requirement wording).

The endpoint every other partner TC depends on and none of them exercised: create, approve,
deactivate and change-tier were all covered, but the plain field update was not.
"""

import pytest
from loguru import logger

from utils.log_helper import async_step

# UpdatePartnerDto, from the OpenAPI spec 2026-09-17. No field is required — a PATCH with an
# empty body is a legitimate no-op.
_TYPES = ("channel", "referral", "msp", "system_integrator")
_GHOST = "000000000000000000000000"

_SENSITIVE = ("password", "token", "secret", "credential")


def _data(resp) -> dict:
    body = resp.json()
    assert isinstance(body, dict) and "data" in body, f"unexpected envelope: {sorted(body)}"
    return body["data"]


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_023(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_023: SA updates a partner - every field is stored.

    Sends every field UpdatePartnerDto accepts that can be asserted as a scalar, then reads
    the partner back to prove each one persisted rather than merely being echoed by the write
    response. Repeating the same PATCH must be idempotent — it is an update, not a create, so
    a second identical call must leave the record unchanged.

    Precondition: a partner exists (SA creates one inside this TC).
    """
    async with async_step("[1/5] Setup: SA creates a partner"):
        created = await seeded_partner()
        partner_id = created.partner_id
        assert partner_id, "precondition: the partner must be created"
        logger.info("SETUP: partner_id={}", partner_id)

    update = {
        "name": "QA-AUTO Updated Ltd",
        "legalName": "QA-AUTO Updated Legal Ltd",
        "website": "https://qa-auto-updated.example.com",
        "taxId": "QA-TAX-20260917",
        "internalNotes": "updated by PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_023",
        "type": "msp",
    }
    logger.info("SETUP: PATCH payload → {} field(s): {}", len(update), sorted(update))

    async with async_step("[2/5] PATCH the partner → 200 with the updated record") as s:
        patched = _data(await sa_partners_client.update_partner(partner_id, update))
        s.check("_id", str(partner_id), str(patched.get("_id")))

    async with async_step("[3/5] Read the partner back → every field persisted") as s:
        stored = _data(await sa_partners_client.raw_get_partner(partner_id, expected_status=200))
        s.check_echo(
            update, stored, tuple(update), label=f"{len(update)} fields on GET after PATCH"
        )
        s.check("type", f"one of {_TYPES}", stored.get("type"), ok=stored.get("type") in _TYPES)

    async with async_step("[4/5] Verify the record is well-formed and leaks nothing") as s:
        missing = [f for f in ("_id", "code", "email", "status", "tier") if f not in stored]
        s.check("required fields", "<all present>", missing or "<all present>", ok=not missing)
        leaked = sorted(k for k in stored if any(w.lower() in k.lower() for w in _SENSITIVE))
        s.check("credential keys", "<none>", leaked or "<none>", ok=not leaked)

    async with async_step("[5/5] Repeat the same PATCH → idempotent, record unchanged") as s:
        again = _data(await sa_partners_client.update_partner(partner_id, update))
        s.check_echo(update, again, tuple(update), label=f"{len(update)} fields after repeat PATCH")

    logger.info("RESULT: partner update verified by read-back for {} field(s)", len(update))


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_account_management_024(sa_partners_client, seeded_partner):
    """PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_024: SA partner update invalid - correct rejection.

    Negative counterpart of _023: a ghost id, a malformed id, an enum outside the spec, and an
    attempt to overwrite an identifier the DTO does not expose. An empty body is refused with
    400 "Please provide at least one field to update." — the BE's PATCH guard (confirmed
    2026-10-02; previously it was a silent no-op).

    All cases run and failures are collected. A ghost id is self-proving: this endpoint is the
    one that must report it.
    """
    async with async_step("[1/5] Setup: SA creates a partner"):
        partner_id = (await seeded_partner()).partner_id
        logger.info("SETUP: partner_id={}", partner_id)

    gaps: list[str] = []

    async with async_step("[2/5] Ghost and malformed id → must be refused", soft=gaps) as s:
        for label, bad in (("ghost", _GHOST), ("malformed", "not-an-id")):
            resp = await sa_partners_client.update_partner(
                bad, {"name": "QA-AUTO nope"}, expected_status=None
            )
            s.check(
                f"HTTP status ({label} id)",
                ">= 400 (refused)",
                resp.status_code,
                ok=resp.status_code >= 400,
            )

    async with async_step(
        "[3/5] Enum outside the spec → 400 naming the allowed values", soft=gaps
    ) as s:
        resp = await sa_partners_client.update_partner(
            partner_id, {"type": "wizard"}, expected_status=None
        )
        s.check("HTTP status (type=wizard)", 400, resp.status_code)
        if resp.status_code == 400:
            missing = [t for t in _TYPES if t not in resp.text]
            s.check("allowed types listed", "<all>", missing or "<all>", ok=not missing)

    async with async_step(
        "[4/5] An empty body is refused with 400 and changes nothing", soft=gaps
    ) as s:
        before = _data(await sa_partners_client.raw_get_partner(partner_id, expected_status=200))
        resp = await sa_partners_client.update_partner(partner_id, {}, expected_status=None)
        msg = str(resp.json().get("message") or "")
        s.check("HTTP status (empty body)", 400, resp.status_code)
        if resp.status_code == 400:
            s.check(
                "message",
                "contains 'at least one field'",
                msg,
                ok="at least one field" in msg.lower(),
            )
            after = _data(await sa_partners_client.raw_get_partner(partner_id, expected_status=200))
            s.check("name (unchanged)", before.get("name"), after.get("name"))

    async with async_step(
        "[5/5] A field the DTO does not expose must not be writable", soft=gaps
    ) as s:
        # One field at a time, so the report names the one that breaks rather than "the
        # payload". Sent together they returned 500. A 5xx must never happen (nor leak the
        # storage engine's error); an overwritten `status` bypasses the approval FSM (PRD §12.1
        # B3). BUG-API-024, confirm with BE.
        for field, attempted in (("_id", _GHOST), ("code", "QA-HACKED"), ("status", "active")):
            resp = await sa_partners_client.update_partner(
                partner_id, {field: attempted}, expected_status=None
            )
            if resp.status_code >= 500:
                s.check(
                    f"PATCH {{{field}: {attempted!r}}}",
                    "ignored or 4xx (never 5xx)",
                    f"{resp.status_code} {resp.text[:80]}",
                    ok=False,
                )
            elif resp.status_code < 400:
                after = _data(
                    await sa_partners_client.raw_get_partner(partner_id, expected_status=200)
                )
                s.check(
                    f"stored {field} after PATCH",
                    f"!= {attempted!r} (not writable)",
                    after.get(field),
                    ok=str(after.get(field)) != attempted,
                )
            else:
                s.check(
                    f"PATCH {{{field}: {attempted!r}}}",
                    "ignored or 4xx (never 5xx)",
                    resp.status_code,
                    ok=True,
                )

    assert not gaps, "Gaps on PATCH /v1/sa/partners/{id}:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid update refused, identifiers not writable")
