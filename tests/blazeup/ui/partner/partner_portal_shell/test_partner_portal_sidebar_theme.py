"""Partner Portal — sidebar collapse / expand and the colour theme (UI).

PARTNER_UI_PARTNER_PORTAL_SHELL_008  the sidebar starts collapsed (named icons), expands to
                                     labels, navigates from either state and collapses back.
PARTNER_UI_PARTNER_PORTAL_SHELL_009  dark mode switched on at sign-in survives a reload, is
                                     kept after signing in, and switches back to light.

Read-only for the account: both settings live in this browser only (the theme in
localStorage "theme_mode", the sidebar in page state). SHELL_009 puts light back even when
it fails.
"""

import contextlib
import re

import pytest
from loguru import logger

from locators.blazeup.partner.partner_shell_locators import PartnerShellLocators as SL
from pages.blazeup.partner.login_page import PartnerLoginPage
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from utils.helpers import require_credentials
from utils.log_helper import async_step

_WHITE = "rgb(255, 255, 255)"


def _is_dark(css_color: str) -> bool:
    """True for a dark background (each RGB channel under 80)."""
    rgb = [int(n) for n in re.findall(r"\d+", css_color or "")[:3]]
    return len(rgb) == 3 and max(rgb) < 80


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_portal_shell_008(make_partner_page):
    """PARTNER_UI_PARTNER_PORTAL_SHELL_008: the sidebar collapses / expands and navigates in both states.

    Steps soft-collect so one run lists every sidebar gap.
    """
    shell = make_partner_page(PartnerShellPage)
    gaps: list[str] = []
    labels = list(SL.NAV_LABELS)
    widths = SL.SIDEBAR_WIDTH
    await shell.page_title("/dashboard", "Dashboard")

    async with async_step(
        "[1/4] Starts collapsed: icons only, each still named, 'Expand sidebar'", soft=gaps
    ) as s:
        side = await shell.sidebar_state()
        s.check("state", "collapsed", side["state"])
        s.check("width (px)", widths["collapsed"], side["width"])
        s.check("labels shown", "<none>", side["labels"] or "<none>", ok=not side["labels"])
        s.check("icon names", labels, side["names"])
        await s.check_visible(
            "'Expand sidebar' button", shell.sidebar_toggle(SL.SIDEBAR_EXPAND_NAME)
        )

    async with async_step(
        "[2/4] Expand → labels shown, 240 px, page pushed aside, 'Collapse sidebar'", soft=gaps
    ) as s:
        await shell.toggle_sidebar(SL.SIDEBAR_EXPAND_NAME)
        side = await shell.sidebar_state()
        s.check("state", "expanded", side["state"])
        s.check("width (px)", widths["expanded"], side["width"])
        s.check("labels shown", labels, side["labels"])
        left = await shell.main_left()
        s.check("page left edge (px)", f">= {side['width']}", left, ok=left >= side["width"])
        await s.check_visible(
            "'Collapse sidebar' button", shell.sidebar_toggle(SL.SIDEBAR_COLLAPSE_NAME)
        )

    async with async_step(
        "[3/4] Click the 'Commissions' label → that page, marked current", soft=gaps
    ) as s:
        await shell.click_sidebar_link("Commissions")
        s.check("path", "/commissions", shell.current_path())
        s.check("current item", "/commissions", (await shell.sidebar_state())["current"])
        s.check("page title", "Commissions", await shell.page_title("/commissions", "Commissions"))

    async with async_step(
        "[4/4] Collapse → icons again; clicking the 'Deals' icon opens Deals", soft=gaps
    ) as s:
        # A nav click closes the expanded sidebar (probed 2026-11-02): open it to collapse it.
        await shell.ensure_sidebar_expanded()
        await shell.toggle_sidebar(SL.SIDEBAR_COLLAPSE_NAME)
        side = await shell.sidebar_state()
        s.check("state", "collapsed", side["state"])
        s.check("width (px)", widths["collapsed"], side["width"])
        await shell.click_sidebar_link("Deals")
        s.check("path", "/deals", shell.current_path())
        s.check("current item", "/deals", (await shell.sidebar_state())["current"])

    assert not gaps, "Sidebar gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the sidebar collapses / expands and navigates from both states")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_portal_shell_009(settings, open_partner_session):
    """PARTNER_UI_PARTNER_PORTAL_SHELL_009: dark mode persists through a reload and the sign-in.

    The switch lives on the sign-in page only, so the test signs in itself (shared channel
    account + 2FA) in a fresh browser. Steps 2–4 soft-collect.
    """
    pbase = str(settings.partner_base_url).rstrip("/")
    email, password = require_credentials(
        settings.partner_channel_email, settings.partner_channel_password
    )
    gaps: list[str] = []

    async with open_partner_session("_theme") as page:
        login = PartnerLoginPage(page, pbase)
        shell = PartnerShellPage(page, pbase)
        try:
            async with async_step("[1/5] The sign-in page starts light") as s:
                await login.open()
                await login.wait_form()
                theme = await shell.theme()
                s.check("<html> mode", "light", theme["mode"])
                s.check("background", _WHITE, theme["background"])
                await s.check_visible("'Switch to dark mode'", login.theme_switch("dark"))

            async with async_step(
                "[2/5] 'Switch to dark mode' → dark page, choice stored", soft=gaps
            ) as s:
                await login.switch_theme("dark")
                theme = await shell.theme()
                s.check("<html> mode", "dark", theme["mode"])
                s.check("stored", "dark", theme["stored"])
                s.check(
                    "background", "<dark>", theme["background"], ok=_is_dark(theme["background"])
                )
                await s.check_visible("'Switch to light mode'", login.theme_switch("light"))

            async with async_step("[3/5] A reload keeps dark mode", soft=gaps) as s:
                await page.reload()
                await login.wait_form()
                theme = await shell.theme()
                s.check("<html> mode", "dark", theme["mode"])
                s.check(
                    "background", "<dark>", theme["background"], ok=_is_dark(theme["background"])
                )

            async with async_step("[4/5] Sign in (+ 2FA) → the portal is dark too", soft=gaps) as s:
                await login.login(email, password, totp_secret=settings.partner_channel_totp_secret)
                assert await shell.wait_signed_in(), "the sign-in did not leave /login"
                await shell.wait_ready("dashboard")
                theme = await shell.theme()
                s.check("<html> mode", "dark", theme["mode"])
                s.check(
                    "background", "<dark>", theme["background"], ok=_is_dark(theme["background"])
                )

            async with async_step(
                "[5/5] Logout → 'Switch to light mode' → light again, kept after a reload"
            ) as s:
                await shell.profile_menu_items()
                await shell.choose_profile_menu("Logout")
                assert await shell.wait_signed_out(), "Logout did not reach /login"
                await login.wait_form()
                await login.switch_theme("light")
                await page.reload()
                await login.wait_form()
                theme = await shell.theme()
                s.check("<html> mode", "light", theme["mode"])
                s.check("stored", "light", theme["stored"])
                s.check("background", _WHITE, theme["background"])
        finally:
            # This browser only, but never leave the next step on a dark page.
            with contextlib.suppress(Exception):
                if (await shell.theme())["stored"] != "light":
                    await shell.store_theme("light")

    assert not gaps, "Dark mode gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: dark mode survives a reload and the sign-in; light comes back")
