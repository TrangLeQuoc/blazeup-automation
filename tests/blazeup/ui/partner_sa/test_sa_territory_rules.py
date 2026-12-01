"""SA Partner Module — territory rules on the Territory page (UI, stgsa /partners/territory).

PRD §5.4 rules seen from the SA UI (TERRITORY_TC_BACKLOG_vi.md U3 / U4 / U5 / U8; the page
load, assign, partner-detail and remove flow is PARTNER_UI_SA_PARTNER_MODULE_012):

    PARTNER_UI_SA_PARTNER_MODULE_025 — an end date before the start date is refused.
    PARTNER_UI_SA_PARTNER_MODULE_026 — a country held exclusively by another partner is refused.
    PARTNER_UI_SA_PARTNER_MODULE_027 — the Partner / Country / Exclusivity filters.
    PARTNER_UI_SA_PARTNER_MODULE_028 — assigning / removing a territory shows in the Audit Log.

Partners are Active throwaways seeded through the API (the form's partner picker lists
Active partners only); every territory of theirs is removed afterwards.
"""

import uuid

import pytest
from loguru import logger

from pages.blazeup.admin.audit_log_page import AuditLogPage
from pages.blazeup.admin.territory_page import TerritoryPage
from utils.data_factory import make_territory
from utils.log_helper import async_step

# Rarely-used countries (code → the name the form lists), so an exclusive set up here never
# meets one held by other data: each test takes the first nobody holds exclusively.
_RULE_COUNTRIES = {
    "SM": "San Marino",
    "AD": "Andorra",
    "MC": "Monaco",
    "LI": "Liechtenstein",
    "MT": "Malta",
    "LU": "Luxembourg",
}


def _label(tag: str) -> str:
    return f"QA-AUTO {tag} {uuid.uuid4().hex[:8]}"


async def _free_countries(client, n: int) -> list[tuple[str, str]]:
    """*n* ``(code, name)`` pairs nobody holds exclusively right now."""
    free = []
    for code, name in _RULE_COUNTRIES.items():
        held = await client.list_territories(country=code, exclusivityType="exclusive", limit=1)
        if not held.data:
            free.append((code, name))
        if len(free) == n:
            return free
    pytest.skip(f"BLOCKED: fewer than {n} free rule countries on staging")


