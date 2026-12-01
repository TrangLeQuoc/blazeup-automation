"""Partner Portal — header controls and the Profile page (UI).

PARTNER_UI_PARTNER_PORTAL_SHELL_004  the language switch (EN ↔ Tiếng Việt) translates every
                                     page and survives a reload.
PARTNER_UI_PARTNER_PORTAL_SHELL_005  Logout from the avatar menu ends the session.
PARTNER_UI_PARTNER_PORTAL_SHELL_006  the Profile page shows the signed-in account as
                                     GET …/auth/me returns it.
PARTNER_UI_PARTNER_PORTAL_SHELL_007  an unknown URL shows the 404 page; Back returns to
                                     where the user came from, still signed in.

All three run on the shared channel account's own fresh session (each test logs in).
Read-only for the account: the language lives in the browser (localStorage "pp_lang") and
SHELL_004 puts English back even when it fails; Logout ends only this test's session.
"""

import pytest
from loguru import logger

from locators.blazeup.partner.partner_shell_locators import PartnerShellLocators as SL
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from pages.blazeup.partner.profile_page import ProfilePage
from utils.log_helper import async_step

_ROLE_LABEL = {"admin": "Admin", "sales": "Sales", "finance": "Finance", "viewer": "Viewer"}
_TYPE_LABEL = {"channel": "Channel", "referral": "Referral", "msp": "MSP"}


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_portal_shell_004(make_partner_page):
    """PARTNER_UI_PARTNER_PORTAL_SHELL_004: EN ↔ Tiếng Việt translates every page and persists.

    Steps 2–3 soft-collect so one run lists every page left untranslated.
    """
    shell = make_partner_page(PartnerShellPage)
    gaps: list[str] = []
    titles = SL.PAGE_TITLES
    try:
        async with async_step("[1/4] The portal starts in English") as s:
            s.check("<html lang>", "en", await shell.html_lang())
            s.check(
                "Dashboard title", "Dashboard", await shell.page_title("/dashboard", "Dashboard")
            )

        async with async_step(
            "[2/4] Choose Tiếng Việt → every page is in Vietnamese", soft=gaps
        ) as s:
            await shell.choose_language("Tiếng Việt")
            s.check("<html lang>", "vi", await shell.html_lang())
            s.check("stored choice", "vi", await shell.stored_language())
            for route, title in titles["vi"].items():
                s.check(f"{route} title", title, await shell.page_title(route, title))

        async with async_step("[3/4] A reload keeps Tiếng Việt", soft=gaps) as s:
            want = titles["vi"]["/dashboard"]
            s.check(
                "Dashboard title after reload", want, await shell.page_title("/dashboard", want)
            )
            s.check("<html lang>", "vi", await shell.html_lang())

        async with async_step("[4/4] Choose English → back to English, kept after a reload") as s:
            await shell.choose_language("English")
            s.check("<html lang>", "en", await shell.html_lang())
            s.check(
                "Deals title after reload",
                "Deal Pipeline",
                await shell.page_title("/deals", "Deal Pipeline"),
            )
    finally:
        # The choice lives in this browser only, but never leave the next step guessing.
        if await shell.html_lang() != "en":
            await shell.store_language("en")

    assert not gaps, "Language switch gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: EN ↔ Tiếng Việt translates every page and survives a reload")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_portal_shell_005(make_partner_page):
    """PARTNER_UI_PARTNER_PORTAL_SHELL_005: Logout ends the session — no page reopens without login.

    Step 3 soft-collects: Back must never show data (hard check) and should land on /login.
    """
    shell = make_partner_page(PartnerShellPage)
    gaps: list[str] = []
    # Two pages in the history, so Back after Logout returns to a PORTAL page (from a
    # single page, Back leaves the site for about:blank and proves nothing).
    await shell.page_title("/dashboard", "Dashboard")
    await shell.page_title("/deals", "Deal Pipeline")

    async with async_step("[1/4] The avatar menu offers Profile and Logout") as s:
        items = await shell.profile_menu_items()
        s.check("menu items", list(SL.PROFILE_MENU_ITEMS), items)

    async with async_step("[2/4] Logout → the login screen") as s:
        await shell.choose_profile_menu("Logout")
        s.check("on /login", True, await shell.wait_signed_out())
        s.check("session token cleared", False, await shell.session_token_present())
        served = shell.watch_data_api()

    async with async_step(
        "[3/4] Browser Back shows no portal data and returns to the login screen", soft=gaps
    ) as s:
        await shell.go_back()
        back_on_login = await shell.wait_signed_out()
        s.check("portal data served after Back", "<none>", served or "<none>", ok=not served)
        s.check(
            "back on /login",
            True,
            True
            if back_on_login
            else f"{shell.current_path()} · {await shell.visible_text() or '<blank page>'}",
            ok=back_on_login,
        )

    async with async_step("[4/4] Opening a page by URL asks for a login again") as s:
        for route in ("/dashboard", "/deals"):
            await shell.goto(route)
            s.check(f"{route} → /login", True, await shell.wait_signed_out())
        s.check("portal data served", "<none>", served or "<none>", ok=not served)

    assert not gaps, "Logout gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Logout ended the session")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_portal_shell_006(make_partner_page):
    """PARTNER_UI_PARTNER_PORTAL_SHELL_006: the Profile page shows the account /auth/me returns."""
    profile = make_partner_page(ProfilePage)

    async with async_step("Setup: open /profile and read the GET …/auth/me it loads with"):
        me = await profile.open_capturing_me()
        assert me.get("email"), f"precondition: /auth/me returned no account — {me}"

    async with async_step("[1/3] Name, email and tier badge match the account") as s:
        card = await profile.identity_text()
        name = f"{me.get('firstName', '')} {me.get('lastName', '')}".strip()
        badge = f"{str(me.get('tier', '')).capitalize()} Partner"
        for label, want in (("name", name), ("email", me["email"]), ("tier badge", badge)):
            s.check(label, want, want if want in card else card, ok=want in card)

    async with async_step("[2/3] Partner ID / Partner Name / Role / Type match the account") as s:
        s.check("Partner ID", me.get("partnerId"), await profile.tile("Partner ID"))
        s.check("Partner Name", me.get("partnerName"), await profile.tile("Partner Name"))
        s.check("Role", _ROLE_LABEL.get(me.get("role"), me.get("role")), await profile.tile("Role"))
        s.check("Type", _TYPE_LABEL.get(me.get("type"), me.get("type")), await profile.tile("Type"))

    async with async_step("[3/3] The 2FA card reflects the account's enrolment") as s:
        want = "Enabled" if me.get("mfaEnrolled") else "Disabled"
        s.check("Two-Factor Authentication", want, await profile.two_factor_status())

    logger.info("RESULT: the Profile page matches /auth/me for {}", me.get("email"))


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_partner_portal_shell_007(make_partner_page):
    """PARTNER_UI_PARTNER_PORTAL_SHELL_007: an unknown URL → 404 page; Back → the previous page."""
    shell = make_partner_page(PartnerShellPage)
    await shell.page_title("/dashboard", "Dashboard")

    async with async_step("[1/2] An unknown URL shows the 404 page, no portal content") as s:
        await shell.goto("/no-such-page-qa-auto")
        s.check(
            "404 message",
            SL.NOT_FOUND_TEXT,
            SL.NOT_FOUND_TEXT if await shell.not_found_shown() else "<not shown>",
        )
        s.check("portal sidebar", False, await shell.sidebar_shown())
        s.check("signed out", False, shell.signed_out())

    async with async_step("[2/2] Back returns to the page before, still signed in") as s:
        await shell.click_not_found_back()
        s.check("back on", "/dashboard", shell.current_path())
        # Read the page Back landed on — no extra reload (wait_ready fails fast on /login).
        await shell.wait_ready("dashboard")
        s.check("signed out", False, shell.signed_out())

    logger.info("RESULT: unknown URLs show the 404 page and Back returns")
