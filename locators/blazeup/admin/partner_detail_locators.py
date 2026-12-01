"""Locators for the SA-side Partner Detail page (stgsa /partners/<id>).

Verified against the live staging DOM (2026-07-31, super-admin). Opened from the
Partners Directory (or created via "Onboard Partner"). The detail shows a header
with the partner name + status + a "Partner actions" menu, tabbed content
(Overview / Deals / Commission / Members), and Overview sections (partner info,
Tier & Performance, Territory Assignments).
"""


class PartnerDetailLocators:
    """SA Partner Detail: onboard flow + detail tabs/sections/actions."""

    # ── Onboard New Partner (from the Directory) ──────────────────────────────
    ONBOARD_BUTTON = "Onboard Partner"  # get_by_role button (opens the form + submits)
    ONBOARD_COMPANY = "input[placeholder*='Acme Partner' i]"
    ONBOARD_EMAIL = "input[placeholder*='contact@partner' i]"
    ONBOARD_SUCCESS = "Partner onboarded successfully"
    # "Partner Type" combobox — defaults to "Channel". Options probed live 2026-10-26.
    ONBOARD_TYPE_OPTIONS = ("Channel", "Referral", "MSP", "System Integrator")

    # ── Directory filters ─────────────────────────────────────────────────────
    # The Directory defaults to Status = "Active", so a just-onboarded (Pending) partner is
    # hidden until the filter is switched. Since 2026-11-03 the Status chip is gone: one
    # "Filter" button (reads "1 Filter" with the default) opens a radix popover whose
    # "Quick Filter" Status group is single-select role=tab buttons (aria-selected) —
    # Active / Pending / Suspended / Inactive / Rejected. An outside click closes it.
    FILTER_BUTTON_RE = r"^\s*(?:\d+\s+)?Filter\s*$"
    FILTER_POPOVER = "[data-radix-popper-content-wrapper]"

    # ── Detail page ───────────────────────────────────────────────────────────
    # The ⋮ kebab in the header (no visible text; this is its aria-label). Its visibility
    # is GATED since the approval-chain redesign (confirmed with the user 2026-10-15):
    #   Active partner  → shown to Super Admin users (both automation accounts are)
    #   Pending partner → shown ONLY to the SA assigned as approver in the chain
    ACTIONS_BUTTON = "Partner actions"  # get_by_role button (kebab menu, aria-label)
    TABS = ("Overview", "Deals", "Commission", "Members")
    SECTIONS = ("Tier & Performance", "Territory Assignments")

    # Approval-chain panel at the top of the detail page: title "APPROVAL CHAIN", a
    # "<approved> / <required> approved" counter, the approver avatars and "Configure".
    APPROVAL_CHAIN_TITLE = "Approval chain"
    APPROVAL_PROGRESS_RE = r"(\d+)\s*/\s*(\d+)\s*approved"
    # Each chain entry renders "<order>" / "<name>[ (you)]" / "<decision>" [/ "<date>"]
    # (probed 2026-11-03 with 2 approvers); the viewer's own entry carries " (you)".
    APPROVAL_DECISIONS = ("Pending", "Approved", "Rejected")
    # The placeholder an approver's name shows until the SA user list has loaded.
    APPROVER_NAME_LOADING = "Unknown SA user"
    APPROVE_ENDPOINT_RE = r"/v1/sa/partners/[0-9a-f]+/approve$"
    # "Configure" on the panel (shown while no approver has decided — gone after the first
    # approval) opens "Configure approval": radios Use default / Custom, a number input
    # "Required approvers" (1–4), one avatar button per slot ("Change approver <n> (<name>)"
    # + "Remove <name>"; an empty slot is "Add approver <n>"), Cancel / Apply (disabled
    # until the chain is complete — "Select exactly <n> approver(s)"). A slot opens a
    # combobox "Search SA users..." over <ul role=listbox> of <span role=option> rows
    # "<initial> <name> <email>"; users already in the chain are left out.
    # Apply PUTs …/partners/:id/approval-config {requiredApprovers, approvers}.
    CONFIGURE_BUTTON = "Configure"
    CONFIGURE_DIALOG_TITLE = "Configure approval"
    CONFIGURE_REQUIRED_INPUT = "input[type=number]"
    CONFIGURE_OPTION = "ul[role=listbox] [role=option]"
    APPROVAL_CONFIG_ENDPOINT_RE = r"/v1/sa/partners/[0-9a-f]+/approval-config$"

    # Status badge in the header. Probed live 2026-08-10 on an active and a suspended
    # partner: the badge is a standalone text node, so an EXACT match hits exactly one
    # element, and the losing values appear nowhere else on the page (an Active partner
    # has 0 occurrences of "Suspended" and vice versa). That is what makes
    # `PartnerDetailPage.status()` a real check instead of a substring scan of <main>.
    # "Inactive" was never observed on this build — kept only in case the FE adds it.
    STATUS_VALUES = ("Active", "Suspended", "Pending", "Inactive", "Rejected")

    # ── Partner actions (state-gated menu items) ──────────────────────────────
    # Active → "Deactivate" (= suspend) + "Upgrade to Select/Advanced/Premier";
    # Deactivated → "Reactivate"/"Activate". Live label is "Deactivate", NOT "Suspend".
    # Pending → approval now goes through the Approval-chain panel, by the ASSIGNED
    # approver only; the old "⋮ → Approve" as the creating admin no longer exists, so test
    # setups approve through the API QA approver instead (see test_sa_partner_member.py).
    ACTION_APPROVE = "Approve"
    # The assigned approver's menu on a Pending partner (probed 2026-11-03, ADMIN2):
    # "Approve Partner" / "Reject Partner". Reject opens "Reject Partner — Reject <name>?
    # One rejection ends this application immediately." with an OPTIONAL "Review notes"
    # textarea; confirming POSTs …/partners/:id/reject {reviewNotes?} → toast "Partner
    # rejected", badge "Rejected", a banner "This application was rejected <notes>", the
    # chain entry "Rejected <date> “<notes>”", and the ⋮ menu is gone.
    ACTION_APPROVE_PARTNER = "Approve Partner"
    ACTION_REJECT_PARTNER = "Reject Partner"
    REJECT_DIALOG_TITLE = "Reject Partner"
    REJECT_NOTES = "textarea"
    REJECT_CONFIRM = "Reject"
    REJECT_ENDPOINT_RE = r"/v1/sa/partners/[0-9a-f]+/reject$"
    REJECTED_TOAST = "Partner rejected"
    REJECTED_BANNER = "This application was rejected"
    ACTION_DEACTIVATE = "Deactivate"
    # Required 'reason' textarea in the Deactivate Partner dialog (Deactivate stays
    # disabled until it is filled). Added by FE for BUG-UI-008; verified 2026-09-30.
    DEACTIVATE_REASON = "textarea[placeholder*='Reason' i], textarea"
    ACTION_REACTIVATE = "Reactivate"
    # Shown when the BE rejects the deactivate call (the FE sends no `reason`, which the
    # API requires — BUG-UI-008). The page object polls for this so the rejection path
    # ends as promptly as the success path, and the banner is read before it auto-hides.
    ACTION_FAILED_BANNER = "Failed to deactivate"

    # ── Members tab (Portal Users) — Add User flow ────────────────────────────
    # Columns: USER | ROLE | STATUS | LAST LOGIN | USER ID | (Reset Password).
    # The only per-row action live is "Reset Password" — there is NO member
    # deactivate/reactivate control on this build (verified 2026-08-03).
    MEMBERS_HEADING = "Portal Users"  # get_by_text; header shows "Portal Users (N)"
    MEMBERS_ADD_USER = "Add User"  # get_by_role button (also "Add First User" when empty)
    MEMBERS_ADD_FIRST_USER = "Add First User"
    MEMBER_FIRST_NAME = "input[placeholder='Jane']"
    MEMBER_LAST_NAME = "input[placeholder='Smith']"
    MEMBER_EMAIL = "input[placeholder='partner@company.com']"
    # "Role" combobox — the form's only combobox; defaults to "Viewer" (probed 2026-10-26).
    MEMBER_ROLES = ("Admin", "Sales", "Finance", "Viewer")
    # Invite form (2026-11-02): "Invite Portal User" — First / Last / Email / Role, no password
    # ("We'll email them a one-time link to set their own password. It's valid for 72 hours.").
    MEMBER_INVITE_TITLE = "Invite Portal User"
    MEMBER_CREATE_BUTTON = "Send Invitation"  # get_by_role button (submits the form)
    # Confirmation text on the success panel. The FE dropped the "successfully" suffix and
    # now renders "Portal user created" followed by the new User ID / Email / Password
    # (verified live 2026-10-08) — match the stable prefix, not the old full sentence.
    MEMBER_CREATED_TOAST = "Invitation sent to"  # "… The link expires in 3 days."

    # ── Members row actions (probed live 2026-10-28) ──────────────────────────
    # Active user: Reset Password / Unlock / Disable. Suspended user: Enable only.
    # Reset Password and Unlock run at once (no confirm — accepted as-is by the user,
    # 2026-10-28); Reset shows an inline panel "Email … New Password … Dismiss".
    # Disable opens "Disable portal user" with a REQUIRED reason; Enable opens "Re-enable
    # portal user" with an optional one. SA labels a disabled user "Suspended" (the
    # portal's Team page says "DEACTIVATED" for the same state — accepted as-is).
    MEMBER_ACTION_RESET = "Reset Password"
    MEMBER_ACTION_UNLOCK = "Unlock"
    MEMBER_ACTION_DISABLE = "Disable"
    MEMBER_ACTION_ENABLE = "Enable"
    MEMBER_STATUS_ACTIVE = "Active"
    MEMBER_STATUS_SUSPENDED = "Suspended"
    MEMBER_STATUS_PENDING = "Pending"  # invited, not activated yet: "Invited … · Expires in 3 days"
    # An invite unused for 72 h: "Invite expired · Invited N days ago · Expired …" (2026-11-02).
    MEMBER_STATUS_INVITE_EXPIRED = "Invite expired"
    MEMBER_STATUSES = ("Active", "Suspended", "Pending", "Invite expired")
    MEMBER_INVITE_STATUSES = ("Pending", "Invite expired")
    # A Pending / Invite expired row offers "Resend invitation" ("Resend in Ns" during its
    # 1-minute cooldown, else 429) and "Cancel invitation" (removes the user outright).
    MEMBER_ACTION_RESEND_RE = r"^Resend"
    MEMBER_ACTION_CANCEL_INVITE = "Cancel invitation"
    # Resend (probed 2026-11-04): a fresh invite shows "Resend in Ns" DISABLED for 60 s; then
    # "Resend invitation" opens "Resend invitation — Send <name> a new link? The previous
    # link will stop working." (Cancel / Resend) → POST …/partner-users/:id/resend-invitation
    # → toast "New invitation sent to <email>." and the cooldown starts again.
    MEMBER_ACTION_RESEND = "Resend invitation"
    MEMBER_RESEND_COOLDOWN_RE = r"^Resend in (\d+)s$"
    MEMBER_RESEND_DIALOG = "Resend invitation"
    MEMBER_RESEND_CONFIRM = "Resend"
    MEMBER_RESEND_ENDPOINT_RE = r"/v1/sa/partner-users/[0-9a-f]+/resend-invitation$"
    MEMBER_RESEND_TOAST = "New invitation sent to"
    MEMBER_REASON = "textarea"
    MEMBER_RESET_PANEL = "New Password"
    MEMBER_RESET_DISMISS = "Dismiss"
    # Add User form: empty required fields show inline "Required" (no request sent); a bad
    # email, a password < 8 chars or an existing email reach the API (400 / 400 / 409) and
    # the API message is toasted ("email must be an email", "password must be longer than
    # or equal to 8 characters", "A partner user with email … already exists"). 2026-10-29.
    MEMBER_FIELD_REQUIRED = "Required"
    MEMBER_TOAST = "[data-sonner-toast], [role=status], [role=alert]"
