"""Locators for the Partner Portal Directory page (/directory).

The partner's own team-members page: a member table (MEMBER / ROLE / STATUS / LAST
LOGIN) + an "Add member" action that opens a dialog (Email / First / Last / Role → Send
Invite; the member sets its own password from the emailed link). Verified against live
staging DOM (stgpartners, 2026-07-29; invite dialog re-probed 2026-11-02).
"""


class PartnerDirectoryLocators:
    """Partner Directory: member table + Invite User dialog."""

    # 2026-10-22: the page is now titled "Team" (/team) and the action reads "Add member";
    # it still opens the same "Invite a User" dialog (same field names, "Send Invite").
    READY_MARKER = "Team"

    INVITE_BUTTON = "Add member"

    # Invite dialog fields (verified names).
    DIALOG = "[role=dialog]"
    EMAIL_INPUT = "input[name='invite-email']"
    FIRST_NAME_INPUT = "input[name='given-name']"
    LAST_NAME_INPUT = "input[name='family-name']"
    SEND_BUTTON = "Send Invite"
    # Since 2026-11-01 (KYB/KYC invite flow) the dialog has NO password field: Email* /
    # First name* / Last name* (all `required`) / Role (default Viewer) and this note. A sent
    # invite toasts "Invitation sent to <email>. The link expires in 3 days." and the row
    # reads PENDING ("Invited … · Expires in 3 days"); unused for 72 h it reads INVITE EXPIRED.
    INVITE_LINK_NOTE = "We'll email them a link to set their own password"
    INVITE_SENT_TOAST = "Invitation sent to"
    INVITE_EXPIRY_TEXT = "expires in 3 days"
    DEFAULT_ROLE = "Viewer"

    # Member table.
    # 2026-10-22: LAST LOGIN became LAST ACTIVITY; CERTIFICATE, EMAIL and ACTIONS were added.
    TABLE_HEADERS = ("MEMBER", "ROLE", "STATUS", "EMAIL", "LAST ACTIVITY")

    # ── Summary cards + toolbar (probed live 2026-10-28, channel admin) ─────────
    CARD_TOTAL = "Team members"
    CARD_ACTIVE = "Active members"
    CARD_PENDING = "Pending invitations"
    GROUP_BY_BUTTON = "Group By"  # get_by_role button, text "Group By: None|Role|Status"
    GROUP_BY_OPTIONS = ("None", "Role", "Status")
    GROUP_BY_OPTION = "[role=option], [role=menuitem], [role=menuitemradio]"
    FILTER_BUTTON = "Filter"  # get_by_role button; opens a popover of quick-filter chips
    # Quick-filter chips in the Filter popover. Status "Deactivated" maps to ?status=suspended.
    FILTER_STATUSES = ("Active", "Pending", "Deactivated")
    FILTER_ROLES = ("Admin", "Sales", "Finance", "Viewer")
    FILTER_POPOVER = "[data-radix-popper-content-wrapper], [role=dialog]"
    # The search control is an icon-only div[role=button] right after Filter; it opens
    # an input with this placeholder (the query goes to ?q=).
    SEARCH_TOGGLE = "div[role=button]"
    SEARCH_INPUT = "input[placeholder*='Search by name or email' i]"
    EMPTY_STATE = "No matching members"
    # "Showing 1 - 20 of 66" under the table — the filtered total.
    PAGER_TOTAL_RE = r"Showing\s+\d+\s*-\s*\d+\s+of\s+(\d+)"
    COLUMN_ROLE = 1
    COLUMN_STATUS = 2
    COLUMN_EMAIL = 4

    # ── Row actions (⋮, aria-label "Member actions") ──────────────────────────
    # Active member: View details / Reset Password / Unlock / Disable; a deactivated one
    # shows Enable instead of Disable; the signed-in admin's own row has neither.
    ROW_ACTIONS = "Member actions"
    ACTION_VIEW = "View details"
    ACTION_RESET = "Reset Password"
    ACTION_UNLOCK = "Unlock"
    ACTION_DISABLE = "Disable"
    ACTION_ENABLE = "Enable"
    STATUS_ACTIVE = "ACTIVE"
    STATUS_DEACTIVATED = "DEACTIVATED"
    # An invitation (PENDING or INVITE EXPIRED) offers View details / Resend invitation /
    # Cancel invitation (probed 2026-11-02). Resend reads "Resend in Ns" during its 1-minute
    # cooldown; Cancel invitation removes the user entirely.
    STATUS_PENDING = "PENDING"
    STATUS_INVITE_EXPIRED = "INVITE EXPIRED"
    INVITE_STATUSES = (STATUS_PENDING, STATUS_INVITE_EXPIRED)
    ACTION_RESEND = "Resend invitation"
    ACTION_RESEND_RE = r"^Resend (invitation|in \d+s)$"
    ACTION_CANCEL_INVITE = "Cancel invitation"
    # Disable asks for a required reason (button stays disabled until filled); Enable's
    # reason is optional. Reset Password asks to confirm, then shows the new temporary
    # password once ("Copy it now — it won't be shown again") with Copy / Done. Unlock
    # runs at once and toasts "User lockouts cleared".
    DISABLE_CONFIRM = "Disable User"
    ENABLE_CONFIRM = "Enable User"
    RESET_CONFIRM = "Reset Password"
    REASON_INPUT = "textarea"
    TEMP_PASSWORD_HINT = "Copy it now"
    TEMP_PASSWORD_DONE = "Done"
    TOAST = "[data-sonner-toast], [role=status], [role=alert]"
    UNLOCK_TOAST = "User lockouts cleared"
    DETAILS_HEADING = "See the team member details"
    # The invite POST — read by the page object to report what the backend answered.
    INVITE_ENDPOINT = "/v1/partner/directory/users"
    # The list GET: one request with limit=100, then the FE pages it 20 per page in the
    # browser (sort / filter / search too — no further request). Probed 2026-10-29.
    LIST_ENDPOINT = "/v1/partner/directory/users?"
    PAGE_SIZE = 20
    PAGER_RANGE_RE = r"Showing\s+(\d+)\s*-\s*(\d+)\s+of\s+(\d+)"
    PAGER_PAGE = "ul li"  # page numbers 1 2 3 … (plain <li>, not buttons)
    GO_TO_PAGE_INPUT = "input[type=number]"
    # Sortable headers carry data-column-key + aria-sort; a click toggles asc/desc and
    # writes ?sort=<key>:<dir>.
    SORT_HEADER = "thead th[data-column-key='{key}']"
    # A non-admin member opening /team (probed 2026-10-29, Viewer).
    ADMIN_REQUIRED = "Admin access required"
    # Member details drawer: per-member deals / commissions are fetched on open.
    MEMBER_DEALS_ENDPOINT = "/deals?"
    MEMBER_COMMISSIONS_ENDPOINT = "/commissions?"
    DRAWER_STATS_RE = (
        r"Deals\s+(\d+)\s+Deals\s+(?:\S+)\s+Win rate\s*·\s*(\d+)/(\d+)\s+deals\s+"
        r"\$([\d,]+\.\d{2})\s+USD\s+Total commission"
    )
    INVITE_ROLE_OPTIONS = ("Admin", "Sales", "Finance", "Viewer")
    # Shown when the list GET fails (seen 2026-10-29 for a partner with 111 users).
    LOAD_ERROR = "Couldn't load team members"
