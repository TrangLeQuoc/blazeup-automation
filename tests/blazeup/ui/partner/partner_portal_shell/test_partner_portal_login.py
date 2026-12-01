"""Partner Portal — sign-in, password and session guards (UI).

PARTNER_UI_SECURITY_COMPLIANCE_005: a wrong password, an unknown email and empty fields are
refused on stgpartners /login with a message about the credentials — never a page that
reads as an expired session — and the right credentials still sign in afterwards.
PARTNER_UI_SECURITY_COMPLIANCE_006: a signed-out visitor opening any portal page by URL is
sent to /login, and no portal data is served on the way.
PARTNER_UI_SECURITY_COMPLIANCE_007: "Forgot password?" validates the email and answers every
address with the same neutral sentence (no account enumeration).
PARTNER_UI_SECURITY_COMPLIANCE_008: the Profile "Change Password" form refuses an empty form,
a confirmation that does not match and a wrong current password — each with a message, and
without signing the user out.
PARTNER_UI_SECURITY_COMPLIANCE_009: a non-admin turns 2FA on and off from the Profile.
PARTNER_UI_SECURITY_COMPLIANCE_010: the login's Show / Hide password button reveals and masks
the typed password without changing it.

Why the UI and not only the API (2061009 / 2061405 assert the HTTP status, BUG-API-045): the
BE is moving a refused login from 400 back to 401 (dev, 2026-10-29). A frontend that treats
every 401 as "session expired" would then show the wrong screen or reload — only the form
shows that. The login's status code is therefore LOGGED here, never asserted, so this TC
passes on 400 and on 401 alike and fails only on what the user sees.

Lockout safety: the account locks after 4 consecutive wrong passwords (30 min, measured in
PARTNER_API_PARTNER_USERS_015), and it is the SHARED portal account. This TC types
ONE wrong password on it and signs in successfully right after (step 4); the unknown-email
attempt locks nobody.
"""

import contextlib

import pytest
from loguru import logger

from locators.blazeup.partner.login_locators import PartnerLoginLocators as LL
from locators.blazeup.partner.partner_shell_locators import PartnerShellLocators as SL
from locators.blazeup.partner.profile_locators import ProfileLocators
from pages.blazeup.partner.login_page import PartnerLoginPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from pages.blazeup.partner.profile_page import ProfilePage
from utils.data_factory import unique_email
from utils.helpers import require_credentials
from utils.log_helper import async_step

