"""SA-side Partner Detail page object (stgsa /partners/<id>).

Onboards a throwaway partner (self-seeding fixture — the Directory list is unreliable
on staging), opens its detail, and reads the tabs / sections / partner-actions menu.
"""

import contextlib
import re
import time

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.admin.partner_detail_locators import PartnerDetailLocators as L
from locators.blazeup.admin.shell_locators import ShellLocators
from pages.base_page import BasePage


class PartnerDetailPage(BasePage):
    """Actions + reads for the SA Partner Detail page (and the Onboard flow)."""

    TABS = L.TABS
    SECTIONS = L.SECTIONS

    def _main(self) -> Locator:
        return self.page.locator("main")

    async def _poll_main(self, minlen: int = 40, secs: int = 60) -> str:
        """Poll <main> until it has real content (staging cold-load safe)."""
        main = self._main()
        deadline = time.perf_counter() + secs
        while time.perf_counter() < deadline:
            if await main.count():
                t = " ".join((await main.inner_text()).split())
                if len(t) >= minlen and "Something went wrong" not in t:
                    return t
            await self.page.wait_for_timeout(1500)
        return " ".join((await main.inner_text()).split()) if await main.count() else ""

    async def open_directory(self) -> None:
        await self.goto("/partners")
        await self._poll_main(40, 60)

    async def _pick_option(self, combo: Locator, option: str, field: str) -> None:
        """Pick *option* in one of the SA form comboboxes (Partner Type, Role).

        Opened from the keyboard: on the build probed 2026-10-26 a mouse click on these
        comboboxes leaves the listbox closed, while focus + Enter opens it.
        """
        await combo.focus()
        await self.page.keyboard.press("Enter")
        item = self.page.get_by_role("option", name=option, exact=True).first
        await item.wait_for(state="visible", timeout=10_000)
        logger.log("STEP", "Select  [{}] = {}", field, option)
        await item.click()

    async def onboard_partner(
        self,
        company: str,
        email: str,
        ready_timeout: int = 45_000,
        *,
        partner_type: str | None = None,
    ) -> None:
        """Create a new partner via 'Onboard Partner' (it starts in Pending status).

        Waits for the 'Onboard Partner' CTA to be visible/actionable before clicking
        — the Directory shell can render before its action bar hydrates, so a bare
        click races the hydration and times out under slow cold-loads (the partner-
        detail setup flaky). ``ready_timeout`` is generous to absorb staging cold-loads.

        ``partner_type`` picks the Partner Type as the form spells it (e.g. "Referral");
        None keeps the form's default ("Channel").
        """
        main = self._main()
        logger.log("STEP", "Onboard partner [{}]", company)
        cta = main.get_by_role("button", name=L.ONBOARD_BUTTON, exact=False).first
        await cta.wait_for(state="visible", timeout=ready_timeout)
        await self.click_on(cta, "Onboard Partner (open form)")
        # Wait for the FIELD, not for a guessed number of milliseconds: the form mounts
        # either in a dialog or inline, and on a cold staging load that takes far longer
        # than any fixed sleep we would be willing to pay on a fast one.
        await self.page.locator(L.ONBOARD_COMPANY).first.wait_for(
            state="visible", timeout=ready_timeout
        )
        dlg = self.page.locator("[role=dialog]").first
        scope = dlg if await dlg.count() else main
        await self.fill_in(scope.locator(L.ONBOARD_COMPANY), company, "Onboard · Company name")
        await self.fill_in(scope.locator(L.ONBOARD_EMAIL), email, "Onboard · Contact email")
        if partner_type:
            types = "|".join(re.escape(t) for t in L.ONBOARD_TYPE_OPTIONS)
            combo = (
                scope.get_by_role("combobox")
                .filter(has_text=re.compile(rf"^\s*({types})\s*$"))
                .first
            )
            await self._pick_option(combo, partner_type, "Onboard · Partner Type")
        await self.click_on(
            scope.get_by_role("button", name=L.ONBOARD_BUTTON, exact=True).first,
            "Onboard Partner (submit)",
        )
        await self._wait_onboard_settled()

    async def _wait_onboard_settled(self, timeout: int = 30_000) -> None:
        """Wait until the onboard request finished, however it finished.

        Two equally valid end states: the success toast shows, or the form closes.
        Polling for either is what makes this adapt — a fixed sleep is simultaneously
        too short on a slow staging write and pure waste on a fast one.
        """
        toast = self.page.get_by_text(L.ONBOARD_SUCCESS, exact=False).first
        field = self.page.locator(L.ONBOARD_COMPANY).first
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if await toast.count() and await toast.is_visible():
                return
            if not await field.count() or not await field.is_visible():
                return
            await self.page.wait_for_timeout(250)
        raise AssertionError(
            f"Onboard Partner did not settle within {timeout} ms "
            "(no success toast and the form is still open)."
        )

    async def filter_status(self, status: str) -> None:
        """Switch the Directory Status quick filter to *status* (Active/Pending/Suspended/…)."""
        logger.log("STEP", "Directory: filter Status = {}", status)
        button = self._main().get_by_role("button", name=re.compile(L.FILTER_BUTTON_RE)).first
        await self.click_on(button, "Filter")
        popover = self.page.locator(L.FILTER_POPOVER).first
        option = popover.get_by_role("tab", name=status, exact=True).first
        await option.wait_for(state="visible", timeout=10_000)
        if await option.get_attribute("aria-selected") != "true":
            await self.click_on(option, f"Status filter · {status}")
        await self.page.mouse.click(5, 5)  # an outside click closes the popover
        await popover.wait_for(state="hidden", timeout=5_000)

    async def open_partner(
        self, company: str, status: str = "Pending", timeout: int = 60_000
    ) -> None:
        """Open the just-onboarded partner's detail: back to the Directory, find its row, click it."""
        # After onboarding, the page is on the onboard form — go back to the Directory
        # and wait for the newly-created partner row to appear, then click it. The
        # Directory defaults to Status = Active, so switch to the partner's status
        # (a fresh onboard is Pending) or its row never renders.
        await self.goto("/partners")
        await self._poll_main(40, 60)
        await self.filter_status(status)
        row = self._main().locator("tbody tr").filter(has_text=company).first
        await row.wait_for(state="visible", timeout=timeout)
        await self.click_on(row, f"Directory row '{company}' (open detail)")
        await self.wait_detail_ready(timeout=timeout)

    async def wait_detail_ready(self, timeout: int = 60_000) -> None:
        """Wait until the detail rendered: the 'Members' tab is visible in <main>."""
        logger.log("STEP", "Wait partner-detail ready ('Members' tab)")
        # Tabs are Radix <button role="tab">, so match by the "tab" role (not "button").
        tab = self._main().get_by_role("tab", name="Members", exact=True).first
        error_loc = self.page.locator(ShellLocators.ERROR_PANEL).first
        deadline = time.perf_counter() + timeout / 1000
        while True:
            if await error_loc.is_visible():
                raise AssertionError(
                    "SA Partner Detail failed to load: the MFE error panel is visible."
                )
            if await tab.is_visible():
                return
            if time.perf_counter() >= deadline:
                raise AssertionError(
                    f"SA Partner Detail did not render within {timeout} ms "
                    "(the 'Members' tab never became visible)."
                )
            await self.page.wait_for_timeout(500)

    def tab(self, name: str) -> Locator:
        return self._main().get_by_role("tab", name=name, exact=True).first

    def section(self, name: str) -> Locator:
        return self._main().get_by_text(name, exact=False).first

    def actions_button(self) -> Locator:
        return self.page.get_by_role("button", name=L.ACTIONS_BUTTON, exact=False).first

    def approval_chain_panel(self) -> Locator:
        """The 'APPROVAL CHAIN' panel title at the top of the detail page."""
        return self._main().get_by_text(L.APPROVAL_CHAIN_TITLE, exact=False).first

    async def approval_progress(self) -> tuple[int, int] | None:
        """``(approved, required)`` from the panel's "<n> / <m> approved" counter, or None."""
        text = " ".join((await self._main().inner_text()).split())
        m = re.search(L.APPROVAL_PROGRESS_RE, text, re.IGNORECASE)
        return (int(m.group(1)), int(m.group(2))) if m else None

    async def wait_approval_progress(
        self, expected: tuple[int, int], timeout: int = 20_000
    ) -> tuple[int, int] | None:
        """Re-read the "<n> / <m> approved" counter until it equals *expected*; the last read."""
        deadline = time.perf_counter() + timeout / 1000
        progress = await self.approval_progress()
        while progress != expected and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(500)
            progress = await self.approval_progress()
        return progress

    async def approval_chain_entries(self, timeout: int = 15_000) -> list[tuple[str, str]]:
        """``[(approver name, decision)]`` in chain order, read from the Approval-chain panel.

        The names load after the panel: each entry first reads "Unknown SA user" (probed
        2026-11-03), so this re-reads until none does — or returns the last read at *timeout*.
        """
        deadline = time.perf_counter() + timeout / 1000
        entries = await self._read_chain_entries()
        while (
            any(name == L.APPROVER_NAME_LOADING for name, _ in entries)
            and time.perf_counter() < deadline
        ):
            await self.page.wait_for_timeout(500)
            entries = await self._read_chain_entries()
        return entries

    async def _read_chain_entries(self) -> list[tuple[str, str]]:
        # Each entry is "<name>" then "<decision>"; the order badge before the name only shows
        # on a chain of 2+ (probed 2026-11-03), so the decision line is the anchor.
        lines = [x.strip() for x in (await self._main().inner_text()).splitlines() if x.strip()]
        # Start after the "<n> / <m> approved" counter: the header's status badge above it
        # also reads "Pending".
        start = next(
            (i + 1 for i, x in enumerate(lines) if re.search(L.APPROVAL_PROGRESS_RE, x, re.I)),
            len(lines),
        )
        entries: list[tuple[str, str]] = []
        for i in range(start, len(lines)):
            line = lines[i]
            if line in L.TABS:  # the panel ends where the tabs start
                break
            if line in L.APPROVAL_DECISIONS:
                entries.append((lines[i - 1].removesuffix("(you)").strip(), line))
        return entries

    async def approve_in_chain(self, timeout: int = 15_000) -> int | None:
        """⋮ → Approve Partner as the assigned approver → the approve POST status.

        One click, no confirm dialog (probed 2026-11-03). None when no request was sent.
        """
        await self.open_actions_menu()
        try:
            async with self.page.expect_response(
                lambda r: re.search(L.APPROVE_ENDPOINT_RE, r.url.split("?")[0]) is not None
                and r.request.method == "POST",
                timeout=timeout,
            ) as info:
                await self.click_on(
                    self.menu_item(L.ACTION_APPROVE_PARTNER), L.ACTION_APPROVE_PARTNER
                )
            return (await info.value).status
        except PlaywrightTimeoutError:
            return None

    def configure_button(self) -> Locator:
        return self._main().get_by_role("button", name=L.CONFIGURE_BUTTON, exact=True).first

    def configure_dialog(self) -> Locator:
        return self.page.get_by_role("dialog").filter(has_text=L.CONFIGURE_DIALOG_TITLE).last

    async def open_configure(self) -> str:
        """Approval chain → Configure; return the dialog's text (the dialog is left open)."""
        await self.click_on(self.configure_button(), "Approval chain · Configure")
        await self.configure_dialog().wait_for(state="visible", timeout=10_000)
        return " ".join((await self.configure_dialog().inner_text()).split())

    async def configure_text(self) -> str:
        return " ".join((await self.configure_dialog().inner_text()).split())

    async def set_required_approvers(self, count: int) -> None:
        await self.fill_in(
            self.configure_dialog().locator(L.CONFIGURE_REQUIRED_INPUT),
            str(count),
            "Configure · Required approvers",
        )

    def approver_slot(self, slot: int) -> Locator:
        """The avatar button of chain position *slot* (1-based) in the Configure dialog."""
        # "Change approver 1 (QA Automation)" on a filled slot; an empty slot is labelled
        # with the same "approver <n>" (case varies), hence the case-insensitive match.
        return self.configure_dialog().locator(f"button[aria-label*='approver {slot}' i]").first

    async def approver_options(self, slot: int) -> list[str]:
        """Open slot *slot*'s "Search SA users…" picker → every option ("<name> <email>").

        Not typed into: the search filters by NAME only (an e-mail query matches nothing,
        probed 2026-11-03), and the unfiltered list holds every SA user who may be picked.
        """
        await self.click_on(self.approver_slot(slot), f"Configure · approver slot {slot}")
        options = self.page.locator(L.CONFIGURE_OPTION)
        await options.first.wait_for(state="visible", timeout=15_000)
        texts = await options.all_inner_texts()
        return [" ".join(t.split()) for t in texts if t.strip()]

    async def pick_approver(self, slot: int, email: str, *, open_picker: bool = True) -> str:
        """Pick the SA user with *email* into slot *slot*; return the option text.

        ``open_picker=False`` picks from a list ``approver_options`` already left open.
        """
        if open_picker:
            options = await self.approver_options(slot)
        else:
            texts = await self.page.locator(L.CONFIGURE_OPTION).all_inner_texts()
            options = [" ".join(t.split()) for t in texts if t.strip()]
        hit = next((o for o in options if email.lower() in o.lower()), None)
        if not hit:
            raise AssertionError(f"{email} is not offered in the approver picker ({len(options)})")
        option = self.page.locator(L.CONFIGURE_OPTION).filter(has_text=email).first
        await self.click_on(option, f"Configure · pick {hit!r}")
        return hit

    async def apply_configure(self, timeout: int = 15_000) -> tuple[int | None, dict]:
        """Click Apply → (approval-config request status, the JSON body sent)."""
        try:
            async with self.page.expect_response(
                lambda r: re.search(L.APPROVAL_CONFIG_ENDPOINT_RE, r.url.split("?")[0]) is not None
                and r.request.method in ("PUT", "PATCH", "POST"),
                timeout=timeout,
            ) as info:
                await self.click_on(
                    self.configure_dialog().get_by_role("button", name="Apply", exact=True),
                    "Configure · Apply",
                )
            response = await info.value
        except PlaywrightTimeoutError:
            return None, {}
        body = response.request.post_data_json if response.request.post_data else {}
        return response.status, body or {}

    async def detail_text(self) -> str:
        return " ".join((await self._main().inner_text()).split())

    async def territory_section(self, expect: str, timeout: int = 20_000) -> str:
        """The "Territory Assignments" card's text, polled until it shows *expect*.

        The card is filled by its own request after the page renders ("No territories
        assigned" first). Case-insensitive (the card upper-cases); returns the last text read.
        """
        title = "Territory Assignments"
        deadline = time.perf_counter() + timeout / 1000
        while True:
            text = await self.detail_text()
            section = text[text.find(title) :][:300] if title in text else ""
            if expect.upper() in section.upper() or time.perf_counter() >= deadline:
                return section or "<no Territory Assignments card>"
            await self.page.wait_for_timeout(500)

    def info_value(self, value: str) -> Locator:
        """A partner-info value rendered as its own text node (company name, 'Channel')."""
        return self._main().get_by_text(value, exact=True).first

    def partner_code(self) -> Locator:
        """The PAR-NNNNNN code shown in the header."""
        return self._main().get_by_text(re.compile(r"^PAR-\d+$")).first

    async def status(self) -> str:
        """Return the partner's status badge text ("" when none is shown).

        Anchored to the badge element with an EXACT text match, rather than asking
        whether the word appears somewhere in <main>. A substring scan cannot tell a
        status badge from a column header or a metric label, so it answers a different
        question than the one the caller is asking — and it answers "yes" far too often.
        """
        main = self._main()
        for value in L.STATUS_VALUES:
            badge = main.get_by_text(value, exact=True).first
            if await badge.count() and await badge.is_visible():
                return value
        return ""

    async def wait_status(self, expected: tuple[str, ...], timeout: int = 15_000) -> str:
        """Poll the status badge until it reads one of *expected*; return the last value read.

        The badge re-renders asynchronously after an action (refetch), so a single read
        right after the confirm races it. Never raises — the caller owns the assertion.
        """
        deadline = time.perf_counter() + timeout / 1000
        while True:
            value = await self.status()
            if value in expected or time.perf_counter() >= deadline:
                return value
            await self.page.wait_for_timeout(500)

    # ── Partner-actions workflow (Approve → Deactivate) ───────────────────────
    async def open_actions_menu(self, timeout: int = 15_000) -> None:
        """Open the 'Partner actions' kebab menu (Radix dropdown)."""
        await self.click_on(self.actions_button(), "Partner actions (menu)")
        # Radix portals the menu in asynchronously — wait for a real menu item to exist
        # instead of sleeping and hoping. The caller clicks one immediately after.
        await self.page.get_by_role("menuitem").first.wait_for(state="visible", timeout=timeout)

    def menu_item(self, name: str) -> Locator:
        return self.page.get_by_role("menuitem", name=name, exact=False).first

    async def approve_partner(self, timeout: int = 30_000) -> None:
        """Approve a Pending partner (one-click menu item → status becomes Active)."""
        logger.log("STEP", "Actions → Approve Partner")
        await self.open_actions_menu()
        await self.click_on(self.menu_item(L.ACTION_APPROVE), f"Menu · {L.ACTION_APPROVE}")
        # Poll the header until the status flips to Active.
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if "Active" in await self.detail_text():
                return
            await self.page.wait_for_timeout(500)
        raise AssertionError("partner did not reach 'Active' after Approve within the timeout")

    async def deactivate_partner(self, reason: str = "QA-AUTO: suspend via UI test") -> str:
        """Confirm the Deactivate (suspend) action; return the resulting banner text.

        Opens Actions → Deactivate, fills the required 'reason' in the 'Deactivate
        Partner' dialog (the confirm button stays disabled until it is filled), then
        confirms. Returns the <main> text after the request settles so the caller can
        assert on the success/error banner.
        """
        logger.log("STEP", "Actions → Deactivate (reason + confirm)")
        await self.open_actions_menu()
        await self.click_on(self.menu_item(L.ACTION_DEACTIVATE), f"Menu · {L.ACTION_DEACTIVATE}")
        # (No sleep here: the dialog wait below IS the wait for the menu item to act.)
        dlg = self.page.get_by_role("dialog").filter(has_text="Deactivate Partner").first
        await dlg.wait_for(state="visible", timeout=10_000)
        await self.fill_in(dlg.locator(L.DEACTIVATE_REASON).first, reason, "Deactivate · Reason")
        await self.click_on(
            dlg.get_by_role("button", name=L.ACTION_DEACTIVATE, exact=True).first,
            "Deactivate (confirm)",
        )
        await self._wait_deactivate_outcome(dlg)
        return await self.detail_text()

    async def actions_offered(self, timeout: int = 10_000) -> list[str]:
        """Every item of the ⋮ 'Partner actions' menu ([] when the button is not shown)."""
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.actions_button().wait_for(state="visible", timeout=timeout)
        if not await self.actions_button().is_visible():
            return []
        await self.open_actions_menu()
        items = [
            " ".join(t.split()) for t in await self.page.get_by_role("menuitem").all_inner_texts()
        ]
        await self.page.keyboard.press("Escape")
        return items

    def reject_dialog(self) -> Locator:
        return (
            self.page.locator("[role=dialog], [role=alertdialog]")
            .filter(has_text=L.REJECT_DIALOG_TITLE)
            .last
        )

    async def open_reject(self) -> str:
        """⋮ → Reject Partner; return the dialog's text (the dialog is left open)."""
        await self.open_actions_menu()
        await self.click_on(self.menu_item(L.ACTION_REJECT_PARTNER), L.ACTION_REJECT_PARTNER)
        await self.reject_dialog().wait_for(state="visible", timeout=10_000)
        return " ".join((await self.reject_dialog().inner_text()).split())

    async def cancel_reject(self) -> None:
        dlg = self.reject_dialog()
        await self.click_on(dlg.get_by_role("button", name="Cancel", exact=True), "Cancel")
        await dlg.wait_for(state="hidden", timeout=10_000)

    async def confirm_reject(
        self, notes: str = "", timeout: int = 15_000
    ) -> tuple[int | None, str]:
        """Type *notes* (optional) and confirm → (reject POST status, the body sent)."""
        dlg = self.reject_dialog()
        if notes:
            await self.fill_in(dlg.locator(L.REJECT_NOTES), notes, "Reject · Review notes")
        try:
            async with self.page.expect_response(
                lambda r: re.search(L.REJECT_ENDPOINT_RE, r.url.split("?")[0]) is not None
                and r.request.method == "POST",
                timeout=timeout,
            ) as info:
                await self.click_on(
                    dlg.get_by_role("button", name=L.REJECT_CONFIRM, exact=True), "Reject (confirm)"
                )
            response = await info.value
        except PlaywrightTimeoutError:
            return None, ""
        return response.status, response.request.post_data or ""

    async def action_offered(self, name: str, timeout: int = 10_000) -> bool:
        """True when 'Partner actions' exists AND its menu offers *name*; leaves the menu closed.

        The ⋮ button itself is state-gated (a Suspended partner showed none on 2026-10-23),
        so its absence answers "not offered" instead of failing on a click timeout.
        """
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.actions_button().wait_for(state="visible", timeout=timeout)
        if not await self.actions_button().is_visible():
            return False
        await self.open_actions_menu()
        offered = await self.menu_item(name).count() > 0
        await self.page.keyboard.press("Escape")
        return offered

    async def reactivate_partner(self, reason: str = "QA-AUTO: reactivate via UI test") -> str:
        """Partner actions → Reactivate on a Suspended partner; return <main> after it settles.

        A confirm dialog, when the build shows one, is filled (reason, if it asks for one)
        and confirmed with its own Reactivate button. Returns the detail text so the caller
        can assert on the banner / badge.
        """
        logger.log("STEP", "Actions → Reactivate")
        await self.open_actions_menu()
        await self.click_on(self.menu_item(L.ACTION_REACTIVATE), f"Menu · {L.ACTION_REACTIVATE}")
        dlg = self.page.get_by_role("dialog").filter(has_text=L.ACTION_REACTIVATE).first
        with contextlib.suppress(PlaywrightTimeoutError):
            await dlg.wait_for(state="visible", timeout=5_000)
        if await dlg.count() and await dlg.is_visible():
            box = dlg.locator(L.DEACTIVATE_REASON).first
            if await box.count():
                await self.fill_in(box, reason, "Reactivate · Reason")
            await self.click_on(
                dlg.get_by_role("button", name=L.ACTION_REACTIVATE, exact=True).first,
                "Reactivate (confirm)",
            )
            with contextlib.suppress(PlaywrightTimeoutError):
                await dlg.wait_for(state="hidden", timeout=20_000)
        return await self.detail_text()

    async def _wait_deactivate_outcome(self, dialog, timeout: int = 20_000) -> None:
        """Return as soon as the request resolved — EITHER way. Never raise.

        Two outcomes, and both have to end the wait:
          * accepted → the confirm dialog closes;
          * rejected → an error banner appears and the dialog STAYS open.

        Waiting only for the close is wrong on both counts: on the rejection path it
        burns the whole timeout, and by the time it gives up the error toast has
        auto-hidden — so the caller reads a page with no error on it and asserts
        something vaguer. That toast IS the evidence PARTNER_UI_SA_PARTNER_MODULE_015
        exists to capture (a be_gap TC whose value is the BE's rejection message).

        Tolerant on timeout for the same reason: the caller owns the assertion.
        """
        banner = self._main().get_by_text(L.ACTION_FAILED_BANNER, exact=False).first
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if await banner.count() and await banner.is_visible():
                return
            if not await dialog.count() or not await dialog.is_visible():
                return
            await self.page.wait_for_timeout(250)
        logger.warning("Deactivate produced neither a closed dialog nor an error banner")

    # ── Members tab (Portal Users) ────────────────────────────────────────────
    def members_heading(self) -> Locator:
        """The 'Portal Users (N)' heading — the element that carries the count."""
        return self._main().get_by_text(L.MEMBERS_HEADING, exact=False).first

    def add_user_button(self) -> Locator:
        """The Add-User control. Labelled 'Add First User' while the list is empty."""
        add = self.page.get_by_role("button", name=L.MEMBERS_ADD_USER, exact=True).first
        return add.or_(
            self.page.get_by_role("button", name=L.MEMBERS_ADD_FIRST_USER, exact=True).first
        )

    async def open_members(self, timeout: int = 20_000) -> None:
        """Switch to the Members tab and wait for the Portal Users list to render."""
        await self.click_on(self.tab("Members"), "Tab · Members")
        await (
            self._main()
            .get_by_text(L.MEMBERS_HEADING, exact=False)
            .first.wait_for(state="visible", timeout=timeout)
        )

    async def add_portal_user(
        self, first: str, last: str, email: str, *, role: str | None = None
    ) -> str:
        """Invite a portal user from the Members tab; return the confirmation toast's text.

        Opens "Invite Portal User" ("Add User", or "Add First User" when the list is empty),
        fills first/last/email (+ Role as the form spells it, e.g. "Admin"; None keeps
        "Viewer"), sends, and waits for the new row (status Pending). There is no password
        any more: the user sets it from the emailed one-time link (2026-11-02).
        """
        logger.log("STEP", "Members → Invite portal user [{}]", email)
        add = self.page.get_by_role("button", name=L.MEMBERS_ADD_USER, exact=True).first
        if not (await add.count() and await add.is_visible()):
            add = self.page.get_by_role("button", name=L.MEMBERS_ADD_FIRST_USER, exact=True).first
        await self.click_on(add, "Members · Add User")
        await self.add_user_form().wait_for(state="visible", timeout=20_000)
        await self.fill_add_user(first, last, email, role)
        status = await self.submit_add_user()
        if status is None or status >= 300:  # 429 already raised in submit_add_user
            return f"<invite answered {status}>"
        toast = await self.wait_toast_containing(L.MEMBER_CREATED_TOAST)
        await self._wait_member_row(email)
        return toast

    async def _wait_member_row(self, email: str, timeout: int = 20_000) -> None:
        """Wait for the newly added user's row to appear. Tolerant: the caller asserts."""
        row = self.member_row(email)
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if await row.count() and await row.is_visible():
                return
            await self.page.wait_for_timeout(250)
        logger.warning("Portal-user row for {} not listed after {} ms", email, timeout)

    def member_row(self, email: str) -> Locator:
        return self._main().locator("tbody tr").filter(has_text=email).first

    async def open_partner_by_id(self, partner_id: str) -> None:
        """Open a partner's detail straight from its id (e.g. the shared portal partner)."""
        await self.goto(f"/partners/{partner_id}")
        await self.wait_detail_ready()

    async def member_actions(self, email: str) -> list[str]:
        """The action buttons shown on *email*'s Members row."""
        row = self.member_row(email)
        await row.wait_for(state="visible", timeout=20_000)
        return [" ".join(t.split()) for t in await row.get_by_role("button").all_inner_texts()]

    async def member_buttons(self, email: str) -> list[tuple[str, bool]]:
        """``(label, enabled)`` of every button on *email*'s Members row."""
        row = self.member_row(email)
        await row.wait_for(state="visible", timeout=20_000)
        return [
            (" ".join(t.split()), not d)
            for t, d in await row.locator("button").evaluate_all(
                "bs => bs.map(b => [b.innerText, b.disabled])"
            )
        ]

    async def wait_resend_ready(self, email: str, timeout: int = 90_000) -> bool:
        """Wait out the resend cooldown ("Resend in Ns") — True once Resend is clickable."""
        button = self.member_row(email).get_by_role(
            "button", name=L.MEMBER_ACTION_RESEND, exact=True
        )
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if await button.count() and await button.is_enabled():
                return True
            await self.page.wait_for_timeout(1_000)
        return False

    def resend_dialog(self) -> Locator:
        return (
            self.page.locator("[role=dialog], [role=alertdialog]")
            .filter(has_text=L.MEMBER_RESEND_DIALOG)
            .last
        )

    async def open_resend(self, email: str) -> str:
        """Row → Resend invitation; return the confirm dialog's text (left open)."""
        await self.click_member_action(email, L.MEMBER_ACTION_RESEND)
        await self.resend_dialog().wait_for(state="visible", timeout=10_000)
        return " ".join((await self.resend_dialog().inner_text()).split())

    async def cancel_resend(self) -> None:
        dlg = self.resend_dialog()
        await self.click_on(dlg.get_by_role("button", name="Cancel", exact=True), "Cancel")
        await dlg.wait_for(state="hidden", timeout=10_000)

    async def confirm_resend(self, timeout: int = 15_000) -> int | None:
        """Confirm the resend → the resend POST's status (None if none was sent)."""
        dlg = self.resend_dialog()
        try:
            async with self.page.expect_response(
                lambda r: re.search(L.MEMBER_RESEND_ENDPOINT_RE, r.url.split("?")[0]) is not None
                and r.request.method == "POST",
                timeout=timeout,
            ) as info:
                await self.click_on(
                    dlg.get_by_role("button", name=L.MEMBER_RESEND_CONFIRM, exact=True),
                    "Resend (confirm)",
                )
            return (await info.value).status
        except PlaywrightTimeoutError:
            return None

    async def member_status(self, email: str) -> str:
        """*email*'s status badge on the Members tab ("" when the row is absent)."""
        row = self.member_row(email)
        with contextlib.suppress(PlaywrightTimeoutError):
            await row.wait_for(state="visible", timeout=20_000)
        if not await row.count():
            return ""
        text = " ".join((await row.inner_text()).split())
        return next((s for s in L.MEMBER_STATUSES if f" {s} " in f" {text} "), "")

    async def first_member_with_status(self, *statuses: str, timeout: int = 20_000) -> str:
        """Email of the first Members row whose status is one of *statuses* ("" if none)."""
        rows = self._main().locator("tbody tr").filter(has_text="@")
        with contextlib.suppress(PlaywrightTimeoutError):
            await rows.first.wait_for(state="visible", timeout=timeout)
        for text in await rows.all_inner_texts():
            text = " ".join(text.split())
            status = next((s for s in L.MEMBER_STATUSES if f" {s} " in f" {text} "), "")
            email = re.search(r"\S+@\S+\.\w+", text)
            if status in statuses and email:
                return email.group(0)
        return ""

    async def wait_member_status(self, email: str, expected: str, timeout: int = 15_000) -> str:
        """Poll *email*'s status until it reads *expected*; return the last value read."""
        deadline = time.perf_counter() + timeout / 1000
        value = await self.member_status(email)
        while value != expected and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(300)
            value = await self.member_status(email)
        return value

    async def click_member_action(self, email: str, action: str) -> None:
        await self.click_on(
            self.member_row(email).get_by_role("button", name=action, exact=True),
            f"Members · {action} · {email}",
        )

    async def unlock_member(self, email: str, timeout: int = 15_000) -> int | None:
        """Click Unlock (no confirm) and wait for its request; return its HTTP status.

        Waiting on the response matters: the click returns at once, and a login fired right
        after it still meets the lockout (measured 2026-10-28, 80 ms after the click).
        """
        try:
            async with self.page.expect_response(
                lambda r: "/unlock" in r.url and r.request.method == "POST", timeout=timeout
            ) as info:
                await self.click_member_action(email, L.MEMBER_ACTION_UNLOCK)
            return (await info.value).status
        except PlaywrightTimeoutError:
            return None

    async def reset_member_password(self, email: str, timeout: int = 15_000) -> str:
        """Click Reset Password (no confirm); read the panel's new password; Dismiss. Never logged."""
        await self.click_member_action(email, L.MEMBER_ACTION_RESET)
        panel = self._main().get_by_text(L.MEMBER_RESET_PANEL, exact=False).first
        await panel.wait_for(state="visible", timeout=timeout)
        text = " ".join((await self._main().inner_text()).split())
        m = re.search(rf"{L.MEMBER_RESET_PANEL}:?\s*(\S+)", text)
        dismiss = self.page.get_by_role("button", name=L.MEMBER_RESET_DISMISS, exact=True).first
        if await dismiss.count():
            await self.click_on(dismiss, L.MEMBER_RESET_DISMISS)
        return m.group(1) if m else ""

    # ── Add User form, step by step (for the negative cases) ──────────────────
    def add_user_form(self) -> Locator:
        """The inline "Invite Portal User" block (title + fields + Send Invitation)."""
        return (
            self._main()
            .locator("form, div")
            .filter(has=self.page.get_by_text(L.MEMBER_INVITE_TITLE, exact=True))
            .filter(has=self.page.get_by_role("button", name=L.MEMBER_CREATE_BUTTON))
            .last
        )

    async def open_add_user(self) -> None:
        await self.click_on(self.add_user_button(), "Members · Add User")
        await self.add_user_form().wait_for(state="visible", timeout=20_000)

    async def fill_add_user(
        self, first: str, last: str, email: str, role: str | None = None
    ) -> None:
        form = self.add_user_form()
        await self.fill_in(form.locator(L.MEMBER_FIRST_NAME), first, "Add User · First name")
        await self.fill_in(form.locator(L.MEMBER_LAST_NAME), last, "Add User · Last name")
        await self.fill_in(form.locator(L.MEMBER_EMAIL), email, "Add User · Email")
        if role:
            await self._pick_option(form.get_by_role("combobox").first, role, "Add User · Role")

    async def submit_add_user(self, timeout: int = 8_000) -> int | None:
        """Click Send Invitation; return the invite POST's status, None when none was sent.

        A 429 raises with the BE's body: staging rate-limits invites (``invite_rate_limited``),
        which the run reports as BLOCKED — the form never got to answer the case.
        """
        button = self.add_user_form().get_by_role("button", name=L.MEMBER_CREATE_BUTTON, exact=True)
        try:
            async with self.page.expect_response(
                lambda r: "/partner-users" in r.url and r.request.method == "POST",
                timeout=timeout,
            ) as info:
                await self.click_on(button, L.MEMBER_CREATE_BUTTON)
            response = await info.value
        except PlaywrightTimeoutError:
            return None
        if response.status == 429:
            raise AssertionError(f"invite answered 429: {(await response.text())[:200]}")
        return response.status

    async def add_user_inline_errors(self) -> int:
        """How many inline "Required" messages the form shows."""
        return await self.add_user_form().get_by_text(L.MEMBER_FIELD_REQUIRED, exact=True).count()

    async def wait_toast_containing(self, message: str, timeout: int = 8_000) -> str:
        """The first toast whose text contains *message*; all toasts seen when none does.

        Toasts stack (an earlier case's message can still be on screen), so "the newest"
        is not reliable — look for the expected one, report everything otherwise.
        """
        toasts = self.page.locator(L.MEMBER_TOAST)
        deadline = time.perf_counter() + timeout / 1000
        texts: list[str] = []
        while time.perf_counter() < deadline:
            # A toast being removed can report no text at all.
            raw = await toasts.all_inner_texts()
            texts = [" ".join(t.split()) for t in raw if t and t.strip()]
            hit = next((t for t in texts if message in t), None)
            if hit:
                return hit
            await self.page.wait_for_timeout(250)
        return " | ".join(dict.fromkeys(texts))

    async def wait_add_user_message(self, message: str, timeout: int = 8_000) -> str:
        """The refusal reason shown for the Invite Portal User form — inline or as a toast.

        Since 2026-11-04 the API's reason ("email must be an email") is printed inside the
        form, above Send Invitation; it used to be a toast. Either place counts.
        """
        form = self.add_user_form()
        deadline = time.perf_counter() + timeout / 1000
        while True:
            lines = [" ".join(t.split()) for t in (await form.inner_text()).splitlines()]
            hit = next((t for t in lines if message in t), None)
            if hit:
                return hit
            toast = await self.wait_toast_containing(message, timeout=250)
            if message in toast or time.perf_counter() >= deadline:
                return toast
            await self.page.wait_for_timeout(250)

    async def reopen_members(self) -> None:
        """Reload the detail and go back to Members — drops a form left open after a refusal.

        (Escape does not close the Add User form; its "Add User" button then stays covered.)
        """
        await self.page.reload()
        await self.wait_detail_ready()
        await self.open_members()

    async def members_heading_count(self) -> int | None:
        """The N in "Portal Users (N)"."""
        m = re.search(r"\((\d+)\)", await self.members_heading().inner_text())
        return int(m.group(1)) if m else None

    async def member_row_count(self) -> int:
        """Member rows rendered on the Members tab (the tab has no pager)."""
        return await self._main().locator("tbody tr").filter(has_text="@").count()

    async def wait_members_loaded(self, timeout: int = 45_000) -> None:
        """Wait until the Members list has rendered and stopped growing.

        The heading reads "Portal Users (0)" until the list request lands, so counts read
        right after opening the tab are meaningless (TEAM_019 read 0 on 2026-10-29).
        """
        deadline = time.perf_counter() + timeout / 1000
        last, stable = -1, 0
        while time.perf_counter() < deadline:
            count = await self.member_row_count()
            stable = stable + 1 if count == last and count > 0 else 0
            if stable >= 2:
                return
            last = count
            await self.page.wait_for_timeout(500)

    async def member_role(self, email: str) -> str:
        row = self.member_row(email)
        await row.wait_for(state="visible", timeout=20_000)
        text = " ".join((await row.inner_text()).split())
        return next((r for r in L.MEMBER_ROLES if f" {r} " in f" {text} "), "")

    def member_dialog(self) -> Locator:
        return self.page.locator("[role=dialog], [role=alertdialog]").last

    async def member_confirm_enabled(self, label: str) -> bool:
        """Whether the open Disable/Enable dialog's confirm button can be clicked."""
        button = self.member_dialog().get_by_role("button", name=label, exact=True)
        await button.wait_for(state="visible", timeout=10_000)
        return await button.is_enabled()

    async def fill_member_reason(self, text: str) -> None:
        await self.fill_in(self.member_dialog().locator(L.MEMBER_REASON).first, text, "Reason")

    async def confirm_member_dialog(self, label: str) -> None:
        dialog = self.member_dialog()
        await self.click_on(dialog.get_by_role("button", name=label, exact=True), label)
        with contextlib.suppress(PlaywrightTimeoutError):
            await dialog.wait_for(state="hidden", timeout=15_000)
