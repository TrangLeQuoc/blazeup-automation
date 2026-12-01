"""Locators for the Partner Portal Deals page (/deals — "Deal Pipeline").

Verified against the live staging DOM (2026-07-24, logged in as the channel-partner
user). The pipeline has 6 stage tabs rendered as ``button[role="tab"]`` (each shows
its name + a deal count), a summary line, a Register CTA, and a deals table with an
empty-state when there are no deals.
"""


class DealsLocators:
    """Deal Pipeline page: stage tabs + counts + primary controls."""

    # Page-title READY_MARKER (visible in <main> once the page rendered).
    READY_MARKER = "Deal Pipeline"

    # Primary controls.
    REGISTER_BUTTON = "button:has-text('Register a deal')"
    FILTER_BUTTON = "button:has-text('Filter')"

    # Pipeline summary line ("N deals in your pipeline") + empty-state.
    SUMMARY_TEXT = "deals in your pipeline"  # pre-2026-10-21 summary line (gone)
    # Since the 2026-10-21 redesign the summary is a strip of KPI cards (label text).
    SUMMARY_CARDS = ("Total Estimated ACV (Won)", "Pending approval", "Won", "Conflict detected")
    EMPTY_STATE_TEXT = "No deals found"

    # Loading spinner over the deals table while its data is still being fetched.
    # The title/stage tabs render first (from the dashboard fetch), so this spinner
    # must clear before the list is truly "ready" — a Tailwind ring spinner
    # (border-t-transparent + animate-spin).
    LIST_SPINNER = "[class*='animate-spin'], [class*='border-t-transparent']"

    # ── Deals table (list/detail) ──────────────────────────────────────────────
    # Verified live 2026-10-02 (partner "QA-AUTO Duncan PLC", 102 deals). After the
    # BE fix for the legacy-slug planId defect (was BUG: GET /portal/deals 400
    # "Invalid id: 'pro-v1'"), the list renders rows again.
    #
    # Stage controls are rendered as BUTTONS; since the 2026-10-21 redesign the label is
    # "<Stage> (<count>)", e.g. "Won (9)" (was "Won 9").
    STAGE_BUTTONS = ("All", "Pending", "Approved", "In Progress", "Won", "Lost", "Expired")

    # The deals table + its parts (semantic roles are stable; class names are not).
    TABLE = "main table"
    ROWS = "main table tbody tr"
    HEADER_CELLS = "main table thead th"
    # Column headers, left→right, as the live DOM renders them. Redesign verified
    # 2026-10-21: PLAN dropped; COMPANY + "USD APPROX." added; the ACV column reads
    # "ESTIMATED ANNUAL"; the last column is ACTIONS (a "Deal actions" ⋮ per row).
    COLUMNS = (
        "DEAL ID",
        "DOMAIN",
        "COMPANY",
        "DEAL TYPE",
        "ESTIMATED ANNUAL",
        "USD APPROX.",
        "PROTECTION",
        "COMMISSION",
        "LAST UPDATED",
        "STATUS",
        "ACTIONS",
    )

    # Deal-detail drawer: a radix dialog opened by clicking a row; its own heading is
    # "Deal Detail" (distinguishes it from the Filter popover, also role=dialog).
    # Since 2026-10-21 it has four tab buttons; "Activity Log" holds the timeline.
    DETAIL_HEADING = "Deal Detail"
    DETAIL_SECTIONS = ("DEAL INFO", "COMPANY INFO")
    DETAIL_TABS = ("Deal", "Plan", "Earnings", "Activity Log")
    DETAIL_CLOSE = "Close"

    # Per-row "Deal actions" (⋮) menu items.
    ROW_ACTIONS_BUTTON = "Deal actions"
    ROW_ACTION_VIEW = "View details"
    ROW_ACTION_EXTEND = "Request extension"
    # The extension request dialog is identified by its own text (not live yet 2026-10-21).
    EXTENSION_FORM_TEXT = r"extension"

    # Filter popover (radix): a builder with a field combobox (default "Deal Type")
    # and an "Add Filter" control.
    FILTER_ADD_BUTTON = "Add Filter"

    # Pagination: a numeric "go to page" input in <main> (102 deals / 20 per page).
    PAGE_INPUT = "main input[type='number']"
    PAGE_SIZE = 20

    # ── View switch (probed 2026-10-30) ───────────────────────────────────────
    # Three icon tabs (role=tab, accessible name below); the choice is kept in the URL
    # (?view=grid / ?view=board; List is the default). Grid = one card per deal ("D#…"),
    # one page. Board = no stage tabs: an "N deals" total, one column per OPEN stage
    # ("PENDING 140" …, 5 cards + "Show N more") and a footer "Closed: Rejected n Lost n
    # Expired n".
    VIEW_TABS = {"List view": None, "Grid view": "grid", "Board view": "board"}
    GRID_CARD_ID_RE = r"^D#[0-9A-F]+$"
    BOARD_TOTAL_RE = r"([\d,]+)\s+deals\b"
    # Board column badge → the stage tab it mirrors.
    BOARD_COLUMNS = {
        "PENDING": "Pending",
        "APPROVED": "Approved",
        "IN PROGRESS": "In Progress",
        "WON": "Won",
    }
    BOARD_CLOSED = ("Rejected", "Lost", "Expired")
    BOARD_SHOW_MORE_RE = r"^\s*Show (\d+) more\s*$"
    # Every board card carries its deal-type tag — one tag per card. (The last-activity line
    # is not a reliable count: older cards print a date instead of "N days ago".)
    BOARD_CARD_TAG_RE = r"\b(?:REFERRAL|RESELLER|CO-SELL)\b"
    BOARD_ENDPOINT = "/partner/portal/deals/board"
    STATS_ENDPOINT = "/partner/portal/deals/stats"

    # Stage tab ↔ API status (the ?status= the dashboard links use).
    STAGE_STATUS = {
        "Pending": "registered",
        "Approved": "approved",
        "In Progress": "in_progress",
        "Won": "won",
        "Lost": "lost",
        "Expired": "expired",
        "Rejected": "rejected",
    }
    # Summary card → deals/stats field (probed 2026-11-01).
    STATS_CARDS = {
        "Total Estimated ACV (Won)": "wonEstimatedAcvCents",
        "Pending approval": ("byStatus", "registered"),
        "Won": "wonCount",
        "Conflict detected": "conflictedCount",
    }

    # Group By (?group=…) and sortable headers (th[data-column-key], aria-sort, ?sort=key:dir).
    GROUP_BY_OPTIONS = {"Status": "status", "Tier": "tier", "Deal Type": "dealType"}
    MENU_OPTION = "[role=option], [role=menuitem], [role=menuitemradio]"
    SORT_HEADER = "main thead th[data-column-key='{key}']"
    PAGE_SIZE_RE = r"^\s*(\d+)\s*/\s*page\s*$"
    PAGINATION_RANGE_RE = r"Showing\s+(\d+)\s*-\s*(\d+)\s+of\s+(\d+)"
