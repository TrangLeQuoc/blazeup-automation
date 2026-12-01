"""SA Dashboard commission ledger page object (Partners / Commission, /partners/commissions).

The ledger lists the newest commission first and has no commission-id column, so a test that
acts on ONE commission creates it through the API right before opening the page and drives
the first row (the test proves that row is its own through the API). Each action lives in the
row's detail drawer — see ``SaCommissionsLocators`` for which status offers which action.
"""

import re

from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.admin.sa_commissions_locators import SaCommissionsLocators as L
from pages.base_page import BasePage


def _flat(text: str) -> str:
    return " ".join(text.split())


class SaCommissionsPage(BasePage):
    """Reads the SA ledger and drives the commission detail drawer."""

    async def open(self, timeout: int = 45_000) -> None:
        """Go to the ledger and wait for its first row."""
        await self.goto(L.ROUTE)
        await self.page.locator(L.ROWS).first.wait_for(state="visible", timeout=timeout)
        await self.page.wait_for_timeout(1000)  # rows re-render once the stats call lands

    async def row_cell(self, header: str, row: int = 0) -> str:
        main = self.page.locator("main")
        headers = [_flat(t) for t in await main.locator("thead th").all_inner_texts()]
        cells = self.page.locator(L.ROWS).nth(row).locator("td")
        return _flat(await cells.nth(headers.index(header)).inner_text())

    # -- drawer ------------------------------------------------------------------------------

    def drawer(self) -> Locator:
        """The commission detail drawer (the dialog holding COMMISSION DETAILS)."""
        return self.page.get_by_role("dialog").filter(has_text="COMMISSION DETAILS").last

    async def open_row(self, row: int = 0) -> None:
        await self.click_on(self.page.locator(L.ROWS).nth(row), f"Commission row #{row}")
        await self.drawer().wait_for(state="visible", timeout=15_000)
        await self.page.wait_for_timeout(800)  # the action panel renders after the chain loads

    async def close_drawer(self) -> None:
        await self.click_on(
            self.drawer().get_by_role("button", name=L.DRAWER_CLOSE).first, "Drawer: Close"
        )
        await self.drawer().wait_for(state="hidden", timeout=10_000)

    async def drawer_text(self) -> str:
        return _flat(await self.drawer().inner_text())

    async def drawer_field(self, label: str) -> str:
        """A COMMISSION DETAILS value: the text between *label* and the next field label."""
        text = await self.drawer_text()
        nxt = L.DRAWER_FIELDS[L.DRAWER_FIELDS.index(label) + 1 :]
        stop = "|".join(re.escape(n) for n in nxt) or "APPROVAL CHAIN"
        m = re.search(rf"COMMISSION DETAILS.*?\b{re.escape(label)} (.*?) (?:{stop}) ", text)
        return m.group(1).strip() if m else ""

    async def drawer_amount(self, label: str) -> str:
        """An Overview amount, e.g. 'Net Payout' → '$1.44'."""
        m = re.search(rf"{re.escape(label)} (\$[\d,]+(?:\.\d+)?)", await self.drawer_text())
        return m.group(1) if m else ""

    async def drawer_actions(self) -> list[str]:
        """The action buttons the drawer offers right now (of ``SaCommissionsLocators.ACTIONS``)."""
        out = []
        for name in L.ACTIONS:
            btn = self.drawer().get_by_role("button", name=name, exact=True)
            if await btn.count() and await btn.last.is_visible():
                out.append(name)
        return out

    async def drawer_status(self) -> str:
        return await self.drawer_field("Status")

    async def wait_drawer_status(self, status: str, timeout: int = 15_000) -> str:
        """Poll the drawer's Status until it reads *status*; return the last read."""
        for _ in range(max(1, timeout // 500)):
            current = await self.drawer_status()
            if current == status:
                return current
            await self.page.wait_for_timeout(500)
        return await self.drawer_status()

    async def approve(self) -> None:
        await self.click_on(
            self.drawer().get_by_role("button", name=L.APPROVE_BUTTON, exact=True).last,
            L.APPROVE_BUTTON,
        )

    async def mark_paid(self, payment_ref: str) -> None:
        await self.fill_in(
            self.drawer().get_by_placeholder(L.PAYMENT_REF_PLACEHOLDER), payment_ref, "Payment ref"
        )
        await self.click_on(
            self.drawer().get_by_role("button", name=L.MARK_PAID_BUTTON, exact=True).last,
            L.MARK_PAID_BUTTON,
        )

    # -- modal dialogs (Reject / Initiate Clawback) ------------------------------------------

    def modal(self, title: str) -> Locator:
        """The Reject / Initiate Clawback box (a ``[role=dialog]`` stacked on the drawer).

        Matched by CSS, never by ARIA role: probed 2026-11-06, opening it over the drawer hides
        its portal from the accessibility tree, so ``get_by_role('button', name=…)`` finds
        nothing inside it although it is on screen.
        """
        return self.page.locator("[role=dialog]").filter(has_text=title).last

    def _modal_button(self, title: str, label: str) -> Locator:
        exact = re.compile(rf"^\s*{re.escape(label)}\s*$")
        return self.modal(title).locator("button").filter(has_text=exact).last

    async def open_modal(self, button: str, title: str) -> Locator:
        await self.click_on(
            self.drawer().get_by_role("button", name=button, exact=True).last, button
        )
        modal = self.modal(title)
        await modal.wait_for(state="visible", timeout=10_000)
        return modal

    async def modal_submit_enabled(self, title: str, submit: str) -> bool:
        return await self._modal_button(title, submit).is_enabled()

    async def submit_modal(self, title: str, reason: str, submit: str) -> None:
        modal = self.modal(title)
        # The box's only textarea — not matched by placeholder: its ellipsis may be one "…"
        # character rather than three dots.
        reason_box = modal.locator("textarea").first
        await self.fill_in(reason_box, reason, f"{title}: reason")
        await self.click_on(self._modal_button(title, submit), submit)
        await modal.wait_for(state="hidden", timeout=15_000)

    # -- Rate Table tab -----------------------------------------------------------------------

    async def open_rate_table(self) -> None:
        await self.click_on(
            self.page.locator("main").get_by_role("button", name=L.RATE_TABLE_TAB).first,
            L.RATE_TABLE_TAB,
        )
        await self.page.get_by_text(L.RATE_MATRIX_TITLE).first.wait_for(timeout=15_000)

    def _matrix(self) -> Locator:
        return self.page.locator("main table").first

    async def rate_cell(self, tier: str, deal_type: str) -> Locator:
        """The matrix cell (a button while idle) of *tier* × *deal_type* (API dealType)."""
        headers = [_flat(t) for t in await self._matrix().locator("thead th").all_inner_texts()]
        # Match on the leading label: since 2026-11-26 the column reads
        # "RESELLER (WHOLESALE DISCOUNT)", not "RESELLER".
        label = L.RATE_COLUMNS[deal_type]
        col = next(
            (i for i, h in enumerate(headers) if h == label or h.startswith(label + " ")), None
        )
        if col is None:
            raise AssertionError(f"Rate matrix has no {label!r} column: {headers}")
        row = self._matrix().locator("tbody tr").filter(has_text=tier.capitalize()).first
        return row.locator("td").nth(col)

    async def rate_shown(self, tier: str, deal_type: str) -> str:
        return _flat(await (await self.rate_cell(tier, deal_type)).inner_text())

    async def edit_rate(self, tier: str, deal_type: str) -> Locator:
        """Click the cell → its inline number input (returned)."""
        cell = await self.rate_cell(tier, deal_type)
        await self.click_on(cell.locator("button").first, f"Rate cell {tier} × {deal_type}")
        box = cell.locator("input[type=number]")
        await box.wait_for(state="visible", timeout=10_000)
        return box

    async def rate_editor_value(self, tier: str, deal_type: str) -> str:
        return await (await self.rate_cell(tier, deal_type)).locator("input").input_value()

    async def set_rate(
        self, tier: str, deal_type: str, percent: str, *, save: bool = True
    ) -> dict | None:
        """Type *percent* into the open editor; Save (or ✕ when *save* is False).

        Returns the JSON body of the rate write Save sends, or None when none is sent (✕, or a
        value the editor refuses).
        """
        cell = await self.rate_cell(tier, deal_type)
        await self.fill_in(
            cell.locator("input[type=number]"), percent, f"Rate {tier} × {deal_type}"
        )
        label = L.RATE_SAVE if save else L.RATE_CANCEL
        button = cell.get_by_role("button", name=label, exact=True)
        if not save:
            await self.click_on(button, label)
            await self.page.wait_for_timeout(800)
            return None
        try:
            async with self.page.expect_request(
                lambda r: "/rate-table" in r.url and r.method == "POST", timeout=8_000
            ) as info:
                await self.click_on(button, label)
            request = await info.value
        except PlaywrightTimeoutError:
            return None
        await self.page.wait_for_timeout(1_500)
        return request.post_data_json or {}

    async def rate_editor_open(self, tier: str, deal_type: str) -> bool:
        return await (await self.rate_cell(tier, deal_type)).locator("input").count() > 0
