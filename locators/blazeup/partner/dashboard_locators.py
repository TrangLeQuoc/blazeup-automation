"""Locators for the Partner Portal Dashboard page (/dashboard).

The SOURCE OF TRUTH is the agreed Figma design (SuperAdmin file, node 10604-18631), not
whatever the live build shows today. The dashboard has been changing while FE implements
that design — 2026-10-13 it showed "Open pipeline (est. ACV)" / "Commission paid YTD" /
"Active Clients", 2026-10-14 "Total pipeline ACV" / "Commission paid YTD" / "Active
Tenants" — and chasing each interim build kept breaking the tests without saying anything
about the product. Asserting the design instead means a test fails for exactly as long as
the build differs from what the team agreed to ship.
"""


class DashboardLocators:
    """Dashboard: KPI cards + section panels."""

    # Page READY_MARKER (in <main>). The dashboard has no page title, so a section
    # heading stands in. "Pipeline Snapshot" exists in the design AND in every build seen
    # so far; the previous marker ("Tier & Performance") vanished from the live build, and
    # every dashboard TC then sat out the full 90 s readiness timeout on a page that had in
    # fact rendered fine. Readiness must not depend on a pending design gap.
    READY_MARKER = "Pipeline Snapshot"

    # Top KPI cards. Each shows its value next to the label — "USD 426K" / "USD 24,000.00"
    # in the design, "$353,244,068.00 USD" on the 2026-10-22 build.
    # EXCEPTION to the Figma rule above: Figma says "Commission YTD", the live build says
    # "Commission paid YTD", and on 2026-10-22 the team chose the LIVE label — so the test
    # follows the build for this card. Same rule for the third card: renamed "Active Tenants"
    # → "Active clients" on the build seen 2026-10-26 (matches the My Clients page wording).
    KPI_CARDS = ("Total pipeline ACV", "Commission paid YTD", "Active clients")
    ACTIVE_CLIENTS = "Active clients"
    # Pipeline Snapshot (2026-10-23 redesign): one column per stage, three cards each, newest
    # activity first — "<STAGE> <count> <company> <TAG> Est. ACV <amount> Last activity …".
    SNAPSHOT_STAGES = ("PENDING", "APPROVED", "IN PROGRESS", "WON")
    # Probed 2026-11-01: each column's "Show all (N)" opens /deals?status=<api status>;
    # under the columns, "Closed: Rejected n Lost n Expired n" — each opens
    # /deals?status=rejected|lost|expired. IN PROGRESS has no "Show all" while empty.
    SNAPSHOT_STATUS = {
        "PENDING": "registered",
        "APPROVED": "approved",
        "IN PROGRESS": "in_progress",
        "WON": "won",
    }
    CLOSED_STAGES = {"Rejected": "rejected", "Lost": "lost", "Expired": "expired"}
    SHOW_ALL_RE = r"^\s*Show all \((\d+)\)\s*$"
    TERRITORY_TITLE = "Territory Assignments"
    TERRITORY_EMPTY = "No territories assigned"
    NEXT_SECTION_AFTER_TERRITORY = "Action Required"
    VIEW_DETAIL = "View detail"
    REGISTER_BUTTON = "Register a deal"
    STATS_ENDPOINT = "/partner/portal/deals/stats"
    TERRITORIES_ENDPOINT = "/partner/portal/territories"

    # Section panels on the dashboard. "Performance" also matches the design's
    # "Tier & Performance" heading (substring match); the missing tier content is asserted
    # by PARTNER_UI_DASHBOARD_003 (BUG-UI-014), so it is not double-counted here.
    SECTIONS = (
        "Performance",
        "Territory Assignments",
        "Action Required",
        "Pipeline Snapshot",
    )
