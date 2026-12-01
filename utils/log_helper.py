"""Step-based logging helpers for BlazeUp automation tests.

Provides context managers that emit structured STEP log entries and
capture failures with elapsed time — integrated with both loguru (terminal
+ file) and Allure reports.

Usage in async tests (most common)::

    from utils.log_helper import async_step

    async def test_tca01_login(settings, auth_client):
        email, password = require_credentials(...)

        async with async_step("Step 1: Login with valid credentials", email=email):
            response = await auth_client.login(email, password)

        async with async_step("Step 2: Verify bearer token is present"):
            assert response.bearer_token

Usage in sync helpers::

    from utils.log_helper import step

    with step("Step A: Prepare payload", count=5):
        data = build_payload(count=5)

Log levels registered by this module
-------------------------------------
Level    | No | Terminal colour
---------|----|-----------------
STEP     | 21 | cyan bold
START    | 22 | blue bold
PASSED   | 23 | green bold
FAILED   | 24 | red bold
FINISH   | 26 | blue bold

These complement loguru built-ins (INFO=20, SUCCESS=25, WARNING=30, ERROR=40).
"""

import re
import time
from collections.abc import AsyncGenerator, Callable, Generator, Iterable
from contextlib import asynccontextmanager, contextmanager, suppress
from typing import Any

import pytest
from loguru import logger

try:
    import allure

    _allure_step = allure.step
except ImportError:  # allure-pytest not installed — degrade to a no-op context

    def _allure_step(_name: str):  # type: ignore[misc]
        from contextlib import nullcontext

        return nullcontext()


# ---------------------------------------------------------------------------
# Register custom log levels once at import time.
# Built-in levels: TRACE=5, DEBUG=10, INFO=20, SUCCESS=25, WARNING=30, ERROR=40
# ---------------------------------------------------------------------------
_CUSTOM_LEVELS: list[tuple[str, int, str, str]] = [
    ("STEP", 21, "<cyan><bold>", ">>"),
    ("START", 22, "<blue><bold>", ">>"),
    ("PASSED", 23, "<green><bold>", "OK"),
    ("FAILED", 24, "<red><bold>", "!!"),
    ("FINISH", 26, "<blue><bold>", "<<"),
]

for _level_name, _level_no, _level_color, _level_icon in _CUSTOM_LEVELS:
    # TypeError = level already registered in this process; ignore on re-import.
    with suppress(TypeError):
        logger.level(_level_name, no=_level_no, color=_level_color, icon=_level_icon)


# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------


def _fmt_params(params: dict[str, Any]) -> str:
    """Format keyword params as a readable string, masking sensitive keys.

    Sensitive key patterns: password, token, secret, key, pwd.
    """
    if not params:
        return ""
    parts: list[str] = []
    for k, v in params.items():
        if any(s in k.lower() for s in ("password", "token", "secret", "key", "pwd")):
            parts.append(f"{k}=***")
        else:
            parts.append(f"{k}={v!r}")
    return "  [" + ", ".join(parts) + "]"


def ordinal(n: int) -> str:
    """Return the English ordinal for a positive int: 1 -> '1st', 2 -> '2nd', ...

    Used to label each page in a looping test ("Check page 1st: Dashboard ...")
    so the run log reads as an ordered checklist rather than repeated identical
    lines. Handles the 11th/12th/13th special case.
    """
    suffix = "th" if 10 <= (n % 100) <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


_STEP_NO_RE = re.compile(r"^\s*(\[\d+/\d+\])")


class SoftStepFailure(AssertionError):
    """Raised INSIDE the Allure step only, so Allure paints that step red; never escapes."""


_VALUE_PREVIEW_LIMIT = 60


def _fmt_val(value: Any) -> str:
    """Short, readable rendering of an expected/actual value for the log lines."""
    text = value if isinstance(value, str) else repr(value)
    text = " ".join(str(text).split())
    if len(text) > _VALUE_PREVIEW_LIMIT:
        text = text[: _VALUE_PREVIEW_LIMIT - 1] + "…"
    return text


