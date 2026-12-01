"""Locators for the SA Territory page (stgsa /partners/territory).

Deployed by 2026-11-03 (it answered "Invalid id: 'territory'" until at least 2026-07-30).
Probed live 2026-11-03 (super-admin): summary cards, a table and a "New Territory" button
that opens the "Assign Territory" dialog. The dialog's pickers are Radix popovers:
partner = a searchable option list, countries = a searchable checklist ("0 of 245
selected"), exclusivity = options Exclusive / Preferred / Open (default Open), dates = a
calendar whose day buttons are named like "Tuesday, November 10th, 2026" (plus Today /
Tomorrow / Next Week shortcuts).
"""


class TerritoryLocators:
    """SA Territory page: cards, table, Assign Territory dialog."""

    ROUTE = "/partners/territory"
    READY_MARKER = "Total Territories"
    CARDS = ("Total Territories", "Exclusive", "Preferred", "Countries Covered")
    TABLE_HEADERS = ("PARTNER", "LABEL", "COUNTRIES", "VERTICALS", "EXCLUSIVITY", "DATE RANGE")
    NEW_BUTTON = "New Territory"  # opens the dialog; the dialog's submit has the same name

    DIALOG_TITLE = "Assign Territory"
    PARTNER_TRIGGER = "Select partner"
    PARTNER_SEARCH = "input[placeholder='Search partners...']"
    LABEL_INPUT = "input[placeholder^='e.g. SEA-3']"
    COUNTRIES_TRIGGER = "Select countries"
    POPOVER = "[data-radix-popper-content-wrapper]"
    COUNTRY_SEARCH = "input"  # the checklist's own search box (its only input)
    COUNTRY_LIST_RE = r"\d+ of \d+ selected"  # identifies the countries popover
    EXCLUSIVITY_DEFAULT = "Open"
    EXCLUSIVITY_OPTIONS = ("Exclusive", "Preferred", "Open")
    DATE_TRIGGER = "Select date"  # Start Date first, End Date second
    NEXT_MONTH = "Go to the Next Month"
    NOTES = "textarea"
    SUBMIT = "button[type=submit]"
    CANCEL = "Cancel"

    REQUIRED = "Required"  # under Partner and Label
    COUNTRY_REQUIRED = "Select at least one country"
    CREATED_TOAST = "Territory assigned successfully"
    TOAST = "[data-sonner-toast]"
    REMOVE_BUTTON = "Remove territory"  # per-row, aria-label
    ENDPOINT = "/v1/sa/territories"
    # The partner detail's Overview section lists a partner's territories as
    # "<EXCLUSIVITY> · <LABEL> <COUNTRIES>".
    DETAIL_SECTION = "Territory Assignments"