_WRONG_PASSWORD = "QA-AUTO WrongPassword!123"


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_005(settings, open_partner_session):
    """PARTNER_UI_SECURITY_COMPLIANCE_005: refused logins say why, the right one still works.

    Steps 1–3 soft-collect so one run reports every refused-login gap; step 4 is hard.
    """
    pbase = str(settings.partner_base_url).rstrip("/")
    email, password = require_credentials(
        settings.partner_channel_email, settings.partner_channel_password
    )
    gaps: list[str] = []

    async with open_partner_session("_login") as page:
        login = PartnerLoginPage(page, pbase)
        shell = PartnerShellPage(page, pbase)
        await login.open()
        await login.wait_form()

        async with async_step(
            "[1/4] Right email + wrong password → refused, with a credentials message",
            soft=gaps,
        ) as s:
            await login.mark_document()
            status = await login.submit_credentials(email, _WRONG_PASSWORD)
            logger.info("Login response for a wrong password: HTTP {}", status)
            wrong_password_message = await login.alert_text()
            s.check(
                "error shown",
                "<a credentials message>",
                wrong_password_message or "<none>",
                ok=bool(wrong_password_message),
            )
            s.check("still on /login", True, shell.signed_out())
            s.check("page not reloaded", True, await login.same_document())
            s.check("email kept", email, await login.email_value())
            s.check("no 'session expired' text", False, await login.session_expired_shown())

        async with async_step(
            "[2/4] Unknown email → the same message (no account enumeration)", soft=gaps
        ) as s:
            status = await login.submit_credentials(unique_email(), _WRONG_PASSWORD)
            logger.info("Login response for an unknown email: HTTP {}", status)
            unknown_message = await login.alert_text()
            s.check(
                "message",
                wrong_password_message or "<same as step 1>",
                unknown_message or "<none>",
                ok=bool(unknown_message) and unknown_message == wrong_password_message,
            )
            s.check("still on /login", True, shell.signed_out())

        async with async_step("[3/4] Empty email + password → nothing is sent", soft=gaps) as s:
            await login.clear_form()
            status = await login.submit_credentials("", "", timeout=3_000)
            s.check("login request", "<not sent>", status, ok=status is None)
            message = await login.email_validation_message()
            s.check("Email field message", "<required>", message or "<none>", ok=bool(message))

        async with async_step("[4/4] The right credentials (+ 2FA) still sign in") as s:
            await login.clear_form()
            await login.login(email, password, totp_secret=settings.partner_channel_totp_secret)
            s.check("left /login", True, await shell.wait_signed_in())
            await shell.wait_ready("dashboard")

    assert not gaps, "Refused-login gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: refused logins say why; the right credentials still sign in")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_006(settings, open_partner_session):
    """PARTNER_UI_SECURITY_COMPLIANCE_006: signed out, every portal page by URL goes to /login.

    Soft-collect: every route is tried, so one run names each page that leaks or stays open.
    """
    pbase = str(settings.partner_base_url).rstrip("/")
    gaps: list[str] = []

    async with open_partner_session("_signed_out") as page:
        shell = PartnerShellPage(page, pbase)
        login = PartnerLoginPage(page, pbase)
        served = shell.watch_data_api()

        async with async_step(
            "[1/2] Each portal page opened by URL lands on /login", soft=gaps
        ) as s:
            for route in (*SL.PROTECTED_ROUTES, "/clients/000417"):
                await shell.goto(route)
                s.check(f"{route} → /login", True, await shell.wait_signed_out())
            await login.wait_form()
            s.check("login form shown", True, await login.login_button_visible())

        async with async_step("[2/2] No portal data was served without a session", soft=gaps) as s:
            s.check("2xx data responses", "<none>", served or "<none>", ok=not served)

    assert not gaps, "Signed-out access gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every portal page asks a signed-out visitor to log in")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_007(settings, open_partner_session):
    """PARTNER_UI_SECURITY_COMPLIANCE_007: Forgot password validates input and never enumerates.

    Only a made-up address is submitted: a real one would reset that account's password.
    Steps 2–4 soft-collect.
    """
    pbase = str(settings.partner_base_url).rstrip("/")
    gaps: list[str] = []

    async with open_partner_session("_forgot") as page:
        login = PartnerLoginPage(page, pbase)
        await login.open()
        await login.wait_form()

        async with async_step("[1/5] 'Forgot password?' opens the reset form") as s:
            await login.open_forgot_password()
            s.check("'Reset your password' shown", True, await login.forgot_title().is_visible())
            s.check("Login button gone", False, await login.login_button_visible())

        async with async_step("[2/5] Empty email → Send is disabled", soft=gaps) as s:
            s.check("Send enabled", False, await login.forgot_send_button().is_enabled())

        async with async_step("[3/5] A malformed email → the browser stops it", soft=gaps) as s:
            status = await login.submit_forgot("not-an-email", timeout=3_000)
            s.check("reset request", "<not sent>", status, ok=status is None)
            message = await login.email_validation_message()
            s.check(
                "Email field message",
                "<explains the format>",
                message or "<none>",
                ok=bool(message),
            )

        async with async_step(
            "[4/5] An unknown email → 200 and the neutral sentence (no enumeration)", soft=gaps
        ) as s:
            status = await login.submit_forgot(unique_email())
            s.check("reset request", "2xx", status, ok=status is not None and 200 <= status < 300)
            notice = await login.forgot_notice()
            s.check("message", "If an account exists …", notice or "<none>", ok=bool(notice))

        async with async_step("[5/5] 'Back to sign in' returns to the login form") as s:
            await login.back_to_sign_in()
            s.check("login form", True, await login.login_button_visible())

    assert not gaps, "Forgot-password gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Forgot password validates and answers neutrally")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_008(make_partner_page):
    """PARTNER_UI_SECURITY_COMPLIANCE_008: Change Password refuses bad input, says why, keeps the session.

    Never submits a change that could succeed: the account is the shared one. Step 3 sends
    ONE wrong current password (the BE answers 401 — the user must stay signed in). Steps
    soft-collect.
    """
    profile = make_partner_page(ProfilePage)
    shell = make_partner_page(PartnerShellPage)
    gaps: list[str] = []
    await profile.open()

    async with async_step(
        "[1/3] Empty form → nothing is sent, the browser flags the first empty field", soft=gaps
    ) as s:
        status = await profile.submit_change_password(timeout=3_000)
        s.check("change-password request", "<not sent>", status, ok=status is None)
        field, message = await profile.browser_validation()
        s.check("flagged field", "Current Password", field or "<none>")
        s.check("browser message", "<required>", message or "<none>", ok=bool(message))

    async with async_step(
        "[2/3] New ≠ Confirm → 'New passwords do not match', nothing sent", soft=gaps
    ) as s:
        await profile.fill_change_password(
            _WRONG_PASSWORD, "QA-AUTO NewPass!123", "QA-AUTO Other!123"
        )
        before = await profile.form_text()
        status = await profile.submit_change_password(timeout=3_000)
        s.check("change-password request", "<not sent>", status, ok=status is None)
        message = await profile.form_message(before)
        s.check(
            "message",
            ProfileLocators.MISMATCH_MESSAGE,
            message or "<none>",
            ok=ProfileLocators.MISMATCH_MESSAGE in message,
        )

    async with async_step(
        "[3/3] Wrong current password → refused with a message, still signed in", soft=gaps
    ) as s:
        await profile.fill_change_password(
            _WRONG_PASSWORD, "QA-AUTO NewPass!123", "QA-AUTO NewPass!123"
        )
        before = await profile.form_text()
        status = await profile.submit_change_password()
        logger.info("change-password with a wrong current password: HTTP {}", status)
        s.check(
            "change-password request",
            "refused (4xx)",
            status,
            ok=status is not None and 400 <= status < 500,
        )
        message = await profile.form_message(before)
        s.check(
            "message shown", "<current password is wrong>", message or "<none>", ok=bool(message)
        )
        s.check("signed out", False, shell.signed_out())

    assert not gaps, "Change Password gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Change Password refuses bad input with a reason")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_009(settings, open_partner_session):
    """PARTNER_UI_SECURITY_COMPLIANCE_009: a non-admin turns 2FA on and off from the Profile.

    Runs on the fixed Viewer (PARTNER_VIEWER_*), never on the shared admin: an admin cannot
    switch 2FA off (PRD / dev 2026-11-01). The account starts and ENDS with 2FA off — the
    secret this test enrols is thrown away. Steps 2–3 soft-collect.
    """
    if not (settings.partner_viewer_email and settings.partner_viewer_password):
        pytest.skip("BLOCKED: PARTNER_VIEWER_EMAIL / PARTNER_VIEWER_PASSWORD are not configured")
    pbase = str(settings.partner_base_url).rstrip("/")
    email, password = settings.partner_viewer_email, settings.partner_viewer_password
    gaps: list[str] = []

    async with open_partner_session("_viewer_2fa") as page:
        login = PartnerLoginPage(page, pbase)
        shell = PartnerShellPage(page, pbase)
        profile = ProfilePage(page, pbase)
        try:
            async with async_step("Setup: sign in as the Viewer; 2FA is off"):
                await login.open()
                await login.wait_form()
                await login.login(email, password)
                assert await shell.wait_signed_in(), "precondition: the Viewer could not sign in"
                await profile.open()
                status = await profile.two_factor_status()
                if status != ProfileLocators.TWO_FACTOR_DISABLED:
                    pytest.skip(f"BLOCKED: the Viewer's 2FA is {status!r}, expected Disabled")

            async with async_step("[1/4] Set up 2FA (key + code) → Enabled") as s:
                await profile.set_up_two_factor()
                s.check("2FA", "Enabled", await profile.two_factor_status())

            async with async_step(
                "[2/4] Disable right away → Disabled, and nothing left open", soft=gaps
            ) as s:
                calls = profile.watch_mfa_calls()
                status = await profile.disable_two_factor(password)
                s.check("…/mfa/disable", "2xx", status, ok=status is not None and status < 300)
                s.check("2FA", "Disabled", await profile.two_factor_status())
                s.check("setup panel reopened", False, await profile.setup_panel_open())
                extra = [c for c in calls if c.endswith("setup")]
                s.check("new …/mfa/setup after disable", "<none>", extra or "<none>", ok=not extra)
                if await profile.setup_panel_open():
                    await profile.cancel_setup_panel()

            async with async_step(
                "[3/4] Set up again, leave the page, come back, Disable → clean", soft=gaps
            ) as s:
                await profile.set_up_two_factor()
                await shell.page_title("/dashboard", "Dashboard")
                await profile.open()
                s.check("2FA kept while away", "Enabled", await profile.two_factor_status())
                status = await profile.disable_two_factor(password)
                s.check("…/mfa/disable", "2xx", status, ok=status is not None and status < 300)
                s.check("2FA", "Disabled", await profile.two_factor_status())
                s.check("setup panel reopened", False, await profile.setup_panel_open())

            async with async_step("[4/4] Sign out and in again → no code is asked") as s:
                await shell.profile_menu_items()
                await shell.choose_profile_menu("Logout")
                assert await shell.wait_signed_out(), "Logout did not reach /login"
                await login.wait_form()
                await login.login(email, password)
                s.check("signed in without a 2FA code", True, await shell.wait_signed_in())
        finally:
            # Never leave the Viewer enrolled: its secret is not kept anywhere.
            with contextlib.suppress(Exception):
                await profile.open()
                if await profile.two_factor_status() == ProfileLocators.TWO_FACTOR_ENABLED:
                    await profile.disable_two_factor(password)

    assert not gaps, "2FA on/off gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the Viewer turned 2FA on and off; sign-in asks no code afterwards")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_010(settings, open_partner_session):
    """PARTNER_UI_SECURITY_COMPLIANCE_010: Show / Hide password reveals and masks the same value.

    Nothing is submitted. Steps soft-collect.
    """
    pbase = str(settings.partner_base_url).rstrip("/")
    typed = "QA-AUTO Reveal!123"
    gaps: list[str] = []

    async with open_partner_session("_show_password") as page:
        login = PartnerLoginPage(page, pbase)
        await login.open()
        await login.wait_form()

        async with async_step("[1/3] The typed password is masked", soft=gaps) as s:
            await login.type_password(typed)
            kind, value = await login.password_field()
            s.check("input type", "password", kind)
            s.check("value", typed, value)
            await s.check_visible("'Show password'", login.password_toggle(LL.SHOW_PASSWORD))

        async with async_step("[2/3] 'Show password' → readable, same value", soft=gaps) as s:
            await login.click_password_toggle(LL.SHOW_PASSWORD)
            kind, value = await login.password_field()
            s.check("input type", "text", kind)
            s.check("value", typed, value)
            await s.check_visible("'Hide password'", login.password_toggle(LL.HIDE_PASSWORD))

        async with async_step("[3/3] 'Hide password' → masked again, same value", soft=gaps) as s:
            await login.click_password_toggle(LL.HIDE_PASSWORD)
            kind, value = await login.password_field()
            s.check("input type", "password", kind)
            s.check("value", typed, value)
            await s.check_visible("'Show password'", login.password_toggle(LL.SHOW_PASSWORD))

    assert not gaps, "Show / Hide password gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Show / Hide password reveals and masks the typed value")
