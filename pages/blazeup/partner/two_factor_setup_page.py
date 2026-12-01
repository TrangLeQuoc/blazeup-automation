"""Page object for the partner portal's forced 2FA setup screen (first admin login)."""

import contextlib
import re
import time

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.partner.two_factor_setup_locators import TwoFactorSetupLocators as L
from pages.base_page import BasePage


class TwoFactorSetupPage(BasePage):
    """Read the manual setup key, enter a code, Activate."""

    def heading(self) -> Locator:
        return self.page.get_by_text(L.HEADING, exact=False).first

    def activate_button(self) -> Locator:
        return self.page.get_by_role("button", name=L.ACTIVATE_BUTTON, exact=True).first

    async def wait_shown(self, timeout: int = 60_000) -> bool:
        """True once the setup screen is on screen; False if it never shows."""
        try:
            await self.heading().wait_for(state="visible", timeout=timeout)
        except PlaywrightTimeoutError:
            return False
        return True

    async def setup_key(self, timeout: int = 20_000) -> str:
        """The base32 key shown under "Can't scan? Enter this key manually" ("" if absent).

        Polled: the heading renders first and the key only once the screen's own
        mfa/setup call returns (measured 2026-10-26: absent on the first read).
        """
        deadline = time.perf_counter() + timeout / 1000
        while True:
            text = " ".join((await self.page.locator("body").inner_text()).split())
            match = re.search(L.MANUAL_KEY_RE, text)
            if match or time.perf_counter() >= deadline:
                return match.group(1) if match else ""
            await self.page.wait_for_timeout(500)

    async def enter_code(self, code: str) -> None:
        """Type *code* into the six digit boxes (one digit each)."""
        logger.log("STEP", "Enter 2FA setup code")
        boxes = self.page.locator(L.DIGIT_BOXES)
        for i, digit in enumerate(code):
            await boxes.nth(i).fill(digit)

    async def submit(self, timeout: int = 30_000) -> str:
        """Finish a code entry; return the error shown, or "" once the screen went away.

        The screen submits by itself on the 6th digit (Activate goes disabled meanwhile), so
        Activate is clicked only while it is still enabled. Never raises on the outcome —
        the caller asserts: "" = activated, text = refused, "<no outcome>" = neither.
        """
        button = self.activate_button()
        with contextlib.suppress(PlaywrightTimeoutError):
            if await button.is_visible() and await button.is_enabled():
                await self.click_on(button, L.ACTIVATE_BUTTON)
        error = self.page.get_by_text(re.compile(L.INVALID_CODE_RE, re.IGNORECASE)).first
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if not await self.heading().is_visible():
                return ""
            if await error.count() and await error.is_visible():
                return " ".join((await error.inner_text()).split())
            await self.page.wait_for_timeout(250)
        return "<no outcome>"
