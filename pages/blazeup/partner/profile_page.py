"""Partner portal Profile page object (/profile).

Reads the identity card and drives the Change Password form. Navigation comes from
``goto`` — the page is reached from the avatar menu, not the sidebar.
"""

import contextlib
import re
import time

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.partner.profile_locators import ProfileLocators as L
from locators.blazeup.partner.two_factor_setup_locators import TwoFactorSetupLocators
from pages.base_page import BasePage
from utils.totp import fresh_totp


class ProfilePage(BasePage):
    """Identity card + Change Password form of the partner portal profile."""

    def _main(self) -> Locator:
        return self.page.locator("main").first

    async def open(self, timeout: int = 45_000) -> None:
        # A full load while the single-use session refresh is still in flight drops the
        # session (SHELL_004/007, SECURITY_COMPLIANCE_009): let the page go quiet first.
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=10_000)
        await self.goto(L.ROUTE)
        await (
            self._main()
            .get_by_text(L.READY_MARKER, exact=True)
            .first.wait_for(state="visible", timeout=timeout)
        )

    async def open_capturing_me(self, timeout: int = 45_000) -> dict:
        """Open the page and return the body of the GET …/auth/me it loads with."""
        async with self.page.expect_response(
            lambda r: r.url.split("?")[0].endswith("/partner/auth/me")
            and r.request.method == "GET",
            timeout=timeout,
        ) as info:
            await self.open(timeout)
        return await (await info.value).json()

    async def main_text(self) -> str:
        return " ".join((await self._main().inner_text()).split())

    async def tile(self, label: str) -> str:
        """Value shown under a tile label, e.g. 'Partner ID' → '6a44…'."""
        tile = (
            self._main()
            .locator("div")
            .filter(has=self.page.get_by_text(label, exact=True))
            .filter(has_not=self.page.get_by_text(L.TWO_FACTOR_TITLE))
        )
        text = " ".join((await tile.last.inner_text()).split())
        return text.removeprefix(label).strip()

    async def identity_text(self) -> str:
        """Text of the identity card (name, email, tier badge, tiles)."""
        card = (
            self._main()
            .locator("div")
            .filter(has=self.page.get_by_text("Partner ID", exact=True))
            .filter(has_not=self.page.get_by_text(L.TWO_FACTOR_TITLE))
        )
        return " ".join((await card.first.inner_text()).split())

    async def two_factor_status(self) -> str:
        card = (
            self._main()
            .locator("div")
            .filter(has=self.page.get_by_text(L.TWO_FACTOR_TITLE, exact=True))
        )
        text = " ".join((await card.last.inner_text()).split())
        m = re.search(rf"{L.TWO_FACTOR_TITLE}\s+(\w+)", text)
        return m.group(1) if m else ""

    # -- Two-factor (non-admin accounts only) ----------------------------------

    def setup_panel(self) -> Locator:
        return self._main().get_by_text(L.SETUP_PANEL_TITLE, exact=True).first

    async def setup_panel_open(self) -> bool:
        return await self.setup_panel().is_visible()

    def watch_mfa_calls(self) -> list[str]:
        """Record every …/auth/mfa/* request from now on ('POST setup' …); the live list."""
        calls: list[str] = []

        def on_request(req) -> None:
            if L.MFA_PATH in req.url:
                calls.append(f"{req.method} {req.url.split('?')[0].split(L.MFA_PATH, 1)[-1]}")

        self.page.on("request", on_request)
        return calls

    async def wait_two_factor_status(self, want: str, timeout: int = 15_000) -> str:
        deadline = time.perf_counter() + timeout / 1000
        status = await self.two_factor_status()
        while status != want and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(300)
            status = await self.two_factor_status()
        return status

    async def set_up_two_factor(self) -> str:
        """Set up → read the manual key → enter its code → wait for Enabled; return the key.

        The secret is the account's from now on — the caller turns 2FA off again.
        """
        await self.click_on(
            self._main().get_by_role("button", name=L.SET_UP_BUTTON, exact=True), L.SET_UP_BUTTON
        )
        await self.setup_panel().wait_for(state="visible", timeout=15_000)
        deadline = time.perf_counter() + 20
        key = ""
        while not key and time.perf_counter() < deadline:
            m = re.search(TwoFactorSetupLocators.MANUAL_KEY_RE, await self.main_text())
            key = m.group(1) if m else ""
            if not key:
                await self.page.wait_for_timeout(400)
        if not key:
            raise AssertionError("the 2FA setup panel shows no manual key")
        code = await fresh_totp(key, set())
        logger.log("STEP", "Enter 2FA setup code")
        boxes = self.page.locator(TwoFactorSetupLocators.DIGIT_BOXES)
        for i, digit in enumerate(code):
            await boxes.nth(i).fill(digit)
        verify = self._main().get_by_role(
            "button", name=re.compile(r"^(Verify|Activate|Enable|Confirm)", re.IGNORECASE)
        )
        if await verify.count() and await verify.last.is_enabled():
            await self.click_on(verify.last, "Verify 2FA code")
        await self.wait_two_factor_status(L.TWO_FACTOR_ENABLED)
        return key

    async def disable_two_factor(self, password: str) -> int | None:
        """Disable → current password → confirm; the …/mfa/disable status (None if none)."""
        await self.click_on(
            self._main().get_by_role("button", name=L.DISABLE_BUTTON, exact=True),
            L.DISABLE_BUTTON,
        )
        dialog = self.page.get_by_role("dialog").filter(has_text=L.DISABLE_DIALOG_TITLE).last
        await dialog.wait_for(state="visible", timeout=10_000)
        await self.fill_in(
            dialog.locator("input[type='password']").first, password, "Current Password"
        )
        try:
            async with self.page.expect_response(
                lambda r: r.url.split("?")[0].endswith(L.MFA_PATH + "disable"), timeout=10_000
            ) as info:
                await self.click_on(
                    dialog.get_by_role("button", name=L.DISABLE_BUTTON, exact=True),
                    "Confirm disable",
                )
            status = (await info.value).status
        except PlaywrightTimeoutError:
            status = None
        await self.wait_two_factor_status(L.TWO_FACTOR_DISABLED)
        await self.page.wait_for_timeout(1_500)  # let anything the page does next show
        return status

    async def cancel_setup_panel(self) -> None:
        """Close a setup panel left open with its own Cancel, else reopen the page."""
        # `has=` takes a locator RELATIVE to each candidate — no "main …" prefix here.
        panel = (
            self._main()
            .locator("div")
            .filter(has=self.page.get_by_text(L.SETUP_PANEL_TITLE, exact=True))
            .last
        )
        cancel = panel.get_by_role("button", name=re.compile(rf"^{L.PANEL_CANCEL}", re.IGNORECASE))
        if await cancel.count() and await cancel.last.is_visible():
            await self.click_on(cancel.last, "Cancel 2FA setup")
            await self.setup_panel().wait_for(state="hidden", timeout=10_000)
        else:
            await self.open()

    # -- Change Password ------------------------------------------------------

    def _inputs(self) -> Locator:
        return self.page.locator(L.PASSWORD_INPUTS)

    async def fill_change_password(self, current: str, new: str, confirm: str) -> None:
        for i, (label, value) in enumerate(
            zip(L.PASSWORD_FIELDS, (current, new, confirm), strict=True)
        ):
            await self.fill_in(self._inputs().nth(i), value, label)

    async def browser_validation(self) -> tuple[str, str]:
        """(field, message) of the first password input the browser flags, or ('', '').

        The inputs are ``required``: on an empty submit the BROWSER shows its own tooltip
        ("Please fill out this field.") — it is not in the DOM, so a text/toast search
        misses it (SECURITY_COMPLIANCE_008 reported "no feedback" that way, 2026-10-30).
        """
        inputs = self._inputs()
        for i, label in enumerate(L.PASSWORD_FIELDS):
            message = await inputs.nth(i).evaluate("e => e.validationMessage")
            if message:
                return label, message
        return "", ""

    async def submit_change_password(self, timeout: int = 6_000) -> int | None:
        """Click Update Password → the change-password request's status, or None if none."""
        button = self._main().get_by_role("button", name=L.UPDATE_BUTTON)
        try:
            async with self.page.expect_response(
                lambda r: L.CHANGE_PASSWORD_ENDPOINT in r.url and r.request.method != "GET",
                timeout=timeout,
            ) as info:
                await self.click_on(button, L.UPDATE_BUTTON)
            return (await info.value).status
        except PlaywrightTimeoutError:
            return None

    def _form(self) -> Locator:
        # The innermost block holding both the inputs and the button. `has=` takes a
        # locator RELATIVE to each candidate, so no "main …" prefix here.
        return (
            self._main()
            .locator("form, div")
            .filter(has=self.page.get_by_role("button", name=L.UPDATE_BUTTON))
            .filter(has=self.page.locator("input[type='password']"))
            .last
        )

    async def form_text(self) -> str:
        return " ".join((await self._form().inner_text()).split())

    async def form_message(self, before: str, timeout: int = 5_000) -> str:
        """What the form says after a submit — a toast/alert, or text new to the form.

        *before* is ``form_text()`` taken before the submit. '' when nothing appeared
        within *timeout*.
        """
        toast = self.page.locator(L.FEEDBACK).first
        deadline = time.perf_counter() + timeout / 1000
        while True:
            if await toast.count() and await toast.is_visible():
                return " ".join((await toast.inner_text()).split())
            now = await self.form_text()
            if now != before:
                return now.replace(before, " ").strip() if before in now else now
            if time.perf_counter() >= deadline:
                return ""
            await self.page.wait_for_timeout(250)
