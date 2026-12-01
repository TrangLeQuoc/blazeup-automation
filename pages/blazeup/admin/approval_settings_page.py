"""SA Approval Settings page object (Partners / Approval Settings, /partners/approval-settings).

Probed live 2026-11-06: one form with three sections — "Partner applications", "Deal
registrations" (plus Default conflict resolver / Default mark-won approver) and "Commission
payouts". Each section has a "Required approvers" number input and approver slots labelled
"Change approver <n> (<name>)" / "Remove <name>"; a slot opens the shared SA-user picker
(``ul[role=listbox] [role=option]``, "<initial> <name> <email>"). Discard / Save sit at the
top and stay disabled until something changed. The settings are GLOBAL — a test restores them.
"""

import re

from playwright.async_api import Locator

from pages.base_page import BasePage

ROUTE = "/partners/approval-settings"
TITLE = "Approval Settings"
SECTIONS = ("Partner applications", "Deal registrations", "Commission payouts")
PICKER_OPTION = "ul[role=listbox] [role=option]"
SLOT_RE = r"Change approver (\d+) \((.*)\)"


class ApprovalSettingsPage(BasePage):
    """Reads and edits the approval-chain defaults."""

    async def open(self, timeout: int = 45_000) -> None:
        await self.goto(ROUTE)
        await self.page.locator("main input[type=number]").first.wait_for(
            state="visible", timeout=timeout
        )
        await self.page.wait_for_timeout(800)

    def section(self, title: str) -> Locator:
        """The block of one section: the nearest container of its title holding a number input."""
        return (
            self.page.locator("main")
            .get_by_text(title, exact=True)
            .first.locator("xpath=ancestor::*[.//input[@type='number']][1]")
        )

    async def required(self, title: str) -> int:
        return int(await self.section(title).locator("input[type=number]").first.input_value())

    async def set_required(self, title: str, count: int) -> None:
        await self.fill_in(
            self.section(title).locator("input[type=number]").first,
            str(count),
            f"{title}: Required approvers",
        )

    async def approver_names(self, title: str) -> list[str]:
        """Names in the section's approver slots, in slot order (from the slot labels)."""
        labels = (
            await self.section(title)
            .locator("button[aria-label^='Change approver']")
            .evaluate_all("els => els.map(e => e.getAttribute('aria-label'))")
        )
        return [m.group(2) for lbl in labels if (m := re.match(SLOT_RE, lbl or ""))]

    async def change_approver(self, title: str, slot: int, email: str) -> None:
        """Open slot *slot* of *title* and pick the SA user with *email*."""
        await self.click_on(
            self.section(title).locator(f"button[aria-label^='Change approver {slot} ']").first,
            f"{title}: approver {slot}",
        )
        options = self.page.locator(PICKER_OPTION)
        await options.first.wait_for(state="visible", timeout=15_000)
        await self.click_on(options.filter(has_text=email).first, f"Pick {email}")
        await self.page.wait_for_timeout(500)

    def _top_button(self, label: str) -> Locator:
        return self.page.locator("main").get_by_role("button", name=label, exact=True).first

    async def save_enabled(self) -> bool:
        return await self._top_button("Save").is_enabled()

    async def discard_enabled(self) -> bool:
        return await self._top_button("Discard").is_enabled()

    async def save(self) -> None:
        await self.click_on(self._top_button("Save"), "Save")
        await self.page.wait_for_timeout(1_500)

    async def discard(self) -> None:
        await self.click_on(self._top_button("Discard"), "Discard")
        await self.page.wait_for_timeout(800)
