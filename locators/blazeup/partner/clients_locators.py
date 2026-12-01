"""Locators for the Partner Portal My Clients page (/clients) + client detail (/clients/<id>).

The partner's post-close tenants (PRD §4.6), served from the attribution ledger. Probed
against the live staging DOM 2026-10-23 (shared partner, 5 clients): a "My Clients" title,
four counter cards, a Group By + Filter + search toolbar and an 8-column table. Not a
sidebar item on this build — reached by URL.
"""


class ClientsLocators:
    """My Clients: route, readiness marker, counter cards, table, filter, detail page."""

    ROUTE = "/clients"
    READY_MARKER = "My Clients"

    # Counter cards: "<n> Active clients", "<n> Total clients", "<n> Suspended", "<n> Churned".
    COUNTER_CARDS = ("Active clients", "Total clients", "Suspended", "Churned")

    TABLE_HEADERS = (
        "CLIENT",
        "DOMAIN",
        "ARR AT SIGNING",
        "BILLING",
        "SOURCE",
        "CLIENT SINCE",
        "STATUS",
        "ACTIONS",
    )
    STATUSES = ("ACTIVE", "SUSPENDED", "CHURNED")
    # A data row carries the zero-padded tenant id (the CLIENT cell prints it).
    # No \b: Playwright's has_text regex did not match it against the row text (2026-10-23).
    TENANT_ID_RE = r"\d{6}"
    # "Showing 1 - 5 of 5" under the table.
    PAGINATION_RE = r"Showing\s+\d+\s*-\s*\d+\s+of\s+(\d+)"

    # Toolbar: Filter opens a popover whose "Quick Filter" lists the Status values (Health
    # was dropped from it by 2026-10-26); the icon-only button right after Filter opens the
    # search box.
    FILTER_BUTTON = "Filter"

    # Group By + Filter "More Options" (probed 2026-10-30). Group By keeps rows with the
    # same value next to each other (no group headers) and writes ?group=… to the URL.
    # More Options = one row per field: a field combobox ("Billing" / "Source") and a
    # multi-select value combobox; a pick writes ?source=partner_referral (etc.) and the
    # button reads "N Filter".
    GROUP_BY_BUTTON = "Group By"
    GROUP_BY_OPTIONS = ("None", "Status", "Billing", "Source")
    MENU_OPTION = "[role=option], [role=menuitem], [role=menuitemradio]"
    POPOVER = "[data-radix-popper-content-wrapper]"
    FILTER_CLEAR = "Clear"
    CLIENTS_ENDPOINT = "/partner/portal/clients"
    # API source / billingModel → the label the table prints.
    SOURCE_LABELS = {
        "partner_referral": "Referral",
        "partner_reseller": "Reseller",
        "partner_cosell": "Co-sell",
        "partner_msp": "MSP",
        "partner_link": "Partner link",
        "direct": "Direct",
        "inbound": "Inbound",
    }
    BILLING_LABELS = {"direct": "Direct"}
    # Quick Filter status → the STATUS badge a matching row shows → its counter card.
    QUICK_FILTER_STATUS = {
        "Active": ("ACTIVE", "Active clients"),
        "Suspended": ("SUSPENDED", "Suspended"),
        "Churned": ("CHURNED", "Churned"),
    }

    # ── Client detail (/clients/<tenant id>) ──
    # "Company profile" added on the build seen 2026-11-01.
    DETAIL_TABS = ("Overview", "Usage", "Company profile", "Commission history")
    # What each tab must render (probed 2026-11-01, client 000417): its section titles.
    DETAIL_TAB_SECTIONS = {
        "Overview": (
            "Client information",
            "Health score",
            "ARR at signing",
            "Commission terms",
            "Support tickets",
        ),
        "Usage": ("AI spend", "Daily tokens", "Agent usage", "Top keywords"),
        "Company profile": ("Company & legal", "Billing & subscription", "Legal entities"),
        "Commission history": ("DATE", "TYPE", "STATUS", "NET AMOUNT"),
    }

    # Sortable headers (th[data-column-key]): click 1 ascending, 2 descending, 3 back to the
    # default (attachedAt:desc); written to ?sort= and sent server-side (probed 2026-11-01).
    SORT_KEYS = {"CLIENT": "client", "ARR AT SIGNING": "arrCents", "CLIENT SINCE": "attachedAt"}
    # Overview section titles, in render order (used to cut the page text per section).
    DETAIL_SECTIONS = (
        "Client information",
        "Health score",
        "ARR at signing",
        "Commission terms",
        "Support tickets",
    )
    SECTION_LOAD_ERROR = "Couldn't load this section"
    # A /clients/<id> the partner may not see — another partner's tenant or a made-up id.
    CLIENT_NOT_FOUND = "This client was not found."
    USAGE_EMPTY = "Usage isn’t available yet"
