"""Partner Portal My Clients page object (/clients) + client detail (/clients/<id>).

Reads the counter cards, the client table, the Filter popover's quick filters, the search
box and the client detail page. Rows are keyed by the client's tenant id (``000386``) — the
value the attribution ledger calls ``clientTenantId`` and the one the page prints in its
CLIENT and DOMAIN columns on this build.
"""

import contextlib
import re
import time

from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.partner.clients_locators import ClientsLocators as L
from pages.base_page import BasePage


class ClientsPage(BasePage):
    """My Clients: counters, rows, filter, search, client detail."""

    TABLE_HEADERS = L.TABLE_HEADERS
    COUNTER_CARDS = L.COUNTER_CARDS
    STATUSES = L.STATUSES
    QUICK_FILTER_STATUS = L.QUICK_FILTER_STATUS
    DETAIL_TABS = L.DETAIL_TABS

    def _main(self) -> Locator:
        return self.page.locator("main")

    async def open(self) -> None:
        await self.goto(L.ROUTE)

    async def wait_ready(self, timeout: int = 60_000) -> None:
        """Wait for the title and for the list fetch to settle."""
        await (
            self._main()
            .get_by_text(L.READY_MARKER, exact=True)
            .first.wait_for(state="visible", timeout=timeout)
        )
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=15_000)
        # The table body paints after its own fetch: a client row OR the pager line.
        with contextlib.suppress(PlaywrightTimeoutError):
            await (
                self.data_rows()
                .first.or_(self._main().get_by_text(re.compile(L.PAGINATION_RE)))
                .first.wait_for(state="visible", timeout=20_000)
            )

    async def main_text(self) -> str:
        return " ".join((await self._main().inner_text()).split())

    async def counter(self, label: str) -> int | None:
        """The number printed before a counter card's label (e.g. 3 for '3 Active clients')."""
        m = re.search(rf"(\d[\d,]*)\s+{re.escape(label)}", await self.main_text())
        return int(m.group(1).replace(",", "")) if m else None

    async def pagination_total(self) -> int | None:
        """N of 'Showing 1 - n of N' under the table."""
        m = re.search(L.PAGINATION_RE, await self.main_text())
        return int(m.group(1)) if m else None

    async def column_headers(self) -> list[str]:
        ths = self._main().locator("th")
        return [(await ths.nth(i).inner_text()).strip() for i in range(await ths.count())]

    def data_rows(self) -> Locator:
        """Rows that show a client (start with a tenant id) — never the empty-state row."""
        return self._main().locator("tbody tr").filter(has_text=re.compile(L.TENANT_ID_RE))

    async def rows(self) -> list[dict[str, str]]:
        """Every visible client row as {header: text}."""
        out = []
        rows = self.data_rows()
        for r in range(await rows.count()):
            cells = rows.nth(r).locator("td")
            n = await cells.count()
            out.append(
                {
                    h: " ".join((await cells.nth(i).inner_text()).split())
                    for i, h in enumerate(L.TABLE_HEADERS)
                    if i < n
                }
            )
        return out

    def client_row(self, tenant_id: str) -> Locator:
        return self.data_rows().filter(has_text=tenant_id).first

    async def wait_client(self, tenant_id: str, timeout: int = 60_000) -> bool:
        """Reload until the tenant's row shows (the ledger can trail the win)."""
        deadline = time.perf_counter() + timeout / 1000
        while True:
            if await self.client_row(tenant_id).count():
                return True
            if time.perf_counter() >= deadline:
                return False
            await self.page.wait_for_timeout(5_000)
            await self.page.reload()
            await self.wait_ready()

    async def client_cells(self, tenant_id: str) -> dict[str, str]:
        """The tenant's row as {header: text}."""
        cells = self.client_row(tenant_id).locator("td")
        return {
            h: " ".join((await cells.nth(i).inner_text()).split())
            for i, h in enumerate(L.TABLE_HEADERS)
            if i < await cells.count()
        }

    async def wait_rows_settled(self, settle_ms: int = 1_500) -> None:
        """Filter / search re-render client-side: let the table repaint before reading it."""
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=10_000)
        await self.page.wait_for_timeout(settle_ms)

    # ── Filter / search ────────────────────────────────────────────────────

    def filter_button(self) -> Locator:
        return self._main().get_by_role("button", name=re.compile(rf"{L.FILTER_BUTTON}$")).first

    async def filter_button_text(self) -> str:
        return " ".join((await self.filter_button().inner_text()).split())

    async def apply_quick_filter(self, value: str) -> None:
        """Open Filter and click one Quick Filter value (e.g. 'Active'), then close it.

        The option is a ``role=tab`` chip inside the popover (``role=dialog``, probed
        2026-10-26). Scoped to the popover on purpose: the same word is also a STATUS
        badge ("ACTIVE" is "Active" upper-cased by CSS) and a counter card ("Suspended"),
        and a page-wide text match clicked those instead (run 2026-10-26 17:34).
        """
        await self.click_on(self.filter_button(), "Filter")
        option = self.page.get_by_role("dialog").get_by_role("tab", name=value, exact=True).first
        await option.wait_for(state="visible", timeout=10_000)
        await self.click_on(option, f"Quick filter: {value}")
        await self.page.keyboard.press("Escape")
        await self.wait_rows_settled()

    async def open_with_api(self, timeout: int = 60_000) -> list[dict]:
        """Open /clients and return the client rows of the GET …/portal/clients it loads."""
        async with self.page.expect_response(
            lambda r: r.url.split("?")[0].endswith(L.CLIENTS_ENDPOINT)
            and r.request.method == "GET",
            timeout=timeout,
        ) as info:
            await self.open()
        body = await (await info.value).json()
        await self.wait_ready()
        return body.get("data") or []

    def url_param(self, name: str) -> str | None:
        m = re.search(rf"[?&]{name}=([^&]+)", self.page.url)
        return m.group(1) if m else None

    async def column(self, header: str) -> list[str]:
        """One column's text for every client row shown."""
        return [row.get(header, "") for row in await self.rows()]

    async def group_by(self, option: str) -> None:
        """Pick a Group By option ('None' / 'Status' / 'Billing' / 'Source')."""
        await self.click_on(
            self._main().get_by_role("button", name=re.compile(rf"^{L.GROUP_BY_BUTTON}")).first,
            "Group By",
        )
        await self.click_on(
            self.page.locator(L.MENU_OPTION)
            .filter(has_text=re.compile(rf"^\s*{re.escape(option)}\s*$"))
            .first,
            f"Group By · {option}",
        )
        await self.page.keyboard.press("Escape")
        await self.wait_rows_settled()

    async def set_more_filter(self, field: str, values: list[str] | None) -> None:
        """Filter → More Options: tick *values* of *field* ('Billing' / 'Source').

        ``values=None`` presses the value list's own "Clear". The value list is a
        multi-select (role=option, with "Select all" / "Clear"); Escape closes it, a
        second Escape closes the popover.
        """
        await self._close_popovers()
        before = self.page.url
        await self.click_on(self.filter_button(), "Filter")
        popover = self.page.locator(L.POPOVER).last
        combos = popover.get_by_role("combobox")
        await combos.first.wait_for(state="visible", timeout=10_000)
        labels = [" ".join(t.split()) for t in await combos.all_inner_texts()]
        if field not in labels:
            raise AssertionError(f"Filter has no '{field}' row — rows: {labels}")
        await self.click_on(combos.nth(labels.index(field) + 1), f"{field} values")
        if values is None:
            await self.click_on(
                self.page.get_by_text(L.FILTER_CLEAR, exact=True).last, f"{field} · Clear"
            )
        for value in values or ():
            option = self.page.get_by_role("option").filter(
                has_text=re.compile(rf"^\s*{re.escape(value)}\s*$")
            )
            await self.click_on(option.first, f"{field} · {value}")
        await self._close_popovers()
        # The pick is written to the URL (?source=…); wait for it before reading rows.
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_url(lambda url: url != before, timeout=5_000)
        await self.wait_rows_settled()

    async def _close_popovers(self, attempts: int = 4) -> None:
        """Escape until no popover is left open.

        Two Escapes are not always enough (the value list, then the Filter popover — and
        sometimes the popover survives): a Filter click on an OPEN popover closes it
        instead of opening it (MY_CLIENTS_014, 2026-10-30).
        """
        popovers = self.page.locator(L.POPOVER)
        for _ in range(attempts):
            if not await popovers.count():
                return
            await self.page.keyboard.press("Escape")
            await self.page.wait_for_timeout(300)

    async def reload(self) -> None:
        await self.page.reload()
        await self.wait_ready()

    def search_button(self) -> Locator:
        """The toolbar's icon-only button (opens the search box).

        The first button in <main> with no text at all: the toolbar renders before the
        table, whose row ⋮ buttons are the only other text-less buttons.
        """
        return self._main().get_by_role("button").filter(has_not_text=re.compile(r"\S")).first

    async def search(self, text: str) -> None:
        box = self._main().get_by_role("textbox").first
        if not await box.is_visible():
            await self.click_on(self.search_button(), "Search")
            await box.wait_for(state="visible", timeout=10_000)
        await self.fill_in(box, text, "Search clients")
        await self.wait_rows_settled()

    # ── Client detail ──────────────────────────────────────────────────────

    async def open_client(self, tenant_id: str, timeout: int = 30_000) -> str:
        """Click the row showing *tenant_id* → /clients/<tenant id>; return the id from the URL.

        The CLIENT column shows the client NAME once the client has one (2026-10-29), while
        the route stays keyed by the tenant id — so the URL is matched on its shape, not on
        the clicked text.
        """
        await self.click_on(self.client_row(tenant_id), f"Client row {tenant_id}")
        await self.page.wait_for_url(re.compile(r"/clients/[^/?#]+$"), timeout=timeout)
        await (
            self._main()
            .get_by_text(L.DETAIL_TABS[0], exact=True)
            .first.wait_for(state="visible", timeout=timeout)
        )
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=15_000)
        return self.page.url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]

    async def open_client_url(self, tenant_id: str) -> None:
        """Go straight to /clients/<tenant id> (what a guessed / shared link does)."""
        await self.goto(f"{L.ROUTE}/{tenant_id}")
        with contextlib.suppress(PlaywrightTimeoutError):
            await (
                self._main()
                .get_by_text(L.DETAIL_TABS[0], exact=True)
                .or_(self._main().get_by_text(L.CLIENT_NOT_FOUND, exact=False))
                .first.wait_for(state="visible", timeout=30_000)
            )

    async def client_not_found(self) -> bool:
        return L.CLIENT_NOT_FOUND in await self.main_text()

    def detail_tab(self, name: str) -> Locator:
        main = self._main()
        return main.get_by_role("tab", name=name).or_(main.get_by_text(name, exact=True)).first

    async def open_detail_tab(self, name: str) -> None:
        await self.click_on(self.detail_tab(name), f"Client tab: {name}")
        await self.wait_rows_settled()

    async def detail_tab_selected(self, name: str) -> bool:
        tab = self._main().get_by_role("tab", name=name, exact=True).first
        return await tab.get_attribute("aria-selected") == "true"

    async def sort_by(self, header: str) -> str | None:
        """Click a sortable header (CLIENT / ARR AT SIGNING / CLIENT SINCE) → its aria-sort."""
        th = self.page.locator(f"main thead th[data-column-key='{L.SORT_KEYS[header]}']")
        with contextlib.suppress(PlaywrightTimeoutError):
            async with self.page.expect_response(
                lambda r: L.CLIENTS_ENDPOINT + "?" in r.url and r.request.method == "GET",
                timeout=10_000,
            ):
                await self.click_on(th, f"Sort by {header}")
        await self.wait_rows_stable()
        return await th.get_attribute("aria-sort")

    async def wait_rows_stable(self, timeout: int = 8_000, poll_ms: int = 400) -> None:
        """Wait until the rows stop changing — a re-sorted list repaints in passes."""
        deadline = time.perf_counter() + timeout / 1000
        last = None
        while time.perf_counter() < deadline:
            now = await self.data_rows().all_inner_texts()
            if now and now == last:
                return
            last = now
            await self.page.wait_for_timeout(poll_ms)

    async def section_text(self, title: str) -> str:
        """Overview text from *title* up to the next known section title."""
        text = await self.main_text()
        start = text.find(title)
        if start < 0:
            return ""
        end = len(text)
        for other in L.DETAIL_SECTIONS:
            pos = text.find(other, start + len(title))
            if other != title and 0 <= pos < end:
                end = pos
        return text[start:end]

    async def arr_at_signing(self) -> str:
        """The amount printed before the 'ARR at signing' tile label ('' when absent)."""
        m = re.search(r"([^\s]*\d[\d,.]*(?:\s+[A-Z]{3})?)\s+ARR at signing", await self.main_text())
        return m.group(1) if m else ""

    async def health_value(self) -> str:
        """The Health score section without its title ('No data yet.', 'At risk', …).

        The ARR tile's amount prints right after the section (its label follows it), so a
        trailing '<amount> <CCY>' is cut off.
        """
        text = (await self.section_text("Health score")).replace("Health score", "", 1)
        return re.sub(r"\s*\S*\d[\d,.]*(?:\s+[A-Z]{3})?\s*$", "", text).strip()

    async def empty_state_text(self) -> str:
        """The table's empty-state copy ('No matching clients …'), or ''."""
        m = re.search(r"(No [a-z ]*clients.*?)(?:Showing|$)", await self.main_text())
        return m.group(1).strip() if m else ""

    async def section_load_error(self, title: str) -> bool:
        return L.SECTION_LOAD_ERROR in await self.section_text(title)

    async def usage_empty(self) -> bool:
        return L.USAGE_EMPTY in await self.main_text()
