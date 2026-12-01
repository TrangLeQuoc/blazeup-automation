"""Locators for the SA Audit Log page (stgsa /audit-log, "Audit Log / Logs").

Probed 2026-10-23 (super-admin): KPI strip (Events / Critical / Errors / Warnings / Unique
actors, last 24 h), Refresh + Export, severity chips, an "All categories" + "All tenants"
filter pair and a table TIME · SEVERITY · EVENT · CATEGORY · ACTOR · RESOURCE · TENANT, newest
first. Partner-module events sit under the category "Partner" (prefix SA_AUDIT_PARTNER) with
actions such as ``partner.account.approved`` / ``partner.deal.rejected``; a row opens a
detail dialog with the raw event.
"""


class AuditLogLocators:
    ROUTE = "/audit-log"
    READY_MARKER = "Audit Log"
    REFRESH_BUTTON = "Refresh"
    CATEGORY_TRIGGER = "All categories"
    CATEGORY_PARTNER = "Partner"
    EMPTY_STATE = "No events match these filters"
