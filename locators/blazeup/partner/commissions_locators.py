"""Locators for the Partner Portal Commissions page (/commissions).

Verified against the live staging DOM (2026-07-27, channel-partner user). The page
shows 4 summary stat cards, a set of ledger status tabs (role="tab"), and a
commissions table with an empty-state when there are none.
"""


class CommissionsLocators:
    """Commissions page: summary cards + ledger tabs + table."""

    # Page-title READY_MARKER (in <main>).
    READY_MARKER = "Commissions"

    # The 4 summary stat cards. Redesign 2026-10-22: relabelled, and the amount now
    # renders ABOVE the label ("$0.00 USD" / "Earned YTD").
    SUMMARY_CARDS = ("Earned YTD", "Pending", "Paid YTD", "Clawback amount")

    # Ledger status tabs (role="tab", labelled "<Name> (<count>)" since 2026-10-22;
    # "Accrued" added).
    TABS = ("All", "Earned", "Accrued", "Pending", "Approved", "Paid", "Disputed", "Clawback")

    # Summary card → the GET …/commissions/summary field it shows (probed 2026-10-30).
    # NB the "*Cents" fields carry WHOLE currency units on staging (acvCents 480 next to
    # gatewayAmountMinorUnits 48000 — the BUG-UI-030 family), and the card prints them as
    # dollars; a card is therefore matched against the field value OR value / 100.
    SUMMARY_API_FIELDS = {
        "Earned YTD": "earnedYtdCents",
        "Pending": "totalPendingCents",
        "Paid YTD": "totalPaidCents",
        "Clawback amount": "clawbackExposureCents",
    }
    SUMMARY_ENDPOINT = "/partner/portal/commissions/summary"
    STATS_ENDPOINT = "/partner/portal/commissions/stats"
    # Tab → its key in stats.byStatus ("All" → stats.total).
    TAB_STATS_KEYS = {
        "All": "total",
        "Earned": "earned",
        "Accrued": "accrued",
        "Pending": "pending_approval",
        "Approved": "approved",
        "Paid": "paid",
        "Disputed": "disputed",
        "Clawback": "clawback",
    }
    STATUS_COLUMN = "STATUS"
    TYPE_COLUMN = "TYPE"
    # Group By (probed 2026-11-01): option → ?group= value.
    GROUP_BY_OPTIONS = {"Status": "status", "Type": "commissionType"}
    MENU_OPTION = "[role=option], [role=menuitem], [role=menuitemradio]"
    AMOUNT_COLUMN = "AMOUNT"
    # Ledger columns (probed 2026-11-16, Referral partner). Clicking a row opens nothing: the
    # whole trace of a commission is ON its row. Empty cells read "—". Money cells read
    # "$144 USD", RATE "12%", dates "5 Nov, 2026". Accrued / Approved rows offer ⋮ → Dispute;
    # Paid / Disputed / Clawback rows have no ⋮ at all.
    LEDGER_COLUMNS = (
        "COMMISSION",
        "APPLIED DEAL",
        "TYPE",
        "AMOUNT",
        "PAYOUT DATE",
        "RATE",
        "BASE",
        "CLAWBACK EXPIRY",
        "APPROVED BY",
        "STATUS",
    )
    EMPTY_CELL = "—"
    DATE_FORMAT = "%d %b, %Y"

    # Row ⋮ → Dispute (probed 2026-10-30): a dialog "Raise a Dispute" — "Disputing
    # commission of $34.00 USD", one Reason textarea (maxlength 2000, counter "n/2000"),
    # Cancel + "Submit Dispute" (disabled while the reason is empty).
    ROW_ACTIONS = "Commission actions"
    ACTION_DISPUTE = "Dispute"
    DISPUTE_TITLE = "Raise a Dispute"
    DISPUTE_AMOUNT_RE = r"Disputing commission of\s+(\$[\d,]+(?:\.\d+)?(?:\s+[A-Z]{3})?)"
    DISPUTE_SUBMIT = "Submit Dispute"
    DISPUTE_CANCEL = "Cancel"
    DISPUTE_REASON_MAX = 2000
    DISPUTE_COUNTER_RE = r"(\d+)\s*/\s*2000"
    PAGINATION_RE = r"Showing\s+\d+\s*-\s*\d+\s+of\s+(\d+)"

    # Empty-state when the partner has no commissions yet.
    EMPTY_STATE_TEXT = "No commissions yet"

    # Loading spinner over the table while its data is fetched (Tailwind ring).
    LIST_SPINNER = "[class*='animate-spin'], [class*='border-t-transparent']"
