"""Approval-chain helper — pin ONE record to a single, non-creating approver.

Partners and deals both run through an approval chain, and the rule it exists to enforce
is that the SA who CREATED a record may not approve it (the same principle as not
approving your own pull request). Two things follow for automation:

* The tenant-wide "Required approvers" value is not ours to depend on. It is whatever the
  product wants (0, 1, 3 …), it changes without warning, and when it is raised with NO
  default approvers every new record arrives with an UNASSIGNED chain — approving or
  rejecting it is then refused with
  ``400 "Approval chain not assigned yet — an SA must assign the approvers first"``
  (observed on staging 2026-10-08 for deals and 2026-10-09 for partners, where that single
  setting failed or blocked 48 of 163 test cases).

* Setting a record's count to **0** would make the problem disappear — and that is exactly
  the loophole we are asking FE to close, because 0 turns the chain off and lets the
  CREATOR approve its own record. Automation must not rely on a defect it is reporting.

So: pin each record WE create to exactly ONE approver — the QA approver account, which is
never the creator. That satisfies the rule rather than bypassing it, and it is independent
of the global setting, so the suite survives 0, 1 or N without changes.
"""

import asyncio
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import httpx
import pytest
from loguru import logger

from utils.helpers import blocked_reason

if TYPE_CHECKING:
    from config.settings import Settings

# One approver is the minimum that still enforces "the creator may not approve".
REQUIRED_APPROVERS = 1

# Sign-in is a POST, so base_client deliberately does not retry it (a retried create could
# double-create). Signing in creates nothing, so the approver login retries on its own —
# on transport errors, gateway 502/503/504 and an over-SLA response, i.e. the outages a
# second try can fix. Never on a 4xx: retrying a 401 would just hammer a wrong password.
_APPROVER_LOGIN_ATTEMPTS = 3
_GATEWAY_ERROR_RE = re.compile(r"\bgot 50[234]\b")


@dataclass(frozen=True)
class ApproverLogin:
    """Outcome of the QA approver's (ADMIN2) session login.

    ``blocked_reason`` is non-empty when the approver cannot act this run — no ADMIN2_*
    configured, or its login failed after retries. ``token`` is then empty.
    """

    token: str = ""
    blocked_reason: str = ""


def _is_transport_error(exc: BaseException) -> bool:
    seen: BaseException | None = exc
    while seen is not None:
        if isinstance(seen, httpx.TransportError):
            return True
        seen = seen.__cause__ or seen.__context__
    return False


def _is_retryable_login_error(exc: BaseException) -> bool:
    """A failure a second sign-in attempt can plausibly fix (see the note above)."""
    text = str(exc)
    return (
        _is_transport_error(exc)
        or bool(_GATEWAY_ERROR_RE.search(text))
        or "exceeded limit" in text  # base_client's over-SLA assertion
    )


async def login_qa_approver(
    settings: "Settings", *, login=None, sleep=asyncio.sleep
) -> ApproverLogin:
    """Log the QA approver (ADMIN2) in — retrying transport errors — or say why it can't.

    A plain function (``login`` / ``sleep`` injectable) so the retry and the classification
    are unit-tested without a network; the ``approver_login`` fixture only calls it. It lives
    here, not in ``fixtures.py``, so the selftest can import it without Playwright /
    pytest-asyncio (the CI selftest job installs neither); ``login_api`` is imported lazily
    for the same reason.
    """
    if login is None:
        from utils.login_helpers import login_api as login
    if not (settings.admin2_email and settings.admin2_password):
        reason = (
            "no QA approver configured (ADMIN2_EMAIL / ADMIN2_PASSWORD) — the creator may "
            "not approve its own record"
        )
        logger.error("SA approver unavailable: {}", reason)
        return ApproverLogin(blocked_reason=reason)
    last_exc: BaseException | None = None
    for attempt in range(1, _APPROVER_LOGIN_ATTEMPTS + 1):
        try:
            token = await login(
                str(settings.api_base_url),
                str(settings.base_url),
                settings.admin2_email,
                settings.admin2_password,
                max_response_time_ms=settings.default_response_time_ms * 5,
            )
        except Exception as exc:  # noqa: BLE001 — classified below, never fatal to the run
            last_exc = exc
            retryable = _is_retryable_login_error(exc)
            logger.warning(
                "SA approver (ADMIN2) login attempt {}/{} failed ({}): {}",
                attempt,
                _APPROVER_LOGIN_ATTEMPTS,
                "retrying" if retryable else "not retryable",
                f"{type(exc).__name__}: {exc}",
            )
            if not retryable or attempt == _APPROVER_LOGIN_ATTEMPTS:
                break
            await sleep(2 * attempt)
            continue
        logger.info("Login API (approver) complete - ADMIN2 token cached for approvals")
        return ApproverLogin(token=token)
    # Type name first: an httpx timeout stringifies to "" and the old log line ended in a
    # bare colon, which named nothing.
    reason = "SA approver (ADMIN2) login failed — " + blocked_reason(
        RuntimeError(f"{type(last_exc).__name__}: {last_exc}")
    )
    logger.error("{} — tests that approve or reject will be BLOCKED", reason)
    return ApproverLogin(blocked_reason=reason)


