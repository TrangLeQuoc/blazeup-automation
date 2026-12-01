"""Shared pytest fixtures for UI and API automation."""

import asyncio
import contextlib
import logging
import os
import re
import sys
import time
from collections.abc import AsyncGenerator, Awaitable, Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import pytest
import pytest_asyncio
from faker import Faker
from loguru import logger
from playwright.async_api import Browser, BrowserContext, Page, async_playwright
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from api_clients.base_client import SETUP_RESPONSE_TIME_MS
from api_clients.blazeup.admin.auth_client import AuthClient
from api_clients.blazeup.admin.partner.sa_commissions_client import SaCommissionsClient
from api_clients.blazeup.admin.partner.sa_deals_client import SaDealsClient
from api_clients.blazeup.admin.partner.sa_partners_client import SaPartnersClient
from api_clients.blazeup.admin.sa_tenants_client import SaTenantsClient
from api_clients.blazeup.partner.auth_client import PartnerAuthClient
from config.settings import Settings, get_settings
from pages.blazeup.partner.login_page import PartnerLoginPage
from pytest_support.approval import ApproverLogin, BlockedApprover, assign_single_approver
from pytest_support.seeding import seed_partner
from utils.helpers import blocked_reason, require_credentials
from utils.iap_session import IAP_RUN_HINT, iap_cookies, is_iap_redirect
from utils.login_helpers import login_api, login_ui
from utils.partner_portal import portal_client
from utils.screenshot_on_fail import attach_screenshot
from utils.test_members import partner_id_of
from utils.ui_cleanup import SaCleanup

PROJECT_ROOT = Path(__file__).resolve().parents[1]


