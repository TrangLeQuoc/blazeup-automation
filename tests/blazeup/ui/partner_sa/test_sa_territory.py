"""SA Partner Module — territory assignment (UI, stgsa /partners/territory).

PARTNER_UI_SA_PARTNER_MODULE_012 — SA assigns an EXCLUSIVE territory with effective dates
to a partner through "New Territory": the form refuses an empty submit, the assignment is
saved with its dates, listed with them, shown on the partner's detail, and removable.

The partner is a throwaway seeded Active through the API (QA approver); the territory is
removed by the test and again by its cleanup, so nothing is left behind (the partner is
soft-deleted).
"""

import uuid

import pytest
from loguru import logger

from locators.blazeup.admin.territory_locators import TerritoryLocators as L
from pages.blazeup.admin.partner_detail_page import PartnerDetailPage
from pages.blazeup.admin.territory_page import TerritoryPage
from pytest_support.seeding import seed_partner
from utils.log_helper import async_step

_COUNTRY, _COUNTRY_CODE = "Vietnam", "VN"


async def _drop_territories(sa_partners_client, partner_id: str) -> None:
    """Cleanup: remove every territory of the throwaway partner (the test removes its own)."""
    listed = await sa_partners_client.list_territories(partner_id=partner_id)
    for t in listed.data or []:
        await sa_partners_client.delete_territory(t.get("_id") or t.get("id"), expected_status=None)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_012(sa_partners_client, make_page, created_resources):
    """PARTNER_UI_SA_PARTNER_MODULE_012: assign an exclusive territory with effective dates.

    Steps 4–6 soft-collect so one run reports every gap after the save.
    """
    page = make_page(TerritoryPage)
    detail = make_page(PartnerDetailPage)
    label = f"QA-AUTO Territory {uuid.uuid4().hex[:8]}"
    gaps: list[str] = []

    async with async_step("Setup: an Active throwaway partner (API)"):
        created = await seed_partner(sa_partners_client, created_resources.add, approve=True)
        pid, name = created.partner_id, (created.data or {}).get("name")
        assert pid and name, f"precondition: the partner was not created — {created.data}"
        created_resources.add(lambda: _drop_territories(sa_partners_client, pid))
        logger.info("SETUP: partner {} ({})", name, pid)

    async with async_step(
        "[1/7] The Territory page renders its cards, table and New Territory"
    ) as s:
        await page.open()
        headers = await page.column_headers()
        s.check(
            "table headers",
            list(L.TABLE_HEADERS),
            headers,
            ok=all(h in headers for h in L.TABLE_HEADERS),
        )
        before = {c: await page.card_value(c) for c in ("Total Territories", "Exclusive")}
        s.check("cards", "<numbers>", before, ok=all(v is not None for v in before.values()))

    async with async_step("[2/7] An empty form is refused field by field, nothing is sent") as s:
        await page.open_new()
        status, _ = await page.submit(timeout=3_000)
        s.check("territory request", "<not sent>", status, ok=status is None)
        text = await page.dialog_text()
        s.check(
            "'Required' (Partner, Label)",
            ">= 2",
            text.count(L.REQUIRED),
            ok=text.count(L.REQUIRED) >= 2,
        )
        s.check("countries message", L.COUNTRY_REQUIRED, text, ok=L.COUNTRY_REQUIRED in text)

    async with async_step(
        "[3/7] Partner + label + Vietnam + Exclusive + start / end dates → saved"
    ) as s:
        await page.pick_partner(name)
        await page.fill_label(label)
        await page.pick_country(_COUNTRY)
        await page.pick_exclusivity("Exclusive")
        await page.pick_date(0, shortcut="Tomorrow")
        await page.pick_date(1, months_ahead=2, day="15th")
        await page.fill_notes("QA-AUTO territory notes")
        status, sent = await page.submit()
        s.check(
            "POST /v1/sa/territories", "2xx", status, ok=status is not None and 200 <= status < 300
        )
        s.check("partnerId sent", pid, sent.get("partnerId"))
        s.check("countries sent", [_COUNTRY_CODE], sent.get("countries"))
        s.check("exclusivityType sent", "exclusive", sent.get("exclusivityType"))
        start, end = sent.get("exclusivityStartDate"), sent.get("exclusivityEndDate")
        s.check(
            "dates sent",
            "<start < end>",
            f"{start} → {end}",
            ok=bool(start) and bool(end) and str(start) < str(end),
        )
        toast = await page.wait_toast(L.CREATED_TOAST)
        s.check("toast", L.CREATED_TOAST, toast, ok=L.CREATED_TOAST in toast)

    async with async_step("[4/7] The row and the cards show the assignment", soft=gaps) as s:
        row = await page.row_cells(label)
        s.check("row", f"<listed: {label}>", row or "<missing>", ok=bool(row))
        s.check("PARTNER", name, row.get("PARTNER"))
        s.check("COUNTRIES", _COUNTRY_CODE, row.get("COUNTRIES"))
        s.check("EXCLUSIVITY", "Exclusive", row.get("EXCLUSIVITY"))
        s.check(
            "DATE RANGE",
            "<both dates>",
            row.get("DATE RANGE"),
            ok=bool(row.get("DATE RANGE")) and row.get("DATE RANGE") != "—",
        )
        for card, was in before.items():
            s.check(f"card {card}", (was or 0) + 1, await page.card_value(card))

    async with async_step(
        "[5/7] Stored as sent: exclusive, Vietnam, the same dates", soft=gaps
    ) as s:
        stored = (await sa_partners_client.list_territories(partner_id=pid)).data or []
        mine = next((t for t in stored if t.get("label") == label), {})
        s.check("territory (API)", label, mine.get("label") or "<missing>")
        s.check("exclusivityType (API)", "exclusive", mine.get("exclusivityType"))
        s.check("countries (API)", [_COUNTRY_CODE], mine.get("countries"))
        for key, want in (("exclusivityStartDate", start), ("exclusivityEndDate", end)):
            got = str(mine.get(key) or "")
            s.check(f"{key} (API)", want, got, ok=bool(want) and got.startswith(str(want)[:10]))

    async with async_step("[6/7] The partner's detail lists the territory", soft=gaps) as s:
        await detail.open_partner_by_id(pid)
        want = f"EXCLUSIVE · {label.upper()}"
        section = await detail.territory_section(want)
        s.check(L.DETAIL_SECTION, want, section, ok=want in section.upper())

    async with async_step("[7/7] Remove territory → gone from the list, the total drops back") as s:
        await page.open()
        status = await page.remove(label)
        s.check("DELETE", "2xx", status, ok=status is not None and 200 <= status < 300)
        s.check(
            "row after remove",
            "<gone>",
            await page.row(label).count(),
            ok=not await page.row(label).count(),
        )
        s.check(
            "card Total Territories",
            before["Total Territories"],
            await page.card_value("Total Territories"),
        )

    assert not gaps, "Territory assignment gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: exclusive territory {} assigned with dates, shown and removed", label)
