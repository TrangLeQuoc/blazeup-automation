"""Locators for the partner portal's forced 2FA setup screen.

Shown over /dashboard on the first login of a partner ADMIN who has not enrolled 2FA yet:
"Two-factor authentication required … Can't scan? Enter this key manually <KEY> ·
Activate · Sign out" (probed live 2026-10-26). The code is entered in six single-digit
boxes and submits by itself on the 6th digit; a wrong code shows "Invalid TOTP code",
clears the boxes and leaves Activate disabled. The key is generated per page load, so it
must be read just before the code is computed.
"""


class TwoFactorSetupLocators:
    """Forced 2FA (TOTP) enrolment screen on the partner portal."""

    HEADING = "Two-factor authentication required"  # get_by_text
    MANUAL_KEY_RE = r"Enter this key manually\s+([A-Z2-7]{16,})"
    DIGIT_BOXES = "input[aria-label^='Digit ']"  # aria-label "Digit 1" … "Digit 6"
    ACTIVATE_BUTTON = "Activate"  # get_by_role button
    INVALID_CODE_RE = r"invalid .*code"  # "Invalid TOTP code" under the boxes (IGNORECASE)
    SIGN_OUT_BUTTON = "Sign out"  # get_by_role button
