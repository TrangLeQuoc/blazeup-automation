"""SA Deal Approval Queue page object (/partners/deals).

Content reads for the SA-side deal-approval workspace (PRD §5.2). Navigates directly
to /partners/deals (a sub-route of the Partners area, not a top sidebar item), waits
for the queue shell to render (a stable filter button — the status tabs are custom
<span> chips), and reads the filters / deals table. Also exposes a check for the
"Server Error / Invalid id" backend-defect banner so a test can assert the queue
CONTENT loaded (not just its shell).
"""

import contextlib
import re
import time

from loguru import logger
from playwright.async_api import Locator
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from locators.blazeup.admin.deal_approval_queue_locators import DealApprovalQueueLocators as L
from locators.blazeup.admin.shell_locators import ShellLocators
from pages.base_page import BasePage


class DealApprovalQueuePage(BasePage):
    """Reads the SA Deal Approval Queue filters, table, and error state."""

    FILTERS = L.FILTERS
    TABLE_HEADERS = L.TABLE_HEADERS

    def _main(self) -> Locator:
        return self.page.locator("main")

    async def open(self) -> None:
        """Navigate directly to the SA Deal Approval Queue (/partners/deals)."""
        await self.goto(L.ROUTE)

    async def wait_ready(self, timeout: int = 90_000, poll_ms: int = 500) -> None:
        """Wait until the queue shell rendered: the 'Deal Type' filter is visible.

        Keys off a STABLE filter button (not the redesigned status tabs, which are
        custom <span> chips with no reliable role/name). Fast-fails on the MFE error
        panel (broken deploy). The deal-list fetch may still error separately.
        """
        logger.log("STEP", "Wait ready [deal-queue] = '{}' filter in <main>", L.READY_FILTER)
        marker = self.filter_button()
        error_loc = self.page.locator(ShellLocators.ERROR_PANEL).first
        deadline = time.perf_counter() + timeout / 1000
        while True:
            if await error_loc.is_visible():
                raise AssertionError(
                    "SA Deal Approval Queue failed to load: the MFE error panel "
                    "('Something went wrong') is visible. Deploy/MFE issue, not a test bug."
                )
            if await marker.is_visible():
                return
            if time.perf_counter() >= deadline:
                raise AssertionError(
                    "SA Deal Approval Queue did not render within "
                    f"{timeout} ms: the '{L.READY_FILTER}' filter never became visible in <main>."
                )
            await self.page.wait_for_timeout(poll_ms)

    def filter_button(self) -> Locator:
        """The single 'Filter' button; it prefixes the active-filter count ("1 Filter")."""
        return self._main().get_by_role("button", name=re.compile(L.FILTER_BUTTON_RE)).first

    async def open_filter(self) -> Locator:
        """Open the Filter popover and return it."""
        await self.click_on(self.filter_button(), "Filter")
        popover = self.page.locator(L.FILTER_POPOVER).first
        await popover.wait_for(state="visible", timeout=10_000)
        return popover

    @staticmethod
    def filter_group(popover: Locator, name: str) -> Locator:
        """A 'Quick Filter' group heading in the open popover (e.g. 'Deal Type', 'Conflict')."""
        return popover.get_by_text(name, exact=True).first

    async def wait_deal_list_settled(self, timeout: int = 20_000, settle_ms: int = 1_000) -> None:
        """Wait until the async deal-list fetch RESOLVED before asserting on it.

        ``wait_ready`` only proves the shell mounted; the deal-list is fetched
        asynchronously and its result (rows, empty-state, or the 'Server Error /
        Invalid id' banner) paints a moment later. Checking for the error right
        after the shell races that pending request and can read a FALSE 'no error'
        (the banner then appears in the video, on a "passing" run). Wait for network
        idle + a short paint buffer so the deal-list's final state is on screen.
        """
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=timeout)
        await self.page.wait_for_timeout(settle_ms)  # let the rows/empty/error banner paint

    async def column_headers(self) -> list[str]:
        """Return the deals-table column header texts (in order)."""
        ths = self._main().locator("th")
        n = await ths.count()
        # Collapse whitespace: a narrow column wraps its label ("ESTIMATED\nANNUAL").
        return [" ".join((await ths.nth(i).inner_text()).split()) for i in range(n)]

    async def data_row_count(self) -> int:
        """Return the number of deal rows in the current tab's table body."""
        return await self._main().locator("tbody tr").count()

    # ── One deal: row → drawer → approve / mark won ─────────────────────────

    def deal_row(self, company: str) -> Locator:
        """The list row of the deal whose company is *company* (unique run-token names)."""
        return self._main().locator("tbody tr", has_text=company).first

    async def open_deal(self, company: str, timeout: int = 30_000) -> None:
        """Open the deal's drawer by clicking its COMPANY cell (the row has no link)."""
        row = self.deal_row(company)
        await row.wait_for(state="visible", timeout=timeout)
        await self.click_on(row.locator("td").nth(L.COMPANY_CELL_INDEX), f"Deal row '{company}'")
        await self.drawer(company).wait_for(state="visible", timeout=timeout)

    def drawer(self, company: str) -> Locator:
        """The deal drawer of *company* — a dialog carrying the deal's own name.

        Keyed by name, not ``dialog.first``: the page can hold other dialogs, and the
        drawer CLOSES by itself after Approve / Mark as Won.
        """
        return self.page.get_by_role("dialog").filter(has_text=company).first

    async def row_status(self, company: str) -> str:
        """The lifecycle status on the deal's list row ('REGISTERED', 'APPROVED', 'WON', …)."""
        text = " ".join((await self.deal_row(company).inner_text()).split())
        return next((s for s in L.ROW_STATUSES if f" {s} " in f" {text} "), "")

    async def wait_row_status(self, company: str, status: str, timeout: int = 60_000) -> str:
        """Reload the list until the deal's row reads *status*; returns the last one read."""
        deadline = time.perf_counter() + timeout / 1000
        while True:
            seen = await self.row_status(company)
            if seen == status or time.perf_counter() >= deadline:
                return seen
            await self.page.wait_for_timeout(3_000)
            await self.page.reload()
            await self.wait_ready()
            await self.wait_deal_list_settled()
            await self.deal_row(company).wait_for(state="visible", timeout=30_000)

    async def drawer_text(self, company: str) -> str:
        return " ".join((await self.drawer(company).inner_text()).split())

    async def close_drawer(self, company: str) -> None:
        await self.click_on(
            self.drawer(company).get_by_role("button", name="Close"), "Close drawer"
        )
        await self.drawer(company).wait_for(state="hidden", timeout=10_000)

    async def wait_drawer_text(self, company: str, needle: str, timeout: int = 20_000) -> str:
        """Poll the drawer until *needle* shows (its sections load after it opens)."""
        deadline = time.perf_counter() + timeout / 1000
        text = await self.drawer_text(company)
        while needle not in text and time.perf_counter() < deadline:
            await self.page.wait_for_timeout(500)
            text = await self.drawer_text(company)
        return text

    async def resolve_conflict(self, company: str, *, decision: str, reasoning: str) -> None:
        """Open 'Resolve conflict', pick *decision* (a card title), write the reasoning, submit.

        The modal is addressed page-wide by its own copy, not as a role=dialog: the drawer
        is a dialog too and also says "Resolve conflict", so a dialog filter can pick it.
        """
        await self.wait_drawer_text(company, L.COMPETING_DEALS)
        await self.click_on(
            self.drawer(company).get_by_role("button", name=L.RESOLVE_OPEN_BUTTON, exact=True),
            L.RESOLVE_OPEN_BUTTON,
        )
        card = self.page.get_by_text(decision, exact=True).first
        await card.wait_for(state="visible", timeout=10_000)
        await self.click_on(card, f"Decision: {decision}")
        await self.fill_in(
            self.page.get_by_placeholder(L.RESOLVE_REASONING), reasoning, "Reasoning"
        )
        # By text, not role: the modal is not in the accessibility tree the role query walks
        # (probed 2026-10-23 — get_by_role never found it while the button was on screen).
        # Case-sensitive: the drawer's own "Resolve conflict" differs only in the "c".
        submit = self.page.locator(
            "button", has_text=re.compile(rf"^\s*{L.RESOLVE_SUBMIT}\s*$")
        ).last
        await self.click_on(submit, L.RESOLVE_SUBMIT)
        await card.wait_for(state="hidden", timeout=20_000)

    async def protection_text(self, company: str) -> str:
        """The drawer's 'Deal Protection' value ('Starts on approval' / '60 days left of 60 d …')."""
        text = await self.drawer_text(company)
        m = re.search(
            r"Deal Protection\s+(.*?)(?:\s+Registered by|\s+Notes|\s+Review Notes|$)", text
        )
        return m.group(1).strip() if m else ""

    async def approve_deal(self, company: str, notes: str) -> None:
        """As the assigned approver: write the review note, click 'Approve Deal'."""
        d = self.drawer(company)
        await self.fill_in(d.get_by_placeholder(L.REVIEW_NOTES_PLACEHOLDER), notes, "Review notes")
        await self.click_on(d.get_by_role("button", name=L.APPROVE_BUTTON), L.APPROVE_BUTTON)

    async def fill_won_details(
        self,
        company: str,
        *,
        actual_acv: int,
        website: str,
        industry: str,
        first_name: str,
        last_name: str,
        email: str,
        phone: str,
    ) -> None:
        """Fill the 'WON DETAILS — TENANT ADMIN' form of an approved deal."""
        d = self.drawer(company)
        await self.fill_in(
            d.get_by_placeholder(L.WON_ACTUAL_ACV), str(actual_acv), "Actual ACV ($)"
        )
        await self.fill_in(d.get_by_placeholder(L.WON_WEBSITE), website, "Company Website")
        await self.choose(
            d.get_by_text(L.WON_INDUSTRY_TRIGGER, exact=True).first,
            self.page.get_by_role("option", name=industry, exact=True).first,
            "Industry",
        )
        await self.fill_in(d.get_by_placeholder(L.WON_ADMIN_FIRST), first_name, "Admin First Name")
        await self.fill_in(d.get_by_placeholder(L.WON_ADMIN_LAST), last_name, "Admin Last Name")
        await self.fill_in(d.get_by_placeholder(L.WON_ADMIN_EMAIL), email, "Admin Email")
        await self.fill_in(d.get_by_placeholder(L.WON_ADMIN_PHONE), phone, "Admin Phone")

    async def mark_won(self, company: str, *, timeout: int = 20_000) -> dict | None:
        """Click Mark as Won → ``{status, url, body}`` of the deal write it sends, or None.

        None means the click sent no write at all (e.g. a client-side check stopped it).
        """
        try:
            async with self.page.expect_response(
                lambda r: "/sa/deals/" in r.url and r.request.method != "GET", timeout=timeout
            ) as info:
                await self.click_on(
                    self.drawer(company).get_by_role("button", name=L.MARK_WON_BUTTON),
                    L.MARK_WON_BUTTON,
                )
            resp = await info.value
        except PlaywrightTimeoutError:
            return None
        try:
            body = await resp.text()
        except Exception:  # noqa: BLE001 — body is evidence only
            body = ""
        return {"status": resp.status, "url": resp.url.split("?")[0], "body": body[:500]}

    # ── Row ⋮, Extend protection, mark-won approver, Mark as Lost, Reject ─────────

    async def row_action(self, company: str, item: str) -> list[str]:
        """Open the row's ⋮ menu, return its items, click *item* (the menu closes)."""
        await self.click_on(
            self.deal_row(company).get_by_role("button", name=L.ROW_ACTIONS),
            f"{L.ROW_ACTIONS} ({company})",
        )
        items = self.page.get_by_role("menuitem")
        await items.first.wait_for(state="visible", timeout=10_000)
        texts = [" ".join(t.split()) for t in await items.all_inner_texts()]
        await self.click_on(self.page.get_by_role("menuitem", name=item).first, item)
        return texts

    def modal(self, copy: str) -> Locator:
        """A dialog stacked on the page/drawer, found by its own copy (CSS, not ARIA)."""
        return self.page.locator("[role=dialog]").filter(has_text=copy).last

    def modal_button(self, copy: str, label: str) -> Locator:
        exact = re.compile(rf"^\s*{re.escape(label)}\s*$")
        return self.modal(copy).locator("button").filter(has_text=exact).last

    async def fill_extend(self, days: int, reasoning: str) -> None:
        dlg = self.modal(L.EXTEND_DIALOG)
        await dlg.wait_for(state="visible", timeout=10_000)
        await self.fill_in(dlg.get_by_placeholder(L.EXTEND_DAYS), str(days), "Days to add")
        await self.fill_in(dlg.locator("textarea").first, reasoning, "Extension reasoning")

    async def drawer_button_enabled(self, company: str, label: str) -> bool | None:
        """None when the drawer offers no such button, else whether it is enabled."""
        btn = self.drawer(company).get_by_role("button", name=label, exact=True)
        if not await btn.count():
            return None
        return await btn.first.is_enabled()

    async def mark_won_approver_options(self, company: str) -> list[str]:
        """Drawer → Assign approver → open slot 1's picker; return every option (left open)."""
        await self.click_on(
            self.drawer(company).get_by_role("button", name=L.MARK_WON_APPROVER_BUTTON),
            L.MARK_WON_APPROVER_BUTTON,
        )
        dlg = self.modal(L.MARK_WON_DIALOG)
        await dlg.wait_for(state="visible", timeout=10_000)
        await self.click_on(dlg.locator(L.MARK_WON_SLOT).first, "Mark-won approver slot 1")
        options = self.page.locator(L.PICKER_OPTION)
        await options.first.wait_for(state="visible", timeout=15_000)
        return [" ".join(t.split()) for t in await options.all_inner_texts() if t.strip()]

    async def pick_mark_won_approver(self, email: str) -> None:
        """Pick *email* in the open picker, then Assign."""
        await self.click_on(
            self.page.locator(L.PICKER_OPTION).filter(has_text=email).first, f"Pick {email}"
        )
        submit = self.modal_button(L.MARK_WON_DIALOG, L.MARK_WON_SUBMIT)
        await self.click_on(submit, L.MARK_WON_SUBMIT)
        await self.modal(L.MARK_WON_DIALOG).wait_for(state="hidden", timeout=15_000)

    async def mark_lost(self, company: str) -> None:
        await self.click_on(
            self.drawer(company).get_by_role("button", name=L.MARK_LOST_BUTTON),
            L.MARK_LOST_BUTTON,
        )

    async def reject_deal(self, company: str, notes: str) -> None:
        """As the assigned approver: write the review note, click 'Reject' (acts at once)."""
        d = self.drawer(company)
        await self.fill_in(d.get_by_placeholder(L.REVIEW_NOTES_PLACEHOLDER), notes, "Review notes")
        await self.click_on(
            d.get_by_role("button", name=L.REJECT_BUTTON, exact=True), L.REJECT_BUTTON
        )

    async def server_error_text(self) -> str:
        """Return the visible backend-defect banner text in <main>, or ''.

        Looks for the "Server Error" / "Invalid id" phrases in <main>. A non-empty
        return means the deal-list fetch failed — the queue shell rendered but its
        CONTENT is broken (a backend defect, not a test bug).
        """
        text = " ".join((await self._main().inner_text()).split())
        for phrase in L.SERVER_ERROR_TEXTS:
            if phrase.lower() in text.lower():
                idx = text.lower().find(phrase.lower())
                return text[idx : idx + 60]
        return ""