class StepChecks:
    """Collects a step's pass criteria and prints them as ``expect:`` / ``actual:``.

    Yielded by :func:`step` / :func:`async_step`. Each :meth:`check` records ONE
    criterion, so the criteria and the evidence come from the same place — a hand-written
    "expect" string drifts from the asserts it describes, this cannot. Both lines are
    printed even when the step fails (an ``assert`` would stop before logging the actual
    values, which is exactly when they are wanted).

    Example::

        async with async_step("[2/5] Deal is accepted + persisted") as s:
            s.check("statusCode", 200, resp.status_code)
            s.check("_id", "<assigned>", deal_id, ok=bool(deal_id))

    Verdict: with no ``soft`` list the step raises ``AssertionError`` naming each failed
    criterion; with one, the failures are appended to it and the run continues.
    """

    def __init__(self) -> None:
        self._items: list[tuple[str, Any, Any, bool]] = []
        self._emitted = False

    def check(self, label: str, expected: Any, actual: Any, *, ok: bool | None = None) -> bool:
        """Record one criterion. ``ok`` overrides the default ``expected == actual``."""
        passed = (expected == actual) if ok is None else bool(ok)
        self._items.append((label, expected, actual, passed))
        return passed

    def check_echo(
        self,
        sent: dict[str, Any],
        stored: Any,
        fields: tuple[str, ...],
        *,
        label: str | None = None,
    ) -> bool:
        """ONE criterion: every field in *fields* came back exactly as sent.

        The register/update tests echo-check 8-10 fields each; recording them
        individually would push the expect/actual lines past readability, so they
        collapse into a single criterion whose ``actual`` names only what diverged.
        """
        diverged = [
            f"{f}: sent {sent[f]!r}, stored {stored.get(f)!r}"
            for f in fields
            if stored.get(f) != sent[f]
        ]
        return self.check(
            label or f"{len(fields)} submitted fields",
            "<all stored as sent>",
            "; ".join(diverged) or "<all stored as sent>",
            ok=not diverged,
        )

    async def check_visible(self, label: str, locator: Any, *, visible: bool = True) -> bool:
        """ONE criterion: a UI element is visible (or, with ``visible=False``, hidden)."""
        shown = await locator.is_visible()
        return self.check(
            label,
            "<visible>" if visible else "<hidden>",
            "<visible>" if shown else "<hidden>",
            ok=shown == visible,
        )

    async def check_all_visible(
        self, label: str, names: Iterable[str], locator_for: Callable[[str], Any]
    ) -> bool:
        """ONE criterion: every named element renders; ``actual`` lists only the hidden ones."""
        names = list(names)
        hidden = [n for n in names if not await locator_for(n).is_visible()]
        return self.check(
            label, names, f"hidden: {hidden}" if hidden else "<all visible>", ok=not hidden
        )

    @property
    def failures(self) -> list[str]:
        return [
            f"{label}: expected {_fmt_val(exp)}, got {_fmt_val(act)}"
            for label, exp, act, ok in self._items
            if not ok
        ]

    def failure_message(self) -> str:
        return " | ".join(self.failures)

    def emit(self) -> None:
        """Log the ``expect:`` / ``actual:`` pair once (no-op when nothing was checked)."""
        if self._emitted or not self._items:
            return
        self._emitted = True
        expect = " · ".join(f"{label}={_fmt_val(exp)}" for label, exp, _, _ in self._items)
        actual = " · ".join(f"{label}={_fmt_val(act)}" for label, _, act, _ in self._items)
        bad = [label for label, _, _, ok in self._items if not ok]
        verdict = "✔" if not bad else f"✘ {', '.join(bad)}"
        logger.info("  expect: {}", expect)
        logger.info("  actual: {}  {}", actual, verdict)


def _step_label(name: str) -> str:
    """'[2/5] Do X' -> '[2/5]'; a step without a number keeps its whole name."""
    m = _STEP_NO_RE.match(name)
    return m.group(1) if m else f"[{name.strip()}]"


def _new_soft_failures(name: str, soft: list[str] | None, before: int, start: float) -> str:
    """Tag the gaps this step added with its step number; return them joined ('' = none).

    Soft-collect tests append to a ``gaps`` list and assert once at the very end, so
    without this every step reads green in Allure and the final error does not say
    which step produced which gap.
    """
    if soft is None or len(soft) <= before:
        return ""
    label = _step_label(name)
    for i in range(before, len(soft)):
        if not soft[i].startswith(label):
            soft[i] = f"{label} {soft[i]}"
    added = soft[before:]
    elapsed_ms = int((time.perf_counter() - start) * 1000)
    logger.error("  SOFT FAIL | {} ({}ms) -- {}", name, elapsed_ms, " | ".join(added))
    return "\n".join(added)


# ---------------------------------------------------------------------------
# Public context managers
# ---------------------------------------------------------------------------


