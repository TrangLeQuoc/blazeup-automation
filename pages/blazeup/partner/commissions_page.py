"""Partner Portal Commissions page object (/commissions).

Content reads for the commissions page. Navigation + shell readiness come from
``PartnerShellPage`` (open("commissions") + wait_ready("commissions")); this object
reads the page-specific widgets (summary cards, ledger tabs).
"""

import asyncio
import contextlib
import re
import time

from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.partner.commissions_locators import CommissionsLocators
from pages.base_page import BasePage


class CommissionsPage(BasePage):
    """Reads the Commissions summary cards, ledger tabs, and table state."""

    SUMMARY_CARDS = CommissionsLocators.SUMMARY_CARDS
    TABS = CommissionsLocators.TABS

    async def wait_list_settled(self, timeout: int = 15_000) -> None:
        """Wait until the commissions data has settled (fetch done, spinner gone)."""
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=timeout)
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.locator(CommissionsLocators.LIST_SPINNER).first.wait_for(
                state="hidden", timeout=5_000
            )

    def summary_card(self, label: str) -> Locator:
        """Locator for a summary stat card by its label (e.g. 'Earned YTD').

        exact=True so 'Pending' matches the card label, not the 'Pending (0)' tab.
        """
        return self.page.locator("main").get_by_text(label, exact=True).first

    async def summary_amount(self, label: str) -> str:
        """Return the $ amount shown for a summary card label (e.g. '$0.00 USD'), or ''.

        Since 2026-10-22 the cards render the amount BEFORE the label in <main>
        ("$0.00 USD Earned YTD"), so take the $value right before the label.
        """
        text = " ".join((await self.page.locator("main").inner_text()).split())
        m = re.search(r"(\$[\d,]+(?:\.\d+)?(?:\s+[A-Z]{3})?)\s+" + re.escape(label), text)
        return m.group(1) if m else ""

    async def open_with_api(self, timeout: int = 45_000) -> dict[str, dict]:
        """Open /commissions; return the bodies of its summary + stats GETs.

        ``{"summary": {...}, "stats": {...}}`` — the data the cards and tabs render from.
        """
        bodies: dict[str, dict] = {}
        wanted = {
            "summary": CommissionsLocators.SUMMARY_ENDPOINT,
            "stats": CommissionsLocators.STATS_ENDPOINT,
        }

        async def on_response(resp) -> None:
            path = resp.url.split("?")[0]
            for key, endpoint in wanted.items():
                if path.endswith(endpoint) and resp.request.method == "GET":
                    with contextlib.suppress(Exception):
                        bodies[key] = await resp.json()

        def listener(resp) -> None:
            asyncio.ensure_future(on_response(resp))

        self.page.on("response", listener)
        try:
            await self.goto("/commissions")
            await (
                self.page.locator("main")
                .get_by_text(CommissionsLocators.READY_MARKER, exact=True)
                .first.wait_for(state="visible", timeout=timeout)
            )
            await self.wait_list_settled()
            deadline = time.perf_counter() + 10
            while len(bodies) < len(wanted) and time.perf_counter() < deadline:
                await self.page.wait_for_timeout(200)
        finally:
            self.page.remove_listener("response", listener)
        return bodies

    async def summary_number(self, label: str) -> float | None:
        """The card's amount as a number ('$34.00 USD' → 34.0), or None."""
        amount = await self.summary_amount(label)
        m = re.search(r"([\d,]+(?:\.\d+)?)", amount)
        return float(m.group(1).replace(",", "")) if m else None

    async def tab_count(self, name: str) -> int | None:
        m = re.search(r"\((\d+)\)", await self.tab(name).inner_text())
        return int(m.group(1)) if m else None

    async def open_tab(self, name: str) -> None:
        await self.click_on(self.tab(name), f"Tab: {name}")
        await self.wait_list_settled()
        await self.page.wait_for_timeout(500)

    async def row_statuses(self) -> list[str]:
        """STATUS cell of every commission row on the page (the empty-state row excluded)."""
        main = self.page.locator("main")
        headers = [" ".join(t.split()) for t in await main.locator("thead th").all_inner_texts()]
        if CommissionsLocators.STATUS_COLUMN not in headers:
            return []
        col = headers.index(CommissionsLocators.STATUS_COLUMN)
        out = []
        rows = main.locator("tbody tr")
        for i in range(await rows.count()):
            cells = rows.nth(i).locator("td")
            if await cells.count() > col:
                out.append(" ".join((await cells.nth(col).inner_text()).split()))
        return out

    async def group_by(self, option: str) -> None:
        """Pick a Group By option ('None' / 'Status' / 'Type')."""
        await self.click_on(
            self.page.locator("main").get_by_role("button", name=re.compile(r"^Group By")).first,
            "Group By",
        )
        await self.click_on(
            self.page.locator(CommissionsLocators.MENU_OPTION)
            .filter(has_text=re.compile(rf"^\s*{re.escape(option)}\s*$"))
            .first,
            f"Group By · {option}",
        )
        await self.page.keyboard.press("Escape")
        await self.wait_list_settled()
        await self.page.wait_for_timeout(500)

    def url_param(self, name: str) -> str | None:
        m = re.search(rf"[?&]{name}=([^&]+)", self.page.url)
        return m.group(1) if m else None

    async def column_values(self, header: str) -> list[str]:
        """One column's text on every commission row (the empty-state row excluded)."""
        main = self.page.locator("main")
        headers = [" ".join(t.split()) for t in await main.locator("thead th").all_inner_texts()]
        col = headers.index(header)
        out = []
        rows = main.locator("tbody tr")
        for i in range(await rows.count()):
            cells = rows.nth(i).locator("td")
            if await cells.count() > col:
                out.append(" ".join((await cells.nth(col).inner_text()).split()))
        return out

    async def row_cell(self, header: str, row: int = 0) -> str:
        main = self.page.locator("main")
        headers = [" ".join(t.split()) for t in await main.locator("thead th").all_inner_texts()]
        cells = main.locator("tbody tr").nth(row).locator("td")
        return " ".join((await cells.nth(headers.index(header)).inner_text()).split())

    async def row_cells(self, row: int = 0) -> dict[str, str]:
        """``{header: cell text}`` of one ledger row (whitespace collapsed)."""
        main = self.page.locator("main")
        headers = [" ".join(t.split()) for t in await main.locator("thead th").all_inner_texts()]
        cells = [
            " ".join(t.split())
            for t in await main.locator("tbody tr").nth(row).locator("td").all_inner_texts()
        ]
        return dict(zip(headers, cells, strict=False))

    async def wait_tab_rows(
        self, status: str | None, expected: int, page_size: int = 20, timeout: int = 10_000
    ) -> bool:
        """Poll until the ledger shows this tab's list: ``min(expected, page_size)`` rows,
        every STATUS starting with *status* (None = any, the All tab). False on timeout —
        the caller's own checks then report what is on screen."""
        want_rows = min(expected, page_size)
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if await self.data_row_count() == want_rows:
                statuses = await self.row_statuses() if want_rows else []
                if status is None or all(s.upper().startswith(status.upper()) for s in statuses):
                    return True
            await self.page.wait_for_timeout(250)
        return False

    async def wait_first_row_status(self, status: str, timeout: int = 15_000) -> bool:
        """Poll until the first ledger row's STATUS reads *status* (a tab switch re-fetches)."""
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            statuses = await self.row_statuses()
            if statuses and statuses[0].upper() == status.upper():
                return True
            await self.page.wait_for_timeout(300)
        return False

    async def all_codes(self, max_pages: int = 25) -> list[str]:
        """COMMISSION codes of every row in the current tab, paging with "Go to page"."""
        codes = await self.column_values("COMMISSION")
        total = await self.pager_total() or 0
        go_to = self.page.locator("main input[type=number]").first
        for n in range(2, min(max_pages, -(-total // 20)) + 1):  # 20 rows a page by default
            await self.fill_in(go_to, str(n), "Go to page")
            await go_to.press("Enter")
            await self.wait_list_settled()
            await self.page.wait_for_timeout(500)
            codes += await self.column_values("COMMISSION")
        return codes

    async def row_has_actions(self, row: int = 0) -> bool:
        """True when ledger row *row* carries a ⋮ "Commission actions" button."""
        btn = (
            self.page.locator("main tbody tr")
            .nth(row)
            .get_by_role("button", name=CommissionsLocators.ROW_ACTIONS)
        )
        return await btn.count() > 0

    async def data_row_count(self) -> int:
        """Ledger rows on this page (rows carrying a C#… code; the empty-state row excluded)."""
        return await self.page.locator("main tbody tr").filter(has_text=re.compile(r"C#")).count()

    # -- Dispute (opened and cancelled only — a submit would change a real commission) --

    async def row_action_button_count(self) -> int:
        """Rows that carry a ⋮ menu. A Disputed row has none (empty ACTIONS cell, 2026-11-04)."""
        return (
            await self.page.locator("main")
            .get_by_role("button", name=CommissionsLocators.ROW_ACTIONS)
            .count()
        )

    async def row_action_items(self, row: int = 0) -> list[str]:
        """Open a row's ⋮ menu and return its items (menu left open)."""
        await self.click_on(
            self.page.locator("main")
            .get_by_role("button", name=CommissionsLocators.ROW_ACTIONS)
            .nth(row),
            CommissionsLocators.ROW_ACTIONS,
        )
        items = self.page.get_by_role("menuitem").or_(self.page.get_by_role("option"))
        await items.first.wait_for(state="visible", timeout=10_000)
        return [" ".join(t.split()) for t in await items.all_inner_texts()]

    def dispute_dialog(self) -> Locator:
        return (
            self.page.get_by_role("dialog").filter(has_text=CommissionsLocators.DISPUTE_TITLE).last
        )

    async def open_dispute(self) -> None:
        """Click Dispute in the open ⋮ menu and wait for its dialog."""
        item = self.page.get_by_role("menuitem", name=CommissionsLocators.ACTION_DISPUTE).or_(
            self.page.get_by_role("option", name=CommissionsLocators.ACTION_DISPUTE)
        )
        await self.click_on(item.first, CommissionsLocators.ACTION_DISPUTE)
        await self.dispute_dialog().wait_for(state="visible", timeout=10_000)

    async def dispute_text(self) -> str:
        return " ".join((await self.dispute_dialog().inner_text()).split())

    async def dispute_amount(self) -> str:
        m = re.search(CommissionsLocators.DISPUTE_AMOUNT_RE, await self.dispute_text())
        return m.group(1) if m else ""

    def _dispute_reason(self) -> Locator:
        return self.dispute_dialog().locator("textarea").first

    async def fill_dispute_reason(self, text: str) -> None:
        await self.fill_in(self._dispute_reason(), text, "Dispute reason")

    async def dispute_reason_value(self) -> str:
        return await self._dispute_reason().input_value()

    async def dispute_counter(self) -> int | None:
        m = re.search(CommissionsLocators.DISPUTE_COUNTER_RE, await self.dispute_text())
        return int(m.group(1)) if m else None

    async def dispute_submit_enabled(self) -> bool:
        button = self.dispute_dialog().get_by_role(
            "button", name=CommissionsLocators.DISPUTE_SUBMIT
        )
        return await button.is_enabled()

    # -- one commission by its code (C#<last 5 hex of the id, upper case>, probed 2026-11-05) --

    @staticmethod
    def commission_code(commission_id: str) -> str:
        return f"C#{commission_id[-5:].upper()}"

    def row_of(self, commission_id: str) -> Locator:
        code = self.commission_code(commission_id)
        return self.page.locator("main tbody tr").filter(has_text=code).first

    async def reveal_row(self, commission_id: str, max_pages: int = 25) -> bool:
        """Page through the ledger until THIS commission's row shows; False when it never does.

        The ledger is not newest-first (2026-11-06: a fresh commission of a partner with 36 rows
        sat on page 2 of 20/page), so a test cannot assume its row is on page 1.
        """
        if await self.row_of(commission_id).count():
            return True
        total = await self.pager_total() or 0
        pages = min(max_pages, -(-total // 20))  # 20 rows a page (the footer's default)
        go_to = self.page.locator("main input[type=number]").first  # the "Go to page" box
        for n in range(2, pages + 1):
            await self.fill_in(go_to, str(n), "Go to page")
            await go_to.press("Enter")
            await self.wait_list_settled()
            await self.page.wait_for_timeout(500)
            if await self.row_of(commission_id).count():
                return True
        return False

    async def row_of_cell(self, commission_id: str, header: str) -> str:
        main = self.page.locator("main")
        headers = [" ".join(t.split()) for t in await main.locator("thead th").all_inner_texts()]
        cell = self.row_of(commission_id).locator("td").nth(headers.index(header))
        return " ".join((await cell.inner_text()).split())

    async def row_of_has_actions(self, commission_id: str) -> bool:
        btn = self.row_of(commission_id).get_by_role("button", name=CommissionsLocators.ROW_ACTIONS)
        return await btn.count() > 0

    async def row_of_action_items(self, commission_id: str) -> list[str]:
        """Open THIS commission's ⋮ menu and return its items (menu left open)."""
        await self.click_on(
            self.row_of(commission_id).get_by_role("button", name=CommissionsLocators.ROW_ACTIONS),
            f"{CommissionsLocators.ROW_ACTIONS} ({self.commission_code(commission_id)})",
        )
        items = self.page.get_by_role("menuitem").or_(self.page.get_by_role("option"))
        await items.first.wait_for(state="visible", timeout=10_000)
        return [" ".join(t.split()) for t in await items.all_inner_texts()]

    async def submit_dispute(self) -> None:
        """Click Submit Dispute and wait for the dialog to close (a real write)."""
        await self.click_on(
            self.dispute_dialog().get_by_role("button", name=CommissionsLocators.DISPUTE_SUBMIT),
            CommissionsLocators.DISPUTE_SUBMIT,
        )
        await self.dispute_dialog().wait_for(state="hidden", timeout=15_000)

    async def cancel_dispute(self) -> None:
        await self.click_on(
            self.dispute_dialog().get_by_role("button", name=CommissionsLocators.DISPUTE_CANCEL),
            CommissionsLocators.DISPUTE_CANCEL,
        )
        await self.dispute_dialog().wait_for(state="hidden", timeout=10_000)

    async def dispute_open(self) -> bool:
        return await self.dispute_dialog().is_visible()

    def watch_writes(self) -> list[str]:
        """Record every write request (POST/PUT/PATCH/DELETE) from now on — token refresh
        aside. Returns the live list."""
        writes: list[str] = []

        def on_request(req) -> None:
            if req.method in ("POST", "PUT", "PATCH", "DELETE") and "auth/refresh" not in req.url:
                writes.append(f"{req.method} {req.url.split('?')[0].split('.ai', 1)[-1]}")

        self.page.on("request", on_request)
        return writes

    async def pager_total(self) -> int | None:
        text = " ".join((await self.page.locator("main").inner_text()).split())
        m = re.search(CommissionsLocators.PAGINATION_RE, text)
        return int(m.group(1)) if m else None

    def tab(self, name: str) -> Locator:
        """Locator for a ledger status tab, e.g. 'Paid' (label 'Paid (0)').

        Anchored on the name + optional '(count)' so 'Paid' never matches 'Paid YTD'.
        Accepts role=tab (current) or button (pre-2026-10-22).
        """
        rx = re.compile(rf"^\s*{re.escape(name)}\s*(\(\d+\))?\s*$")
        main = self.page.locator("main")
        return main.get_by_role("tab", name=rx).or_(main.get_by_role("button", name=rx)).first
