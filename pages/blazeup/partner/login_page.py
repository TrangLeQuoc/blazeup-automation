"""Login page object for the partner portal (stgpartners.blazeup.ai).

Single-step login: email + password + Sign in on one screen (the SA admin login
is a two-step flow — hence a separate page object per domain). Same BasePage
helpers; only the flow + selectors differ.
"""

import contextlib
import re

from loguru import logger
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import expect

from locators.blazeup.partner.login_locators import PartnerLoginLocators
from pages.base_page import BasePage


class PartnerLoginPage(BasePage):
    """Actions + assertions for the partner portal login screen."""

    _ERROR_REGEX = re.compile(
        r"invalid|incorrect|not found|unauthorized|does not exist|wrong|not permitted",
        re.IGNORECASE,
    )

    async def open(self) -> None:
        """Open the partner login page."""
        await self.goto("/login")

    async def login(
        self,
        email: str,
        password: str,
        timeout: int = 60_000,
        totp_secret: str | None = None,
    ) -> None:
        """Submit credentials through the partner login form (+ TOTP 2FA if enabled).

        The portal added a two-factor step: after email+password it prompts for a
        6-digit authenticator code. When *totp_secret* (the base32 enrolment key) is
        provided, this generates the current code with pyotp and completes the step.
        When it is None, only email+password are submitted (pre-2FA behaviour / when
        the account has no 2FA), so existing flows are unaffected.
        """
        logger.info("Partner login with configured user {}", self._mask_email(email))
        await self.fill(
            PartnerLoginLocators.EMAIL_INPUT, email, label="Email Input", timeout=timeout
        )
        await self.fill(
            PartnerLoginLocators.PASSWORD_INPUT, password, label="Password Input", timeout=timeout
        )
        await self.click(
            PartnerLoginLocators.SIGN_IN_BUTTON, label="Sign in Button", timeout=timeout
        )
        if totp_secret:
            await self._complete_totp(totp_secret)

    async def _complete_totp(self, totp_secret: str, timeout: int = 20_000) -> None:
        """Fill the current TOTP code into the 2FA step, then submit.

        Waits briefly for the code input to appear (single one-time-code field OR
        6 single-char boxes). If it never appears, the account may not require 2FA on
        this login — log and return without failing.
        """
        try:
            from utils.totp import fresh_totp, used_windows
        except ImportError as exc:
            raise RuntimeError(
                "The partner portal requires 2FA (TOTP) but the 'pyotp' package is not "
                "installed. Install dependencies with `pip install -r requirements.txt` "
                "(or `pip install pyotp`)."
            ) from exc

        # A code is accepted once: two logins of the same account inside one 30 s window
        # (back-to-back tests) sent the same code and the second hung on the 2FA step
        # (TC 12060618 BLOCKED, 2026-10-29). Remember the windows used per secret in this
        # run — shared with the API login — and wait for a fresh one when needed.
        code = await fresh_totp(totp_secret, used_windows(totp_secret))
        single = self.page.locator(PartnerLoginLocators.TOTP_SINGLE_INPUT).first
        boxes = self.page.locator(PartnerLoginLocators.TOTP_DIGIT_BOXES)
        try:
            await single.wait_for(state="visible", timeout=timeout)
        except Exception:
            if not await boxes.count():
                logger.info("Partner login: no 2FA code step detected — skipping TOTP")
                return
        logger.log("STEP", "Enter 2FA authenticator code (TOTP)")
        n_boxes = await boxes.count()
        if n_boxes >= len(code):
            for i, digit in enumerate(code):
                await boxes.nth(i).fill(digit)
        else:
            await single.fill(code)
        # Some builds auto-submit once the 6th digit is entered (the Verify button
        # goes disabled/aria-busy while it processes). Only click it when it is
        # actually enabled — otherwise the form is already submitting, so clicking a
        # busy button would hang. Best-effort: a missing/busy button is not an error.
        verify = self.page.locator(PartnerLoginLocators.TOTP_VERIFY_BUTTON).first
        with contextlib.suppress(PlaywrightTimeoutError):
            if await verify.count() and await verify.is_visible() and await verify.is_enabled():
                await verify.click(timeout=5_000)

    async def expect_error(self, timeout: int = 10_000) -> str:
        """Assert a login error is visible and return its text."""
        css_locator = self.page.locator(PartnerLoginLocators.ERROR_CONTAINERS).first
        text_locator = self.page.get_by_text(self._ERROR_REGEX).first
        combined = css_locator.or_(text_locator).first
        await expect(combined).to_be_visible(timeout=timeout)
        return " ".join((await combined.inner_text()).split())

    # ── Refused logins ───────────────────────────────────────────────────────

    def _email(self):
        return self.page.locator(PartnerLoginLocators.EMAIL_INPUT).first

    def _password(self):
        return self.page.locator(PartnerLoginLocators.PASSWORD_INPUT).first

    def _login_button(self):
        return self.page.get_by_role(
            "button", name=re.compile(PartnerLoginLocators.LOGIN_BUTTON_RE, re.IGNORECASE)
        ).first

    async def wait_form(self, timeout: int = 60_000) -> None:
        """Wait until the login form is fillable."""
        await self._email().wait_for(state="visible", timeout=timeout)

    async def submit_credentials(
        self, email: str, password: str, timeout: int = 10_000
    ) -> int | None:
        """Type *email* / *password*, click Login → the login POST's status, or None if none.

        No TOTP step: for logins that are expected to be REFUSED. None means the click sent
        nothing within *timeout* (e.g. the browser stopped an empty required field).
        """
        await self.fill_in(self._email(), email, "Email")
        await self.fill_in(self._password(), password, "Password")
        try:
            async with self.page.expect_response(
                lambda r: r.url.split("?")[0].endswith(PartnerLoginLocators.LOGIN_ENDPOINT)
                and r.request.method == "POST",
                timeout=timeout,
            ) as info:
                await self.click_on(self._login_button(), "Login")
            return (await info.value).status
        except PlaywrightTimeoutError:
            return None

    async def alert_text(self, timeout: int = 10_000) -> str:
        """Text of the login's error box (role=alert), or '' if none shows within *timeout*."""
        alert = self.page.get_by_role("alert").first
        with contextlib.suppress(PlaywrightTimeoutError):
            await alert.wait_for(state="visible", timeout=timeout)
        if await alert.count() and await alert.is_visible():
            return " ".join((await alert.inner_text()).split())
        return ""

    async def session_expired_shown(self) -> bool:
        """True if the page talks about an expired session instead of the credentials."""
        loc = self.page.get_by_text(
            re.compile(PartnerLoginLocators.SESSION_EXPIRED_RE, re.IGNORECASE)
        )
        return await loc.count() > 0

    async def email_value(self) -> str:
        return await self._email().input_value()

    async def email_validation_message(self) -> str:
        """The browser's own message on the Email field ('' when the field is valid)."""
        return await self._email().evaluate("e => e.validationMessage")

    async def mark_document(self) -> None:
        """Tag the current document, so ``same_document()`` can tell whether it reloaded."""
        await self.page.evaluate("() => { window.__qaLoginDoc = true; }")

    async def same_document(self) -> bool:
        """True while the document tagged by ``mark_document()`` is still the one shown."""
        return bool(await self.page.evaluate("() => window.__qaLoginDoc === true"))

    async def clear_form(self) -> None:
        await self._email().fill("")
        await self._password().fill("")

    # ── Forgot password ──────────────────────────────────────────────────────

    def forgot_title(self):
        return self.page.get_by_text(PartnerLoginLocators.FORGOT_TITLE, exact=True).first

    def forgot_send_button(self):
        return self.page.get_by_role(
            "button", name=re.compile(PartnerLoginLocators.FORGOT_SEND_RE, re.IGNORECASE)
        ).first

    async def open_forgot_password(self, timeout: int = 15_000) -> None:
        await self.click_on(
            self.page.get_by_text(PartnerLoginLocators.FORGOT_LINK, exact=True).first,
            PartnerLoginLocators.FORGOT_LINK,
        )
        await self.forgot_title().wait_for(state="visible", timeout=timeout)

    async def submit_forgot(self, email: str, timeout: int = 10_000) -> int | None:
        """Type *email*, click Send → the forgot-password POST's status, or None if none."""
        await self.fill_in(self._email(), email, "Reset · Email")
        try:
            async with self.page.expect_response(
                lambda r: PartnerLoginLocators.FORGOT_ENDPOINT in r.url
                and r.request.method == "POST",
                timeout=timeout,
            ) as info:
                await self.click_on(self.forgot_send_button(), "Send temporary password")
            return (await info.value).status
        except PlaywrightTimeoutError:
            return None

    async def forgot_notice(self, timeout: int = 10_000) -> str:
        """The neutral 'If an account exists…' sentence, or '' if it does not show."""
        loc = self.page.get_by_text(
            re.compile(PartnerLoginLocators.FORGOT_NEUTRAL_RE, re.IGNORECASE)
        ).first
        with contextlib.suppress(PlaywrightTimeoutError):
            await loc.wait_for(state="visible", timeout=timeout)
        return " ".join((await loc.inner_text()).split()) if await loc.count() else ""

    async def back_to_sign_in(self) -> None:
        await self.click_on(
            self.page.get_by_text(PartnerLoginLocators.FORGOT_BACK, exact=True).first,
            PartnerLoginLocators.FORGOT_BACK,
        )
        await self.wait_form()

    async def login_button_visible(self) -> bool:
        return await self._login_button().is_visible()

    # ── Show / hide password ─────────────────────────────────────────────────

    def password_toggle(self, name: str):
        """The eye button by its current name ('Show password' / 'Hide password')."""
        return self.page.get_by_role("button", name=name, exact=True).first

    async def password_field(self) -> tuple[str | None, str]:
        """The Password input's (type, value)."""
        field = self._password()
        return await field.get_attribute("type"), await field.input_value()

    async def type_password(self, value: str) -> None:
        await self.fill_in(self._password(), value, "Password")

    async def click_password_toggle(self, name: str) -> None:
        await self.click_on(self.password_toggle(name), name)

    # ── Theme switch ─────────────────────────────────────────────────────────

    def theme_switch(self, to: str):
        """The theme button while it offers to switch *to* 'dark' / 'light'."""
        name = PartnerLoginLocators.THEME_SWITCH_NAME[to]
        return self.page.get_by_role("button", name=name, exact=True).first

    async def switch_theme(self, to: str) -> None:
        """Click the theme button to switch *to* 'dark' / 'light'; wait for <html> to follow."""
        await self.click_on(self.theme_switch(to), PartnerLoginLocators.THEME_SWITCH_NAME[to])
        await self.page.wait_for_function(
            f"() => document.documentElement.classList.contains('{to}')", timeout=10_000
        )

    @staticmethod
    def _mask_email(email: str) -> str:
        if "@" not in email:
            return "***"
        prefix, domain = email.split("@", 1)
        return f"{prefix[:2]}***@{domain}"
