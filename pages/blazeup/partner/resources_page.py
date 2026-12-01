"""Partner portal Resources page object (/resources).

Opens the page while capturing the rates + territories it loads, and reads the
Commission Rates table and the Assigned Territories card.
"""

import asyncio
import contextlib
import time

from playwright.async_api import Locator

from locators.blazeup.partner.resources_locators import ResourcesLocators as L
from pages.base_page import BasePage


class ResourcesPage(BasePage):
    """Commission Rates table + Assigned Territories card."""

    def _main(self) -> Locator:
        return self.page.locator("main").first

    async def open_with_api(self, timeout: int = 45_000) -> dict[str, dict]:
        """Open /resources; return ``{"rates": body, "territories": body}`` it loaded."""
        bodies: dict[str, dict] = {}
        wanted = {"rates": L.RATES_ENDPOINT, "territories": L.TERRITORIES_ENDPOINT}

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
            await self.goto(L.ROUTE)
            await (
                self._main()
                .get_by_text(L.READY_MARKER, exact=True)
                .first.wait_for(state="visible", timeout=timeout)
            )
            deadline = time.perf_counter() + 10
            while len(bodies) < len(wanted) and time.perf_counter() < deadline:
                await self.page.wait_for_timeout(200)
            await self.page.wait_for_timeout(500)  # let the table paint from the data
        finally:
            self.page.remove_listener("response", listener)
        return bodies

    async def rate_headers(self) -> list[str]:
        table = self._main().locator("table").first
        return [" ".join(t.split()) for t in await table.locator("thead th").all_inner_texts()]

    async def rate_rows(self) -> dict[str, dict[str, str]]:
        """{deal type label: {header: cell}} for the Commission Rates table."""
        table = self._main().locator("table").first
        headers = await self.rate_headers()
        out: dict[str, dict[str, str]] = {}
        rows = table.locator("tbody tr")
        for i in range(await rows.count()):
            cells = [" ".join(t.split()) for t in await rows.nth(i).locator("td").all_inner_texts()]
            row = dict(zip(headers, cells, strict=False))
            if row.get(headers[0]):
                out[row[headers[0]]] = row
        return out

    async def territories_text(self) -> str:
        card = (
            self._main()
            .locator("div")
            .filter(has=self.page.get_by_text(L.TERRITORIES_TITLE, exact=True))
            .filter(has_not=self.page.get_by_text(L.READY_MARKER, exact=True))
        )
        return " ".join((await card.first.inner_text()).split())
