"""SA Territory page object (stgsa /partners/territory) — list + "Assign Territory" dialog."""

import contextlib
import json
import re
import time

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.admin.territory_locators import TerritoryLocators as L
from pages.base_page import BasePage


class TerritoryPage(BasePage):
    """Reads the territory list and drives the Assign Territory dialog."""

    def _main(self) -> Locator:
        return self.page.locator("main")

    async def open(self, timeout: int = 60_000) -> None:
        await self.goto(L.ROUTE)
        await (
            self._main()
            .get_by_text(L.READY_MARKER, exact=True)
            .first.wait_for(state="visible", timeout=timeout)
        )
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=15_000)

    async def card_value(self, name: str) -> int | None:
        """The number shown on a summary card ("Total Territories 1" → 1)."""
        text = " ".join((await self._main().inner_text()).split())
        m = re.search(rf"{re.escape(name)}\s+(\d+)", text)
        return int(m.group(1)) if m else None

    async def column_headers(self) -> list[str]:
        return [
            " ".join(t.split()) for t in await self._main().locator("thead th").all_inner_texts()
        ]

    # ── Assign Territory dialog ──────────────────────────────────────────────
    def dialog(self) -> Locator:
        return self.page.locator("[role=dialog]").filter(has_text=L.DIALOG_TITLE).last

    async def open_new(self) -> None:
        await self.click_on(
            self._main().get_by_role("button", name=L.NEW_BUTTON).first, L.NEW_BUTTON
        )
        await self.dialog().wait_for(state="visible", timeout=15_000)

    async def dialog_text(self) -> str:
        return " ".join((await self.dialog().inner_text()).split())

    async def _open_popover(self, trigger: Locator, label: str, ready: Locator) -> None:
        """Click *trigger* until *ready* shows (at most twice).

        Radix popovers close on an outside click: right after another picker, the first
        click on the next trigger often only dismisses the previous popover.
        """
        # A popover still unmounting would both swallow the click and satisfy *ready*.
        deadline = time.perf_counter() + 5
        while await self.page.locator(L.POPOVER).count() and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(200)
        await self.click_on(trigger, label)
        try:
            await ready.wait_for(state="visible", timeout=3_000)
        except PlaywrightTimeoutError:
            await self.click_on(trigger, f"{label} (again)")
            await ready.wait_for(state="visible", timeout=10_000)

    async def pick_partner(self, name: str) -> None:
        search = self.page.locator(L.PARTNER_SEARCH)
        await self._open_popover(
            self.dialog().get_by_text(L.PARTNER_TRIGGER, exact=True), "Partner", search
        )
        await self.fill_in(search, name, "Partner · search")
        option = self.page.get_by_role("option", name=name, exact=True).first
        await option.wait_for(state="visible", timeout=15_000)
        await self.click_on(option, f"Partner · {name}")

    async def fill_label(self, text: str) -> None:
        await self.fill_in(self.dialog().locator(L.LABEL_INPUT), text, "Label")

    async def pick_country(self, name: str) -> None:
        """Tick *name* in the countries checklist, then close the checklist."""
        # Several popovers can sit in the DOM (the partner picker lingers): take the checklist.
        checklist = (
            self.page.locator(L.POPOVER).filter(has_text=re.compile(L.COUNTRY_LIST_RE)).first
        )
        await self._open_popover(
            self.dialog().get_by_text(L.COUNTRIES_TRIGGER, exact=True), "Countries", checklist
        )
        await self.fill_in(checklist.locator(L.COUNTRY_SEARCH).first, name, "Countries · search")
        await self.click_on(checklist.get_by_text(name, exact=True).first, f"Countries · {name}")
        await self.page.keyboard.press("Escape")
        await checklist.wait_for(state="hidden", timeout=10_000)

    async def pick_exclusivity(self, option: str) -> None:
        """Pick *option* in the Exclusivity select, opened from the keyboard.

        A mouse click right after the countries checklist closes only focused the select
        (screenshot 2026-11-03), and Radix also renders a hidden native <select> whose
        <option>s match by name — so focus + Enter, then the visible option.
        """
        combo = self.dialog().get_by_role("combobox").filter(has_text=L.EXCLUSIVITY_DEFAULT)
        await combo.first.focus()
        await self.page.keyboard.press("Enter")
        choice = self.page.locator("[role=option]:visible").filter(
            has_text=re.compile(rf"^\s*{re.escape(option)}\s*$")
        )
        try:
            await choice.first.wait_for(state="visible", timeout=3_000)
        except PlaywrightTimeoutError:
            await self.page.keyboard.press("ArrowDown")
            await choice.first.wait_for(state="visible", timeout=10_000)
        logger.log("STEP", "Select  [Exclusivity] = {}", option)
        await choice.first.click()

    async def pick_date(
        self, which: int, *, shortcut: str | None = None, months_ahead: int = 0, day: str = "15th"
    ) -> None:
        """Open the next empty date picker (Start first, then End) and choose a day.

        *which* (0 = Start, 1 = End) only names the step: a picked date replaces its
        "Select date" trigger text, so the first one left is always the next to fill.
        ``shortcut`` clicks a quick button (Today / Tomorrow / Next Week); otherwise the
        calendar moves ``months_ahead`` months and the day whose name contains *day* is picked.
        """
        pop = (
            self.page.locator(L.POPOVER)
            .filter(has=self.page.get_by_role("button", name=L.NEXT_MONTH))
            .first
        )
        await self._open_popover(
            self.dialog().get_by_text(L.DATE_TRIGGER, exact=True).first,
            f"Date #{which + 1}",
            pop,
        )
        if shortcut:
            await self.click_on(pop.get_by_role("button", name=shortcut, exact=True), shortcut)
        else:
            for _ in range(months_ahead):
                await self.click_on(pop.get_by_role("button", name=L.NEXT_MONTH), L.NEXT_MONTH)
            await self.click_on(
                pop.get_by_role("button", name=re.compile(rf"\b{re.escape(day)}\b")).first,
                f"Day {day}",
            )
        with contextlib.suppress(PlaywrightTimeoutError):
            await pop.wait_for(state="hidden", timeout=3_000)
        if await pop.is_visible():
            await self.page.keyboard.press("Escape")

    async def fill_notes(self, text: str) -> None:
        await self.fill_in(self.dialog().locator(L.NOTES), text, "Notes")

    async def submit(self, timeout: int = 8_000) -> tuple[int | None, dict]:
        """Click the dialog's New Territory → (POST status, the JSON body SENT) — (None, {}) if none."""
        try:
            async with self.page.expect_response(
                lambda r: r.url.split("?")[0].endswith(L.ENDPOINT) and r.request.method == "POST",
                timeout=timeout,
            ) as info:
                await self.click_on(self.dialog().locator(L.SUBMIT), "New Territory (submit)")
            response = await info.value
        except PlaywrightTimeoutError:
            return None, {}
        sent: dict = {}
        with contextlib.suppress(Exception):
            sent = json.loads(response.request.post_data or "{}")
        return response.status, sent

    async def cancel(self) -> None:
        await self.click_on(
            self.dialog().get_by_role("button", name=L.CANCEL, exact=True), "Cancel"
        )
        await self.dialog().wait_for(state="hidden", timeout=10_000)

    async def wait_toast(self, text: str, timeout: int = 10_000) -> str:
        toast = self.page.locator(L.TOAST).filter(has_text=text).first
        with contextlib.suppress(PlaywrightTimeoutError):
            await toast.wait_for(state="visible", timeout=timeout)
            return " ".join((await toast.inner_text()).split())
        return ""

    # ── Filters ───────────────────────────────────────────────────────────────
    async def filter_by(self, name: str, option: str, timeout: int = 15_000) -> str:
        """Toolbar filter *name* (Partner / Country / Exclusivity) → *option*; the list URL.

        Each filter opens a popover of ``[role=option]`` rows; picking one re-queries the
        list with its parameter (probed 2026-11-04: Exclusivity → ``exclusivityType=``).
        Returns the GET that answered, for the caller to check the parameter sent.
        """
        await self.click_on(
            self._main().get_by_role("button", name=name, exact=True).first, f"Filter · {name}"
        )
        choice = (
            self.page.locator(L.POPOVER)
            .locator("[role=option]")
            .filter(has_text=re.compile(rf"^\s*{re.escape(option)}\s*$"))
            .first
        )
        await choice.wait_for(state="visible", timeout=timeout)
        url = ""
        with contextlib.suppress(PlaywrightTimeoutError):
            async with self.page.expect_response(
                lambda r: L.ENDPOINT in r.url and r.request.method == "GET", timeout=timeout
            ) as info:
                await self.click_on(choice, f"Filter · {name} = {option}")
            url = (await info.value).url
        await self.page.keyboard.press("Escape")
        await self.page.wait_for_timeout(500)  # the table repaints after the response
        return url

    async def table_rows(self) -> list[dict[str, str]]:
        """Every data row as ``{header: cell text}`` (the empty-state row is skipped)."""
        headers = await self.column_headers()
        out = []
        for raw in await self._main().locator("tbody tr").all():
            cells = [" ".join(t.split()) for t in await raw.locator("td").all_inner_texts()]
            if len(cells) >= len(headers) - 1:
                out.append(dict(zip(headers, cells, strict=False)))
        return out

    # ── Table ─────────────────────────────────────────────────────────────────
    def row(self, label: str) -> Locator:
        return self._main().locator("tbody tr").filter(has_text=label).first

    async def row_cells(self, label: str, timeout: int = 15_000) -> dict[str, str]:
        """``{header: cell text}`` for the row carrying *label* ({} when it never shows)."""
        row = self.row(label)
        with contextlib.suppress(PlaywrightTimeoutError):
            await row.wait_for(state="visible", timeout=timeout)
        if not await row.count():
            return {}
        cells = [" ".join(t.split()) for t in await row.locator("td").all_inner_texts()]
        return dict(zip(await self.column_headers(), cells, strict=False))

    async def remove(self, label: str, timeout: int = 15_000) -> int | None:
        """Row → Remove territory (+ its confirm, when one is shown) → the DELETE status."""
        logger.log("STEP", "Remove territory [{}]", label)
        try:
            async with self.page.expect_response(
                lambda r: L.ENDPOINT in r.url and r.request.method == "DELETE", timeout=timeout
            ) as info:
                await self.click_on(
                    self.row(label).get_by_role("button", name=L.REMOVE_BUTTON), L.REMOVE_BUTTON
                )
                confirm = (
                    self.page.locator("[role=dialog], [role=alertdialog]")
                    .get_by_role("button", name=re.compile(r"^(Remove|Delete|Confirm|Yes)", re.I))
                    .last
                )
                with contextlib.suppress(PlaywrightTimeoutError):
                    await confirm.wait_for(state="visible", timeout=3_000)
                    await self.click_on(confirm, "Confirm remove")
            status = (await info.value).status
        except PlaywrightTimeoutError:
            return None
        deadline = time.perf_counter() + timeout / 1000
        while await self.row(label).count() and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(300)
        return status
