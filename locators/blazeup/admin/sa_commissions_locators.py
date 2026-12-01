"""Locators for the SA Dashboard commission ledger (Partners / Commission, /partners/commissions).

Probed live on stgsa 2026-11-05 (super-admin): summary cards Pending Payout / Paid YTD /
Clawback Exposure, tabs Ledger / Rate Table, a Filter (Quick Filter by Status), and a ledger
table loaded by ``GET /v1/sa/commissions?sort=createdAt:desc&page=1&limit=20`` — the newest
commission is the first row. A row has no commission-id column; clicking it opens a detail
drawer (role=dialog) whose action panel depends on the status:

    Accrued  → Configure (approval chain) · Notes · Reject · Approve Commission
    Approved → Payment reference · Notes · Mark as Paid
    Paid     → Clawback (opens "Initiate Clawback": amount in $, blank = full · reason)
    Disputed / Clawback → no action

"Reject" opens "Reject Commission" (rejection reason required). Approve and Mark as Paid act
at once, without a confirmation step.
"""


class SaCommissionsLocators:
    ROUTE = "/partners/commissions"
    BREADCRUMB = "Commission"
    SUMMARY_CARDS = ("Pending Payout", "Paid YTD", "Clawback Exposure")
    TABLE_HEADERS = (
        "PARTNER",
        "TYPE",
        "DEAL ACV",
        "RATE",
        "GROSS",
        "NET PAYOUT",
        "STATUS",
        "EARNED",
        "UPDATED AT",
    )
    ROWS = "main tbody tr"

    # Detail drawer — field labels in render order, so a value is the text between two labels.
    DRAWER_CLOSE = "Close"
    DRAWER_FIELDS = (
        "Partner",
        "Deal ID",
        "Type",
        "Status",
        "Approved By",
        "Approved At",
        "Paid At",
        "Payment Ref",
        "Clawback Window Ends",
        "Dispute Reason",
        "Notes",
        "Earned",
    )
    DRAWER_AMOUNTS = ("Gross Amount", "Net Payout")

    APPROVE_BUTTON = "Approve Commission"
    REJECT_BUTTON = "Reject"
    MARK_PAID_BUTTON = "Mark as Paid"
    PAYMENT_REF_PLACEHOLDER = "Payment reference (e.g. TXN-12345)"
    CLAWBACK_BUTTON = "Clawback"

    REJECT_DIALOG = "Reject Commission"
    REJECT_SUBMIT = "Reject Commission"

    CLAWBACK_DIALOG = "Initiate Clawback"
    CLAWBACK_SUBMIT = "Initiate Clawback"
    DIALOG_CANCEL = "Cancel"

    # Every action a drawer can offer — a status's "nothing else" checks read against this.
    ACTIONS = (APPROVE_BUTTON, REJECT_BUTTON, MARK_PAID_BUTTON, CLAWBACK_BUTTON)

    # Rate Table tab (probed 2026-11-06): "Commission Rate Matrix — Click any cell to edit". The
    # first table is tier rows × deal-type columns of "<n>.0%" buttons; a clicked cell turns
    # into a number input (percent) with Save / ✕ in place. The second table lists Clawback
    # Window & Min ACV per tier × deal type (read-only).
    RATE_TABLE_TAB = "Rate Table"
    RATE_MATRIX_TITLE = "Commission Rate Matrix"
    RATE_COLUMNS = {"referral": "REFERRAL", "reseller": "RESELLER", "co_sell": "CO-SELL"}
    RATE_TIERS = ("Registered", "Select", "Advanced", "Premier")
    RATE_SAVE = "Save"
    RATE_CANCEL = "✕"
