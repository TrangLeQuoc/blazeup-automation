"""Locators for the SA Deal Approval Queue page (/partners/deals).

The SA-side deal-approval workspace (PRD §5.2). Re-verified against the live staging
DOM (stgsa, 2026-08-05, super-admin) after a redesign: a breadcrumb "Partners /
Deals", KPI cards, **status tabs rendered as custom <span> chips** (All / Pending /
Approved / In Progress / Won / Expired / Lost / Rejected — no button/tab role, so
fragile to match), a "Deal Type" + "Conflicts only" filter row, and a 9-column deals
table. NOTE: the deal list still fails to load — "Server Error / Invalid id: 'pro-v1'"
+ "No Data Found" (backend defect on the deal-list fetch), so the shell renders but no
deal rows load. Readiness/assertions key off the STABLE shell (filters + table header),
NOT the fragile <span> tab chips.
"""


class DealApprovalQueueLocators:
    """SA Deal Approval Queue: shell markers (filters + table) + error state."""

    ROUTE = "/partners/deals"
    # Breadcrumb / page marker in <main>.
    BREADCRUMB = "Deals"

    # Stable readiness marker: the Filter button proves the queue shell mounted (the
    # status tabs are custom <span> chips with no stable role — do not key off them).
    # It was the "Deal Type" filter button until 2026-11-03; a non-exact "Deal Type" match
    # kept passing only because the DEAL TYPE column header is a sort button too.
    READY_FILTER = "Filter"
    FILTER_BUTTON_RE = r"^\s*(?:\d+\s+)?Filter\s*$"
    FILTER_POPOVER = "[data-radix-popper-content-wrapper]"

    # Filter groups — "Quick Filter" groups in the Filter popover since 2026-11-03.
    # "Conflict" (No conflict / Flagged / Resolved for/against partner) replaced the
    # "Conflicts only" toggle.
    FILTERS = ("Deal Type", "Conflict")

    # Deals table column headers (<th>), in render order. Re-verified 2026-10-26: the ACV
    # column reads "ESTIMATED ANNUAL" (was "ESTIMATED ACV") and "USD APPROXIMATE" follows it.
    TABLE_HEADERS = (
        "DEAL ID",
        "DOMAIN",
        "COMPANY",
        "PARTNER",
        "ESTIMATED ANNUAL",
        "USD APPROXIMATE",
        "DEAL TYPE",
        "PLAN",
        "STATUS",
        "ACTIONS",
    )

    # Backend-defect banner phrases that must NOT be visible when the queue is healthy.
    SERVER_ERROR_TEXTS = ("Server Error", "Invalid id")

    # Empty-state shown when a queue has no deals.
    EMPTY_STATE_TEXT = "No Data Found"

    # ── Deal drawer (click a row's COMPANY cell) — probed 2026-10-23, super-admin ──
    # The list is sorted newest first, so a deal registered moments ago is on page 1.
    COMPANY_CELL_INDEX = 2
    # Registered deal, viewer = the assigned approver: review notes + Reject / Approve Deal.
    REVIEW_NOTES_PLACEHOLDER = "Add context for this decision..."
    APPROVE_BUTTON = "Approve Deal"
    REJECT_BUTTON = "Reject"
    # Approved deal: "WON DETAILS — TENANT ADMIN" form + Mark as Lost / Mark as Won. The
    # inputs carry no id/name, so they are addressed by placeholder (stable copy).
    WON_ACTUAL_ACV = "e.g. 12000"  # label "Actual ACV ($)", type=number
    WON_WEBSITE = "e.g. saigonlogistics.vn"  # "Company Website*"
    WON_INDUSTRY_TRIGGER = "Select industry"  # "Industry*" combobox
    WON_ADMIN_FIRST = "e.g. Jane"
    WON_ADMIN_LAST = "e.g. Doe"
    WON_ADMIN_EMAIL = "Leave blank to reuse the prospect email"
    WON_ADMIN_PHONE = (
        "Leave blank to reuse the prospect phone"  # picker defaults to the prospect country
    )
    MARK_WON_BUTTON = "Mark as Won"
    # Conflict (probed 2026-10-23): the drawer's DEAL CONFLICT block shows the resolver and
    # the competing deals; its "Resolve conflict" button (offered to the assigned resolver
    # only) opens a "Resolve Conflict" modal — two decision cards + a reasoning box; the
    # modal's own "Resolve Conflict" button stays disabled until both are given.
    CONFLICT_BLOCK = "DEAL CONFLICT"
    COMPETING_DEALS = "Competing deals"
    RESOLVE_OPEN_BUTTON = "Resolve conflict"
    RESOLVE_MODAL_TITLE = "Resolve Conflict"
    RESOLVE_FOR = "Resolve for this partner"
    RESOLVE_AGAINST = "Resolve against this partner"
    RESOLVE_REASONING = "Explain the reasoning for this decision..."
    RESOLVE_SUBMIT = "Resolve Conflict"
    # Deal protection line in the drawer: "Starts on approval" before, "<n> days left" after.
    PROTECTION_NOT_STARTED = "Starts on approval"
    PROTECTION_RUNNING_RE = r"(\d+)\s+days left\s+of\s+(\d+)\s*d"

    # Row ⋮ ("Row actions") and the dialogs it / the drawer open — probed 2026-11-06. The
    # dialogs stack on the drawer, which hides them from the accessibility tree: they are
    # addressed by CSS + their own copy, never by ARIA role.
    ROW_ACTIONS = "Row actions"
    ACTION_EXTEND = "Extend protection"
    EXTEND_DIALOG = "Add days to this deal"  # "Extend Protection — Add days to this deal's …"
    EXTEND_DAYS = "Days to add (1–180)"  # number input; 1..180
    EXTEND_REASON = "Explain the reasoning for this extension..."
    EXTEND_SUBMIT = "Extend Protection"
    MARK_WON_APPROVER_BUTTON = "Assign approver"  # drawer, while nobody is assigned
    MARK_WON_DIALOG = "Assign mark-won approver"
    MARK_WON_SLOT = "button[aria-label*='approver 1' i]"
    PICKER_OPTION = "ul[role=listbox] [role=option]"  # "<initial> <name> <email>"
    MARK_WON_SUBMIT = "Assign"
    MARK_LOST_BUTTON = "Mark as Lost"  # acts at once — no confirmation, no reason
    NEEDS_MARK_WON = "Needs mark-won approver"

    # STATUS badge on a list row (the drawer closes itself after Approve / Mark as Won, so
    # the row is where the new state is read).
    ROW_STATUSES = ("REGISTERED", "APPROVED", "IN PROGRESS", "WON", "LOST", "REJECTED", "EXPIRED")
