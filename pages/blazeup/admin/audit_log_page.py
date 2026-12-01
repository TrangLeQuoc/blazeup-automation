"""SA Audit Log page object (stgsa /audit-log).

Reads the event table, filtered by category. Rows are newest first; a test looks for the
row(s) whose text names the record it acted on (the RESOURCE column carries its label).
"""

import contextlib
import time

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.admin.audit_log_locators import AuditLogLocators as L
from pages.base_page import BasePage


class AuditLogPage(BasePage):
    """The SA-wide audit log: category filter + event rows."""

    def _main(self) -> Locator:
        return self.page.locator("main")

    async def open(self) -> None:
        await self.goto(L.ROUTE)
        await (
            self._main()
            .get_by_text(L.CATEGORY_TRIGGER, exact=True)
            .first.wait_for(state="visible", timeout=60_000)
        )
        await self._settle()

    async def _settle(self) -> None:
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=15_000)
        await self.page.wait_for_timeout(1_000)

    async def filter_category(self, category: str) -> None:
        await self.choose(
            self._main().get_by_text(L.CATEGORY_TRIGGER, exact=True).first,
            self.page.get_by_role("option", name=category, exact=True).first,
            "Audit category",
        )
        await self._settle()

    async def row_texts(self, limit: int = 50) -> list[str]:
        rows = self._main().locator("tbody tr")
        n = min(await rows.count(), limit)
        return [" ".join((await rows.nth(i).inner_text()).split()) for i in range(n)]

    async def wait_rows_naming(
        self, needle: str, *, category: str, timeout: int = 120_000, poll_ms: int = 15_000
    ) -> list[str]:
        """Reload + re-filter until rows naming *needle* show; [] when they never do.

        Audit events are written asynchronously, so a just-done action may trail the page.
        """
        deadline = time.perf_counter() + timeout / 1000
        while True:
            hits = [r for r in await self.row_texts() if needle in r]
            if hits or time.perf_counter() >= deadline:
                return hits
            logger.info("audit log: no row names {!r} yet — reloading", needle)
            await self.page.wait_for_timeout(poll_ms)
            await self.open()
            await self.filter_category(category)
