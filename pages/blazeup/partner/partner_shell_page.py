"""Partner Portal shell page object — sidebar navigation + load-state checks.

Mirrors ``pages/blazeup/admin/shell_page.py`` for the partner portal
(stgpartners.blazeup.ai). The portal is a micro-frontend host: the sidebar always
renders, each section's module is fetched dynamically and can fail. So the stable
surface to automate first is: navigate to a section, then assert it actually
rendered (READY_MARKER visible in <main>, fast-fail on the MFE error panel).

Usage::

    from pages.blazeup.partner.partner_shell_page import PartnerShellPage

    async def test_x(make_partner_page):
        shell = make_partner_page(PartnerShellPage)
        await shell.open("deals")
        await shell.wait_ready("deals")
"""

import contextlib
import re
import time

from loguru import logger
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeoutError
from playwright.async_api import expect

from locators.blazeup.partner.partner_shell_locators import PartnerShellLocators
from pages.base_page import BasePage


class PartnerShellPage(BasePage):
    """Actions for the Partner Portal sidebar shell."""

    SECTIONS = PartnerShellLocators.SECTIONS

    # -- navigation -----------------------------------------------------------

    async def open(self, section: str = "dashboard") -> None:
        """Navigate directly to a section by its route (default: Dashboard)."""
        meta = self._meta(section)
        await self.goto(meta["route"])

    async def ensure_sidebar_expanded(self, timeout: int = 10_000) -> None:
        """Expand the sidebar if collapsed (idempotent) so nav labels render.

        The portal sidebar defaults to COLLAPSED (icons only); in that state the
        nav labels aren't rendered, so click-by-label can't find them. Click the
        expand trigger only when it is present (i.e. currently collapsed).
        """
        trigger = self.page.locator(PartnerShellLocators.SIDEBAR_EXPAND_TRIGGER).first
        if await trigger.count() and await trigger.is_visible():
            logger.log("STEP", "Expand sidebar (was collapsed)")
            await trigger.click(timeout=timeout)
            await expect(trigger).to_have_count(0, timeout=timeout)

    async def click_nav(self, section: str) -> None:
        """Click a sidebar nav item by its key (expands the sidebar first)."""
        meta = self._meta(section)
        await self.ensure_sidebar_expanded()
        label = meta["label"]
        logger.log("STEP", "Click sidebar nav [{}]", label)
        link = self.page.get_by_role("link", name=label, exact=False).first
        await link.click(timeout=15_000)

    def nav_link(self, section: str):
        """Locator for a section's sidebar link, built from its declared route.

        Use this instead of writing ``aside a[href='/commissions']`` in a test: the
        route already lives in SECTIONS, so a route change is one edit here.
        Works while the sidebar is collapsed (the <a> is present, only its label is
        not) — unlike click_nav, which needs the labels expanded.
        """
        route = self._meta(section)["route"]
        return self.page.locator(f"{PartnerShellLocators.SIDEBAR} a[href='{route}']").first

    async def open_mobile_menu(self) -> None:
        """Mobile width: slide the off-canvas sidebar in via the top bar's 'Open menu'."""
        await self.click_on(
            self.page.get_by_role("button", name=PartnerShellLocators.MOBILE_MENU_NAME).first,
            PartnerShellLocators.MOBILE_MENU_NAME,
        )

    # -- shell chrome ---------------------------------------------------------
    # Present on every section, including a broken one. Proving the chrome rendered
    # is a different claim from proving a section rendered (marker_locator).

    def brand(self):
        """Locator for the portal brand (the BlazeUp logo) in the shell header."""
        name = PartnerShellLocators.BRAND_LOGO_NAME
        header = self.page.locator("header")
        return header.get_by_role("img", name=name).or_(header.get_by_label(name)).first

    def profile_button(self):
        """Locator for the profile-menu control in the shell chrome."""
        return self.page.get_by_role("button", name=PartnerShellLocators.PROFILE_BUTTON_NAME).first

    # -- readiness marker -----------------------------------------------------

    def _meta(self, section: str) -> dict[str, str]:
        meta = self.SECTIONS.get(section)
        if meta is None:
            raise KeyError(
                f"Unknown Partner Portal section '{section}'. "
                f"Valid keys: {', '.join(self.SECTIONS)}"
            )
        return meta

    def marker_text(self, section: str) -> str:
        """Return the READY_MARKER text (page title) for a section."""
        return self._meta(section)["marker"]

    def marker_locator(self, section: str):
        """Locator for a section's READY_MARKER, scoped to <main>.

        Scoped to <main> on purpose: the sidebar + top bar always render (even on
        a failed module), so a page-title match outside <main> would give a false
        "loaded". Matching the title text inside <main> proves the section's own
        module rendered.
        """
        marker = self.marker_text(section)
        return self.page.locator(PartnerShellLocators.MAIN).get_by_text(marker, exact=True).first

    def signed_out(self) -> bool:
        """True when the portal has bounced us to the login screen.

        Cheap (reads the current URL, no round trip) and unambiguous. Used to tell an
        expired SESSION apart from a page that failed to render — the two look
        identical to a readiness wait, and the shared partner session (one login for
        each test logs in afresh, see ``partner_authenticated_page``) is what expires.
        """
        return PartnerShellLocators.is_login_url(self.page.url)

    async def wait_signed_out(self, timeout: int = 20_000, poll_ms: int = 300) -> bool:
        """Poll until the portal bounces to the login screen; False if it never does."""
        deadline = time.perf_counter() + timeout / 1000
        while not self.signed_out():
            if time.perf_counter() >= deadline:
                return False
            await self.page.wait_for_timeout(poll_ms)
        return True

    # -- header: language + profile menu -------------------------------------

    def _header(self):
        return self.page.locator("header").first

    async def choose_language(self, name: str) -> None:
        """Pick *name* ('English' / 'Tiếng Việt') in the header language menu."""
        button = self._header().get_by_role(
            "button", name=re.compile(PartnerShellLocators.LANGUAGE_BUTTON_RE)
        )
        await self.click_on(button.first, "Language")
        await self.click_on(
            self.page.get_by_role("option", name=name, exact=True).first, f"Language · {name}"
        )
        code = PartnerShellLocators.LANGUAGES[name]
        await self.page.wait_for_function(f"() => document.documentElement.lang === '{code}'")
        await self._quiet()

    async def _quiet(self, timeout: int = 10_000) -> None:
        """Let in-flight requests finish before a full navigation.

        The portal rotates its single-use refresh token on reload; reloading while a
        refresh is still in flight dropped the session (SHELL_004, 2026-10-30) — a user
        does not navigate within milliseconds of a click, so the test does not either.
        """
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=timeout)

    async def html_lang(self) -> str:
        return await self.page.evaluate("() => document.documentElement.lang")

    async def store_language(self, code: str) -> None:
        """Set the stored language directly (cleanup — the UI way is ``choose_language``)."""
        key = PartnerShellLocators.LANGUAGE_STORAGE_KEY
        await self.page.evaluate(f"() => localStorage.setItem('{key}', '{code}')")

    async def stored_language(self) -> str | None:
        key = PartnerShellLocators.LANGUAGE_STORAGE_KEY
        return await self.page.evaluate(f"() => localStorage.getItem('{key}')")

    async def page_title(self, route: str, expected: str, timeout: int = 45_000) -> str:
        """Open *route*; return *expected* once <main> shows it, else what the page shows.

        Pages do not share a heading tag (the title sits in a breadcrumb + h1/h3), so the
        title is matched as the opening text of <main>. A bounce to /login returns
        '<signed out>' at once instead of waiting out *timeout*.
        """
        await self._quiet()
        await self.goto(route)
        main = self.page.locator(PartnerShellLocators.MAIN).first
        head = ""
        deadline = time.perf_counter() + timeout / 1000
        while time.perf_counter() < deadline:
            if self.signed_out():
                return "<signed out>"
            if await main.count():
                head = " ".join((await main.inner_text()).split())[:80]
                if head.startswith(expected) or f" {expected} " in f" {head} ":
                    return expected
            await self.page.wait_for_timeout(300)
        return head or "<nothing rendered>"

    async def profile_menu_items(self) -> list[str]:
        """Open the avatar menu and return its item labels (menu left open)."""
        await self.click_on(
            self._header().get_by_role("button", name=PartnerShellLocators.PROFILE_BUTTON_NAME),
            "Open profile menu",
        )
        items = self.page.get_by_role("option").or_(self.page.get_by_role("menuitem"))
        await items.first.wait_for(state="visible", timeout=10_000)
        return [" ".join(t.split()) for t in await items.all_inner_texts()]

    async def choose_profile_menu(self, item: str) -> None:
        """Click *item* in the (open) avatar menu."""
        option = self.page.get_by_role("option", name=item, exact=True).or_(
            self.page.get_by_role("menuitem", name=item, exact=True)
        )
        await self.click_on(option.first, f"Profile menu · {item}")

    def watch_data_api(self) -> list[str]:
        """Start recording portal DATA responses that succeeded; returns the live list.

        Each entry is ``"<status> <path>"`` for a 2xx from …/partner/portal|directory/… —
        while signed out, any entry is data served to a visitor without a session.
        """
        served: list[str] = []
        data_re = re.compile(PartnerShellLocators.DATA_API_RE)

        def on_response(resp) -> None:
            if data_re.search(resp.url) and 200 <= resp.status < 300:
                served.append(f"{resp.status} {resp.url.split('?')[0].split('.ai', 1)[-1]}")

        self.page.on("response", on_response)
        return served

    async def not_found_shown(self, timeout: int = 15_000) -> bool:
        """True once the 404 page ('The page you are looking for does not exist.') shows."""
        text = self.page.get_by_text(PartnerShellLocators.NOT_FOUND_TEXT, exact=True).first
        with contextlib.suppress(PlaywrightTimeoutError):
            await text.wait_for(state="visible", timeout=timeout)
        return await text.is_visible()

    async def sidebar_shown(self) -> bool:
        return await self.page.locator(PartnerShellLocators.SIDEBAR).first.is_visible()

    async def sidebar_state(self) -> dict:
        """The sidebar as the user sees it.

        ``state`` (data-state collapsed/expanded), ``width`` (px), ``labels`` (nav text
        shown), ``names`` (each link's accessible name — what a screen reader announces,
        icons included) and ``current`` (the href marked aria-current=page).
        """
        return await self.page.locator(PartnerShellLocators.SIDEBAR).first.evaluate(
            """a => {
                const links = [...a.querySelectorAll('a[href]')];
                return {
                    state: a.getAttribute('data-state'),
                    width: Math.round(a.getBoundingClientRect().width),
                    labels: links.map(x => (x.innerText || '').trim()).filter(Boolean),
                    names: links.map(x => (x.getAttribute('aria-label') || x.innerText || '').trim()),
                    current: (links.find(x => x.getAttribute('aria-current') === 'page') || {})
                        .getAttribute?.('href') || null,
                };
            }"""
        )

    def sidebar_toggle(self, name: str):
        """The sidebar button by its current name ('Expand sidebar' / 'Collapse sidebar')."""
        return self.page.get_by_role("button", name=name, exact=True).first

    async def toggle_sidebar(self, name: str) -> None:
        """Click the sidebar button named *name* and wait for the width to settle."""
        want = "expanded" if name == PartnerShellLocators.SIDEBAR_EXPAND_NAME else "collapsed"
        await self.click_on(self.sidebar_toggle(name), name)
        aside = self.page.locator(f"{PartnerShellLocators.SIDEBAR}[data-state='{want}']").first
        await aside.wait_for(state="attached", timeout=10_000)
        await self.page.wait_for_timeout(300)  # 150 ms width transition

    async def click_sidebar_link(self, name: str) -> None:
        """Click a nav link by its accessible name (label or icon), then wait for the page."""
        link = self.page.locator(PartnerShellLocators.SIDEBAR).get_by_role("link", name=name)
        before = self.page.url
        await self.click_on(link.first, f"Sidebar · {name}")
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_url(lambda url: url != before, timeout=15_000)

    async def main_left(self) -> int:
        """Left edge of <main> in px — below the sidebar width means the sidebar covers it."""
        return await self.page.locator(PartnerShellLocators.MAIN).first.evaluate(
            "m => Math.round(m.getBoundingClientRect().left)"
        )

    # -- colour theme ---------------------------------------------------------

    async def theme(self) -> dict:
        """``mode`` (light/dark class on <html>), ``stored`` (localStorage) and ``background``."""
        key = PartnerShellLocators.THEME_STORAGE_KEY
        return await self.page.evaluate(
            f"""() => ({{
                mode: ['dark', 'light'].find(c => document.documentElement.classList.contains(c))
                    || null,
                stored: localStorage.getItem('{key}'),
                background: getComputedStyle(document.body).backgroundColor,
            }})"""
        )

    async def store_theme(self, mode: str) -> None:
        """Set the stored theme directly (cleanup — the UI way is the sign-in page switch)."""
        key = PartnerShellLocators.THEME_STORAGE_KEY
        await self.page.evaluate(f"() => localStorage.setItem('{key}', '{mode}')")

    async def click_not_found_back(self) -> None:
        # The 404 page still refreshes the session after its text shows; leaving it while
        # that single-use token refresh is in flight dropped the session (SHELL_007,
        # 2026-11-01) — the same race as SHELL_004. Let the page go quiet first.
        await self._quiet()
        before = self.page.url
        await self.click_on(
            self.page.get_by_role("button", name=PartnerShellLocators.NOT_FOUND_BACK, exact=True),
            "404 · Back",
        )
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_url(lambda url: url != before, timeout=10_000)

    async def go_back(self) -> None:
        """Browser Back. A page that redirects while Back is committing aborts that
        navigation (net::ERR_ABORTED) — the redirect is what the caller checks next."""
        logger.log("STEP", "Browser Back")
        with contextlib.suppress(PlaywrightTimeoutError, PlaywrightError):
            await self.page.go_back(wait_until="commit", timeout=15_000)

    def current_path(self) -> str:
        return "/" + self.page.url.split("://", 1)[-1].split("/", 1)[-1].split("?")[0]

    async def visible_text(self, limit: int = 120) -> str:
        """The page's visible text, whitespace-collapsed and cut to *limit* ('' if blank)."""
        text = await self.page.locator(PartnerShellLocators.BODY).inner_text()
        return " ".join(text.split())[:limit]

    async def session_token_present(self) -> bool:
        key = PartnerShellLocators.SESSION_TOKEN_KEY
        return bool(await self.page.evaluate(f"() => sessionStorage.getItem('{key}')"))

    async def wait_signed_in(self, timeout: int = 30_000, poll_ms: int = 300) -> bool:
        """Poll until the portal leaves the login screen; False if it never does."""
        deadline = time.perf_counter() + timeout / 1000
        while self.signed_out():
            if time.perf_counter() >= deadline:
                return False
            await self.page.wait_for_timeout(poll_ms)
        return True

    async def wait_ready(self, section: str, timeout: int = 90_000, poll_ms: int = 500) -> None:
        """Wait until a section is READY, distinguishing 'broken' from 'slow'.

        Polls three signals: bounced to the login screen → raise IMMEDIATELY (the
        session is gone, the page never had a chance); the MFE error panel ("Something
        went wrong") → raise IMMEDIATELY (broken, no point waiting); and the section's
        READY_MARKER visible in <main> → return. Only if none happens within *timeout*
        does it raise "did not render". The large timeout protects slow staging cold
        loads; a broken page is still reported in ~1-2 s because the other signals are
        polled every ``poll_ms``.

        Why the login check earns its place: 21 partner TCs share ONE cached session.
        Without it, an expired session makes every one of them sit out the full 90 s and
        then blame the page — 21 x 90 s of misdirection from a single root cause.
        """
        marker = self.marker_text(section)
        logger.log(
            "STEP",
            "Wait ready [{}] = marker '{}' in <main> (fast-fail on login redirect / error panel)",
            section,
            marker,
        )
        marker_loc = self.marker_locator(section)
        error_loc = self.page.locator(PartnerShellLocators.ERROR_PANEL).first
        deadline = time.perf_counter() + timeout / 1000
        while True:
            if self.signed_out():
                raise AssertionError(
                    f"Partner Portal section '{section}' is not authenticated: the portal "
                    f"redirected to '{self.page.url}'. The SHARED partner session (one login "
                    "per run) is no longer valid — expired, or invalidated server-side. This is "
                    "a session problem, NOT a defect in this page. The run log line 'shared "
                    "partner session age' above says how old the session was."
                )
            if await error_loc.is_visible():
                raise AssertionError(
                    f"Partner Portal section '{section}' failed to load: the MFE error panel "
                    f"('Something went wrong') is visible. Deploy/MFE issue, not a test bug."
                )
            if await marker_loc.is_visible():
                return
            if time.perf_counter() >= deadline:
                raise AssertionError(
                    f"Partner Portal section '{section}' did not render within {timeout} ms: "
                    f"its page title '{marker}' never became visible in <main>."
                )
            await self.page.wait_for_timeout(poll_ms)

    async def assert_content_loaded(self, section: str, settle_timeout: int = 8_000) -> None:
        """After the shell is READY, assert the page's CONTENT loaded (no error banner).

        The READY_MARKER (page title) renders even when the section's data fetch
        fails, showing a banner like "Failed to load your apps." — so wait_ready
        (marker + no MFE panel) can pass on a page whose content is actually broken.
        This waits for the fetches to settle (network idle), then fails if any
        CONTENT_ERROR_TEXTS phrase is visible in <main>.
        """
        # a page that keeps polling never idles — check the banner anyway on timeout
        with contextlib.suppress(PlaywrightTimeoutError):
            await self.page.wait_for_load_state("networkidle", timeout=settle_timeout)
        text = (await self.page.locator(PartnerShellLocators.MAIN).inner_text()).lower()
        for phrase in PartnerShellLocators.CONTENT_ERROR_TEXTS:
            if phrase.lower() in text:
                raise AssertionError(
                    f"Partner Portal section '{section}' rendered its shell but the CONTENT "
                    f"failed to load: banner '{phrase}' is visible in <main>. Data-fetch/backend "
                    f"issue for this page — confirm with BE."
                )
        logger.log("STEP", "Content OK [{}] (no error banner)", section)

    # -- text snapshots + phrase checks ---------------------------------------

    async def main_text(self) -> str:
        """Whitespace-normalised text of <main> — the section's OWN content."""
        return " ".join((await self.page.locator(PartnerShellLocators.MAIN).inner_text()).split())

    async def page_text(self) -> str:
        """Whitespace-normalised text of the whole page, chrome included.

        Only for things that can render OUTSIDE <main> — a toast, for instance.
        Prefer main_text(): the chrome is always present, so a page-wide match can
        pass on a section that never rendered.
        """
        return " ".join((await self.page.locator(PartnerShellLocators.BODY).inner_text()).split())

    async def error_phrases_found(self, phrases=None) -> list[str]:
        """Return which of *phrases* are present anywhere on the page (default: auth).

        Page-wide on purpose — an authorization banner renders outside <main>. For a
        section's CONTENT load failure use assert_content_loaded() instead, which is
        scoped to <main> and carries the "confirm with BE" wording.
        """
        found = []
        for phrase in phrases if phrases is not None else PartnerShellLocators.AUTH_ERROR_TEXTS:
            if await self.page.get_by_text(phrase, exact=False).count():
                found.append(phrase)
        return found

    async def horizontal_overflow_px(self) -> int:
        """Return how many px the page content overflows the viewport horizontally.

        0 (or a tiny scrollbar allowance) = responsive/no horizontal scroll; a large
        positive value means the layout does not fit the viewport width (content is
        cut off / needs sideways scrolling) — a responsive-layout defect on mobile.
        """
        return await self.page.evaluate(
            "() => document.documentElement.scrollWidth - window.innerWidth"
        )

    async def visible_nav_link_count(self) -> int:
        """Return the number of sidebar/nav links currently visible (nav is usable)."""
        return await self.page.evaluate(
            "() => Array.from(document.querySelectorAll('aside a[href], nav a[href]'))"
            ".filter(a => a.offsetParent !== null).length"
        )

    async def nav_hrefs(self) -> list[str]:
        """Return all sidebar/nav hrefs (to check the partner nav set / no SA-only routes)."""
        return await self.page.evaluate(
            "() => Array.from(document.querySelectorAll('aside a[href], nav a[href]'))"
            ".map(a => a.getAttribute('href'))"
        )
