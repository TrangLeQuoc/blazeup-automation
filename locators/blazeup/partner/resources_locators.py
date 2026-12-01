"""Locators for the partner portal Resources page (/resources).

Probed live 2026-10-30 (channel partner, tier Registered): two cards — "Commission Rates"
("Rates applicable to your tier"; a table Deal Type / Rate / Min ACV / Clawback Window, one
row per deal type) and "Assigned Territories" (rows, or "No territories assigned. Contact
your programme manager."). Data: GET …/portal/rates and …/portal/territories.
"""


class ResourcesLocators:
    """Resources page: commission-rate table + assigned territories."""

    ROUTE = "/resources"
    READY_MARKER = "Commission Rates"
    RATES_HEADERS = ("Deal Type", "Rate", "Min ACV", "Clawback Window")
    TERRITORIES_TITLE = "Assigned Territories"
    TERRITORIES_EMPTY = "No territories assigned"
    RATES_ENDPOINT = "/partner/portal/rates"
    TERRITORIES_ENDPOINT = "/partner/portal/territories"
    # API dealType → the label in the Deal Type column.
    DEAL_TYPE_LABELS = {"referral": "Referral", "reseller": "Reseller", "co_sell": "Co-sell"}
    NO_MINIMUM = "—"
