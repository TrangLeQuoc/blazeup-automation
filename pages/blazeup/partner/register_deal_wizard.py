"""Partner Portal "Register a Deal" wizard page object (modal on /deals).

Drives the 3-step registration modal. Step 1 ("Register company") captures company
info + primary contact; the "Next" button is DISABLED until the step's required
fields are filled (the wizard's validation mechanism — there is no inline error
text). Navigation to /deals + shell readiness come from PartnerShellPage.
"""

import asyncio
import contextlib
import re
import time
from typing import Any

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import expect as pw_expect

from locators.blazeup.partner.register_wizard_locators import RegisterWizardLocators as L
from pages.base_page import BasePage

# Inline warning shown when the entered domain cannot be used as-is. Matched by its wording
# (no stable selector on this build). Two wordings exist:
#   * "This domain is already taken. Please try a different one." — a tenant already exists
#     on that domain. Introduced by the check-domain change of 2026-10-05 (Khoa); this is
#     what a taken label such as "test" shows now.
#   * "This domain is reserved by another active deal. Register will get a conflict queue."
#     — the original wording, for a domain held by another partner's active deal.
_DOMAIN_WARNING_RE = re.compile(r"already taken|reserved|active deal|conflict", re.IGNORECASE)

# Summary step. EXACT labels only: a loose "Register" matches the stepper button
# "Register company" and navigates back to step 1.
_SUBMIT_LABEL_RE = re.compile(r"^\s*(submit deal|submit|register deal|create deal)\s*$", re.I)
# Required before 'Submit Deal' enables: "I confirm this deal is in USD" (since 2026-10).
_CURRENCY_CONFIRM_RE = re.compile(r"I confirm this deal is in", re.IGNORECASE)
# The plan list the wizard loads as it opens — carries each plan's seat tiers.
_PLANS_URL_RE = re.compile(r"/portal/plans(\?|$)")