@contextmanager
def step(name: str, *, soft: list[str] | None = None, **params: Any) -> Generator[None]:
    """Sync context manager that logs a named test step.

    Emits a STEP-level entry on start.  On failure, emits an ERROR with the
    elapsed time and exception details before re-raising.

    Args:
        name:     Human-readable step description (shown in logs and Allure).
        soft:     The test's soft-collect list (``gaps``). If the step appends to it,
                  the step is marked FAILED in Allure (red) and the new entries are
                  prefixed with the step number — but the test keeps running; the
                  final ``assert not gaps`` still decides the verdict.
        **params: Optional key=value data appended to the log line.
                  Keys matching ``password``, ``token``, ``secret``, ``key``,
                  or ``pwd`` are automatically masked as ``***``.

    Example::

        with step("Step 1: Build test payload", record_count=100):
            payload = generate_payload(100)
    """
    param_str = _fmt_params(params)
    start = time.perf_counter()
    before = len(soft) if soft is not None else 0
    logger.log("STEP", "{}{}", name, param_str)
    checks = StepChecks()
    with suppress(SoftStepFailure), _allure_step(name):
        try:
            yield checks
            if checks.failures and soft is None:
                raise AssertionError(checks.failure_message())
        except Exception as exc:
            checks.emit()
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            logger.error(
                "  FAIL | {} ({}ms) -- {}: {}",
                name,
                elapsed_ms,
                type(exc).__name__,
                exc,
            )
            raise
        checks.emit()
        if soft is not None:
            soft.extend(checks.failures)
        if added := _new_soft_failures(name, soft, before, start):
            raise SoftStepFailure(added)


@asynccontextmanager
async def async_step(
    name: str, *, soft: list[str] | None = None, **params: Any
) -> AsyncGenerator[StepChecks]:
    """Async context manager that logs a named test step.

    Emits a STEP-level entry on start.  On failure, emits an ERROR with the
    elapsed time and exception details before re-raising.

    Args:
        name:     Human-readable step description (shown in logs and Allure).
        soft:     The test's soft-collect list (``gaps``). If the step appends to it,
                  the step is marked FAILED in Allure (red) and the new entries are
                  prefixed with the step number — but the test keeps running; the
                  final ``assert not gaps`` still decides the verdict.
        **params: Optional key=value data appended to the log line.
                  Keys matching ``password``, ``token``, ``secret``, ``key``,
                  or ``pwd`` are automatically masked as ``***``.

    Example::

        async with async_step("[2/5] Slug resolves the plan", soft=gaps):
            if resp.status_code != 200:
                gaps.append("slug answered 400")   # step turns red, test continues
    """
    param_str = _fmt_params(params)
    start = time.perf_counter()
    before = len(soft) if soft is not None else 0
    logger.log("STEP", "{}{}", name, param_str)
    checks = StepChecks()
    with suppress(SoftStepFailure), _allure_step(name):
        try:
            yield checks
            if checks.failures and soft is None:
                raise AssertionError(checks.failure_message())
        except Exception as exc:
            checks.emit()
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            logger.error(
                "  FAIL | {} ({}ms) -- {}: {}",
                name,
                elapsed_ms,
                type(exc).__name__,
                exc,
            )
            raise
        checks.emit()
        if soft is not None:
            soft.extend(checks.failures)
        if added := _new_soft_failures(name, soft, before, start):
            raise SoftStepFailure(added)


# ---------------------------------------------------------------------------
# Multi-item test verdict
# ---------------------------------------------------------------------------


def finalize_checks(
    request: Any,
    failures: list[str],
    total: int,
    *,
    unit: str = "pages",
) -> None:
    """Emit a single per-TC verdict and fail the test when any check failed.

    Use at the end of a test that checks many items in one loop (e.g. all 15
    SA Dashboard pages).  The pattern is::

        failures: list[str] = []
        for section in PAGES:
            logger.log("STEP", "Check page [{}]", section)
            ok = await do_one_check(section)          # never raises — caught here
            if ok:
                logger.info("page [{}] PASSED", section)
            else:
                logger.error("page [{}] FAILED — <reason>", section)
                failures.append(section)
        finalize_checks(request, failures, len(PAGES))

    Why this instead of ``@pytest.mark.parametrize``: one test function then maps
    to exactly ONE test case (one START/FINISH banner, one verdict) instead of N
    look-alike runs.  All items are still checked even if an early one fails
    (soft-collect), and the verdict names exactly which ones failed.

    The verdict string is stored on ``request.node._tc_detail`` so the
    ``tc_logger`` fixture can append it to the PASSED/FAILED banner shown right
    before FINISH.
    """
    if failures:
        detail = f"{len(failures)}/{total} {unit} failed: {', '.join(failures)}"
    else:
        detail = f"all {total} {unit} passed"

    node = getattr(request, "node", None)
    if node is not None:
        node._tc_detail = detail

    if failures:
        pytest.fail(detail, pytrace=False)
