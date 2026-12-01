"""SA Partner Module — the numbers on the SA pages equal the API (UI, stgsa).

    PARTNER_UI_SA_PARTNER_MODULE_037 — Deals: the 4 summary cards and the 8 status tabs equal
        ``GET /v1/sa/deals/stats``.
    PARTNER_UI_SA_PARTNER_MODULE_038 — Directory: Total Partners / Active / Pending Approval /
        Premier Tier equal the platform's partner counts.
    PARTNER_UI_SA_PARTNER_MODULE_039 — Analytics: every KPI card, the deal funnel and the tier
        distribution equal ``GET /v1/sa/partner-analytics`` for the same year.

Read-only. Money is compared in WHOLE units of the reporting currency (ADR 029: every
``…Cents`` field holds whole units since 2026-10-26); a card printed as "$20.52M" is read as
20 520 000 and must match within its display rounding. The UI is read first, then the API, so
a record created in between can at most move a count by one.
"""

import re
from datetime import UTC, datetime

import pytest
from loguru import logger

from pages.blazeup.admin.deal_approval_queue_page import DealApprovalQueuePage
from pages.blazeup.admin.partner_analytics_page import PartnerAnalyticsPage
from pages.blazeup.admin.shell_page import ShellPage
from utils.log_helper import async_step

_SUFFIX = {"K": 1e3, "M": 1e6, "B": 1e9}


def _card(text: str, label: str) -> str:
    """The value printed right after *label* in a page's text ('' when absent)."""
    m = re.search(rf"{re.escape(label)}\s+(\$?[\d][\d,]*(?:\.\d+)?[KMB]?%?)", text)
    return m.group(1) if m else ""


def _number(shown: str) -> float | None:
    m = re.match(r"\$?([\d,]+(?:\.\d+)?)([KMB]?)", shown or "")
    if not m:
        return None
    return float(m.group(1).replace(",", "")) * _SUFFIX.get(m.group(2), 1)


def _money_ok(shown: str, whole: float) -> bool:
    """Equal within the card's own rounding (2 significant decimals of its K/M/B unit)."""
    value = _number(shown)
    if value is None:
        return False
    unit = _SUFFIX.get(shown[-1], 1) if shown and shown[-1] in _SUFFIX else 1
    return abs(value - whole) <= 0.006 * unit + 0.005


