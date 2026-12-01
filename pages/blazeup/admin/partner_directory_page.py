"""SA Dashboard Partner Directory page object (/partners).

Content reads for the SA-side partner-management directory. Navigation + shell
readiness come from ``ShellPage`` (open("partners") + wait_ready("partners")); this
object reads the page-specific widgets (summary cards, filters, partner table).
"""

import re

from playwright.async_api import Locator

from locators.blazeup.admin.partner_directory_locators import PartnerDirectoryLocators
from pages.base_page import BasePage


class PartnerDirectoryPage(BasePage):
    """Reads the SA Partner Directory summary cards, filters, and partner table."""

    SUMMARY_CARDS = PartnerDirectoryLocators.SUMMARY_CARDS
    FILTERS = PartnerDirectoryLocators.FILTERS
    TABLE_HEADERS = PartnerDirectoryLocators.TABLE_HEADERS

    def _main(self) -> Locator:
        return self.page.locator("main")

    def breadcrumb(self) -> Locator:
        """Locator for the 'Directory' breadcrumb/tab label."""
        return self._main().get_by_text(PartnerDirectoryLocators.BREADCRUMB, exact=False).first

    def summary_card(self, label: str) -> Locator:
        """Locator for a summary stat card by its label (e.g. 'Total Partners')."""
        return self._main().get_by_text(label, exact=False).first

    def filter_button(self) -> Locator:
        """The single 'Filter' button; it prefixes the active-filter count ("1 Filter")."""
        label = re.compile(PartnerDirectoryLocators.FILTER_BUTTON_RE, re.IGNORECASE)
        return self._main().get_by_role("button", name=label).first

    async def open_filter(self) -> Locator:
        """Open the Filter popover and return it."""
        await self.click_on(self.filter_button(), "Filter")
        popover = self.page.locator(PartnerDirectoryLocators.FILTER_POPOVER).first
        await popover.wait_for(state="visible", timeout=10_000)
        return popover

    @staticmethod
    def filter_group(popover: Locator, name: str) -> Locator:
        """A 'Quick Filter' group heading in the open popover (e.g. 'Status', 'Tier')."""
        return popover.get_by_text(name, exact=True).first

    def action_button(self, name: str) -> Locator:
        """Locator for a primary action button (e.g. 'Onboard Partner')."""
        return self._main().get_by_role("button", name=name, exact=False).first

    async def column_headers(self) -> list[str]:
        """Return the partner-table column header texts (upper-cased, in order)."""
        ths = self._main().locator("th")
        n = await ths.count()
        return [(await ths.nth(i).inner_text()).strip() for i in range(n)]

    async def data_row_count(self) -> int:
        """Return the number of partner data rows in the table body (0 when empty)."""
        return await self._main().locator("tbody tr").count()

    def empty_state(self) -> Locator:
        """Locator for the 'No Data Found' empty-state (shown when there are no partners)."""
        return (
            self._main().get_by_text(PartnerDirectoryLocators.EMPTY_STATE_TEXT, exact=False).first
        )