async def _active_partner(seeded_partner, client, created_resources) -> tuple[str, str]:
    """An Active throwaway partner whose territories are removed afterwards → (id, name)."""
    created = await seeded_partner(approve=True)
    pid, name = created.partner_id, (created.data or {}).get("name")
    assert pid and name, f"precondition: the partner was not created — {created.data}"

    async def drop() -> None:
        for t in (await client.list_territories(partner_id=pid, limit=100)).data or []:
            await client.delete_territory(t.get("_id") or t.get("id"), expected_status=None)

    created_resources.add(drop)
    return pid, name


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_025(
    sa_partners_client, seeded_partner, make_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_025: an end date before the start date is refused.

    Start = the 15th two months on, End = Tomorrow. The form must refuse it (no request, or
    a 4xx with a message) and nothing is stored.
    """
    page = make_page(TerritoryPage)
    label = _label("TerrDates")

    async with async_step("Setup: an Active partner"):
        pid, name = await _active_partner(seeded_partner, sa_partners_client, created_resources)

    async with async_step("[1/3] Fill the form with End (tomorrow) before Start (+2 months)"):
        await page.open()
        await page.open_new()
        await page.pick_partner(name)
        await page.fill_label(label)
        await page.pick_country(_RULE_COUNTRIES["AD"])
        await page.pick_date(0, months_ahead=2, day="15th")
        await page.pick_date(1, shortcut="Tomorrow")

    async with async_step("[2/3] New Territory → refused") as s:
        status, sent = await page.submit(timeout=5_000)
        logger.info("sent: {}", sent)
        s.check(
            "territory request",
            "<not sent> or 4xx",
            status,
            ok=status is None or status >= 400,
        )

    async with async_step("[3/3] Nothing stored for the partner") as s:
        stored = (await sa_partners_client.list_territories(partner_id=pid)).data or []
        mine = [t for t in stored if t.get("label") == label]
        s.check(
            "stored territory",
            "<none>",
            [(t.get("exclusivityStartDate"), t.get("exclusivityEndDate")) for t in mine]
            or "<none>",
            ok=not mine,
        )
    logger.info("RESULT: an inverted date range was refused")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_026(
    sa_partners_client, seeded_partner, make_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_026: a country held exclusively by another partner is refused.

    PRD §5.4 "Exclusive: only this partner may register deals in this region". Partner A
    holds <country> exclusively (API); assigning it exclusively to partner B in the UI is
    refused with the conflict shown, the dialog stays open and nothing is stored.
    """
    page = make_page(TerritoryPage)
    gaps: list[str] = []
    label = _label("TerrB")

    async with async_step("Setup: partner A holds <country> exclusively; partner B"):
        pid_a, _ = await _active_partner(seeded_partner, sa_partners_client, created_resources)
        pid_b, name_b = await _active_partner(seeded_partner, sa_partners_client, created_resources)
        ((code, country),) = await _free_countries(sa_partners_client, 1)
        r = await sa_partners_client.raw_assign_territory(
            make_territory(pid_a, countries=[code], verticals=[], exclusivityType="exclusive")
        )
        assert r.status_code == 201, f"precondition: A's exclusive {code} — {r.status_code}"

    async with async_step(f"[1/3] Assign {country} exclusively to partner B → 400") as s:
        await page.open()
        await page.open_new()
        await page.pick_partner(name_b)
        await page.fill_label(label)
        await page.pick_country(country)
        await page.pick_exclusivity("Exclusive")
        status, _ = await page.submit()
        s.check("POST /v1/sa/territories", 400, status)

    async with async_step("[2/3] The conflict is explained; the form stays open", soft=gaps) as s:
        toast = await page.wait_toast("conflict")
        s.check("toast", "<exclusive territory conflict>", toast, ok="conflict" in toast.lower())
        s.check("dialog still open", True, await page.dialog().is_visible())

    async with async_step("[3/3] Nothing stored for partner B", soft=gaps) as s:
        stored = (await sa_partners_client.list_territories(partner_id=pid_b)).data or []
        s.check("B's territories", "<none>", [t.get("label") for t in stored] or "<none>")
        await page.cancel()

    assert not gaps, "exclusive-conflict UI gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the exclusive conflict on {} was refused in the UI", code)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_027(
    sa_partners_client, seeded_partner, make_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_027: the Partner / Country / Exclusivity filters.

    Partner A holds <X> exclusively, partner B <Y> as preferred (API). Each filter, on a
    fresh page, sends its parameter and leaves only matching rows. Steps soft-collect.
    """
    page = make_page(TerritoryPage)
    gaps: list[str] = []
    label_a, label_b = _label("TerrA"), _label("TerrB")

    async with async_step("Setup: A exclusive on X, B preferred on Y"):
        pid_a, name_a = await _active_partner(seeded_partner, sa_partners_client, created_resources)
        pid_b, _ = await _active_partner(seeded_partner, sa_partners_client, created_resources)
        (code_x, _), (code_y, country_y) = await _free_countries(sa_partners_client, 2)
        for pid, code, kind, label in (
            (pid_a, code_x, "exclusive", label_a),
            (pid_b, code_y, "preferred", label_b),
        ):
            r = await sa_partners_client.raw_assign_territory(
                make_territory(
                    pid, countries=[code], verticals=[], exclusivityType=kind, label=label
                )
            )
            assert r.status_code == 201, f"precondition: {label} — {r.status_code}"

    async def check(s, url_param: str, url: str, keep, want: str, drop: str | None) -> None:
        rows = await page.table_rows()
        labels = [r.get("LABEL") for r in rows]
        s.check("request", f"<has {url_param}>", url, ok=url_param in url)
        s.check("rows", ">= 1", len(rows), ok=bool(rows))
        s.check("non-matching rows", "<none>", [r for r in rows if not keep(r)] or "<none>")
        s.check(f"{want} listed", want, want if want in labels else "<absent>")
        if drop:
            s.check(f"{drop} hidden", "<absent>", drop if drop in labels else "<absent>")

    async with async_step("[1/3] Exclusivity = Exclusive", soft=gaps) as s:
        await page.open()
        url = await page.filter_by("Exclusivity", "Exclusive")
        await check(
            s,
            "exclusivityType=exclusive",
            url,
            lambda r: r.get("EXCLUSIVITY") == "Exclusive",
            label_a,
            label_b,
        )

    async with async_step("[2/3] Partner = partner A", soft=gaps) as s:
        await page.open()
        url = await page.filter_by("Partner", name_a)
        await check(
            s, f"partnerId={pid_a}", url, lambda r: r.get("PARTNER") == name_a, label_a, label_b
        )

    async with async_step(f"[3/3] Country = {country_y}", soft=gaps) as s:
        await page.open()
        url = await page.filter_by("Country", country_y)
        await check(
            s,
            f"country={code_y}",
            url,
            lambda r: code_y in r.get("COUNTRIES", ""),
            label_b,
            label_a,
        )

    assert not gaps, "territory filter gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the three territory filters narrow the list")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_sa_partner_module_028(
    sa_partners_client, seeded_partner, make_page, created_resources
):
    """PARTNER_UI_SA_PARTNER_MODULE_028: assigning / removing a territory shows in the Audit Log.

    PRD §12: "Territory assignment changes" are audited. Both actions (API) appear under the
    Audit Log's Partner category naming the territory, with the SA who did them. The log is
    written asynchronously — polled (≤ 2 min). Steps soft-collect.
    """
    audit = make_page(AuditLogPage)
    gaps: list[str] = []
    label = _label("TerrAudit")

    async with async_step("Setup: assign, then remove a territory (API)"):
        pid, _ = await _active_partner(seeded_partner, sa_partners_client, created_resources)
        r = await sa_partners_client.raw_assign_territory(
            make_territory(pid, countries=["IS"], exclusivityType="preferred", label=label)
        )
        assert r.status_code == 201, f"precondition: territory — {r.status_code}"
        tid = (r.json().get("data") or {}).get("_id")
        d = await sa_partners_client.delete_territory(tid, expected_status=None)
        assert d.status_code < 300, f"precondition: remove — {d.status_code}"

    hits: list[str] = []
    async with async_step("[1/3] Audit Log → Partner lists rows naming the territory") as s:
        await audit.open()
        await audit.filter_category("Partner")
        hits = await audit.wait_rows_naming(label, category="Partner")
        s.check(f"rows naming {label!r}", ">= 1", len(hits), ok=bool(hits))

    async with async_step("[2/3] Both actions are listed", soft=gaps) as s:
        for action in ("partner.territory.assigned", "partner.territory.removed"):
            row = next((h for h in hits if action in h), "")
            s.check(action, "<listed>", row[:120] or "<absent>", ok=bool(row))

    async with async_step("[3/3] Each row names the SA who acted", soft=gaps) as s:
        unnamed = [h[:120] for h in hits if "Unknown user" in h]
        s.check("actor", "<the SA's name>", unnamed or "<named>", ok=not unnamed)

    assert not gaps, "territory audit-log gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: territory changes are visible in the Audit Log")