class BlockedApprover:
    """Stands in for the QA approver client when that account cannot act this run.

    The alternative — approving as the CREATOR — is always refused while the chain is on:
    the chain assignment answers 400 "The requester cannot be an approver on their own
    request" and the approve answers 403. Measured 2026-10-13 16:44: ONE ADMIN2 sign-in
    timeout made the old fallback do exactly that, and TC-2061602 failed with what looked
    like a BE defect. In a full run it would hit every test that approves.

    Any client method called on this object becomes a BLOCKED skip that names the real
    cause — and ONLY in tests that actually approve or reject. A test that never touches
    the approver is unaffected, which a skip at fixture level could not guarantee (every
    ``sa_partners_client`` user depends on the approver fixture). ``close`` stays a no-op
    so fixture teardown still runs.
    """

    def __init__(self, reason: str) -> None:
        self.reason = reason

    def __getattr__(self, name: str):
        if name.startswith("__"):  # keep copy/pickle/introspection protocols honest
            raise AttributeError(name)
        reason = self.__dict__.get("reason", "the QA approver is unavailable")

        async def _blocked(*_args: Any, **_kwargs: Any):
            pytest.skip(f"BLOCKED: {reason}")

        return _blocked

    async def close(self) -> None:
        return None


async def assign_single_approver(
    set_approval_config: Callable[..., Awaitable[Any]],
    record_id: str,
    approver_id: str,
    *,
    label: str = "record",
) -> bool:
    """Pin one record's chain to ``REQUIRED_APPROVERS`` with ``approver_id`` as the approver.

    ``set_approval_config`` is the bound client method for the record type —
    ``SaPartnersClient.set_partner_approval_config`` or
    ``SaDealsClient.set_deal_approval_config`` — so this stays one helper for both.

    Returns True when the chain was assigned. A refusal is reported and swallowed rather
    than raised: the caller's own approve/reject is the assertion that matters, and this is
    setup. Never raises, so it is safe to call unconditionally.
    """
    if not approver_id:
        logger.warning(
            "No QA approver id — leaving the {} chain as it is. Approving will fail unless "
            "the chain is already assigned.",
            label,
        )
        return False
    try:
        response = await set_approval_config(
            record_id, required_approvers=REQUIRED_APPROVERS, approvers=[approver_id]
        )
    except Exception as exc:  # noqa: BLE001 — setup helper: report, never break the test here
        logger.warning("Could not assign the {} approval chain for {}: {}", label, record_id, exc)
        return False
    status = getattr(response, "status_code", None)
    if status is not None and status >= 400:
        logger.warning(
            "Assigning the {} approval chain for {} answered {}: {}",
            label,
            record_id,
            status,
            getattr(response, "text", "")[:160],
        )
        return False
    logger.info(
        "APPROVAL CHAIN {} {} → {} approver ({})", label, record_id, REQUIRED_APPROVERS, approver_id
    )
    return True
