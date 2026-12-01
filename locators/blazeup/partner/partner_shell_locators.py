"""Selectors for the Partner Portal (stgpartners.blazeup.ai) left-nav shell.

Like the SA Dashboard, the partner portal is a micro-frontend host: the sidebar
(<aside>) + top bar always render, while each section's content module is fetched
dynamically. So the stable surface to automate first is: navigate to a section,
then assert its content actually rendered (its page-title READY_MARKER visible in
<main>, no error panel).

Route map + markers discovered/validated against the LIVE staging DOM
(2026-07-23, logged in as the configured channel-partner user): the primary
sidebar has exactly 5 nav items. Their routes + rendered page titles are below.
Re-verify here if the portal nav changes.
"""


class PartnerShellLocators:
    """Partner Portal shell: sidebar nav links + global error/loading state."""

    # ── Error / loading state (MFE "Something went wrong" panel) ──────────────
    ERROR_PANEL = ":text('Something went wrong')"
    ERROR_DETAIL = ":text('Failed to fetch dynamically imported module')"

    # ── Content-level load error (data fetch failed) ──────────────────────────
    # DISTINCT from the MFE ERROR_PANEL: the section heading (READY_MARKER) still
    # renders while the page's DATA fails to load, showing a red banner like
    # "Failed to load your apps. Please refresh and try again." So marker-readiness
    # alone is NOT enough — a healthy page must ALSO show none of these phrases in
    # <main>. Kept to explicit failure phrasing (not the bare word "error") so a
    # valid empty-state (e.g. "0 apps submitted") is never mis-flagged.
    CONTENT_ERROR_TEXTS = (
        "Failed to load",
        "Please refresh and try again",
        "Something went wrong",
    )

    # ── Authorization / global failure phrases ────────────────────────────────
    # A THIRD list, deliberately separate from CONTENT_ERROR_TEXTS — they differ in
    # both WHAT they mean and WHERE they are checked:
    #   CONTENT_ERROR_TEXTS : a section's data fetch failed  -> checked inside <main>
    #                         (PartnerShellPage.assert_content_loaded)
    #   AUTH_ERROR_TEXTS    : the user is not allowed to see the page -> checked
    #                         PAGE-WIDE, because an auth banner renders outside <main>
    # Not merged on purpose: "Failed to load" on the dashboard is a data defect for
    # that page, while "403" is an access-control problem — different verdicts, and
    # merging would silently change what each existing test fails on. Both lists live
    # here so adding a phrase is one edit, in one place.
    AUTH_ERROR_TEXTS = (
        "Something went wrong",
        "not authorized",
        "Unauthorized",
        "403",
        "Access denied",
    )

    # ── Main content region ───────────────────────────────────────────────────
    # The sidebar/top bar always render; to prove a *section* rendered we look for
    # its title text scoped to <main>, never the always-present chrome.
    MAIN = "main"
    BODY = "body"

    # ── Sidebar (collapsed by default, icons only; expand to see labels) ──────
    # The trigger toggles a button whose accessible name is "Expand sidebar"
    # (collapsed) / "Collapse sidebar" (expanded).
    SIDEBAR = "aside"
    SIDEBAR_EXPAND_TRIGGER = "button[aria-label='Expand sidebar']"
    # Probed 2026-11-02: <aside data-state="collapsed|expanded">, 48 px wide collapsed (icon
    # links named by aria-label) and 240 px expanded (labels shown, <main> pushed right to
    # 240 px). It closes again after a nav click and on reload.
    SIDEBAR_EXPAND_NAME = "Expand sidebar"
    SIDEBAR_COLLAPSE_NAME = "Collapse sidebar"
    SIDEBAR_WIDTH = {"collapsed": 48, "expanded": 240}
    NAV_LABELS = ("Dashboard", "Deals", "Commissions", "My Clients", "Team", "Resources")
    # Mobile (375 px, probed 2026-11-03): the sidebar is off-canvas; the top bar's
    # "Open menu" button slides it in, and it closes again after a nav tap.
    MOBILE_MENU_NAME = "Open menu"

    # ── Colour theme (probed 2026-11-02) ──────────────────────────────────────
    # The mode is a class on <html> ("light" / "dark") kept in localStorage "theme_mode";
    # the switch is on the sign-in page only (none in the signed-in header or Profile).
    THEME_STORAGE_KEY = "theme_mode"
    THEMES = ("light", "dark")

    # ── Signed-out signal ─────────────────────────────────────────────────────
    # The portal sends an unauthenticated request to /login. A section's readiness
    # wait uses this to fail FAST with the real reason instead of burning its full
    # 90 s timeout on "the page did not render" while a login form is on screen.
    LOGIN_ROUTE = "/login"

    @staticmethod
    def is_login_url(url: str | None) -> bool:
        """True when *url* is the portal's login screen.

        Kept here, as a pure string test, so it is covered by the framework selftests —
        `locators/` imports nothing, while anything in `pages/` needs Playwright and the
        selftest job deliberately does not install it.

        Matches the login PATH only, and only as a whole segment: a section route that
        merely CONTAINS the word (say `/deals?ref=login-flow`, or a hypothetical
        `/logins`) must not read as signed-out. A purely client-side guard that renders
        the login form WITHOUT changing the URL would slip past this — there is no
        evidence the portal does that, and probing the DOM for a password field would
        mis-fire on any legitimate password screen.
        """
        if not url:
            return False
        path = url.split("?", 1)[0].split("#", 1)[0]
        return path.rstrip("/").endswith(PartnerShellLocators.LOGIN_ROUTE)

    # ── Shell chrome (renders on every section, even a broken one) ────────────
    # Asserting on these proves the SHELL loaded; it says nothing about the section,
    # which is exactly why section readiness uses SECTIONS[...]["marker"] in <main>.
    # The header lost its "PARTNER PORTAL" text (2026-10-22); it now shows the BlazeUp
    # logo (accessible name "BlazeUp") + a "PARTNER" badge. The logo is the brand.
    BRAND_TEXT = "PARTNER PORTAL"  # pre-2026-10-22 wording (gone)
    BRAND_LOGO_NAME = "BlazeUp"
    PROFILE_BUTTON_NAME = "Open profile menu"

    # ── Header controls (probed 2026-10-30) ───────────────────────────────────
    # Profile menu = "Profile" + "Logout". The language button (accessible name
    # "Language", visible text EN / VI) opens role=option items; the choice is kept in
    # localStorage "pp_lang" and mirrored on <html lang>.
    PROFILE_MENU_ITEMS = ("Profile", "Logout")
    LANGUAGE_BUTTON_RE = r"^(Language|Ngôn ngữ|EN|VI)$"
    LANGUAGES = {"English": "en", "Tiếng Việt": "vi"}
    LANGUAGE_STORAGE_KEY = "pp_lang"
    # Session token the portal keeps in sessionStorage (see partner-portal auth notes).
    SESSION_TOKEN_KEY = "pp_refresh_token"
    # Page titles per language (first heading in <main>), probed live 2026-10-30.
    PAGE_TITLES = {
        "en": {
            "/dashboard": "Dashboard",
            "/deals": "Deal Pipeline",
            "/commissions": "Commissions",
            "/clients": "My Clients",
            "/team": "Team",
            "/resources": "Resources",
            "/profile": "Profile",
        },
        "vi": {
            "/dashboard": "Tổng quan",
            "/deals": "Danh sách giao dịch",
            "/commissions": "Hoa hồng",
            "/clients": "Khách hàng của tôi",
            "/team": "Nhóm",
            "/resources": "Tài nguyên",
            "/profile": "Hồ sơ",
        },
    }
    # Every signed-in route, for "a signed-out visitor is sent to /login" checks.
    PROTECTED_ROUTES = (
        "/dashboard",
        "/deals",
        "/commissions",
        "/clients",
        "/team",
        "/resources",
        "/profile",
    )
    # Unknown route (probed 2026-11-01): a bare page — no sidebar/header — "404", "The page
    # you are looking for does not exist." and a "Back" button that goes back in history.
    NOT_FOUND_CODE = "404"
    NOT_FOUND_TEXT = "The page you are looking for does not exist."
    NOT_FOUND_BACK = "Back"

    # Portal data endpoints — a 2xx from one of these while signed out is a data leak.
    DATA_API_RE = r"/sa-partners-api/v1/partner/(portal|directory)/"

    # ── Sidebar nav items + per-page READY_MARKER ─────────────────────────────
    # Key -> {label (sidebar text), route (path for goto), marker (page title in
    # <main> once the section rendered)}. All 5 verified rendering with no error
    # panel on 2026-07-23.
    #
    # NOTE on the plan wording: PARTNER_UI_PARTNER_PORTAL_SHELL_001's step text
    # names "My Pipeline / My Clients / Training", but the live portal's primary
    # nav is Dashboard / Deals / Commissions / Resources / My Apps. "My Pipeline"
    # maps to Deals (its page title is "Deal Pipeline"); "My Clients"/"Training"
    # are not top-level nav items (sub-sections / future). The test drives the
    # REAL nav, not the plan's assumed labels.
    # Live nav = 6 items (re-verified 2026-07-29): a "Directory" (team members) item
    # was added since the original 5-item snapshot.
    # Live nav = 5 items (re-verified 2026-09-30): "My Apps" was REMOVED from the portal
    # (no nav item; /apps now renders a 404 page) — dropped from SECTIONS.
    SECTIONS: dict[str, dict[str, str]] = {
        # Marker changed 2026-10-13: the dashboard redesign removed "Tier & Performance".
        # Must stay equal to DashboardLocators.READY_MARKER.
        "dashboard": {"label": "Dashboard", "route": "/dashboard", "marker": "Pipeline Snapshot"},
        "deals": {"label": "Deals", "route": "/deals", "marker": "Deal Pipeline"},
        "commissions": {"label": "Commissions", "route": "/commissions", "marker": "Commissions"},
        # Renamed 2026-10-22: the "Directory" nav item is now "Team" at /team (/directory
        # redirects there). Key kept as "directory" so existing callers keep working.
        "directory": {"label": "Team", "route": "/team", "marker": "Team"},
        "resources": {"label": "Resources", "route": "/resources", "marker": "Resources"},
    }
