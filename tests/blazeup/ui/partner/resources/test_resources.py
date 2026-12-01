"""Partner Portal — Resources page (/resources) (UI, RESOURCES).

    PARTNER_UI_RESOURCES_006 — the Commission Rates table and the Assigned Territories card
                               show what GET …/portal/rates and …/portal/territories return.

Read-only, on the shared partner (PARTNER_CHANNEL_EMAIL). _001–_005 (sandbox, marketing
assets, pitch deck, ROI calculator) stay BLOCKED: those features are not on the page.
"""

import pytest
from loguru import logger

from locators.blazeup.partner.resources_locators import ResourcesLocators as L
from pages.blazeup.partner.resources_page import ResourcesPage
from utils.log_helper import async_step


def _rate_label(rate: float) -> str:
    """0.05 → '5%', 0.075 → '7.5%'."""
    return f"{rate * 100:g}%"


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_resources_006(make_partner_page):
    """PARTNER_UI_RESOURCES_006: the rate table and territories equal what the API returns.

    Steps soft-collect so one run names every row that disagrees.
    """
    res = make_partner_page(ResourcesPage)
    gaps: list[str] = []

    async with async_step("Setup: open Resources and read the rates + territories it loads"):
        api = await res.open_with_api()
        rates = [r for r in (api.get("rates") or {}).get("data") or [] if r.get("isActive", True)]
        territories = (api.get("territories") or {}).get("data")
        assert rates, f"precondition: …/portal/rates returned no active rate — {api.get('rates')}"
        assert territories is not None, f"precondition: no …/portal/territories response — {api}"
        logger.info("rates API: {}", [(r.get("dealType"), r.get("rate")) for r in rates])

    async with async_step("[1/3] The rate table has its four columns", soft=gaps) as s:
        s.check("columns", list(L.RATES_HEADERS), await res.rate_headers())

    async with async_step("[2/3] One row per rate, each cell as the API says", soft=gaps) as s:
        rows = await res.rate_rows()
        want_types = [L.DEAL_TYPE_LABELS.get(r["dealType"], r["dealType"]) for r in rates]
        s.check("deal types", sorted(want_types), sorted(rows))
        for r in rates:
            label = L.DEAL_TYPE_LABELS.get(r["dealType"], r["dealType"])
            row = rows.get(label, {})
            s.check(f"{label} · Rate", _rate_label(r["rate"]), row.get("Rate"))
            s.check(
                f"{label} · Clawback Window",
                f"{r['clawbackWindowDays']} days",
                row.get("Clawback Window"),
            )
            if not r.get("minimumAcvCents"):
                s.check(f"{label} · Min ACV", L.NO_MINIMUM, row.get("Min ACV"))
            else:
                s.check(
                    f"{label} · Min ACV",
                    "<an amount>",
                    row.get("Min ACV"),
                    ok=any(ch.isdigit() for ch in row.get("Min ACV") or ""),
                )

    async with async_step("[3/3] Assigned Territories match the API", soft=gaps) as s:
        card = await res.territories_text()
        if not territories:
            s.check("empty state", L.TERRITORIES_EMPTY, card, ok=L.TERRITORIES_EMPTY in card)
        else:
            names = [
                str(t.get("name") or t.get("region") or t.get("code") or "") for t in territories
            ]
            missing = [n for n in names if n and n not in card]
            s.check("territories listed", names, missing or "<all listed>", ok=not missing)

    assert not gaps, "Resources gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Resources shows the partner's rates and territories as the API returns")
