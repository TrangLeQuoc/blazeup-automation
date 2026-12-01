"""Locators for the partner portal login page (stgpartners.blazeup.ai/login).

Single-step form (email + password + Sign in on one screen) — unlike the SA admin
two-step flow. Selectors are resilient (type/name/placeholder + button text) so
they survive minor markup changes; verify on the first UI run.
"""


class PartnerLoginLocators:
    """Partner portal login locators."""

    EMAIL_INPUT = "input[type='email'], input[name*='email' i], input[placeholder*='email' i]"
    PASSWORD_INPUT = (
        "input[type='password'], input[name*='password' i], input[placeholder*='password' i]"
    )
    SIGN_IN_BUTTON = (
        "button:text-is('Sign in'), "
        "button:text-is('Sign In'), "
        "button:text-is('Login'), "
        "button[type='submit']"
    )
    # ── Two-factor (TOTP) step ────────────────────────────────────────────────
    # After email+password the portal shows a 6-digit authenticator-code step.
    # OTP inputs are commonly either a single one-time-code field or 6 single-char
    # boxes — the page object handles both. Selectors kept broad on purpose.
    TOTP_SINGLE_INPUT = (
        "input[autocomplete='one-time-code'], "
        "input[name*='otp' i], input[name*='code' i], "
        "input[placeholder*='code' i], input[inputmode='numeric']"
    )
    TOTP_DIGIT_BOXES = "input[maxlength='1']"
    TOTP_VERIFY_BUTTON = (
        "button:text-is('Verify'), "
        "button:text-is('Verify code'), "
        "button:text-is('Continue'), "
        "button:text-is('Submit'), "
        "button:text-is('Confirm'), "
        "button[type='submit']"
    )

    # ── Refused login (probed 2026-10-29) ─────────────────────────────────────
    # A refused login shows one red role="alert" box ("Invalid credentials") under Login,
    # stays on /login and keeps the typed email. Empty fields never reach the API: the
    # inputs are `required`, so the browser stops the submit.
    LOGIN_ENDPOINT = "/partner/auth/login"
    LOGIN_BUTTON_RE = r"^\s*(login|sign in)\s*$"
    # What a login that the FE mistook for an expired session would say instead.
    SESSION_EXPIRED_RE = r"session (has )?expired|signed out|log in again"

    # ── Forgot password (same /login route, probed 2026-10-30) ────────────────
    # "Forgot password?" swaps the form for "Reset your password": one email input,
    # "Send temporary password" (disabled while empty) and "Back to sign in". Any email
    # gets the same 200 + neutral sentence, so the page cannot tell who has an account.
    FORGOT_LINK = "Forgot password?"
    FORGOT_TITLE = "Reset your password"
    FORGOT_SEND_RE = r"^\s*Send temporary password\s*$"
    FORGOT_BACK = "Back to sign in"
    FORGOT_ENDPOINT = "/partner/auth/forgot-password"
    FORGOT_NEUTRAL_RE = r"If an account exists"

    # ── Show / hide password + theme switch (probed 2026-11-02) ───────────────
    # An eye button beside Password, named "Show password" / "Hide password", flips the
    # input between type=password and type=text without touching the value. The theme
    # button's name says what it will switch TO.
    SHOW_PASSWORD = "Show password"
    HIDE_PASSWORD = "Hide password"
    THEME_SWITCH_NAME = {"dark": "Switch to dark mode", "light": "Switch to light mode"}

    ERROR_CONTAINERS = (
        "[role='alert'], "
        ".error, "
        ".error-message, "
        ".invalid-feedback, "
        ".text-danger, "
        "[class*='error' i]"
    )
