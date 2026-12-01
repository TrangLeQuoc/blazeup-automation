"""Partner Portal Deals page object (/deals — "Deal Pipeline").

Content actions/reads for the pipeline page. Navigation + shell readiness come from
``PartnerShellPage`` (open("deals") + wait_ready("deals")); this object reads the
page-specific widgets (stage tabs + counts, controls), mirroring how the admin side
pairs ShellPage with DashboardPage.
"""

import asyncio
import contextlib
import re

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.partner.deals_locators import DealsLocators
from pages.base_page import BasePage


class DealsPage(BasePage):
    """Reads the Deal Pipeline stage tabs, counts, and primary controls."""

    STAGES = DealsLocators.STAGE_BUTTONS

    async def wait_list_settled(self, timeout: int = 15_000) -> None:
        """Wait until the deals-list data has settled (fetch done, loading spinner gone).

        The page title + stage tabs render from the dashboard fetch, but the deals
        table keeps a loading spinner until its OWN fetch returns. Waiting for network
        idle + the spinner to disappear gives a stable page (final counts, clean
        screenshot/video) before assertions — otherwise the page reads mid-load.
        """
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=timeout)
        # If the spinner is present, wait for it to clear; hidden/absent both pass.
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.locator(DealsLocators.LIST_SPINNER).first.wait_for(
                state="hidden", timeout=5_000
            )

    def register_button(self) -> Locator:
        """The 'Register a deal' CTA."""
        return self.page.locator(DealsLocators.REGISTER_BUTTON).first

    def summary(self) -> Locator:
        """The pipeline summary line ('N deals in your pipeline'), scoped to <main>."""
        return self.page.locator("main").get_by_text(DealsLocators.SUMMARY_TEXT).first

    def summary_card(self, label: str) -> Locator:
        """A pipeline KPI card by its label, e.g. 'Pending approval' (exact text node)."""
        return self.page.locator("main").get_by_text(label, exact=True).first

    # ── Deals table: list rows, columns, detail, filter, pagination ─────────────
    # Stage controls are BUTTONS now ("<Stage> <count>"), e.g. "Won 8" — not role=tab.

    def stage_button(self, stage: str) -> Locator:
        """A pipeline stage control, matched by its 'Stage (<count>)' label.

        The control has flipped between role=tab and role=button across redesigns
        (role=tab again since 2026-10-21), so either role is accepted.
        """
        name = re.compile(rf"^\s*{re.escape(stage)}\s*\(?\s*\d", re.I)
        main = self.page.locator("main")
        return main.get_by_role("tab", name=name).or_(main.get_by_role("button", name=name)).first

    async def stage_button_count(self, stage: str) -> int | None:
        """The deal count shown on a stage button (e.g. 'Won 8' → 8), or None."""
        text = await self.stage_button(stage).inner_text()
        m = re.search(r"(\d[\d,]*)", text)
        return int(m.group(1).replace(",", "")) if m else None

    async def click_stage(self, stage: str) -> None:
        """Switch the list to a stage, then wait for the table to settle."""
        await self.click_on(self.stage_button(stage), f"Stage: {stage}")
        await self.wait_list_settled()

    def table(self) -> Locator:
        return self.page.locator(DealsLocators.TABLE).first

    def rows(self) -> Locator:
        """All data rows currently rendered in the deals table body."""
        return self.page.locator(DealsLocators.ROWS)

    def data_rows(self) -> Locator:
        """Only real deal rows (carry a 'D#...' Deal ID), excluding the empty-state row.

        An empty stage still renders one ``<tr>`` holding the 'No deals found' message,
        so ``rows()`` would count 1; this filters to rows that actually show a deal.
        """
        return self.rows().filter(has_text=re.compile(r"D#"))

    async def row_count(self) -> int:
        return await self.rows().count()

    async def data_row_count(self) -> int:
        return await self.data_rows().count()

    async def wait_empty_state(self, timeout: int = 8_000) -> bool:
        """Poll until the 'No deals found' empty-state is visible (True) or times out."""
        end = asyncio.get_event_loop().time() + timeout / 1000
        while True:
            with contextlib.suppress(PlaywrightTimeoutError):
                if await self.empty_state().is_visible():
                    return True
            if asyncio.get_event_loop().time() >= end:
                return False
            await self.page.wait_for_timeout(250)

    async def wait_row_count(self, expected: int, timeout: int = 8_000) -> bool:
        """Poll until the rendered row count equals ``expected`` (True) or times out.

        Stage switching and pagination re-render the table CLIENT-SIDE with no network
        spinner, so ``wait_list_settled`` can return before the new rows paint. Polling
        the row count is the reliable settle signal. Counts DEAL rows only — the
        'No deals found' row would otherwise read as one deal.

        Not proof on its own that a stage switch applied: if the previous view already
        showed ``expected`` rows this returns at once. Use ``wait_stage_applied`` for that.
        """
        end = asyncio.get_event_loop().time() + timeout / 1000
        while True:
            if await self.data_row_count() == expected:
                return True
            if asyncio.get_event_loop().time() >= end:
                return False
            await self.page.wait_for_timeout(250)

    async def wait_stage_applied(self, stage: str, expected: int, timeout: int = 8_000) -> bool:
        """Poll until the table shows exactly ``expected`` deal rows, ALL of ``stage``.

        A count match alone can come from the PREVIOUS view (the switch re-renders
        client-side with no spinner), so the statuses are checked too: only the new
        stage's rows can satisfy both at once.

        A stage with more deals than one page holds (Approved reached 22 on 2026-11-26,
        20 per page) shows only its first page: then the pager must read "… of
        ``expected``" and the page must be full. Before this, every TC opening an Approved
        deal reported "no Approved deal" (BLOCKED) while 22 existed.
        """
        want = stage.lower()
        end = asyncio.get_event_loop().time() + timeout / 1000
        while True:
            rows = await self.data_row_count()
            rng = await self.pagination_range()
            if rng and expected and rng[2] == expected and rng[0] == 1:
                on_page = rng[1] - rng[0] + 1
            else:
                on_page = expected
            if rows == on_page:
                statuses = [(await self.row_status(i)).lower() for i in range(rows)]
                if all(want in st for st in statuses):
                    return True
            if asyncio.get_event_loop().time() >= end:
                return False
            await self.page.wait_for_timeout(250)

    async def wait_first_deal_changed(self, previous_id: str, timeout: int = 8_000) -> bool:
        """Poll until the first row's Deal ID differs from ``previous_id`` (after paging)."""
        end = asyncio.get_event_loop().time() + timeout / 1000
        while True:
            if (
                await self.data_row_count() > 0
                and (await self.row_cell(0, "DEAL ID")) != previous_id
            ):
                return True
            if asyncio.get_event_loop().time() >= end:
                return False
            await self.page.wait_for_timeout(250)

    async def column_headers(self, timeout: int = 8_000) -> list[str]:
        """Visible column-header labels, left→right (trailing empty actions dropped).

        Polls until the header row has rendered: read straight after the list settles it
        can still be empty (run_20261026_151133 read none while the screenshot taken a
        moment later showed every column). Whitespace is collapsed because a narrow
        column wraps its label ("ESTIMATED\\nANNUAL").
        """
        heads = self.page.locator(DealsLocators.HEADER_CELLS)
        end = asyncio.get_event_loop().time() + timeout / 1000
        while True:
            out: list[str] = []
            for i in range(await heads.count()):
                txt = " ".join((await heads.nth(i).inner_text()).split())
                if txt:
                    out.append(txt)
            if out or asyncio.get_event_loop().time() >= end:
                return out
            await self.page.wait_for_timeout(250)

    def _col_index(self, column: str) -> int:
        """0-based cell index for a known column name (from the live header order)."""
        return DealsLocators.COLUMNS.index(column)

    async def row_cell(self, row_index: int, column: str) -> str:
        """Text of one cell, addressed by row index + column name (e.g. 'STATUS')."""
        cells = self.rows().nth(row_index).get_by_role("cell")
        return (await cells.nth(self._col_index(column)).inner_text()).strip()

    async def row_status(self, row_index: int) -> str:
        return await self.row_cell(row_index, "STATUS")

    def row_for(self, company: str) -> Locator:
        """The row of the deal whose COMPANY is *company* (unique run-token names)."""
        return self.rows().filter(has_text=company).first

    def row_of_code(self, code: str) -> Locator:
        """The row of the deal whose Deal ID is *code* (e.g. 'D#76C05')."""
        return self.rows().filter(has_text=code).first

    async def reveal_deal(self, code: str, max_pages: int = 25) -> bool:
        """Page through the list until deal *code* shows; False when it never does."""
        if await self.row_of_code(code).count():
            return True
        total = await self.total_deals() or 0
        go_to = self.page.locator("main input[type=number]").first  # the "Go to page" box
        for n in range(2, min(max_pages, -(-total // 20)) + 1):  # 20 rows a page by default
            await self.fill_in(go_to, str(n), "Go to page")
            await go_to.press("Enter")
            await self.wait_list_settled()
            await self.page.wait_for_timeout(500)
            if await self.row_of_code(code).count():
                return True
        return False

    async def status_of_code(self, code: str) -> str:
        """STATUS cell of deal *code*'s row ('' when the row is not on screen)."""
        row = self.row_of_code(code)
        if not await row.count():
            return ""
        return (await row.get_by_role("cell").nth(self._col_index("STATUS")).inner_text()).strip()

    async def status_of(self, company: str, timeout: int = 20_000) -> str:
        """STATUS cell of *company*'s row ('' when the row never shows)."""
        return await self.cell_of(company, "STATUS", timeout=timeout)

    async def cell_of(self, company: str, column: str, timeout: int = 20_000) -> str:
        """One cell (e.g. 'DEAL TYPE') of *company*'s row ('' when the row never shows)."""
        row = self.row_for(company)
        with contextlib.suppress(PlaywrightTimeoutError):
            await row.wait_for(state="visible", timeout=timeout)
        if not await row.count():
            return ""
        cells = row.get_by_role("cell")
        return (await cells.nth(self._col_index(column)).inner_text()).strip()

    async def open_detail(self, row_index: int = 0, timeout: int = 10_000) -> None:
        """Click a deal row and wait for the Deal Detail drawer to open."""
        await self.click_on(self.rows().nth(row_index), f"Deal row #{row_index}")
        await self.detail_heading().wait_for(state="visible", timeout=timeout)

    def detail_heading(self) -> Locator:
        """The Deal Detail drawer's own heading (distinguishes it from the filter popover)."""
        return self.page.get_by_role("heading", name=DealsLocators.DETAIL_HEADING).first

    def detail_drawer(self) -> Locator:
        """The Deal Detail drawer dialog, scoped by its own 'Deal Detail' heading."""
        return self.page.get_by_role("dialog").filter(has=self.detail_heading())

    def detail_section(self, name: str) -> Locator:
        """A section heading inside the detail drawer, e.g. 'DEAL INFO' / 'COMPANY INFO'."""
        return self.page.get_by_text(name, exact=False).first

    def detail_tab(self, name: str) -> Locator:
        """A tab inside the Deal Detail drawer: Deal / Plan / Earnings / Activity Log."""
        drawer = self.detail_drawer()
        return (
            drawer.get_by_role("tab", name=name, exact=True)
            .or_(drawer.get_by_role("button", name=name, exact=True))
            .first
        )

    async def open_detail_tab(self, name: str) -> None:
        await self.click_on(self.detail_tab(name), f"Deal Detail tab: {name}")
        await self.page.wait_for_timeout(500)  # tab content swaps client-side, no spinner

    async def detail_text(self) -> str:
        """The drawer's visible text, whitespace-normalised per line."""
        raw = await self.detail_drawer().inner_text()
        return "\n".join(line.strip() for line in raw.splitlines() if line.strip())

    async def close_detail(self) -> None:
        """Close the drawer via its footer 'Close' button (Escape does not close it)."""
        btn = self.detail_drawer().get_by_role("button", name=DealsLocators.DETAIL_CLOSE)
        await self.click_on(btn.last, "Deal Detail: Close")
        await self.detail_heading().wait_for(state="hidden", timeout=8_000)

    async def open_row_action(self, row_index: int, action: str) -> None:
        """Open a row's 'Deal actions' (⋮) menu and pick an item, e.g. 'Request extension'."""
        row = self.rows().nth(row_index)
        await self.click_on(
            row.get_by_role("button", name=DealsLocators.ROW_ACTIONS_BUTTON),
            f"Deal actions (row #{row_index})",
        )
        await self.click_on(self.page.get_by_role("menuitem", name=action).first, action)
        await self.page.wait_for_timeout(1_000)

    async def filter_row_count(self, popover: Locator) -> int:
        """Filter rows in the builder — each row is a field + a value combobox."""
        return await popover.get_by_role("combobox").count() // 2

    def add_filter_button(self, popover: Locator) -> Locator:
        """The builder's '+ Add Filter' button."""
        return popover.get_by_role("button", name=DealsLocators.FILTER_ADD_BUTTON).first

    async def click_add_filter(self, popover: Locator) -> None:
        """Click the builder's '+ Add Filter' button (meant to append a filter row)."""
        await self.click_on(self.add_filter_button(popover), "+ Add Filter")
        await self.page.wait_for_timeout(1_000)  # the row is added client-side, no request

    async def filter_field_options(self, popover: Locator) -> list[str]:
        """Fields the builder can filter on — the options of the first row's field combobox.

        Probed 2026-11-03: the only field is "Deal Type", and the builder opens with one row
        already on it, so '+ Add Filter' is disabled (no free field left). Escape closes the
        listbox only; the popover stays open.
        """
        await self.click_on(popover.get_by_role("combobox").first, "Filter field")
        options = [t.strip() for t in await self.page.get_by_role("option").all_inner_texts()]
        await self.page.keyboard.press("Escape")
        await self.page.wait_for_timeout(300)
        return options

    def extension_request_form(self) -> Locator:
        """The protection-extension request dialog (titled with 'extension')."""
        return self.page.get_by_role("dialog").filter(
            has_text=re.compile(DealsLocators.EXTENSION_FORM_TEXT, re.I)
        )

    async def apply_filter_value(self, value: str) -> None:
        """Filter builder: pick *value* for the default field (Deal Type), then close it.

        The builder opens with one row (field combobox "Deal Type" + value combobox); the
        value combobox is the last one. Closing = clicking outside (Escape is swallowed).
        """
        popover = await self.open_filter()
        await self.click_on(popover.get_by_role("combobox").last, "Filter value")
        await self.click_on(self.page.get_by_role("option", name=value).first, f"Option: {value}")
        await self.page.mouse.click(5, 5)
        await popover.wait_for(state="hidden", timeout=5_000)
        await self.wait_list_settled()

    async def wait_total_changed(self, previous: int | None, timeout: int = 10_000) -> int | None:
        """Poll the 'of N' total until it differs from *previous*; return the last read.

        A filter re-fetches the list after ``wait_list_settled`` returns: on 2026-10-27 the
        total still read the unfiltered 166 for a few seconds before settling at 130, so a
        read straight after applying the filter looked like a filter that does nothing.
        Returns the unchanged value on timeout — the caller asserts on it.
        """
        end = asyncio.get_event_loop().time() + timeout / 1000
        while True:
            total = await self.total_deals()
            if total != previous or asyncio.get_event_loop().time() >= end:
                return total
            await self.page.wait_for_timeout(250)

    def filter_button(self) -> Locator:
        """The Filter control; its label reads 'N Filter' once filters are applied."""
        return self.page.locator("main").get_by_role("button", name=re.compile(r"Filter$"))

    def pagination_summary(self) -> Locator:
        """The footer 'Showing a - b of N' text."""
        return self.page.locator("main").get_by_text(re.compile(r"Showing \d")).first

    async def total_deals(self) -> int | None:
        """N from 'Showing a - b of N', or None when the footer is absent."""
        if not await self.pagination_summary().count():
            return None
        m = re.search(r"of\s+([\d,]+)", await self.pagination_summary().inner_text())
        return int(m.group(1).replace(",", "")) if m else None

    def empty_state(self) -> Locator:
        """The 'No deals found' empty-state, scoped to <main>."""
        return self.page.locator("main").get_by_text(DealsLocators.EMPTY_STATE_TEXT).first

    async def open_filter(self, timeout: int = 8_000) -> Locator:
        """Open the Filter popover (radix) and return its container."""
        await self.click_on(self.page.locator(DealsLocators.FILTER_BUTTON).first, "Filter")
        popover = self.page.locator("[data-radix-popper-content-wrapper]").first
        await popover.wait_for(state="visible", timeout=timeout)
        return popover

    # ── View switch: List / Grid / Board ────────────────────────────────────────

    def view_tab(self, name: str) -> Locator:
        return self.page.locator("main").get_by_role("tab", name=name, exact=True).first

    async def switch_view(self, name: str) -> None:
        """Click the 'List view' / 'Grid view' / 'Board view' tab and let the page settle."""
        await self.click_on(self.view_tab(name), name)
        want = DealsLocators.VIEW_TABS[name]
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_url(
                re.compile(rf"view={want}") if want else re.compile(r"^(?!.*view=(grid|board))"),
                timeout=8_000,
            )
        await self.wait_list_settled()

    async def selected_view(self) -> str:
        """Name of the view tab marked aria-selected ('' if none)."""
        for name in DealsLocators.VIEW_TABS:
            if await self.view_tab(name).get_attribute("aria-selected") == "true":
                return name
        return ""

    def view_param(self) -> str | None:
        m = re.search(r"[?&]view=(\w+)", self.page.url)
        return m.group(1) if m else None

    async def stage_counts(self, stages) -> dict[str, int | None]:
        """{stage: count} read from the stage tabs (List / Grid view)."""
        return {stage: await self.stage_button_count(stage) for stage in stages}

    async def grid_card_count(self) -> int:
        main = self.page.locator("main")
        return await main.get_by_text(re.compile(DealsLocators.GRID_CARD_ID_RE)).count()

    async def board_numbers(self, timeout: int = 15_000) -> dict[str, int | None]:
        """Board view → {'total', <column stage>…, <closed stage>…} read from its text."""
        main = self.page.locator("main")
        with contextlib.suppress(PlaywrightTimeoutError):
            await main.get_by_text(re.compile(DealsLocators.BOARD_TOTAL_RE)).first.wait_for(
                state="visible", timeout=timeout
            )
        text = " ".join((await main.inner_text()).split())

        def num(pattern: str) -> int | None:
            m = re.search(pattern, text)
            return int(m.group(1).replace(",", "")) if m else None

        out = {"total": num(DealsLocators.BOARD_TOTAL_RE)}
        for badge, stage in DealsLocators.BOARD_COLUMNS.items():
            out[stage] = num(rf"\b{badge}\s+(\d[\d,]*)\b")
        closed = text[text.find("Closed:") :] if "Closed:" in text else ""
        for stage in DealsLocators.BOARD_CLOSED:
            m = re.search(rf"\b{stage}\s+(\d+)", closed)
            out[stage] = int(m.group(1)) if m else None
        return out

    async def board_columns(self) -> dict[str, dict[str, int | None]]:
        """Board view → {stage: {"count", "cards", "more"}} read column by column.

        The columns sit in <main> text in order (PENDING … APPROVED … WON … Closed:); each
        card carries its deal-type tag (REFERRAL / RESELLER / CO-SELL), each full column ends
        with "Show N more".
        """
        text = " ".join((await self.page.locator("main").inner_text()).split())
        badges = list(DealsLocators.BOARD_COLUMNS)
        out: dict[str, dict[str, int | None]] = {}
        for i, badge in enumerate(badges):
            head = re.search(rf"\b{badge}\s+(\d[\d,]*)\b", text)
            if not head:
                out[DealsLocators.BOARD_COLUMNS[badge]] = {
                    "count": None,
                    "cards": None,
                    "more": None,
                }
                continue
            end = len(text)
            for nxt in [*badges[i + 1 :], "Closed:"]:
                m = re.search(rf"\b{re.escape(nxt)}(\s+\d|\s)", text[head.end() :])
                if m:
                    end = head.end() + m.start()
                    break
            segment = text[head.end() : end]
            more = re.search(r"Show (\d+) more", segment)
            out[DealsLocators.BOARD_COLUMNS[badge]] = {
                "count": int(head.group(1).replace(",", "")),
                "cards": len(re.findall(DealsLocators.BOARD_CARD_TAG_RE, segment)),
                "more": int(more.group(1)) if more else 0,
            }
        return out

    async def board_show_more(self, more: int) -> None:
        """Click the column button 'Show <more> more' and let the column grow."""
        button = self.page.locator("main").get_by_role("button", name=f"Show {more} more")
        await self.click_on(button.first, f"Show {more} more")
        await self.wait_list_settled()
        await self.page.wait_for_timeout(500)

    async def open_with_api(self, route: str = "/deals", timeout: int = 45_000) -> dict:
        """Open *route*; return the deals/stats (and deals/board) bodies it loaded."""
        bodies: dict[str, dict] = {}
        wanted = {"stats": DealsLocators.STATS_ENDPOINT, "board": DealsLocators.BOARD_ENDPOINT}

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
            await self.goto(route)
            await (
                self.page.locator("main")
                .get_by_text(DealsLocators.READY_MARKER, exact=True)
                .first.wait_for(state="visible", timeout=timeout)
            )
            await self.wait_list_settled()
            deadline = asyncio.get_event_loop().time() + 10
            while "stats" not in bodies and asyncio.get_event_loop().time() < deadline:
                await self.page.wait_for_timeout(200)
        finally:
            self.page.remove_listener("response", listener)
        return bodies

    async def stats_card_value(self, label: str) -> float | None:
        """The number shown before a summary card label ('140 Pending approval' → 140)."""
        text = " ".join((await self.page.locator("main").inner_text()).split())
        # (?!\w), not \b: a label may end in ")" — "Total Estimated ACV (Won)".
        pattern = rf"(\$?[\d,]+(?:\.\d+)?)(?:\s+[A-Z]{{3}})?\s+{re.escape(label)}(?!\w)"
        m = re.search(pattern, text)
        return float(m.group(1).lstrip("$").replace(",", "")) if m else None

    def url_param(self, name: str) -> str | None:
        m = re.search(rf"[?&]{name}=([^&]+)", self.page.url)
        return m.group(1).replace("%3A", ":") if m else None

    async def wait_selected_stage(self, stage: str, timeout: int = 10_000) -> str:
        """Poll :meth:`selected_stage` until it reads *stage*; return what it last read."""
        end = asyncio.get_event_loop().time() + timeout / 1000
        while True:
            current = await self.selected_stage()
            if current == stage or asyncio.get_event_loop().time() >= end:
                return current
            await self.page.wait_for_timeout(250)

    async def selected_stage(self) -> str:
        """The stage tab marked aria-selected ('' if none)."""
        for stage in ("All", *DealsLocators.STAGE_STATUS):
            tab = self.stage_button(stage)
            if await tab.count() and await tab.get_attribute("aria-selected") == "true":
                return stage
        return ""

    async def pagination_range(self) -> tuple[int, int, int] | None:
        text = " ".join((await self.page.locator("main").inner_text()).split())
        m = re.search(DealsLocators.PAGINATION_RANGE_RE, text)
        return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None

    async def column_values(self, column: str) -> list[str]:
        """One column's text on every data row of the current page."""
        return [await self.row_cell(i, column) for i in range(await self.data_row_count())]

    async def group_by(self, option: str) -> None:
        await self.click_on(
            self.page.locator("main").get_by_role("button", name=re.compile(r"^Group By")).first,
            "Group By",
        )
        await self.click_on(
            self.page.locator(DealsLocators.MENU_OPTION)
            .filter(has_text=re.compile(rf"^\s*{re.escape(option)}\s*$"))
            .first,
            f"Group By · {option}",
        )
        await self.page.keyboard.press("Escape")
        await self.wait_list_settled()
        await self.page.wait_for_timeout(500)

    async def sort_by(self, key: str) -> str | None:
        """Click a sortable header (data-column-key) → its aria-sort afterwards."""
        header = self.page.locator(DealsLocators.SORT_HEADER.format(key=key))
        with contextlib.suppress(PlaywrightTimeoutError):
            async with self.page.expect_response(
                lambda r: "/portal/deals?" in r.url and "sort=" in r.url, timeout=10_000
            ):
                await self.click_on(header, f"Sort by {key}")
        await self.wait_rows_stable()
        return await header.get_attribute("aria-sort")

    async def wait_rows_stable(self, timeout: int = 8_000, poll_ms: int = 400) -> None:
        """Wait until the rendered rows stop changing (two equal reads in a row).

        Right after a re-sorted page arrives the table repaints in passes: a read at that
        moment saw the first rows of the PREVIOUS order on top of the new ones (sort TC,
        2026-11-01) — the page itself is right a second later.
        """
        deadline = asyncio.get_event_loop().time() + timeout / 1000
        last = None
        while asyncio.get_event_loop().time() < deadline:
            now = await self.rows().all_inner_texts()
            if now and now == last:
                return
            last = now
            await self.page.wait_for_timeout(poll_ms)

    async def set_page_size(self, size: int) -> None:
        main = self.page.locator("main")
        await self.click_on(
            main.get_by_text(re.compile(DealsLocators.PAGE_SIZE_RE)).first, "Page size"
        )
        await self.click_on(
            self.page.locator(DealsLocators.MENU_OPTION)
            .filter(has_text=re.compile(rf"^\s*{size}\s*/\s*page\s*$"))
            .first,
            f"{size} / page",
        )
        await self.wait_list_settled()
        await self.page.wait_for_timeout(500)

    async def row_menu_items(self, row_index: int = 0) -> list[str]:
        """Open a row's ⋮ menu, return its items, close it again."""
        row = self.rows().nth(row_index)
        await self.click_on(
            row.get_by_role("button", name=DealsLocators.ROW_ACTIONS_BUTTON),
            f"Deal actions (row #{row_index})",
        )
        items = self.page.get_by_role("menuitem")
        await items.first.wait_for(state="visible", timeout=10_000)
        names = [" ".join(t.split()) for t in await items.all_inner_texts()]
        await self.page.keyboard.press("Escape")
        await self.page.wait_for_timeout(300)
        return names

    async def table_visible(self) -> bool:
        return await self.table().is_visible()

    async def reload(self) -> None:
        logger.log("STEP", "Reload {}", self.page.url)
        await self.page.reload()
        await self.wait_list_settled()

    def page_input(self) -> Locator:
        """The numeric 'go to page' input in the pagination footer."""
        return self.page.locator(DealsLocators.PAGE_INPUT).first

    async def go_to_page(self, n: int) -> None:
        """Jump to a page number via the pagination input, then wait for settle."""
        inp = self.page_input()
        await self.fill_in(inp, str(n), "Go to page")
        await inp.press("Enter")
        await self.wait_list_settled()
