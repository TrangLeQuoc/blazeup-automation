"""Locators for the partner portal Profile page (/profile, from the avatar menu).

Probed live 2026-10-30 (channel admin): an identity card (avatar, full name, email, a tier
badge "<Tier> Partner", then four label/value tiles), a Two-Factor Authentication card
(status pill + Disable) and a Change Password form (three password inputs + Update
Password). Not a sidebar item.
"""


class ProfileLocators:
    """Profile page: identity tiles, 2FA card, Change Password form."""

    ROUTE = "/profile"
    READY_MARKER = "Change Password"

    # Identity tiles: label → the /auth/me field it shows.
    TILES = ("Partner ID", "Partner Name", "Role", "Type")
    TIER_BADGE_SUFFIX = "Partner"  # "Registered Partner"

    TWO_FACTOR_TITLE = "Two-Factor Authentication"
    TWO_FACTOR_ENABLED = "Enabled"
    TWO_FACTOR_DISABLED = "Disabled"
    # Non-admin 2FA (probed 2026-11-01 on a Viewer): "Set up" opens an inline panel "Set up
    # two-factor authentication" (QR + "Enter this key manually <KEY>" + six digit boxes,
    # POST …/mfa/setup then …/mfa/totp/enroll); "Disable" opens a dialog asking the CURRENT
    # PASSWORD only (POST …/mfa/disable). Admins cannot switch 2FA off (PRD / dev).
    SET_UP_BUTTON = "Set up"
    SETUP_PANEL_TITLE = "Set up two-factor authentication"
    DISABLE_BUTTON = "Disable"
    DISABLE_DIALOG_TITLE = "Disable two-factor authentication"
    PANEL_CANCEL = "Cancel"
    MFA_PATH = "/partner/auth/mfa/"

    # Change Password form, in DOM order.
    PASSWORD_INPUTS = "main input[type='password']"
    PASSWORD_FIELDS = ("Current Password", "New Password", "Confirm New Password")
    UPDATE_BUTTON = "Update Password"
    MISMATCH_MESSAGE = "New passwords do not match"
    # Where a refused submit may be reported besides inline text: a toast or an alert.
    FEEDBACK = "[data-sonner-toast], [role=alert]"
    CHANGE_PASSWORD_ENDPOINT = "/partner/auth/change-password"
