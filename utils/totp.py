"""TOTP codes for tests that enrol 2FA on a throwaway partner user.

A code is valid for one 30 s window, and the portal refuses a code it has already
accepted. A test that enrols and then logs in again therefore has to wait for the next
window between the two — ``fresh_totp`` does that wait, only when it is needed.
"""

import asyncio
import time

import pyotp

_PERIOD_S = 30

# Windows already spent per secret in this process. Shared by the API login
# (``api_clients.auth_base``) and the UI login (``PartnerLoginPage``): the portal accepts a
# code once, whichever path sent it, so an API login and a UI login of the same account
# inside one window must not both send it.
_USED: dict[str, set[int]] = {}


def used_windows(secret: str) -> set[int]:
    """The process-wide set of windows already used for *secret* (pass it to ``fresh_totp``)."""
    return _USED.setdefault(secret.replace(" ", ""), set())


def _window() -> int:
    return int(time.time() // _PERIOD_S)


async def fresh_totp(secret: str, used: set[int]) -> str:
    """The current code for *secret*, from a 30 s window not in *used* (recorded there).

    Also skips a window with under 3 s left, so the code does not expire in flight.
    """
    while _window() in used or _PERIOD_S - time.time() % _PERIOD_S < 3:
        await asyncio.sleep(_PERIOD_S - time.time() % _PERIOD_S + 0.5)
    used.add(_window())
    return pyotp.TOTP(secret.replace(" ", "")).now()
