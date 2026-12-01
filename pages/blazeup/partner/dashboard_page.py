"""Partner Portal Dashboard page object (/dashboard).

Content reads for the dashboard. Navigation + shell readiness come from
``PartnerShellPage`` (open("dashboard") + wait_ready("dashboard")); this object reads
the page-specific widgets (KPI cards, section panels).
"""

import asyncio
import contextlib
import re
import time

from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.partner.dashboard_locators import DashboardLocators
from pages.base_page import BasePage


class DashboardPage(BasePage):
    """Reads the Dashboard KPI cards and section panels."""

    KPI_CARDS = DashboardLocators.KPI_CARDS
    SECTIONS = DashboardLocators.SECTIONS

    def kpi_card(self, label: str) -> Locator:
        """Locator for a KPI card by its label (e.g. 'Commission paid YTD')."""
        return self.page.locator("main").get_by_text(label, exact=False).first

    async def kpi_value(self, label: str) -> str:
        """Return the metric value shown with a KPI card (e.g. 'USD 426K'), or ''.

        Cards render as "<value> <label>" in <main>, so read the normalized main text and
        pull the value right before the label. Accepts every form seen so far: the design's
        currency-coded compact amounts ("USD 426K", "USD 24,000.00"), plain counts ("11"),
        interim builds' bare amounts ("3,505,844") and, since 2026-10-22, symbol + suffix
        amounts ("$353,244,068.00 USD").
        """
        text = " ".join((await self.page.locator("main").inner_text()).split())
        amount = r"\$?\d[\d,]*(?:\.\d+)?[KMB]?"
        # An explicit currency list, not any 3 capitals: the label BEFORE a card ends in
        # "ACV" / "YTD", which a generic [A-Z]{3} would read as the next value's currency
        # ("Commission paid YTD 1 Active Tenants" must read 1, not "YTD 1").
        ccy = r"(?:USD|EUR|GBP|INR|VND|SGD|AUD|AED|JPY|CNY|AFN)"
        m = re.search(rf"((?:{ccy}\s*)?{amount}(?:\s+{ccy})?)\s*" + re.escape(label), text)
        return m.group(1) if m else ""

    def section(self, name: str) -> Locator:
        """Locator for a dashboard section heading (e.g. 'Pipeline Snapshot')."""
        return self.page.locator("main").get_by_text(name, exact=False).first

    async def tier_panel_text(self) -> str:
        """Return the 'Tier & Performance' panel text (up to the next section)."""
        text = " ".join((await self.page.locator("main").inner_text()).split())
        start = text.find("Tier & Performance")
        if start < 0:
            return ""
        end = text.find("Territory Assignments", start)
        return text[start:end] if end > start else text[start : start + 250]

    async def pipeline_snapshot_tags(self) -> tuple[int, list[str]]:
        """``(card count, deal-type tags in order)`` of the Pipeline Snapshot.

        Read from <main>'s text after the 'Pipeline Snapshot' heading: every card prints one
        'Est. ACV' line, and its deal-type tag (REFERRAL / RESELLER / CO-SELL) right before
        it. Since 2026-10-23 the snapshot is a column per stage (PENDING / APPROVED /
        IN PROGRESS / WON, three cards each + "Show all (N)") and a card reads
        "<company> RESELLER Est. ACV …"; the 2026-10-22 card had a 'Company' label between.
        """
        # The cards load after the section heading — wait for the first 'Est. ACV' line.
        with contextlib.suppress(PlaywrightTimeoutError):
            await (
                self.page.locator("main")
                .get_by_text("Est. ACV", exact=False)
                .first.wait_for(state="visible", timeout=20_000)
            )
        text = " ".join((await self.page.locator("main").inner_text()).split())
        start = text.find("Pipeline Snapshot")
        if start < 0:
            return 0, []
        body = text[start:]
        tags = re.findall(r"\b(REFERRAL|RESELLER|CO-SELL)\s+(?:Company\b.*?)?Est\. ACV", body)
        return body.count("Est. ACV"), tags

    async def snapshot_card(self, company: str) -> tuple[str, str]:
        """``(stage, deal-type tag)`` of *company*'s Pipeline Snapshot card, or ``("", "")``.

        The snapshot lists each stage's three most recently active deals, so a deal the test
        just registered / moved is on it — unlike page 1 of the Deals list, which is not
        sorted by recency (seen 2026-10-26).
        """
        await self.pipeline_snapshot_tags()  # waits for the cards to load
        text = " ".join((await self.page.locator("main").inner_text()).split())
        body = text[text.find("Pipeline Snapshot") :]
        at = body.find(f"{company} ")
        if at < 0:
            return "", ""
        stages = "|".join(re.escape(s) for s in DashboardLocators.SNAPSHOT_STAGES)
        heads = list(re.finditer(rf"\b({stages})\s+\d+\b", body[:at]))
        tag = re.match(r"(REFERRAL|RESELLER|CO-SELL)\b", body[at + len(company) + 1 :])
        return (heads[-1].group(1) if heads else ""), (tag.group(1) if tag else "")

    async def tier_progressbar_count(self) -> int:
        """Number of progress-bar elements rendered in <main> (tier qualification bar).

        The tier-qualification plan expects a progress bar toward the next-tier T12M
        ARR threshold. Counts ``role=progressbar`` / ``<progress>`` / ``progress``-class
        elements so a test can assert the bar is (or is not) rendered.
        """
        return await self.page.locator(
            "main [role='progressbar'], main progress, main [class*='progress']"
        ).count()

    # ── Pipeline Snapshot links, closed counters, territory card ──────────────

    def _main(self) -> Locator:
        return self.page.locator("main")

    async def open_with_api(self, timeout: int = 60_000) -> dict[str, dict]:
        """Open /dashboard; return ``{"stats": …, "territories": …}`` bodies it loaded.

        The dashboard itself calls …/territories; …/deals/stats is read by the Deals
        page, so it is fetched through the page's own session right after.
        """
        bodies: dict[str, dict] = {}

        async def on_response(resp) -> None:
            path = resp.url.split("?")[0]
            if (
                path.endswith(DashboardLocators.TERRITORIES_ENDPOINT)
                and resp.request.method == "GET"
            ):
                with contextlib.suppress(Exception):
                    bodies["territories"] = await resp.json()

        def listener(resp) -> None:
            asyncio.ensure_future(on_response(resp))

        self.page.on("response", listener)
        try:
            await self.goto("/dashboard")
            await (
                self._main()
                .get_by_text(DashboardLocators.READY_MARKER, exact=True)
                .first.wait_for(state="visible", timeout=timeout)
            )
            with contextlib.suppress(PlaywrightTimeoutError):
                await self.page.wait_for_load_state("networkidle", timeout=15_000)
            deadline = time.perf_counter() + 10
            while "territories" not in bodies and time.perf_counter() < deadline:
                await self.page.wait_for_timeout(200)
        finally:
            self.page.remove_listener("response", listener)
        return bodies

    async def snapshot_counts(self) -> dict[str, int | None]:
        """{stage: count} from the Pipeline Snapshot column heads ('PENDING 140' …)."""
        text = " ".join((await self._main().inner_text()).split())
        body = text[text.find(DashboardLocators.READY_MARKER) :]
        out: dict[str, int | None] = {}
        for stage in DashboardLocators.SNAPSHOT_STAGES:
            m = re.search(rf"\b{re.escape(stage)}\s+(\d+)\b", body)
            out[stage] = int(m.group(1)) if m else None
        return out

    async def closed_counts(self) -> dict[str, int | None]:
        """{Rejected|Lost|Expired: count} from the 'Closed:' line under the snapshot."""
        text = " ".join((await self._main().inner_text()).split())
        closed = text[text.find("Closed:") :] if "Closed:" in text else ""
        out: dict[str, int | None] = {}
        for name in DashboardLocators.CLOSED_STAGES:
            m = re.search(rf"\b{name}\s+(\d+)", closed)
            out[name] = int(m.group(1)) if m else None
        return out

    def show_all_buttons(self) -> Locator:
        return self._main().get_by_role("button", name=re.compile(DashboardLocators.SHOW_ALL_RE))

    async def show_all_labels(self) -> list[str]:
        return [" ".join(t.split()) for t in await self.show_all_buttons().all_inner_texts()]

    async def click_show_all(self, index: int) -> None:
        label = (await self.show_all_labels())[index]
        await self.click_on(self.show_all_buttons().nth(index), label)
        await self.page.wait_for_url(re.compile(r"/deals\?"), timeout=15_000)

    async def click_closed(self, name: str) -> None:
        await self.click_on(
            self._main().get_by_role("button", name=re.compile(rf"^\s*{name}\s+\d+")).first,
            f"Closed · {name}",
        )
        await self.page.wait_for_url(re.compile(r"/deals\?"), timeout=15_000)

    async def territory_card_text(self) -> str:
        """The Territory card's text: from its title up to the next section heading."""
        text = " ".join((await self._main().inner_text()).split())
        start = text.find(DashboardLocators.TERRITORY_TITLE)
        if start < 0:
            return ""
        end = text.find(DashboardLocators.NEXT_SECTION_AFTER_TERRITORY, start)
        return text[start : end if end > 0 else None]

    async def click_view_detail(self) -> None:
        await self.click_on(
            self._main().get_by_role("button", name=DashboardLocators.VIEW_DETAIL).first,
            DashboardLocators.VIEW_DETAIL,
        )
        await self.page.wait_for_url(re.compile(r"/resources"), timeout=15_000)

    async def click_register(self) -> None:
        await self.click_on(
            self._main()
            .get_by_role("button", name=re.compile(DashboardLocators.REGISTER_BUTTON))
            .first,
            DashboardLocators.REGISTER_BUTTON,
        )

    def current_url(self) -> str:
        return self.page.url