class RegisterDealWizard(BasePage):
    """Actions for the Register-a-Deal wizard (step 1 focus)."""

    def dialog(self) -> Locator:
        return self.page.locator(L.DIALOG).first

    async def open(self, timeout: int = 15_000, field_timeout: int = 45_000) -> None:
        """Open the wizard via the 'Register a deal' CTA and wait until it is fillable.

        Waits for the dialog AND for the first step-1 field (company name) to be
        visible/editable before returning — the modal shell can render before its
        form MFE hydrates, so without this the caller's first ``fill`` races the
        hydration and times out under slow cold-loads (the register-wizard flaky).
        ``field_timeout`` is generous to absorb staging cold-loads.
        """
        self._watch_plans()
        await self.click_on(
            self.page.get_by_role("button", name="Register a deal").first, "Register a deal"
        )
        await self.dialog().wait_for(state="visible", timeout=timeout)
        await self.page.locator(L.COMPANY_NAME).wait_for(state="visible", timeout=field_timeout)
        logger.log("STEP", "Opened Register-a-Deal wizard")

    async def wait_opened(self, timeout: int = 10_000) -> str:
        """Wait for the wizard opened by someone else's click → its step text, '' if none."""
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.dialog().wait_for(state="visible", timeout=timeout)
            await self.page.locator(L.COMPANY_NAME).wait_for(state="visible", timeout=timeout)
        return await self.step_text() if await self.dialog().is_visible() else ""

    async def step_text(self) -> str:
        """Return the step indicator, e.g. 'Step 1 of 3' (empty if not found)."""
        m = re.search(L.STEP_RE, await self.dialog().inner_text())
        return m.group(0) if m else ""

    async def wait_step(self, expected: str, hold_ms: int = 1000, timeout: int = 10_000) -> None:
        """Wait until the wizard shows *expected* (e.g. 'Step 2 of 3'), then hold briefly.

        Step transitions are client-side and instant, so without this the assertions
        fire in the same frame and the step is barely visible in the recorded video.
        Waiting for the indicator makes the assertion robust; the short hold makes each
        step actually visible on the run video.
        """
        await pw_expect(self.dialog()).to_contain_text(expected, timeout=timeout)
        await self.page.wait_for_timeout(hold_ms)

    async def fill_company(self, name: str | None, domain: str) -> None:
        """Fill company name (skip when name is None) + domain."""
        if name is not None:
            await self.fill_in(self.page.locator(L.COMPANY_NAME), name, "Step 1 · Company name")
        await self.fill_in(self.page.locator(L.DOMAIN), domain, "Step 1 · Domain")

    async def fill_domain(self, value: str) -> None:
        """Set the Domain field and blur it (to trigger any field-level validation)."""
        await self.fill_in(self.page.locator(L.DOMAIN), value, "Step 1 · Domain", blur=True)

    async def domain_aria_invalid(self) -> bool:
        """True if the Domain field is flagged invalid (aria-invalid='true')."""
        return (await self.page.locator(L.DOMAIN).get_attribute("aria-invalid")) == "true"

    async def wait_domain_warning(self, timeout: int = 8_000) -> str:
        """Wait for + return the inline 'domain reserved / active deal' warning text.

        The Domain field triggers an async ``check-domain`` call on blur; a reserved
        domain shows an inline warning. Returns "" if no warning appears within
        *timeout* (i.e. the domain is available).
        """
        loc = self.dialog().get_by_text(_DOMAIN_WARNING_RE).first
        with contextlib.suppress(PlaywrightTimeoutError):
            await loc.wait_for(state="visible", timeout=timeout)
        if await loc.count() and await loc.is_visible():
            return " ".join((await loc.inner_text()).split())
        return ""

    async def wait_domain_warning_cleared(
        self, timeout: int = 15_000, stable_ms: int = 1_000
    ) -> None:
        """Wait until no domain warning is shown AND it stays that way.

        For proving a domain is AVAILABLE — an assertion about something being absent,
        which cannot be waited on directly. Two parts:

        * poll until the warning is gone (a previously reserved domain leaves one on
          screen, so its disappearance is the signal the new ``check-domain`` answered);
        * then hold ``stable_ms`` and re-check, because the field clears the old warning
          on input BEFORE the check returns — without the hold this would read the gap
          between "old warning removed" and "new warning painted" as "domain is free".

        Still far tighter than a flat sleep: it exits as soon as the state is settled
        instead of always paying the worst case.
        """
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if not await self.domain_warning_text():
                await self.page.wait_for_timeout(stable_ms)
                if not await self.domain_warning_text():
                    return
            await self.page.wait_for_timeout(250)
        logger.warning("Domain warning still present after {} ms — caller will assert", timeout)

    async def domain_warning_text(self) -> str:
        """Return the current inline domain warning text ("" if none) — no waiting."""
        loc = self.dialog().get_by_text(_DOMAIN_WARNING_RE).first
        if await loc.count() and await loc.is_visible():
            return " ".join((await loc.inner_text()).split())
        return ""

    async def select_first_country(self) -> None:
        """Open the Country combobox and pick the first option (any valid country)."""
        await self.choose(
            self.page.get_by_text(L.COUNTRY_TRIGGER_TEXT, exact=False).first,
            self.page.get_by_role("option").first,
            "Step 1 · Country",
        )

    async def select_country(self, name: str | None) -> None:
        """Pick *name* in the Country combobox (as the list spells it, e.g. 'Viet Nam').

        ``None`` picks the first option — for tests that do not care which country.
        """
        if not name:
            await self.select_first_country()
            return
        await self.choose(
            self.page.get_by_text(L.COUNTRY_TRIGGER_TEXT, exact=False).first,
            self.page.get_by_role("option", name=name, exact=True).first,
            "Step 1 · Country",
        )

    async def fill_contact(self, name: str, email: str) -> None:
        """Fill the primary-contact full name + email."""
        await self.fill_in(self.page.locator(L.CONTACT_NAME), name, "Step 1 · Contact full name")
        await self.fill_in(
            self.page.locator(L.CONTACT_EMAIL).first, email, "Step 1 · Contact email"
        )

    async def fill_email(self, value: str) -> None:
        """Set only the primary-contact email and blur it (to trigger validation)."""
        await self.fill_in(
            self.page.locator(L.CONTACT_EMAIL).first, value, "Step 1 · Contact email", blur=True
        )

    async def email_aria_invalid(self) -> bool:
        """True if the contact-email field is flagged invalid (aria-invalid='true')."""
        return (
            await self.page.locator(L.CONTACT_EMAIL).first.get_attribute("aria-invalid")
        ) == "true"

    async def deal_info_visible(self) -> bool:
        """True if step 2 (Deal info) CONTENT is rendered (a step-2-only field is visible).

        Checks a field that appears only on the Deal-info content (not the always-
        present 'Deal info' stepper label), to prove the wizard truly advanced.
        """
        return (
            await self.dialog().get_by_text(L.STEP2_CONTENT_MARKER, exact=False).first.is_visible()
        )

    # -- step 2 (Deal info) fields ------------------------------------------
    # The Region field was removed from step 2 on 2026-10-22 (plan + seats + expected
    # close date are what enable Next; billing cycle follows the plan).

    def _watch_plans(self) -> None:
        """Keep the plan list the wizard loads (GET …/portal/plans) — read by ``plan()``."""
        if getattr(self, "_plans", None) is not None:
            return
        self._plans: list[dict[str, Any]] = []

        async def on_response(resp) -> None:
            if resp.request.method == "GET" and _PLANS_URL_RE.search(resp.url):
                with contextlib.suppress(Exception):
                    data = (await resp.json()).get("data")
                    self._plans = data if isinstance(data, list) else (data or {}).get("items", [])

        self.page.on("response", lambda r: asyncio.ensure_future(on_response(r)))

    async def plan(self, name: str, timeout: int = 10_000) -> dict[str, Any] | None:
        """The record of the plan the dropdown shows as *name* (as the wizard loaded it).

        None when the wizard was not opened through ``open()`` or the plan list never
        arrived — the caller then has no seat limits to go by.
        """
        deadline = time.perf_counter() + timeout / 1000
        while True:
            match = next(
                (p for p in getattr(self, "_plans", None) or [] if p.get("displayName") == name),
                None,
            )
            if match or time.perf_counter() >= deadline:
                return match
            await self.page.wait_for_timeout(200)

    async def pick_first_plan(self) -> str:
        """Open the Plan dropdown and pick the first plan (billing cycle auto-sets).

        Returns the picked plan's name as the dropdown shows it.
        """
        return await self.choose(
            self.dialog().get_by_text("Select a plan", exact=False).first,
            self.page.get_by_role("option").first,
            "Step 2 · Plan",
        )

    async def plan_options(self) -> list[str]:
        """Open the Plan dropdown → every option's text; the dropdown is closed again."""
        await self.click_on(
            self.dialog().get_by_text("Select a plan", exact=False).first, "Step 2 · Plan (open)"
        )
        options = self.page.get_by_role("option")
        await options.first.wait_for(state="visible", timeout=15_000)
        texts = [" ".join(t.split()) for t in await options.all_inner_texts() if t.strip()]
        await self.page.keyboard.press("Escape")
        return texts

    async def fill_seats(self, amount: int = 10) -> None:
        """Fill the granted-seats amount."""
        await self.fill_in(
            self.page.locator("input[placeholder='Enter the amount']"),
            str(amount),
            "Step 2 · Granted seats",
        )

    async def pick_expected_close_date(self) -> None:
        """Pick an expected close date in the NEXT month (all days future/enabled).

        Opens the calendar, advances one month, and clicks day 15 (a mid-month day
        that always exists and is in the future).
        """
        await self._open_close_date_calendar()
        calendar = self.page.locator("[role=dialog]").last
        before = " ".join((await calendar.inner_text()).split())
        await self.page.get_by_role("button", name="Go to the Next Month").first.click()
        await self._wait_calendar_repainted(calendar, before)
        day = self.page.locator("[role=dialog] button", has_text=re.compile(r"^15$")).first
        await self.click_on(day, "Step 2 · Expected close date = day 15 of next month")
        field = self.dialog().get_by_text(re.compile(r"\d{1,2}/\d{1,2}/\d{4}")).first
        with contextlib.suppress(PlaywrightTimeoutError):
            await field.wait_for(state="visible", timeout=3_000)
            logger.log(
                "STEP", "Selected  [Step 2 · Expected close date] = {}", await field.inner_text()
            )

    async def _open_close_date_calendar(self, attempts: int = 3) -> None:
        """Click the close-date field until its calendar opens AND stays open.

        Measured 2026-11-27: once a plan is picked, the first click opens the calendar and
        it closes again within 250 ms (focus goes back to the Plan combobox); the second
        click opens it for good. Clicking 'Go to the Next Month' on the closing popover is
        what timed out with "element is not stable" on MY_PIPELINE_005/011/012/013/023.
        """
        trigger = self.dialog().get_by_text("Select expected close date", exact=False).first
        nxt = self.page.get_by_role("button", name="Go to the Next Month")
        for _ in range(attempts):
            await trigger.click()
            await self.page.wait_for_timeout(600)  # past the measured auto-close (<250 ms)
            if await nxt.count() and await nxt.first.is_visible():
                return
        logger.warning("Expected-close-date calendar did not stay open after {} clicks", attempts)

    async def _wait_calendar_repainted(self, calendar, before: str, timeout: int = 5_000) -> None:
        """Wait until the month grid actually changed after 'Go to the Next Month'.

        Clicking day 15 before the repaint picks the PREVIOUS month's 15th — a date that
        may already be in the past, so the wizard rejects it and the test fails for a
        reason that has nothing to do with what it is testing. The old fixed 400 ms was
        a bet that the re-render always fits in 400 ms.

        Compares the calendar's own text instead of needing a month-caption locator, so
        it works whether the picker renders in its own popover or inside the wizard
        dialog. Tolerant on timeout: the click below then fails loudly on its own.
        """
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if " ".join((await calendar.inner_text()).split()) != before:
                return
            await self.page.wait_for_timeout(100)
        logger.warning("Calendar did not repaint after advancing the month")

    async def submit(self, timeout: int = 5_000) -> str:
        """On the Summary step: confirm the deal currency, then click the submit button.

        Returns the button's label. Two things changed on this step (probed 2026-10-14):

        * a REQUIRED checkbox — "I confirm this deal is in <CURRENCY>" — keeps 'Submit Deal'
          disabled until it is ticked;
        * the old loose name list ('Submit', …, 'Register') then skipped the disabled
          'Submit Deal' and matched the STEPPER button 'Register company', clicking the wizard
          back to step 1. No deal was ever sent, and one TC still passed on a page-text
          fallback.

        So the confirmation is ticked when present, the button is matched by its EXACT label,
        and a submit button that stays disabled fails loudly with the step's text instead of
        falling through to some other button.
        """
        await self._confirm_deal_currency()
        btn = self.dialog().get_by_role("button", name=_SUBMIT_LABEL_RE).first
        if not await btn.count():
            raise AssertionError("no submit button on the wizard Summary step")
        with contextlib.suppress(AssertionError):
            await pw_expect(btn).to_be_enabled(timeout=timeout)
        label = " ".join((await btn.inner_text()).split())
        if await btn.is_disabled():
            tail = " ".join((await self.dialog().inner_text()).split())[-300:]
            raise AssertionError(f"'{label}' stays disabled on the Summary step — {tail!r}")
        await self.click_on(btn, f"Step 3 · {label}")
        return label

    async def _confirm_deal_currency(self) -> None:
        """Tick 'I confirm this deal is in <CURRENCY>' if the Summary step shows it."""
        box = self.dialog().get_by_role("checkbox", name=_CURRENCY_CONFIRM_RE)
        if await box.count():
            if not await box.first.is_checked():
                await self.click_on(box.first, "Step 3 · confirm deal currency")
            return
        # Custom control without an accessible checkbox role: its label text toggles it.
        text = self.dialog().get_by_text(_CURRENCY_CONFIRM_RE).first
        if await text.count() and await text.is_visible():
            await self.click_on(text, "Step 3 · confirm deal currency")

    async def deal_currency(self) -> str:
        """The ISO code the Summary step asks to confirm ("I confirm this deal is in INR")."""
        m = re.search(r"I confirm this deal is in\s+([A-Z]{3})\b", await self.dialog_text())
        return m.group(1) if m else ""

    async def dialog_text(self) -> str:
        """The wizard's visible text, whitespace-collapsed (for reading a whole step)."""
        return " ".join((await self.dialog().inner_text()).split())

    def next_button(self) -> Locator:
        return self.dialog().get_by_role("button", name="Next").first

    def back_button(self) -> Locator:
        return self.dialog().get_by_role("button", name="Back").first

    async def next_enabled(self) -> bool:
        """True when the 'Next' button is enabled (step's required fields satisfied)."""
        return not await self.next_button().is_disabled()

    async def click_next(self) -> None:
        await self.click_on(self.next_button(), f"Next ({await self.step_text() or 'wizard'})")

    async def click_back(self) -> None:
        await self.click_on(self.back_button(), f"Back ({await self.step_text() or 'wizard'})")

    async def company_value(self) -> str:
        """Current value of the company-name input (to prove data is preserved)."""
        return await self.page.locator(L.COMPANY_NAME).input_value()

    async def domain_value(self) -> str:
        """Current value of the Domain input."""
        return await self.page.locator(L.DOMAIN).input_value()

    async def contact_name_value(self) -> str:
        """Current value of the primary-contact full-name input."""
        return await self.page.locator(L.CONTACT_NAME).input_value()

    async def contact_email_value(self) -> str:
        """Current value of the primary-contact email input."""
        return await self.page.locator(L.CONTACT_EMAIL).first.input_value()

    async def country_selected(self) -> bool:
        """True once a country is chosen (the 'Select country' placeholder is gone)."""
        return await self.dialog().get_by_text(L.COUNTRY_TRIGGER_TEXT, exact=False).count() == 0