async def _main_text(page_object) -> str:
    """The flattened text of <main> — through the page object's own reader."""
    return await page_object.get_text("main")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_037(make_page, sa_deals_client):
    """PARTNER_UI_SA_PARTNER_MODULE_037: the Deals cards and tabs equal /deals/stats."""
    queue = make_page(DealApprovalQueuePage)
    gaps: list[str] = []

    async with async_step("Setup: open the SA Deals page, then read /deals/stats"):
        await queue.open()
        await queue.wait_ready()
        await queue.wait_deal_list_settled()
        text = await _main_text(queue)
        stats = (await sa_deals_client.get_deal_stats()).json().get("data") or {}
        by = stats.get("byStatus") or {}
        logger.info("SETUP: stats {}", stats)

    async with async_step("[1/2] The 4 summary cards", soft=gaps) as s:
        acv = _card(text, "Total Estimated ACV (Won)")
        s.check(
            "Total Estimated ACV (Won)",
            stats.get("wonEstimatedAcvCents"),
            acv,
            ok=_money_ok(acv, float(stats.get("wonEstimatedAcvCents") or 0)),
        )
        for label, want in (
            ("Pending approval", by.get("registered")),
            ("Won", stats.get("wonCount")),
            ("Conflict detected", stats.get("conflictedCount")),
        ):
            s.check(label, want, _card(text, label), ok=_number(_card(text, label)) == want)

    async with async_step("[2/2] The 8 status tabs", soft=gaps) as s:
        for label, key in (
            ("All", None),
            ("Pending", "registered"),
            ("Approved", "approved"),
            ("In Progress", "in_progress"),
            ("Won", "won"),
            ("Expired", "expired"),
            ("Lost", "lost"),
            ("Rejected", "rejected"),
        ):
            want = stats.get("total") if key is None else by.get(key)
            m = re.search(rf"\b{re.escape(label)} \((\d+)\)", text)
            shown = int(m.group(1)) if m else None
            s.check(f"tab {label}", want, shown, ok=shown == want)

    assert not gaps, "Deals numbers differ from /deals/stats:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the Deals cards and tabs equal /deals/stats")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_038(make_page, sa_partners_client):
    """PARTNER_UI_SA_PARTNER_MODULE_038: the Directory cards equal the partner counts.

    The expected counts are the platform's (``GET /v1/sa/partner-analytics`` → partners, a
    snapshot), not the page's: the Directory opens filtered to Active and paged by 20, and a
    summary card must not depend on either.
    """
    shell = make_page(ShellPage)
    gaps: list[str] = []

    async with async_step("Setup: open the SA Directory, then read the partner counts"):
        await shell.open("partners")
        await shell.wait_ready("partners")
        await shell.page.wait_for_timeout(3_000)
        text = await _main_text(shell)
        partners = (
            await sa_partners_client.get_partner_analytics(params={"topLimit": 1})
        ).json().get("data", {}).get("partners") or {}
        logger.info("SETUP: partners {}", partners)

    async with async_step(
        "[1/1] Total Partners / Active / Pending Approval / Premier Tier", soft=gaps
    ) as s:
        for label, want in (
            ("Total Partners", partners.get("total")),
            ("Active", (partners.get("byStatus") or {}).get("active")),
            ("Pending Approval", (partners.get("byStatus") or {}).get("pending")),
            ("Premier Tier", (partners.get("byTier") or {}).get("premier")),
        ):
            shown = _card(text, label)
            s.check(label, want, shown, ok=_number(shown) == want)

    assert not gaps, "Directory cards differ from the partner counts:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the Directory cards equal the partner counts")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_039(make_page, sa_partners_client):
    """PARTNER_UI_SA_PARTNER_MODULE_039: the Analytics numbers equal /partner-analytics.

    Avg Deal Size is recorded, not asserted: the API gives one average per currency and the
    page's rule for combining them is not specified.
    """
    analytics = make_page(PartnerAnalyticsPage)
    gaps: list[str] = []
    year = datetime.now(UTC).year

    async with async_step(f"Setup: open Analytics ({year}), then read /partner-analytics"):
        await analytics.open()
        await analytics.wait_ready()
        await analytics.wait_data_settled()
        text = await _main_text(analytics)
        data = (
            await sa_partners_client.get_partner_analytics(
                params={"topLimit": 10, "from": f"{year}-01-01", "to": f"{year + 1}-01-01"}
            )
        ).json().get("data") or {}
        partners, deals = data.get("partners") or {}, data.get("deals") or {}
        usd = next(
            (
                c
                for c in (data.get("commissions") or {}).get("byCurrency") or []
                if c.get("currency") == "USD"
            ),
            {},
        )
        logger.info(
            "SETUP: analytics partners={} funnel={} commissions={}",
            partners,
            deals.get("funnel"),
            usd,
        )

    async with async_step("[1/3] KPI cards (money in whole USD)", soft=gaps) as s:
        s.check(
            "Total Partners",
            partners.get("total"),
            _card(text, "Total Partners"),
            ok=_number(_card(text, "Total Partners")) == partners.get("total"),
        )
        m = re.search(r"(\d+) active", text)
        s.check(
            "active",
            partners.get("activeCount"),
            m.group(1) if m else "",
            ok=bool(m) and int(m.group(1)) == partners.get("activeCount"),
        )
        for label, whole in (
            ("Total ARR (Programme)", (partners.get("tierArr") or {}).get("totalCents")),
            ("Pending Payouts", usd.get("pendingCents")),
            ("Clawback Exposure", usd.get("clawbackExposureCents")),
        ):
            shown = _card(text, label)
            s.check(label, whole, shown, ok=_money_ok(shown, float(whole or 0)))
        win = round(float((deals.get("funnel") or {}).get("winRate") or 0) * 100)
        s.check(
            "Win Rate", f"{win}%", _card(text, "Win Rate"), ok=_card(text, "Win Rate") == f"{win}%"
        )
        logger.info("Avg Deal Size shown {} (not asserted)", _card(text, "Avg Deal Size"))

    async with async_step("[2/3] Deal funnel", soft=gaps) as s:
        funnel = deals.get("funnel") or {}
        for stage in ("Registered", "Approved", "Closed", "Won"):
            m = re.search(rf"Deal Funnel.*?\b{stage} (\d+) \d+%", text)
            shown = int(m.group(1)) if m else None
            s.check(
                f"funnel {stage}",
                funnel.get(stage.lower()),
                shown,
                ok=shown == funnel.get(stage.lower()),
            )

    async with async_step("[3/3] Tier distribution", soft=gaps) as s:
        tiers = partners.get("byTier") or {}
        for tier in ("Registered", "Select", "Advanced", "Premier"):
            m = re.search(rf"Tier Distribution.*?\b{tier} (\d+) \d+%", text)
            shown = int(m.group(1)) if m else None
            s.check(
                f"tier {tier}", tiers.get(tier.lower()), shown, ok=shown == tiers.get(tier.lower())
            )

    assert not gaps, "Analytics differs from /partner-analytics:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the Analytics numbers equal /partner-analytics")
