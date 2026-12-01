"""Google IAP in front of stgsa — capture a signed-in IAP session once, reuse it in tests.

From 2026-11-26 every page of stgsa.blazeup.ai first redirects to Google sign-in (Identity-
Aware Proxy, ``app_domain=iap.googleapis.com``); the SA app's own email/password login sits
BEHIND it. Automation cannot (and must not) type a Google password, so a person signs in once
in a browser window this module opens, and the cookies are saved to ``.auth/`` (gitignored).
Every browser context the fixtures create then starts with them.

Temporary: replace with a service account allowed through IAP (ID token in an
``Authorization`` header) once dev provides one. The file holds a Google session — keep it
local, never commit or share it.

Run (a window opens; sign in with the Google account IAP allows, wait for the SA login page):

    python -m utils.iap_session
"""

import asyncio
import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).resolve().parents[1]
IAP_STATE_FILE = PROJECT_ROOT / ".auth" / "sa_iap_state.json"
IAP_RUN_HINT = "python -m utils.iap_session"


def iap_cookies() -> list[dict[str, Any]]:
    """Cookies saved by :func:`capture` ([] when nothing was captured)."""
    try:
        return json.loads(IAP_STATE_FILE.read_text(encoding="utf-8")).get("cookies") or []
    except (OSError, ValueError):
        return []


def is_iap_redirect(url: str) -> bool:
    """True when the browser was sent off the app to sign in (IAP → Google → company IdP).

    The chain ends on accounts.google.com, or — once the Google session also lapsed — on the
    company IdP (in-accounts.oneidp.com, seen 2026-11-27), so any host outside blazeup.ai
    counts.
    """
    host = urlparse(url).hostname or ""
    return bool(host) and not host.endswith("blazeup.ai")


async def capture(base_url: str, timeout_s: int = 300) -> int:
    """Open a headed browser on *base_url*, wait for a person to pass IAP, save the cookies."""
    from playwright.async_api import async_playwright

    host = urlparse(base_url).hostname

    def back_on_app(url: str) -> bool:
        parsed = urlparse(url)
        return parsed.hostname == host and not parsed.path.startswith("/_gcp_iap")

    async with async_playwright() as pw:
        browser = await pw.chromium.launch(
            headless=False,
            channel="msedge",
            args=["--disable-blink-features=AutomationControlled"],
            ignore_default_args=["--enable-automation"],
        )
        context = await browser.new_context()
        page = await context.new_page()
        await page.goto(base_url.rstrip("/") + "/login")
        print(f"Sign in with Google in the opened window (waiting up to {timeout_s}s)...")
        await page.wait_for_url(back_on_app, timeout=timeout_s * 1000)
        await page.wait_for_load_state("load")
        state = await context.storage_state()
        await browser.close()

    iap = [c for c in state["cookies"] if "GCP_IAP" in c["name"]]
    if not iap:
        print("No IAP cookie found — the session was not saved.", file=sys.stderr)
        return 1
    IAP_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    IAP_STATE_FILE.write_text(json.dumps({"cookies": state["cookies"]}), encoding="utf-8")
    print(f"Saved {len(state['cookies'])} cookies ({len(iap)} IAP) to {IAP_STATE_FILE}")
    return 0


if __name__ == "__main__":
    from config.settings import get_settings

    sys.exit(asyncio.run(capture(str(get_settings().base_url))))
