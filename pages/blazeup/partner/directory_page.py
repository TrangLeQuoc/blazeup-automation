"""Partner Portal Directory page object (/directory) — team members + invite.

The partner's own team management: reads the member table and drives the "Invite
User" dialog. Navigation + shell readiness come from ``PartnerShellPage``
(open("directory") + wait_ready("directory")).
"""

import contextlib
import difflib
import re
import time

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.partner.directory_locators import PartnerDirectoryLocators as L
from pages.base_page import BasePage


class PartnerDirectoryPage(BasePage):
    """Reads the partner team-member table and drives the Invite User dialog."""

    TABLE_HEADERS = L.TABLE_HEADERS
    INVITE_LABEL = L.INVITE_BUTTON

    def _main(self) -> Locator:
        return self.page.locator("main")

    def dialog(self) -> Locator:
        return self.page.locator(L.DIALOG).first

    def invite_button(self) -> Locator:
        return self._main().get_by_role("button", name=L.INVITE_BUTTON, exact=False).first

    async def open_invite(self, timeout: int = 15_000) -> None:
        """Click 'Invite User' and wait for the dialog."""
        logger.log("STEP", "Open Invite User dialog")
        await self.click_on(self.invite_button(), "Invite User")
        await self.dialog().wait_for(state="visible", timeout=timeout)

    async def fill_invite(self, email: str, first: str, last: str) -> None:
        """Fill the invite form's required fields (email + first/last name)."""
        dlg = self.dialog()
        await self.fill_in(dlg.locator(L.EMAIL_INPUT), email, "Invite · Email")
        await self.fill_in(dlg.locator(L.FIRST_NAME_INPUT), first, "Invite · First name")
        await self.fill_in(dlg.locator(L.LAST_NAME_INPUT), last, "Invite · Last name")

    async def current_role(self) -> str:
        """Return the Role control's current selection (default 'Viewer'), best-effort."""
        combo = self.dialog().get_by_role("combobox").first
        if await combo.count():
            txt = (await combo.inner_text()).strip()
            return " ".join(txt.split())
        return ""

    async def send_invite(self) -> None:
        """Submit the invite (Send Invite)."""
        await self.click_on(
            self.dialog().get_by_role("button", name=L.SEND_BUTTON, exact=False).first,
            "Invite · Send Invite",
        )

    async def send_disabled(self) -> bool:
        """True when Send Invite is disabled (required fields not satisfied)."""
        btn = self.dialog().get_by_role("button", name=L.SEND_BUTTON, exact=False).first
        return await btn.is_disabled()

    def invite_password_field(self) -> Locator:
        """Any password input in the invite dialog — there should be none (2026-11-01)."""
        return self.dialog().locator("input[type='password'], input[name*='password' i]")

    async def wait_toast(self, text: str, timeout: int = 10_000) -> str:
        """The toast containing *text*, whitespace-collapsed ("" if none shows in time)."""
        toast = self.page.locator(L.TOAST).filter(has_text=text).first
        with contextlib.suppress(PlaywrightTimeoutError):
            await toast.wait_for(state="visible", timeout=timeout)
            return " ".join((await toast.inner_text()).split())
        return ""

    async def column_headers(self) -> list[str]:
        """Return the member-table column header texts."""
        ths = self._main().locator("th")
        n = await ths.count()
        return [(await ths.nth(i).inner_text()).strip() for i in range(n)]

    def member_row(self, email: str) -> Locator:
        """Locator for a member table row containing *email* (proves the invite persisted)."""
        return self._main().locator("tbody tr").filter(has_text=email).first

    def _member_rows(self) -> Locator:
        # The empty state ("No matching members") renders as a table row too; a member
        # row is the one carrying an email.
        return self._main().locator("tbody tr").filter(has_text="@")

    async def member_count(self) -> int:
        """Return the number of member rows currently in the table."""
        return await self._member_rows().count()

    # ── Summary cards, pager, view controls ──────────────────────────────────
    async def _main_text(self) -> str:
        return " ".join((await self._main().inner_text()).split())

    def empty_state(self) -> Locator:
        return self._main().get_by_text(L.EMPTY_STATE, exact=False).first

    async def wait_table(self, timeout: int = 30_000) -> None:
        """Wait until the table shows member rows or its empty state (after a load or a refetch).

        Member rows, not any row: right after a reload the table shows skeleton rows first.
        """
        rows = self._member_rows().first
        await rows.or_(self.empty_state()).first.wait_for(state="visible", timeout=timeout)

    async def card_value(self, label: str, timeout: int = 15_000) -> int | None:
        """The number on a summary card ("66 Team members" → 66); None when absent.

        Polled: the cards load from their own request and can trail the table.
        """
        deadline = time.perf_counter() + timeout / 1000
        while True:
            m = re.search(rf"(\d+)\s+{re.escape(label)}", await self._main_text())
            if m:
                return int(m.group(1))
            if time.perf_counter() >= deadline:
                return None
            await self.page.wait_for_timeout(300)

    async def pager_total(self) -> int | None:
        """The filtered total under the table ("Showing 1 - 20 of N" → N); 0 when empty."""
        m = re.search(L.PAGER_TOTAL_RE, await self._main_text())
        if m:
            return int(m.group(1))
        return 0 if await self.empty_state().is_visible() else None

    async def _settle(self, before_url: str, timeout: int = 15_000) -> None:
        """Wait for the view to apply: the URL query changes, then the table re-renders."""
        deadline = time.perf_counter() + timeout / 1000
        while self.page.url == before_url and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(200)
        await self.page.wait_for_timeout(500)  # the refetch lands right after the URL
        await self.wait_table()

    async def reset_view(self) -> None:
        """Back to the unfiltered, ungrouped list."""
        await self.goto("/team")
        await self.wait_table()

    async def group_by(self, option: str) -> None:
        """Pick a Group By option (None / Role / Status)."""
        before = self.page.url
        await self.click_on(
            self._main().get_by_role("button", name=re.compile(L.GROUP_BY_BUTTON)).first,
            "Group By",
        )
        item = self.page.locator(L.GROUP_BY_OPTION).filter(
            has_text=re.compile(rf"^\s*{re.escape(option)}\s*$")
        )
        await self.click_on(item.first, f"Group By · {option}")
        await self.page.keyboard.press("Escape")
        await self._settle(before)

    def filter_button(self) -> Locator:
        """The Filter button — labelled "Filter", or "N Filter" once N filters are set."""
        return (
            self._main()
            .get_by_role("button", name=re.compile(rf"^\s*(\d+\s+)?{L.FILTER_BUTTON}\s*$"))
            .first
        )

    async def apply_filter(self, value: str) -> None:
        """Click one quick-filter chip (a Status or a Role) in the Filter popover."""
        before = self.page.url
        await self.click_on(self.filter_button(), "Filter")
        popover = self.page.locator(L.FILTER_POPOVER).last
        await self.click_on(popover.get_by_text(value, exact=True).first, f"Filter · {value}")
        await self.page.keyboard.press("Escape")
        await self._settle(before)

    def _search_input(self) -> Locator:
        return self.page.locator(L.SEARCH_INPUT).first

    async def search(self, text: str) -> None:
        """Open the search box (icon next to Filter) and search by name or email."""
        box = self._search_input()
        if not (await box.count() and await box.is_visible()):
            toggle = (
                self.filter_button().locator("xpath=ancestor::div[2]").locator(L.SEARCH_TOGGLE).last
            )
            await self.click_on(toggle, "Search")
        before = self.page.url
        await self.fill_in(box, text, "Search")
        await self._settle(before)

    async def column_values(self, index: int) -> list[str]:
        """The text of one column for every row on the current page."""
        return await self._member_rows().evaluate_all(
            f"rows => rows.map(r => ((r.cells[{index}] || {{}}).innerText || '').trim())"
        )

    async def row_texts(self) -> list[str]:
        return [" ".join(t.split()) for t in await self._member_rows().all_inner_texts()]

    # ── Row actions (⋮ "Member actions") ─────────────────────────────────────
    async def row_status(self, email: str) -> str:
        """The STATUS badge of *email*'s row ("" when the row is not on screen)."""
        row = self.member_row(email)
        if not await row.count():
            return ""
        return " ".join((await row.locator("td").nth(L.COLUMN_STATUS).inner_text()).split())

    async def wait_row_status(self, email: str, expected: str, timeout: int = 15_000) -> str:
        """Poll the row's status until it reads *expected*; return the last value read."""
        deadline = time.perf_counter() + timeout / 1000
        value = await self.row_status(email)
        while value != expected and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(300)
            value = await self.row_status(email)
        return value

    async def row_actions(self, email: str) -> list[str]:
        """Open *email*'s ⋮ menu, read its items, close it."""
        await self.click_on(
            self.member_row(email).get_by_role("button", name=L.ROW_ACTIONS),
            f"Member actions · {email}",
        )
        items = self.page.get_by_role("menuitem")
        await items.first.wait_for(state="visible", timeout=10_000)
        names = [" ".join(t.split()) for t in await items.all_inner_texts()]
        await self.page.keyboard.press("Escape")
        await items.first.wait_for(state="hidden", timeout=10_000)
        return names

    async def choose_action(self, email: str, action: str) -> None:
        await self.click_on(
            self.member_row(email).get_by_role("button", name=L.ROW_ACTIONS),
            f"Member actions · {email}",
        )
        await self.click_on(
            self.page.get_by_role("menuitem", name=action, exact=True), f"Action · {action}"
        )

    def action_dialog(self) -> Locator:
        return self.page.locator("[role=dialog], [role=alertdialog]").last

    async def confirm_enabled(self, label: str) -> bool:
        """Whether the open dialog's confirm button (e.g. 'Disable User') can be clicked."""
        button = self.action_dialog().get_by_role("button", name=label, exact=True)
        await button.wait_for(state="visible", timeout=10_000)
        return await button.is_enabled()

    async def fill_reason(self, text: str) -> None:
        await self.fill_in(self.action_dialog().locator(L.REASON_INPUT).first, text, "Reason")

    async def confirm(self, label: str) -> None:
        """Click the dialog's confirm button and wait for the dialog to close."""
        dialog = self.action_dialog()
        await self.click_on(dialog.get_by_role("button", name=label, exact=True), label)
        with contextlib.suppress(PlaywrightTimeoutError):
            await dialog.wait_for(state="hidden", timeout=15_000)

    async def reset_member_password(self, email: str) -> str:
        """Reset *email*'s password (confirm), read the one-time password, close. Never logged."""
        await self.choose_action(email, L.ACTION_RESET)
        dialog = self.action_dialog()
        await self.click_on(
            dialog.get_by_role("button", name=L.RESET_CONFIRM, exact=True), "Confirm reset"
        )
        await dialog.get_by_text(L.TEMP_PASSWORD_HINT, exact=False).wait_for(timeout=15_000)
        text = " ".join((await dialog.inner_text()).split())
        m = re.search(r"shown again\.?\s+(\S+)\s+Copy", text)
        await self.click_on(
            dialog.get_by_role("button", name=L.TEMP_PASSWORD_DONE, exact=True), "Done"
        )
        return m.group(1) if m else ""

    async def unlock_member(self, email: str) -> str:
        """Unlock *email* (no confirm step); return the toast text ("" if none showed)."""
        await self.choose_action(email, L.ACTION_UNLOCK)
        toast = self.page.locator(L.TOAST).filter(has_text=L.UNLOCK_TOAST).first
        with contextlib.suppress(PlaywrightTimeoutError):
            await toast.wait_for(state="visible", timeout=10_000)
            return " ".join((await toast.inner_text()).split())
        return ""

    async def view_details(self, email: str) -> str:
        """Open *email*'s detail panel; return its text and close it."""
        await self.choose_action(email, L.ACTION_VIEW)
        panel = self.page.get_by_text(L.DETAILS_HEADING, exact=False).first
        await panel.wait_for(state="visible", timeout=15_000)
        text = " ".join((await self.action_dialog().inner_text()).split())
        await self.page.keyboard.press("Escape")
        return text

    # ── Actions from the Member details drawer (BUG-UI-038) ──────────────────
    def details_drawer(self) -> Locator:
        return self.page.locator("[role=dialog]").filter(has_text=L.DETAILS_HEADING).first

    async def open_details(self, email: str) -> str:
        """⋮ → View details; leave the drawer OPEN and return its text."""
        await self.choose_action(email, L.ACTION_VIEW)
        drawer = self.details_drawer()
        await drawer.wait_for(state="visible", timeout=15_000)
        return " ".join((await drawer.inner_text()).split())

    async def drawer_action(self, action: str) -> None:
        """Pick *action* from the drawer's own ⋮ menu (Reset Password / Unlock / Disable)."""
        await self.click_on(
            self.details_drawer().get_by_role("button", name=L.ROW_ACTIONS), "Drawer · ⋮"
        )
        await self.click_on(
            self.page.get_by_role("menuitem", name=action, exact=True), f"Drawer · {action}"
        )

    def confirm_button(self, label: str) -> Locator:
        """The confirm button of the dialog that carries it (e.g. 'Reset Password')."""
        return (
            self.page.locator("[role=dialog], [role=alertdialog]")
            .filter(has=self.page.get_by_role("button", name=label, exact=True))
            .last.get_by_role("button", name=label, exact=True)
        )

    async def is_topmost(self, target: Locator) -> bool:
        """True when a user's click at *target*'s centre would land on it (nothing covers it)."""
        await target.wait_for(state="visible", timeout=10_000)
        return await target.evaluate(
            """el => { const b = el.getBoundingClientRect();
                       const hit = document.elementFromPoint(b.left + b.width / 2,
                                                             b.top + b.height / 2);
                       return !!hit && (hit === el || el.contains(hit)); }"""
        )

    async def click_like_a_user(self, target: Locator, label: str) -> None:
        """ONE real mouse click at *target*'s centre — no actionability wait, no retry.

        Playwright's own click waits until nothing covers the element, which would hide
        exactly the defect under test: a click that lands on an overlay instead.
        """
        box = await target.bounding_box()
        assert box, f"{label}: not on screen"
        logger.log("STEP", "Mouse click (single) [{}]", label)
        await self.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)

    async def read_temp_password(self, timeout: int = 10_000) -> str:
        """If the one-time password dialog is up, read it and close it ("" when it never showed)."""
        dialog = self.page.locator("[role=dialog], [role=alertdialog]").filter(
            has_text=L.TEMP_PASSWORD_HINT
        )
        try:
            await dialog.first.wait_for(state="visible", timeout=timeout)
        except PlaywrightTimeoutError:
            return ""
        text = " ".join((await dialog.first.inner_text()).split())
        m = re.search(r"shown again\.?\s+(\S+)\s+Copy", text)
        await self.click_on(
            dialog.first.get_by_role("button", name=L.TEMP_PASSWORD_DONE, exact=True), "Done"
        )
        return m.group(1) if m else ""

    # ── Add member: what happens on Send ─────────────────────────────────────
    async def invite_dialog_text(self) -> str:
        return " ".join((await self.dialog().inner_text()).split())

    async def email_validation_message(self) -> str:
        """The browser's validation message on the Email field ("" when it is valid)."""
        return await self.dialog().locator(L.EMAIL_INPUT).evaluate("e => e.validationMessage")

    async def send_invite_status(self, timeout: int = 8_000) -> int | None:
        """Click Send Invite; return the invite POST's HTTP status, None if none was sent."""
        status, _ = await self.send_invite_response(timeout)
        return status

    async def send_invite_response(self, timeout: int = 8_000) -> tuple[int | None, dict]:
        """Click Send Invite; return the invite POST's (status, JSON body) — (None, {}) if none.

        A 429 raises with the BE's body: staging rate-limits invites (``invite_rate_limited``),
        which the run reports as BLOCKED — the dialog never got to answer the case.
        """
        try:
            async with self.page.expect_response(
                lambda r: L.INVITE_ENDPOINT in r.url and r.request.method == "POST",
                timeout=timeout,
            ) as info:
                await self.send_invite()
            response = await info.value
        except PlaywrightTimeoutError:
            return None, {}
        if response.status == 429:
            raise AssertionError(f"invite answered 429: {(await response.text())[:200]}")
        body: dict = {}
        with contextlib.suppress(Exception):
            body = await response.json()
        return response.status, body if isinstance(body, dict) else {}

    async def invite_member(self, email: str, first: str, last: str) -> tuple[int | None, dict]:
        """Add member → fill → Send Invite (default role); wait for the dialog to close.

        Returns the invite POST's (status, JSON body) — the body carries the new user's id.
        """
        await self.open_invite()
        await self.fill_invite(email, first, last)
        status, body = await self.send_invite_response()
        if status is not None and 200 <= status < 300:
            await self.dialog().wait_for(state="hidden", timeout=15_000)
        return status, body

    async def cancel_invitation(self, email: str, timeout: int = 15_000) -> None:
        """⋮ → Cancel invitation (+ its confirm, when one is shown); wait for the row to go."""
        await self.choose_action(email, L.ACTION_CANCEL_INVITE)
        confirm = (
            self.page.locator("[role=dialog], [role=alertdialog]")
            .get_by_role("button", name=re.compile(r"^(Cancel invitation|Confirm|Yes)", re.I))
            .last
        )
        with contextlib.suppress(PlaywrightTimeoutError):
            await confirm.wait_for(state="visible", timeout=3_000)
            await self.click_on(confirm, "Confirm · Cancel invitation")
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.member_row(email).wait_for(state="detached", timeout=timeout)

    async def first_invite_row(self) -> str:
        """Email of the first row on screen whose status is PENDING / INVITE EXPIRED ("" if none)."""
        statuses = await self.column_values(L.COLUMN_STATUS)
        emails = await self.column_values(L.COLUMN_EMAIL)
        for status, email in zip(statuses, emails, strict=False):
            if " ".join(status.split()) in L.INVITE_STATUSES and "@" in email:
                return email.strip()
        return ""

    async def invite_feedback(self, base_text: str) -> str:
        """Any error the UI shows after Send: new text in the dialog or a toast ("" = none)."""
        await self.page.wait_for_timeout(1500)  # let an error message render
        parts = []
        if await self.dialog().is_visible():
            # The message is inserted mid-dialog (under Email: "This email can't be invited.",
            # 2026-11-02) — keep only the words that were not there before.
            before, now = base_text.split(), (await self.invite_dialog_text()).split()
            matcher = difflib.SequenceMatcher(a=before, b=now, autojunk=False)
            added = [
                " ".join(now[j1:j2])
                for op, _, _, j1, j2 in matcher.get_opcodes()
                if op in ("insert", "replace")
            ]
            parts += added
        parts += [" ".join(t.split()) for t in await self.page.locator(L.TOAST).all_inner_texts()]
        return " | ".join(p for p in parts if p)

    async def close_invite(self) -> None:
        dialog = self.dialog()
        if await dialog.is_visible():
            await self.click_on(dialog.get_by_role("button", name="Cancel", exact=True), "Cancel")
            await dialog.wait_for(state="hidden", timeout=10_000)

    async def select_invite_role(self, role: str) -> None:
        """Pick *role* in the invite dialog's Role combobox (opened from the keyboard)."""
        combo = self.dialog().get_by_role("combobox").first
        await combo.focus()
        await self.page.keyboard.press("Enter")
        option = self.page.get_by_role("option", name=role, exact=True).first
        await option.wait_for(state="visible", timeout=10_000)
        logger.log("STEP", "Select  [Invite · Role] = {}", role)
        await option.click()

    # ── Access, sorting, paging ──────────────────────────────────────────────
    def admin_required_notice(self) -> Locator:
        return self.page.get_by_text(L.ADMIN_REQUIRED, exact=False).first

    async def wait_admin_required(self, timeout: int = 30_000) -> bool:
        """True once the non-admin notice shows (the page renders it after its own fetch)."""
        try:
            await self.admin_required_notice().wait_for(state="visible", timeout=timeout)
        except PlaywrightTimeoutError:
            return False
        return True

    def member_actions_buttons(self) -> Locator:
        return self._main().get_by_role("button", name=L.ROW_ACTIONS)

    async def sort_by(self, key: str) -> str:
        """Click a sortable header (data-column-key *key*); return its aria-sort after."""
        header = self._main().locator(L.SORT_HEADER.format(key=key)).first
        before = self.page.url
        await self.click_on(header, f"Sort · {key}")
        await self._settle(before)
        return await header.get_attribute("aria-sort") or ""

    async def pager_range(self, timeout: int = 10_000) -> tuple[int, int, int] | None:
        """("Showing a - b of n") → (a, b, n); None when the pager never shows.

        Polled: the pager renders a moment after the rows.
        """
        deadline = time.perf_counter() + timeout / 1000
        while True:
            m = re.search(L.PAGER_RANGE_RE, await self._main_text())
            if m:
                return int(m.group(1)), int(m.group(2)), int(m.group(3))
            if time.perf_counter() >= deadline:
                return None
            await self.page.wait_for_timeout(200)

    async def _wait_range_change(self, before, timeout: int = 10_000):
        deadline = time.perf_counter() + timeout / 1000
        value = await self.pager_range()
        while value == before and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(200)
            value = await self.pager_range()
        return value

    async def open_page(self, number: int):
        """Click page *number* in the pager; return the new range."""
        before = await self.pager_range()
        item = self._main().locator(L.PAGER_PAGE).filter(has_text=re.compile(rf"^\s*{number}\s*$"))
        await self.click_on(item.first, f"Page {number}")
        return await self._wait_range_change(before)

    async def go_to_page(self, number: int):
        """Type *number* into "Go to page" + Enter; return the new range."""
        before = await self.pager_range()
        box = self._main().locator(L.GO_TO_PAGE_INPUT).first
        await self.fill_in(box, str(number), "Go to page")
        await box.press("Enter")
        return await self._wait_range_change(before)

    async def filter_badge(self) -> int:
        """The number on the Filter button ("2 Filter" → 2; 0 when no filter is set)."""
        text = (
            await self._main()
            .get_by_role("button", name=re.compile(L.FILTER_BUTTON))
            .first.inner_text()
        )
        m = re.match(r"\s*(\d+)", text)
        return int(m.group(1)) if m else 0

    async def reload(self) -> dict:
        """Reload and wait for the list GET to land (not just any row — see list_load)."""
        return await self.list_load(self.page.reload())

    async def list_load(self, action, timeout: int = 45_000) -> dict:
        """Run *action* (a navigation / reload) and capture the list GET it triggers.

        Returns ``{"status", "total", "rows", "error"}`` — what the API answered, so a test
        can tell a list the UI cut short from a request that failed outright. Then waits
        for the table (or its error / empty state) to render. Right after a reload the
        filtered view can flash its empty state before the data arrives, so waiting for
        the response first is what makes the read that follows reliable.
        """
        async with self.page.expect_response(
            lambda r: L.LIST_ENDPOINT in r.url and r.request.method == "GET", timeout=timeout
        ) as info:
            await action
        resp = await info.value
        try:
            body = await resp.json()
        except Exception:  # noqa: BLE001 — a non-JSON error page is reported as text
            body = {}
        rows = body.get("data") if isinstance(body, dict) else None
        result = {
            "status": resp.status,
            "total": body.get("total") if isinstance(body, dict) else None,
            "rows": len(rows) if isinstance(rows, list) else None,
            "error": "" if resp.ok else (await resp.text())[:200],
        }
        if resp.ok:
            await self.wait_table()
        return result

    def load_error(self) -> Locator:
        """The "Couldn't load team members" error panel."""
        return self._main().get_by_text(L.LOAD_ERROR, exact=False).first

    # ── Drawer stats vs the API that fed them ────────────────────────────────
    async def open_details_with_api(self, email: str, timeout: int = 15_000) -> dict:
        """Open *email*'s drawer and capture the deals / commissions it fetched.

        Returns ``{"text", "deals", "commissions"}`` — the drawer text and the two JSON
        bodies the FE received, so a test can compare what is shown with what was sent.
        """
        captured: dict[str, dict] = {}

        async def on_response(resp) -> None:
            if resp.request.method != "GET" or "/directory/users/" not in resp.url:
                return
            for key, marker in (
                ("deals", L.MEMBER_DEALS_ENDPOINT),
                ("commissions", L.MEMBER_COMMISSIONS_ENDPOINT),
            ):
                if marker in resp.url:
                    with contextlib.suppress(Exception):
                        captured[key] = await resp.json()

        self.page.on("response", on_response)
        try:
            text = await self.open_details(email)
            deadline = time.perf_counter() + timeout / 1000
            while len(captured) < 2 and time.perf_counter() < deadline:
                await self.page.wait_for_timeout(200)
            await self.page.wait_for_timeout(500)  # the stats render right after the fetch
            text = " ".join((await self.details_drawer().inner_text()).split())
        finally:
            self.page.remove_listener("response", on_response)
        return {"text": text, **captured}

    @staticmethod
    def drawer_stats(text: str) -> dict | None:
        """Parse the drawer's Deals block → {deals, won, closed, commission}."""
        m = re.search(L.DRAWER_STATS_RE, text)
        if not m:
            return None
        return {
            "deals": int(m.group(1)),
            "won": int(m.group(2)),
            "closed": int(m.group(3)),
            "commission": m.group(4).replace(",", ""),
        }