logging.getLogger("faker").setLevel(logging.WARNING)
logging.getLogger("faker.factory").setLevel(logging.WARNING)
logging.getLogger("asyncio").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Return typed runtime settings."""

    return get_settings()


@pytest.fixture(scope="session")
def result_dir() -> Path:
    """Return the current run artifact directory and configure loguru sinks.

    The path is resolved here (at first fixture call = test-execution time),
    NOT at module-import time.  This ensures the fallback timestamp is
    accurate even when test collection takes several seconds.

    Priority:
      1. $BLAZEUP_RESULT_DIR env var  — set by runner/test_runner.py
      2. Fallback: results/run_<timestamp>  — used when pytest is run directly
    """
    run_dir = Path(
        os.getenv(
            "BLAZEUP_RESULT_DIR",
            f"results/run_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
        )
    )

    for subfolder in ["logs", "videos", "screenshots", "traces", "allure-results"]:
        (run_dir / subfolder).mkdir(parents=True, exist_ok=True)

    # Ensure custom log levels (STEP, START, PASSED, FAILED) are registered.
    import utils.log_helper  # noqa: F401 — side-effect import registers levels

    log_level = os.getenv("BLAZEUP_LOG_LEVEL", "INFO")
    logger.remove()

    # ── Terminal: compact & beautiful ────────────────────────────────────────
    logger.add(
        sys.stderr,
        format=(
            "<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <level>{message}</level>"
        ),
        level=log_level,
        enqueue=True,
        colorize=True,
        backtrace=False,
        diagnose=False,
    )

    # ── File: detailed & grep-friendly ───────────────────────────────────────
    def _add_tc_id_default(record: dict) -> bool:
        record["extra"].setdefault("tc_id", "--")
        return True

    logger.add(
        run_dir / "logs" / "test.log",
        format=(
            "{time:YYYY-MM-DD HH:mm:ss.SSS} | "
            "{level: <8} | "
            "{extra[tc_id]: <10} | "
            "{file.name}:{function}:{line} | "
            "{message}"
        ),
        level=log_level,
        filter=_add_tc_id_default,
        encoding="utf-8",
        enqueue=True,
        backtrace=True,
        diagnose=False,
    )
    return run_dir


# ---------------------------------------------------------------------------
# TC-logger helpers
# ---------------------------------------------------------------------------


def _split_node_name(node_name: str) -> tuple[str, str]:
    """Split a pytest node name into (base_func_name, param_suffix).

    Parametrized tests carry a ``[param]`` suffix, e.g.::

        test_shell_ui_load_time_page_001[dashboard]
        ->  ("test_shell_ui_load_time_page_001", "[dashboard]")

    The base name is what TC_REGISTRY stores in ``test_func``; the suffix is
    kept for the log banner so each parametrized run is distinguishable.
    """
    base, sep, params = node_name.partition("[")
    return base, (f"[{params}" if sep else "")


def _parse_tc_id(node_name: str) -> str:
    """Return the registry TC ID string for a pytest node name.

    Looks up TC_REGISTRY by test_func — single source of truth, handles
    any numbering scheme (sequential demo IDs, structured Partner IDs, …).
    The pytest ``[param]`` suffix is stripped before matching so every
    parametrized run resolves to its function's TC ID.
    Falls back to regex extraction for tests not yet registered.
    """
    base_name, _ = _split_node_name(node_name)
    try:
        from runner.tc_registry import TC_REGISTRY

        for tc_id, tc in TC_REGISTRY.items():
            if tc.test_func == base_name:
                return str(tc_id)
    except ImportError:
        pass

    # Fallback: parse from function name (unregistered tests)
    m = re.search(r"test_tc(a?)(\d+)", base_name)
    if not m:
        return "???"
    if m.group(1):
        return f"A{int(m.group(2)):02d}"
    return str(1000 + int(m.group(2)))


def _parse_tc_title(item: pytest.Item) -> str:
    """Return the first docstring line of the test function (strips TC prefix)."""
    fn = getattr(item, "function", None) or getattr(item, "obj", None)
    doc = (getattr(fn, "__doc__", None) or "").strip()
    if not doc:
        return item.name
    first_line = doc.split("\n")[0]
    return first_line.split(": ", 1)[-1] if ": " in first_line else first_line


@pytest_asyncio.fixture(autouse=True)
async def tc_logger(
    request: pytest.FixtureRequest,
    result_dir: Path,
) -> AsyncGenerator[None]:
    """Autouse fixture: emits TC START/PASSED/FAILED banners and binds the
    TC ID to every log record produced during the test via loguru contextualize.
    """
    tc_id = _parse_tc_id(request.node.name)
    _, param = _split_node_name(request.node.name)  # e.g. "[dashboard]" for parametrized runs
    title = _parse_tc_title(request.node)
    start = time.perf_counter()

    # Label shown in every banner: TC-<id> plus the parametrize case (if any),
    # so 15 parametrized runs of one TC are distinguishable instead of looking
    # like 15 identical START lines.
    label = f"TC-{tc_id}{param}"

    with logger.contextualize(tc_id=label):
        print("", file=sys.stderr, flush=True)
        logger.log("START", "[{}] {}", label, title)
        try:
            yield
        finally:
            elapsed = time.perf_counter() - start
            rep_call = getattr(request.node, "rep_call", None)
            rep_setup = getattr(request.node, "rep_setup", None)

            failed = (rep_call is not None and rep_call.failed) or (
                rep_setup is not None and rep_setup.failed
            )
            # A skip raised by a FIXTURE (the BLOCKED path: shared login down, missing
            # credentials) lands on rep_setup and leaves rep_call as None — checking only
            # rep_call made every BLOCKED test fall through to the else branch and log
            # "PASSED". The summary table read the pytest report directly and correctly
            # said BLOCK, so the log and the table disagreed on the same test case.
            skipped = (rep_call is not None and rep_call.skipped) or (
                rep_setup is not None and rep_setup.skipped
            )

            # Optional verdict detail set by the test body via
            # utils.log_helper.finalize_checks (e.g. "2/15 pages failed: ...").
            detail = getattr(request.node, "_tc_detail", "")
            suffix = f" - {detail}" if detail else ""

            # ── Test-case verdict (right before FINISH) ──────────────────────
            if failed:
                logger.log("FAILED", "[{}] FAILED ({:.2f}s){}", label, elapsed, suffix)
            elif skipped:
                logger.warning("[{}] SKIPPED ({:.2f}s)", label, elapsed)
            else:
                logger.log("PASSED", "[{}] PASSED ({:.2f}s){}", label, elapsed, suffix)

            # ── End-of-test marker (include the title so the line isn't bare) ─
            logger.log("FINISH", "[{}] {} — done", label, title)


@pytest.fixture(scope="session")
def fake() -> Faker:
    """Return a Faker generator for dynamic test data."""

    return Faker()


# ---------------------------------------------------------------------------
# Browser context helper
# ---------------------------------------------------------------------------


async def _create_browser_context(
    playwright_obj: Any,
    settings: Settings,
    result_dir: Path,
    base_url: str | None = None,
    viewport: dict | None = None,
    storage_state: dict | None = None,
) -> tuple[Browser, BrowserContext]:
    """Launch a browser and create a context.

    Args:
        playwright_obj: The async_playwright instance.
        settings:       Runtime settings (browser type, viewport, etc.).
        result_dir:     Artifact directory for video recording.
        base_url:       Context base URL (defaults to the SA app).
        viewport:       Override the configured viewport (e.g. the 375×812 mobile size).
        storage_state:  Cookies/localStorage to start from — only the SA session relay
                        (``_sa_ui_session``) passes it, with the state the PREVIOUS test
                        left behind, never a fixed snapshot.

    No fixed storage-state snapshot: the partner portal's ``pp_refresh_token`` is
    single-use, so a captured session replayed into another context was refused
    (2026-10-09), and stgsa rotates its refresh cookie the same way.

    Returns:
        ``(Browser, BrowserContext)`` — both must be closed by the caller.
    """
    browser_launcher = getattr(playwright_obj, settings.browser)
    launch_options: dict[str, Any] = {
        "headless": settings.headless,
        "slow_mo": settings.slow_mo,
        "args": ["--no-sandbox", "--disable-dev-shm-usage"],
    }
    if settings.browser == "chromium":
        launch_options["channel"] = "chromium"

    browser: Browser = await browser_launcher.launch(**launch_options)

    vp = viewport or {"width": settings.viewport_width, "height": settings.viewport_height}
    context_options: dict[str, Any] = {
        "viewport": vp,
        "base_url": base_url or str(settings.base_url),
        "record_video_dir": str(result_dir / "videos"),
        "record_video_size": vp,  # match the viewport so the video has no dead margin
    }
    if storage_state:
        context_options["storage_state"] = storage_state
    context = await browser.new_context(**context_options)
    if not storage_state and (cookies := iap_cookies()):
        # stgsa sits behind Google IAP (2026-11-26): start from the saved IAP session. A
        # relayed state already carries it (newer), so it is only added to a fresh context.
        await context.add_cookies(cookies)
    await context.tracing.start(screenshots=True, snapshots=True, sources=True)
    return browser, context


async def _save_page_artifacts(
    page_obj: Page,
    request: pytest.FixtureRequest,
    result_dir: Path,
) -> None:
    """Take a screenshot (pass or fail) and attach it to the run artifacts.

    Best-effort: a page that never finished loading makes ``screenshot`` time out
    ("waiting for fonts to load…"). That must not replace the test's own verdict — a
    BLOCKED login turned into a FAILED TimeoutError that way (12060701, 2026-10-29) — nor
    skip the trace/video/browser cleanup that runs after this.
    """
    report = getattr(request.node, "rep_call", None)
    status = "failed" if report and report.failed else "passed"
    timestamp = datetime.now().strftime("%H%M%S")
    safe_name = request.node.name.replace("/", "_").replace("\\", "_")
    screenshot_name = f"{safe_name}_{status}_{timestamp}"
    try:
        if status == "failed":
            await attach_screenshot(
                page_obj, screenshot_name, output_dir=str(result_dir / "screenshots")
            )
        else:
            screenshot_path = result_dir / "screenshots" / f"{screenshot_name}.png"
            await page_obj.screenshot(path=str(screenshot_path), full_page=True)
            logger.info("Saved final screenshot to {}", screenshot_path)
    except Exception as exc:  # noqa: BLE001 — evidence only, never the verdict
        logger.warning("Final screenshot skipped — {}", str(exc).splitlines()[0])


async def _rename_video(video, request: pytest.FixtureRequest, result_dir: Path) -> None:
    """Rename the auto-generated ``page@<hash>.webm`` to ``TC-<id>_<status>.webm``.

    Playwright names each context's video by a random hash, so it's impossible to
    tell which run a video belongs to. This renames it to the test-case id + verdict
    once the video is finalized (called AFTER the context is closed). A timestamp is
    appended only if a same-named file already exists (e.g. parametrized runs), so we
    never clobber a sibling video.
    """
    if video is None:
        return
    with contextlib.suppress(Exception):
        src = Path(await video.path())
        if not src.exists():
            return
        tc_id = _parse_tc_id(request.node.name)
        report = getattr(request.node, "rep_call", None)
        status = "failed" if report and report.failed else "passed"
        dst = src.with_name(f"TC-{tc_id}_{status}{src.suffix}")
        if dst.exists():
            dst = src.with_name(f"TC-{tc_id}_{status}_{datetime.now():%H%M%S}{src.suffix}")
        src.rename(dst)
        logger.info("Saved run video to {}", dst.name)


# ---------------------------------------------------------------------------
# Unauthenticated browser fixtures  (login-page tests, non-auth scenarios)
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def browser_context(
    request: pytest.FixtureRequest,
    settings: Settings,
    result_dir: Path,
) -> AsyncGenerator[BrowserContext]:
    """Unauthenticated browser context.

    Use this (via the ``page`` fixture) when the test itself exercises the
    login flow or does not require an authenticated session.
    """
    trace_name = request.node.name.replace("/", "_").replace("\\", "_")
    async with async_playwright() as playwright:
        browser, context = await _create_browser_context(playwright, settings, result_dir)
        try:
            yield context
        finally:
            await context.tracing.stop(path=str(result_dir / "traces" / f"{trace_name}.zip"))
            # capture the page's video (set by the `page` fixture) before closing the context
            _pg = getattr(request.node, "_playwright_page", None)
            _video = _pg.video if _pg else None
            await context.close()
            await _rename_video(_video, request, result_dir)
            await browser.close()


@pytest_asyncio.fixture
async def page(
    request: pytest.FixtureRequest,
    browser_context: BrowserContext,
    result_dir: Path,
) -> AsyncGenerator[Page]:
    """Unauthenticated page — one fresh page per test."""

    page_obj = await browser_context.new_page()
    request.node._playwright_page = page_obj
    yield page_obj
    if "ui" in request.node.keywords:
        await _save_page_artifacts(page_obj, request, result_dir)
    await page_obj.close()


# ---------------------------------------------------------------------------
# Auth — SA UI (fresh login per test; see authenticated_page for why)
# ---------------------------------------------------------------------------


# The stgsa session each SA account left behind at the end of its last test, keyed by email.
# stgsa caps sign-ins ("Too many sign-in attempts. Try again in a few minutes." — 8 of 14 SA
# UI TCs BLOCKED on 2026-11-04), so a run cannot afford one login per test. The refresh
# cookie is single-use, so a FIXED snapshot dies after its first use — but tests run one at
# a time, so the state a test ends with (holding the newest cookie) is valid for the next.
_SA_SESSION_RELAY: dict[str, dict] = {}


async def _resume_sa_session(page_obj: Page, timeout_s: float = 30) -> bool:
    """Open stgsa on a relayed state; True once ``current-user`` answers 200, False on /login."""
    ok: list[bool] = []
    page_obj.on(
        "response",
        lambda r: ok.append(True) if "current-user" in r.url and r.status == 200 else None,
    )
    with contextlib.suppress(PlaywrightTimeoutError):
        await page_obj.goto("/", wait_until="domcontentloaded", timeout=int(timeout_s * 1000))
    deadline = time.perf_counter() + timeout_s
    while time.perf_counter() < deadline:
        if ok:
            return True
        if "/login" in page_obj.url:
            return False
        await asyncio.sleep(0.5)
    return False


@contextlib.asynccontextmanager
async def _sa_ui_session(
    request: pytest.FixtureRequest,
    settings: Settings,
    result_dir: Path,
    email: str | None,
    password: str | None,
    *,
    trace_suffix: str = "",
) -> AsyncGenerator[Page]:
    """A stgsa browser session signed in as *email* (see ``authenticated_page``).

    Resumes the session the previous test of the same account left behind; logs in through
    the UI only when there is none or it no longer holds.
    """
    trace_name = request.node.name.replace("/", "_").replace("\\", "_") + trace_suffix
    relay_key = (email or "").lower()
    async with async_playwright() as playwright:
        relayed = _SA_SESSION_RELAY.pop(relay_key, None)
        browser, context = await _create_browser_context(
            playwright, settings, result_dir, storage_state=relayed
        )
        page_obj = await context.new_page()
        if not trace_suffix:
            request.node._playwright_page = page_obj
        resumed = bool(relayed) and await _resume_sa_session(page_obj)
        if relayed:
            logger.info("SA UI session relay for {}: {}", email, "resumed" if resumed else "stale")
        try:
            email, password = require_credentials(email, password)
            if not resumed:
                await login_ui(page_obj, str(settings.base_url), email, password)
        except Exception as exc:  # noqa: BLE001 — precondition failure → BLOCKED, not a defect
            logger.error("SA UI login FAILED — blocking this test: {}", exc)
            behind_iap = is_iap_redirect(page_obj.url)
            await context.tracing.stop(path=str(result_dir / "traces" / f"{trace_name}.zip"))
            await context.close()
            await browser.close()
            if behind_iap:
                pytest.skip(
                    "BLOCKED: stgsa redirects to Google sign-in (IAP) — no valid IAP session; "
                    f"run `{IAP_RUN_HINT}` and sign in once"
                )
            pytest.skip(f"BLOCKED: SA UI login failed — {blocked_reason(exc)}")
        try:
            yield page_obj
        finally:
            with contextlib.suppress(Exception):  # best-effort: no state → next test logs in
                _SA_SESSION_RELAY[relay_key] = await context.storage_state()
            await _save_page_artifacts(page_obj, request, result_dir)
            await context.tracing.stop(path=str(result_dir / "traces" / f"{trace_name}.zip"))
            video = page_obj.video
            await page_obj.close()
            await context.close()
            await _rename_video(video, request, result_dir)
            await browser.close()


@pytest_asyncio.fixture
async def authenticated_page(
    request: pytest.FixtureRequest,
    settings: Settings,
    result_dir: Path,
) -> AsyncGenerator[Page]:
    """Pre-authenticated stgsa page — the previous test's session relayed, else a UI login.

    Why not one shared ``auth_state`` snapshot injected into every context: the stgsa
    SA auth uses a rotating, single-use refresh cookie. The first page load refreshes
    the token and the server invalidates the old refresh cookie, so a 2nd+ context that
    replays the SAME captured storage_state 401s on ``current-user`` /
    ``refresh-cookie-token`` and the SA micro-frontend never renders (the "1st SA test
    passes, the rest time out at 90s" flaky).

    Why not a fresh login per test either (the rule until 2026-11-04): stgsa caps
    sign-ins, and a run of SA UI TCs hit "Too many sign-in attempts". So each test hands
    its END state (newest cookie) to the next one (``_SA_SESSION_RELAY``); tests run
    sequentially, so exactly ONE session is live at a time. Everything (context, login,
    the test) still runs on the SAME function-scoped event loop — only plain data
    crosses tests, never a live BrowserContext (that would deadlock across loops).
    """
    async with _sa_ui_session(
        request, settings, result_dir, settings.test_email, settings.test_password
    ) as page_obj:
        yield page_obj


@pytest_asyncio.fixture
async def approver_page(
    request: pytest.FixtureRequest,
    settings: Settings,
    result_dir: Path,
) -> AsyncGenerator[Page]:
    """A stgsa page signed in as the QA approver (ADMIN2) — its own browser and session.

    For approval-chain UIs: a Pending partner's "Approve Partner / Reject Partner" menu is
    shown ONLY to its assigned approver, never to the admin that created it. BLOCKED when
    ADMIN2 is not configured.
    """
    if not (settings.admin2_email and settings.admin2_password):
        pytest.skip("BLOCKED: ADMIN2_EMAIL / ADMIN2_PASSWORD (QA approver) are not configured")
    async with _sa_ui_session(
        request,
        settings,
        result_dir,
        settings.admin2_email,
        settings.admin2_password,
        trace_suffix="_approver",
    ) as page_obj:
        yield page_obj


@pytest.fixture
def make_approver_page(approver_page: Page, settings: Settings):
    """``make_page`` for the QA approver's stgsa session (see ``approver_page``)."""

    def _make(page_cls):
        return page_cls(approver_page, str(settings.base_url))

    return _make


@pytest_asyncio.fixture
async def second_approver_page(
    request: pytest.FixtureRequest,
    settings: Settings,
    result_dir: Path,
) -> AsyncGenerator[Page]:
    """A stgsa page signed in as the SECOND QA approver (ADMIN3) — its own browser and session.

    For chains of two non-creating approvers (ADMIN2 + ADMIN3): one approves, the other is
    still pending. BLOCKED when ADMIN3 is not configured.
    """
    if not (settings.admin3_email and settings.admin3_password):
        pytest.skip("BLOCKED: ADMIN3_EMAIL / ADMIN3_PASSWORD (second QA approver) not configured")
    async with _sa_ui_session(
        request,
        settings,
        result_dir,
        settings.admin3_email,
        settings.admin3_password,
        trace_suffix="_approver2",
    ) as page_obj:
        yield page_obj


@pytest.fixture
def make_second_approver_page(second_approver_page: Page, settings: Settings):
    """``make_page`` for the second QA approver's stgsa session (see ``second_approver_page``)."""

    def _make(page_cls):
        return page_cls(second_approver_page, str(settings.base_url))

    return _make


@pytest.fixture
def make_page(authenticated_page: Page, settings: Settings):
    """Factory for building authenticated page objects without boilerplate.

    Replaces the repeated ``XPage(authenticated_page, str(settings.base_url))``::

        async def test_x(make_page):
            shell = make_page(ShellPage)
            dash  = make_page(DashboardPage)

    For UNAUTHENTICATED flows (e.g. the login page), construct directly with the
    ``page`` fixture instead: ``LoginPage(page, str(settings.base_url))``.
    """

    def _make(page_cls):
        return page_cls(authenticated_page, str(settings.base_url))

    return _make


# ---------------------------------------------------------------------------
# Partner-portal UI auth — separate origin (stgpartners) + single-step login
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture
async def partner_authenticated_page(
    request: pytest.FixtureRequest,
    settings: Settings,
    result_dir: Path,
) -> AsyncGenerator[Page]:
    """Pre-authenticated PARTNER-portal page — a FRESH login per test.

    Why not one cached login reused by every test (which is what this used to do): the
    portal keeps ``pp_refresh_token`` in sessionStorage and that token is SINGLE-USE. The
    context that logged in consumes it, so replaying the same snapshot into a second
    context is refused and every protected page bounces to /login. Measured 2026-10-09:
    the original context reached /deals while a freshly seeded one redirected to /login,
    and a full run lost 19 TCs to it at session age 0m00s. The SA side
    (``authenticated_page``) already re-logs in per test for the same reason.

    Tests marked ``@pytest.mark.mobile`` get a mobile-sized context (375×812) so the
    viewport AND the recorded video match — no need to resize at runtime (which would
    leave the video canvas at the desktop size with a grey dead margin).
    """
    email, password = require_credentials(
        settings.partner_channel_email, settings.partner_channel_password
    )
    async with _partner_ui_session(
        request, settings, result_dir, email, password, settings.partner_channel_totp_secret
    ) as page_obj:
        yield page_obj


@pytest_asyncio.fixture
async def referral_partner_page(
    request: pytest.FixtureRequest,
    settings: Settings,
    result_dir: Path,
) -> AsyncGenerator[Page]:
    """Pre-authenticated portal page as the fixed REFERRAL partner (PARTNER_REFERRAL_*).

    Same session rules as ``partner_authenticated_page``; BLOCKED when the account is not
    configured. Used by the per-partner-type deal-lifecycle E2E.
    """
    if not (settings.partner_referral_email and settings.partner_referral_password):
        pytest.skip("BLOCKED: PARTNER_REFERRAL_EMAIL / PARTNER_REFERRAL_PASSWORD not set in .env")
    async with _partner_ui_session(
        request,
        settings,
        result_dir,
        settings.partner_referral_email,
        settings.partner_referral_password,
        settings.partner_referral_totp_secret,
        trace_suffix="_referral",
    ) as page_obj:
        yield page_obj


@contextlib.asynccontextmanager
async def _partner_ui_session(
    request: pytest.FixtureRequest,
    settings: Settings,
    result_dir: Path,
    email: str | None,
    password: str | None,
    totp_secret: str | None,
    *,
    trace_suffix: str = "",
    login: bool = True,
) -> AsyncGenerator[Page]:
    """One fresh partner-portal browser session for *email* (see partner_authenticated_page).

    ``login=False`` yields the page still signed out — for a test whose subject IS the login.
    """
    partner_url = settings.partner_base_url
    if partner_url is None:
        pytest.skip("BLOCKED: PARTNER_BASE_URL not configured — cannot run partner UI tests")
    partner_url = str(partner_url)
    trace_name = request.node.name.replace("/", "_").replace("\\", "_") + trace_suffix
    viewport = {"width": 375, "height": 812} if request.node.get_closest_marker("mobile") else None
    async with async_playwright() as playwright:
        browser, context = await _create_browser_context(
            playwright,
            settings,
            result_dir,
            base_url=partner_url,
            viewport=viewport,
        )
        page_obj = await context.new_page()
        request.node._playwright_page = page_obj
        try:
            try:
                if login:
                    await login_ui(
                        page_obj,
                        partner_url,
                        email,
                        password,
                        login_page_cls=PartnerLoginPage,
                        totp_secret=totp_secret,
                    )
            except Exception as exc:  # noqa: BLE001 — precondition, not the feature under test
                logger.error("Login UI (partner) FAILED — blocking this test: {}", exc)
                pytest.skip(f"BLOCKED: partner UI login failed — {blocked_reason(exc)}")
            yield page_obj
        finally:
            await _save_page_artifacts(page_obj, request, result_dir)
            await context.tracing.stop(path=str(result_dir / "traces" / f"{trace_name}.zip"))
            video = page_obj.video
            await page_obj.close()
            await context.close()
            await _rename_video(video, request, result_dir)
            await browser.close()


@pytest.fixture
def open_partner_session(request: pytest.FixtureRequest, settings: Settings, result_dir: Path):
    """Factory: a fresh, SIGNED-OUT partner-portal browser session (async context manager).

    For tests whose subject is the portal login itself (a user created mid-test, a first
    login, a 2FA enrolment) — the test drives the login, so a failure there is a FAIL, not
    a BLOCKED precondition::

        async with open_partner_session("_first_login") as portal_page:
            await login_ui(portal_page, ...)
    """

    def _open(trace_suffix: str = "_portal"):
        return _partner_ui_session(
            request, settings, result_dir, None, None, None, trace_suffix=trace_suffix, login=False
        )

    return _open


@pytest.fixture
def make_partner_page(partner_authenticated_page: Page, settings: Settings):
    """Factory for partner-portal page objects (bound to the partner base URL)."""

    def _make(page_cls):
        return page_cls(partner_authenticated_page, str(settings.partner_base_url))

    return _make


@pytest.fixture
def make_referral_partner_page(referral_partner_page: Page, settings: Settings):
    """Factory for page objects bound to the fixed REFERRAL partner's session."""

    def _make(page_cls):
        return page_cls(referral_partner_page, str(settings.partner_base_url))

    return _make


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def api_token(settings: Settings) -> AsyncGenerator[str]:
    """JWT token valid for the entire test session.

    Session-scoped: one API login per run.  Tokens typically live for hours,
    so there is no need to re-authenticate before every test.

    Logs an INFO line on login and a ``FINISH Disconnect API`` banner at
    session teardown so API runs are bracketed the same way UI runs are.

    Delegates to :func:`utils.login_helpers.login_api`.
    """
    logger.info("Login API - requesting the shared session token for all API tests")
    email, password = require_credentials(settings.test_email, settings.test_password)
    try:
        token = await login_api(
            str(settings.api_base_url),
            str(settings.base_url),
            email,
            password,
            max_response_time_ms=settings.default_response_time_ms * 5,
        )
    except Exception as exc:  # noqa: BLE001 — precondition failure → BLOCKED, not a test defect
        logger.error("Login API FAILED — blocking the run: {}", exc)
        pytest.skip(f"BLOCKED: shared SA API login failed — {blocked_reason(exc)}")
    logger.info("Login API complete - token cached (no re-login for the rest of the run)")
    yield token
    logger.log("FINISH", "Disconnect API - shared API session token released")


# Sign-in is a POST, so base_client deliberately does not retry it (a retried create could
# double-create). Signing in creates nothing, so the approver login retries on its own —
# on transport errors, gateway 502/503/504 and an over-SLA response, i.e. the outages a
# second try can fix. Never on a 4xx: retrying a 401 would just hammer a wrong password.
_APPROVER_LOGIN_ATTEMPTS = 3


def _is_transport_error(exc: BaseException) -> bool:
    seen: BaseException | None = exc
    while seen is not None:
        if isinstance(seen, httpx.TransportError):
            return True
        seen = seen.__cause__ or seen.__context__
    return False


_GATEWAY_ERROR_RE = re.compile(r"\bgot 50[234]\b")


def _is_retryable_login_error(exc: BaseException) -> bool:
    """A failure a second sign-in attempt can plausibly fix (see the note above)."""
    text = str(exc)
    return (
        _is_transport_error(exc)
        or bool(_GATEWAY_ERROR_RE.search(text))
        or "exceeded limit" in text  # base_client's over-SLA assertion
    )


async def login_qa_approver(
    settings: Settings, *, login=login_api, sleep=asyncio.sleep
) -> ApproverLogin:
    """Log the QA approver (ADMIN2) in — retrying transport errors — or say why it can't.

    A plain function (``login`` / ``sleep`` injectable) so the retry and the classification
    are unit-tested without a network; the ``approver_login`` fixture only calls it.
    """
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


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def approver_login(settings: Settings) -> AsyncGenerator[ApproverLogin]:
    """Session login of the SECOND SA actor — the one that APPROVES what the first created.

    The approval chain forbids the REQUESTER from approving its own record (the same rule a
    code review encodes: the author does not approve their own PR). Seeding therefore
    creates with ``ADMIN_*`` and approves with ``ADMIN2_*``.

    There is NO fallback to the creating account any more. It used to fall back, and that
    can never work while the chain is on: on 2026-10-13 one ADMIN2 sign-in timeout made
    the creator the "approver", and the approve was refused with a 400/403 that read like a
    BE defect. Instead this reports WHY the approver is unavailable, and every test that
    actually approves turns BLOCKED with that reason (see ``BlockedApprover``).
    """
    result = await login_qa_approver(settings)
    yield result
    if result.token:
        logger.log("FINISH", "Disconnect API - approver session token released")


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def approver_api_token(approver_login: ApproverLogin) -> AsyncGenerator[str]:
    """The QA approver's token — empty when it is unavailable (see ``approver_login``)."""
    yield approver_login.token


@pytest.fixture(scope="session")
def referral_token_cache() -> dict[str, Any]:
    """One API login per fixed account per run, shared by ``referral_portal`` / ``channel_portal``."""
    return {}


@contextlib.asynccontextmanager
async def _fixed_portal_session(
    settings: Settings,
    cache: dict[str, Any],
    label: str,
    email: str | None,
    password: str | None,
    totp_secret: str | None,
) -> AsyncGenerator[tuple[Any, str, str]]:
    """``(portal_client, partner_id, user_id)`` for a FIXED portal account (see referral_portal).

    The token is cached per account for the run. Every use re-checks it with ``/auth/me`` and
    logs in again on 401: the portal keeps ONE session per user (measured 2026-11-02 — a
    second login revokes the first), so any other login of the account ends the cached one.
    """
    if not (email and password):
        pytest.skip(f"BLOCKED: the {label} account is not configured in .env")
    pbase = str(settings.partner_base_url).rstrip("/")

    async def login() -> None:
        cache[label] = await login_api(
            str(settings.api_base_url).rstrip("/"),
            pbase,
            email,
            password,
            auth_cls=PartnerAuthClient,
            totp_secret=totp_secret,
        )

    client = None
    try:
        if not cache.get(label):
            await login()
        client = portal_client(settings, cache[label], app_origin=pbase)
        me = await client.me(expected_status=None)
        if me.status_code == 401:
            await client.close()
            await login()
            client = portal_client(settings, cache[label], app_origin=pbase)
            me = await client.me()
        data = me.json().get("data") or me.json()
        partner_id, user_id = data.get("partnerId"), data.get("userId")
        if not (partner_id and user_id):
            raise RuntimeError(f"/auth/me returned no partnerId / userId: {sorted(data)}")
        logger.info("SETUP: {} partner portal session (partner {})", label, partner_id)
    except Exception as exc:  # noqa: BLE001 — precondition failure → BLOCKED, not a defect
        if client:
            await client.close()
        pytest.skip(f"BLOCKED: could not sign in the {label} partner — {blocked_reason(exc)}")
    try:
        yield client, partner_id, user_id
    finally:
        await client.close()


@pytest_asyncio.fixture
async def referral_portal(
    settings: Settings, referral_token_cache: dict[str, Any]
) -> AsyncGenerator[tuple[Any, str, str]]:
    """``(portal_client, partner_id, user_id)`` signed in as the fixed REFERRAL partner.

    Replaces ``mint_partner_session``: since 2026-11-02 a freshly invited user can only sign
    in after activating from the emailed link (manual), so a throwaway session can no longer
    be minted. The account is SHARED with the referral E2E: a test may add data to it (deals
    accumulate — accepted 2026-11-02) and must remove whatever it can (bank accounts,
    certifications, territories), but must never change its password, 2FA or session
    (no logout). BLOCKED when the account is not configured or cannot sign in.
    """
    async with _fixed_portal_session(
        settings,
        referral_token_cache,
        "Referral",
        settings.partner_referral_email,
        settings.partner_referral_password,
        settings.partner_referral_totp_secret,
    ) as session:
        yield session


@pytest_asyncio.fixture
async def channel_portal(
    settings: Settings, referral_token_cache: dict[str, Any]
) -> AsyncGenerator[tuple[Any, str, str]]:
    """Same as ``referral_portal`` for the fixed CHANNEL partner (PARTNER_CHANNEL_*).

    For tests that need a SECOND partner (e.g. cross-partner isolation). Its API login ends
    any open browser session of the account — never use it inside a UI test.
    """
    async with _fixed_portal_session(
        settings,
        referral_token_cache,
        "Channel",
        settings.partner_channel_email,
        settings.partner_channel_password,
        settings.partner_channel_totp_secret,
    ) as session:
        yield session


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def partner_profile(settings: Settings) -> AsyncGenerator[dict[str, Any]]:
    """The partner record of the account the portal UI tests log in with — read ONCE.

    Gives ``code`` / ``type`` / ``tier`` / ``status`` / ``id``, so a test asks the partner rules
    (``utils.partner_rules``) what THIS partner should see instead of hard-coding it.

    Session-scoped on purpose: it is created before any function-scoped page fixture, so
    its API login happens before every portal UI login. The partner refresh token is
    single-use — an API login made after the browser logged in invalidates the browser's
    session (TC _004/_005, 2026-10-13).
    """
    pbase = str(settings.partner_base_url).rstrip("/")
    try:
        email, password = require_credentials(
            settings.partner_channel_email, settings.partner_channel_password
        )
        token = await login_api(
            str(settings.api_base_url).rstrip("/"),
            pbase,
            email,
            password,
            auth_cls=PartnerAuthClient,
            totp_secret=settings.partner_channel_totp_secret,
        )
        client = portal_client(settings, token, app_origin=pbase)
        try:
            body = (await client.get_dashboard()).json()
        finally:
            await client.close()
    except Exception as exc:  # noqa: BLE001 — precondition failure → BLOCKED, not a test defect
        pytest.skip(f"BLOCKED: could not read the UI partner's profile — {blocked_reason(exc)}")
    partner = (body.get("data") or {}).get("partner") or {}
    profile = {k: partner.get(k) for k in ("code", "type", "tier", "status")}
    # The record id — lets an SA-side setup add throwaway members to THIS partner.
    profile["id"] = partner.get("_id")
    logger.info("UI partner profile: {}", profile)
    yield profile


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def approver_user_id(
    settings: Settings, approver_login: ApproverLogin
) -> AsyncGenerator[str]:
    """The QA approver's own user id, read from its token — never hard-coded.

    Needed because assigning an approval chain names the approver by id. Resolved once per
    session from ``GET /sa-auth-api/current-user``; an empty string when it cannot be read,
    which ``assign_single_approver`` reports rather than crashing the run.

    When the approver is unavailable this does NOT call current-user at all: with the old
    creator fallback that call returned the CREATOR's id, which was then assigned as the
    approver and refused by the BE.
    """
    if approver_login.blocked_reason:
        logger.warning("QA approver user id not resolved — {}", approver_login.blocked_reason)
        yield ""
        return
    client = AuthClient(
        str(settings.api_base_url),
        token=approver_login.token,
        max_response_time_ms=settings.default_response_time_ms,
        app_origin=str(settings.base_url),
    )
    user_id = ""
    try:
        response = await client.get("/sa-auth-api/current-user", expected_status=None)
        if response.status_code < 400:
            body = response.json()
            data = body.get("data", body)
            user_id = str(data.get("_id") or data.get("id") or "")
    except Exception as exc:  # noqa: BLE001 — resolved lazily; absence is handled downstream
        logger.warning("Could not resolve the QA approver's user id: {}", exc)
    finally:
        await client.close()
    if user_id:
        logger.info("QA approver user id resolved: {}", user_id)
    else:
        logger.warning("QA approver user id is unknown — approval chains cannot be assigned")
    yield user_id


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def second_approver_user_id(settings: Settings) -> AsyncGenerator[str]:
    """The user id of the SECOND QA approver (ADMIN3) — "" when it is not configured or
    cannot sign in; tests that need two approvers report BLOCKED on "".

    One API login per run (session scope): staging answers 429 "Too many sign-in attempts"
    when an account signs in repeatedly within a few minutes.
    """
    if not (settings.admin3_email and settings.admin3_password):
        yield ""
        return
    user_id = ""
    client = None
    try:
        token = await login_api(
            str(settings.api_base_url),
            str(settings.base_url),
            settings.admin3_email,
            settings.admin3_password,
        )
        client = AuthClient(
            str(settings.api_base_url),
            token=token,
            max_response_time_ms=settings.default_response_time_ms * 5,
            app_origin=str(settings.base_url),
        )
        user_id = str((await client.me()).id)
    except Exception as exc:  # noqa: BLE001 — absence is reported BLOCKED by the caller
        logger.warning("Could not resolve the second QA approver (ADMIN3): {}", exc)
    finally:
        if client:
            await client.close()
    yield user_id


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def sa_user_id(settings: Settings, api_token: str) -> AsyncGenerator[str]:
    """The id of the SA user the SA UI tests log in as (TEST_EMAIL) — never hard-coded.

    An SA drawer offers Approve / Mark as Won / Resolve conflict only to the user assigned to
    that role on that record, so a UI test that drives one of them first assigns the role to
    THIS user through the API. Empty string when it cannot be read; callers report BLOCKED.
    """
    client = AuthClient(
        str(settings.api_base_url),
        token=api_token,
        max_response_time_ms=settings.default_response_time_ms * 5,
        app_origin=str(settings.base_url),
    )
    user_id = ""
    try:
        user_id = str((await client.me()).id)
    except Exception as exc:  # noqa: BLE001 — absence is handled by the caller
        logger.warning("Could not resolve the SA UI user's id: {}", exc)
    finally:
        await client.close()
    yield user_id


@pytest.fixture
def assign_qa_approver(
    approver_user_id: str,
    sa_partners_client: SaPartnersClient,
    sa_deals_client: SaDealsClient,
):
    """Reusable STEP: pin one record's approval chain to the QA approver (count = 1).

    Any test that has to get a partner or a deal approved calls this first, so the record
    carries exactly one approver who is NOT its creator::

        await assign_qa_approver(partner_id, kind="partner")
        await sa_approver_client.approve_partner(partner_id)   # approved by the QA account

        await assign_qa_approver(deal_id, kind="deal")

    Why it exists and why the count is 1 (never 0) is documented in
    ``pytest_support.approval``. Returns True when the chain was assigned.
    """

    async def _assign(record_id: str, *, kind: str = "partner") -> bool:
        setter = {
            "partner": sa_partners_client.set_partner_approval_config,
            "deal": sa_deals_client.set_deal_approval_config,
        }.get(kind)
        if setter is None:
            raise ValueError(f"kind must be 'partner' or 'deal', got {kind!r}")
        return await assign_single_approver(setter, record_id, approver_user_id, label=kind)

    return _assign


@pytest_asyncio.fixture
async def sa_approver_client(
    settings: Settings, approver_login: ApproverLogin
) -> AsyncGenerator[SaPartnersClient | BlockedApprover]:
    """SA Partners client bound to the APPROVER actor (see ``approver_login``).

    A ``BlockedApprover`` when that account is unavailable: approving through it marks the
    test BLOCKED with the reason, instead of failing it on the creator's refusal.
    """
    if approver_login.blocked_reason:
        yield BlockedApprover(approver_login.blocked_reason)
        return
    client = SaPartnersClient(
        str(settings.api_base_url),
        token=approver_login.token,
        max_response_time_ms=settings.default_response_time_ms,
        app_origin=str(settings.base_url),
    )
    yield client
    await client.close()


@pytest_asyncio.fixture
async def auth_client(settings: Settings, api_token: str) -> AsyncGenerator[AuthClient]:
    """Authenticated AuthClient — fresh instance per test, token from session."""

    client = AuthClient(
        str(settings.api_base_url),
        token=api_token,
        max_response_time_ms=settings.default_response_time_ms,
        app_origin=str(settings.base_url),
    )
    yield client
    await client.close()


@pytest_asyncio.fixture
async def sa_partners_client(
    settings: Settings,
    api_token: str,
    sa_approver_client: SaPartnersClient,
    approver_user_id: str,
) -> AsyncGenerator[SaPartnersClient]:
    """Authenticated SA Partners API client (sa-partners-api), token from session.

    Carries the QA approver alongside it, so ``approve_partner`` assigns the partner's
    chain to that account and lets IT approve — the creator may not approve its own
    partner. Every call site (seeding, ``provision_partner_user``, the approval TCs) gets
    this for free.
    """

    client = SaPartnersClient(
        str(settings.api_base_url),
        token=api_token,
        max_response_time_ms=settings.default_response_time_ms,
        app_origin=str(settings.base_url),
    )
    client.approver_client = sa_approver_client
    client.approver_user_id = approver_user_id
    yield client
    await client.close()


@pytest_asyncio.fixture
async def sa_deals_approver_client(
    settings: Settings, approver_login: ApproverLogin
) -> AsyncGenerator[SaDealsClient | BlockedApprover]:
    """SA Deals client bound to the QA APPROVER actor — it approves what the creator cannot.

    A ``BlockedApprover`` when that account is unavailable (see ``sa_approver_client``).
    """
    if approver_login.blocked_reason:
        yield BlockedApprover(approver_login.blocked_reason)
        return
    client = SaDealsClient(
        str(settings.api_base_url),
        token=approver_login.token,
        max_response_time_ms=settings.default_response_time_ms,
        app_origin=str(settings.base_url),
    )
    yield client
    await client.close()


@pytest_asyncio.fixture
async def sa_deals_client(
    settings: Settings,
    api_token: str,
    sa_deals_approver_client: SaDealsClient,
    approver_user_id: str,
) -> AsyncGenerator[SaDealsClient]:
    """Authenticated SA Deals API client (sa-partners-api /v1/sa/deals), token from session.

    Carries the QA approver alongside it, so ``approve_deal`` / ``reject_deal`` can assign
    the deal's chain to that account and let IT make the call — the creator may not approve
    its own deal. Call sites stay unchanged.
    """

    client = SaDealsClient(
        str(settings.api_base_url),
        token=api_token,
        max_response_time_ms=settings.default_response_time_ms,
        app_origin=str(settings.base_url),
    )
    client.approver_client = sa_deals_approver_client
    client.approver_user_id = approver_user_id
    yield client
    await client.close()


@pytest_asyncio.fixture
async def sa_commissions_client(
    settings: Settings, api_token: str
) -> AsyncGenerator[SaCommissionsClient]:
    """Authenticated SA Commissions API client (sa-partners-api /v1/sa/commissions)."""

    client = SaCommissionsClient(
        str(settings.api_base_url),
        token=api_token,
        max_response_time_ms=settings.default_response_time_ms,
        app_origin=str(settings.base_url),
    )
    yield client
    await client.close()


@pytest_asyncio.fixture
async def sa_cleanup(settings: Settings) -> AsyncGenerator[SaCleanup]:
    """Deletes records a UI test created through the browser. Logs in LAZILY.

    Why not reuse ``sa_partners_client`` / ``api_token``:

    * ``api_token`` calls ``pytest.skip`` when the SA API login fails. That is right for
      an API test (no token = nothing to test) but wrong for a UI test, which needs only
      the UI login — staging answers ``/sign-in/credentials`` with 500
      ``MongoWriteConcernError`` often enough that coupling the two would make the whole
      UI suite hostage to an unrelated API outage. Here a failed login only disables
      cleanup (reported as a leak); the UI test still runs.
    * The login is deferred to the first cleanup call, i.e. teardown. stgsa's SA auth
      uses a rotating, single-use refresh cookie (see ``authenticated_page``), so an API
      session held open ALONGSIDE the browser session for the length of the test can
      rotate the session out from under the UI. Logging in only after the UI work is
      done keeps the two sessions from overlapping.

    Request ``created_resources`` AFTER this fixture so the cleanups run before the
    client is closed::

        async def test_x(sa_cleanup, make_page, created_resources):
            ...
            created_resources.add(lambda: sa_cleanup.delete_partner_by_name(company))
    """

    async def _login() -> SaPartnersClient | None:
        if not (settings.admin_email and settings.admin_password):
            logger.warning(
                "UI cleanup DISABLED: ADMIN_EMAIL/ADMIN_PASSWORD are not configured — "
                "records created through the UI will be left on staging."
            )
            return None
        try:
            token = await login_api(
                str(settings.api_base_url),
                str(settings.base_url),
                settings.admin_email,
                settings.admin_password,
                max_response_time_ms=settings.default_response_time_ms * 5,
            )
        except Exception as exc:  # noqa: BLE001 — cleanup is best-effort, never a blocker
            # Include the exception TYPE: httpx timeout errors stringify to "", so
            # blocked_reason() alone would render an empty, undebuggable reason.
            logger.warning(
                "UI cleanup DISABLED: SA API login failed ({}: {}). The test result is "
                "unaffected, but anything it created is left on staging. Sweep with: "
                "python -m utils.cleanup_staging",
                type(exc).__name__,
                blocked_reason(exc),
            )
            return None
        return SaPartnersClient(
            str(settings.api_base_url),
            token=token,
            # Cleanup is a setup-grade call, not the assertion under test: staging
            # mutations routinely take 10-25s, so a tight SLA would only add noise.
            max_response_time_ms=SETUP_RESPONSE_TIME_MS,
            app_origin=str(settings.base_url),
        )

    cleanup = SaCleanup(_login)
    try:
        yield cleanup
    finally:
        await cleanup.aclose()


@pytest.fixture
def test_user(fake: Faker) -> dict[str, str]:
    """Return a dict of generated user data for use as test input."""

    return {
        "first_name": fake.first_name(),
        "last_name": fake.last_name(),
        "email": fake.unique.email(),
        "department": fake.job(),
    }


# ---------------------------------------------------------------------------
# Cleanup — track resources a test creates and remove them on teardown
# ---------------------------------------------------------------------------


class _CleanupRegistry:
    """Collects async teardown callbacks registered during a test."""

    def __init__(self) -> None:
        self.cleanups: list[Callable[[], Awaitable[Any]]] = []

    def add(self, cleanup: Callable[[], Awaitable[Any]]) -> None:
        """Register an async cleanup callback, e.g. ``lambda: client.delete(...)``."""
        self.cleanups.append(cleanup)

    def __len__(self) -> int:
        return len(self.cleanups)


@pytest_asyncio.fixture
async def created_resources() -> AsyncGenerator[_CleanupRegistry]:
    """Track resources a test creates and delete them on teardown (LIFO order).

    Register a cleanup for ANYTHING you create so it is removed even when the
    test fails::

        async def test_create_tenant(auth_client, created_resources):
            from utils.data_factory import make_tenant
            resp = await auth_client.post("/tenants", json=make_tenant())
            tenant_id = resp.json()["data"]["id"]
            created_resources.add(lambda: auth_client.delete(f"/tenants/{tenant_id}"))
            # ... assertions ...
        # teardown auto-deletes the tenant, pass OR fail.

    Cleanups run in reverse creation order; a failing cleanup is logged but never
    blocks the others or fails the test.
    """
    registry = _CleanupRegistry()
    yield registry
    for cleanup in reversed(registry.cleanups):
        try:
            await cleanup()
        except Exception as exc:  # noqa: BLE001 — cleanup must never break teardown
            logger.warning("Resource cleanup failed (non-blocking): {}", exc)


@pytest.fixture
def seeded_partner(
    sa_partners_client: SaPartnersClient,
    sa_approver_client: SaPartnersClient,
    approver_user_id: str,
    created_resources: _CleanupRegistry,
):
    """Create a partner with its cleanup ALREADY registered — impossible to forget.

    Requests ``sa_partners_client`` before ``created_resources`` on purpose: that sets the
    setup order, so at teardown the registered DELETEs run BEFORE the client closes.

    Thin wrapper over ``pytest_support.seeding.seed_partner``, where the rules and the
    reasoning live (that module is Playwright-free so the selftests cover it in CI)::

        partner = await seeded_partner()                    # pending
        active = await seeded_partner(approve=True)          # pending -> active
        custom = await seeded_partner(payload=make_partner(type="referral"))

    Returns the create response unchanged: call sites keep using ``partner.partner_id``
    and ``partner.data``.
    """

    async def _seed(*, approve: bool = False, payload: dict[str, Any] | None = None):
        return await seed_partner(
            sa_partners_client,
            created_resources.add,
            approve=approve,
            payload=payload,
            approver_client=sa_approver_client,
            approver_user_id=approver_user_id,
        )

    return _seed


async def _all_pages(list_call, *, limit: int = 100, max_pages: int = 50) -> list[dict]:
    """Every row of a ``{data, total}`` SA list endpoint that takes ``params=`` (page, limit)."""
    rows: list[dict] = []
    for page in range(1, max_pages + 1):
        body = (await list_call(params={"page": page, "limit": limit})).json()
        batch = body.get("data") or []
        rows += batch
        if not batch or len(batch) < limit or len(rows) >= (body.get("total") or 0):
            break
    return rows


@pytest_asyncio.fixture(scope="module", loop_scope="session")
async def attributed_client(settings, api_token, approver_api_token, approver_user_id):
    """ONE attributed "My Clients" row, shared by every card test in this module.

    Yields ``{partner_id, client_tenant_id, attribution_id}`` — plain data, never a live
    client: the tests run on per-function event loops, so an httpx client built here
    (session loop) could not be awaited from them.

    Why shared rather than per-test (the usual self-contained rule): the only way to mint a
    row is ``assign-tenant``, which attaches a REAL staging tenant. Sharing makes that one
    attach per run instead of one per test, and one attach is one chance to strand it.

    The row is attached to the FIXED Referral partner (config ``test_members.referral``), so
    ``client_portal`` can read it as that partner's own admin. A throwaway partner would need
    a fresh user, and since 2026-10-29 an invitee signs in only after the e-mailed activation
    (and staging caps invites at 50 per caller per 24 h). Teardown terminates the attribution;
    the partner is never deleted — it stays ACTIVE, so the terminate always succeeds.
    """
    if not approver_user_id or not approver_api_token:
        pytest.skip(
            "BLOCKED: the QA approver account is unavailable, so the attribution cannot be "
            "terminated on teardown and no client can be attached"
        )
    partner_id = partner_id_of("referral")
    if not partner_id:
        pytest.skip("BLOCKED: no referral partner_id under test_members in config.yaml")

    api = str(settings.api_base_url)
    origin = str(settings.base_url)
    slow = settings.default_response_time_ms * 5
    sa = SaPartnersClient(api, token=api_token, max_response_time_ms=slow, app_origin=origin)
    approver = SaPartnersClient(
        api, token=approver_api_token, max_response_time_ms=slow, app_origin=origin
    )
    deals = SaDealsClient(api, token=api_token, max_response_time_ms=slow, app_origin=origin)
    tenants_client = SaTenantsClient(
        api, token=api_token, max_response_time_ms=slow, app_origin=origin
    )
    sa.approver_client, sa.approver_user_id = approver, approver_user_id

    attribution_id = None
    try:
        plan_id = await deals.pick_billing_plan_id()

        # A tenant nobody has claimed yet — discovered, never hard-coded, so repeat runs do
        # not fight over the same row.
        # Every page of both lists: a tenant attributed on page 2 is NOT free (93
        # attributions on 2026-11-26, close to one page), and a free tenant may sit past
        # the first page of tenants.
        tenants = await _all_pages(tenants_client.list_tenants)
        taken = {str(a.get("clientTenantId")) for a in await _all_pages(sa.list_attributions)}
        tenant = next(
            (t for t in tenants if str(t.get("id")) not in taken and t.get("status") == "ACTIVE"),
            None,
        )
        if tenant is None:
            pytest.skip(
                "BLOCKED: every ACTIVE tenant on staging is already attributed, so no client "
                "can be attached without disturbing an existing attribution"
            )

        client_tenant_id = str(tenant["id"])
        await deals.assign_tenant(
            {
                "partnerId": partner_id,
                "tenantId": client_tenant_id,
                "dealType": "referral",
                "actualAcvCents": 120_000,
                "prospectName": "QA-AUTO My Clients",
                "prospectCountry": "VN",
                "planId": plan_id,
            }
        )
        rows = (
            await sa.list_attributions(params={"partnerId": partner_id, "limit": 100})
        ).json().get("data") or []
        # The shared partner holds other attributions (the E2E's): take THIS tenant's.
        mine = next((r for r in rows if str(r.get("clientTenantId")) == client_tenant_id), None)
        assert mine, f"assign-tenant returned 201 but wrote no attribution for {client_tenant_id}"
        attribution_id = mine["_id"]

        logger.info(
            "SETUP: partner={} tenant={} attribution={}",
            partner_id,
            client_tenant_id,
            attribution_id,
        )
        yield {
            "partner_id": partner_id,
            "client_tenant_id": client_tenant_id,
            "attribution_id": attribution_id,
        }
    finally:
        if attribution_id:
            resp = await sa.terminate_attribution(
                attribution_id,
                reason="QA automation teardown — releasing the shared My Clients tenant",
                approved_by=approver_user_id,
                expected_status=None,
            )
            logger.info("TEARDOWN: terminate attribution → {}", resp.status_code)
        for c in (sa, approver, deals, tenants_client):
            await c.close()


# An existing deal is chosen only when it has been WON for at least this long, so a deal that
# another TC of the same run has just won (and may still be working on) is never picked.
_ACCRUAL_DEAL_MIN_AGE = timedelta(hours=24)
# goLiveAt + 12 months must still lie this far ahead: step 3 pays "today" inside the window.
_ACCRUAL_WINDOW_MARGIN = timedelta(days=30)


def _iso(value: Any) -> datetime | None:
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")) if value else None


@pytest_asyncio.fixture
async def won_referral_deal(settings, sa_deals_client, sa_commissions_client):
    """An EXISTING won Referral deal of the fixed Referral partner, ready for a payment.

    Yields ``{partner_id, deal_id, tenant_id, go_live_at, rate}``. Nothing is created and
    nothing is torn down: the commissions a run accrues stay on that partner's deal.

    Until 2026-11-05 this minted its own partner → deal → win → tenant, but a fresh win now
    takes ~20-28 min to reach provisioningState='resolved' (BUG-API-060), so the TCs were
    always BLOCKED. A deal qualifies when (BE: ``findAttributedDeal`` + ``isAccruableDeal``):

    * it belongs to ``test_members.referral.partner_id``, is ``won`` and ``referral``;
    * it went through the win flow — ``provisioningState='resolved'`` with ``wonTenantId`` and
      ``goLiveAt`` (assign-tenant deals of other TCs carry no provisioningState);
    * its rate is stamped (``commissionRate``), so step 2 has an exact expectation;
    * it was won >= 24 h ago — never a deal another TC of this run has just won;
    * ``goLiveAt`` + 12 months is still >= 30 days away (inside the accrual window);
    * its tenant has NO other WON deal — BE accrues nothing then (accrual_multiple_won_deals);
    * it holds no legacy one-shot commission (a row without ``invoiceId``) — BE skips those.

    The newest qualifying deal is used; none → BLOCKED in setup.
    """
    if not settings.sa_internal_api_key:
        pytest.skip(
            "BLOCKED: SA_INTERNAL_API_KEY is not set — the test payment event "
            "(POST /v1/sa/admin/test-payment-event) only accepts the internal x-api-key"
        )
    partner_id = partner_id_of("referral")
    if not partner_id:
        pytest.skip("BLOCKED: test_members.referral.partner_id is not set in config.yaml")

    won: list[dict] = []
    for page in range(1, 51):
        rows = (
            await sa_deals_client.list_deals(params={"status": "won", "page": page, "limit": 100})
        ).json().get("data") or []
        won += rows
        if len(rows) < 100:
            break
    won_per_tenant: dict[str, int] = {}
    for d in won:
        if d.get("wonTenantId"):
            t = str(d["wonTenantId"])
            won_per_tenant[t] = won_per_tenant.get(t, 0) + 1

    now = datetime.now(UTC)
    candidates = [
        d
        for d in won
        if str(d.get("partnerId")) == partner_id
        and d.get("dealType") == "referral"
        and d.get("provisioningState") == "resolved"
        and d.get("wonTenantId")
        and d.get("commissionRate") is not None
        and (_iso(d.get("closedAt")) or now) <= now - _ACCRUAL_DEAL_MIN_AGE
        and (go_live := _iso(d.get("goLiveAt")))
        and go_live + timedelta(days=365) >= now + _ACCRUAL_WINDOW_MARGIN
        and won_per_tenant.get(str(d["wonTenantId"])) == 1
    ]
    candidates.sort(key=lambda d: str(d.get("closedAt")), reverse=True)
    for deal in candidates:
        rows = (await sa_commissions_client.list_commissions(deal_id=deal["_id"], limit=50)).data
        if any(not r.get("invoiceId") for r in rows):
            continue  # legacy one-shot row → BE never accrues on this deal
        logger.info(
            "SETUP: existing referral deal {} (tenant {}, won {}, goLiveAt {}, rate {}) "
            "— {} candidate(s) of {} WON deals",
            deal["_id"],
            deal["wonTenantId"],
            deal.get("closedAt"),
            deal.get("goLiveAt"),
            deal.get("commissionRate"),
            len(candidates),
            len(won),
        )
        yield {
            "partner_id": partner_id,
            "deal_id": deal["_id"],
            "tenant_id": str(deal["wonTenantId"]),
            "go_live_at": deal["goLiveAt"],
            "rate": deal["commissionRate"],
        }
        return
    pytest.skip(
        f"BLOCKED: the Referral partner {partner_id} has no WON referral deal fit for a "
        f"payment (resolved, rate stamped, won >= 24 h ago, inside the 12-month window, sole "
        f"WON deal of its tenant) — {len(candidates)} candidate(s) of {len(won)} WON deals"
    )


@pytest_asyncio.fixture
async def client_portal(attributed_client, referral_portal):
    """A partner-portal session for the partner that owns the shared client (its admin)."""
    portal, partner_id, _user_id = referral_portal
    if partner_id != attributed_client["partner_id"]:
        pytest.skip(
            f"BLOCKED: the Referral login belongs to partner {partner_id}, not to "
            f"test_members.referral.partner_id {attributed_client['partner_id']} — fix config.yaml"
        )
    yield portal
