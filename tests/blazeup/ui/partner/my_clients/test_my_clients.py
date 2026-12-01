"""Partner Portal — My Clients (/clients, PRD §4.6) (UI, MY_CLIENTS).

    PARTNER_UI_MY_CLIENTS_002 — the list shows the partner's post-close clients.
    PARTNER_UI_MY_CLIENTS_003 — client detail shows ARR, renewal, usage, tickets and CSM.
    PARTNER_UI_MY_CLIENTS_008 — Quick filter Status keeps only clients of that status.
    PARTNER_UI_MY_CLIENTS_009 — search by client name keeps only matching clients.
    PARTNER_UI_MY_CLIENTS_014 — Group By Source + Filter More Options (Source, Billing),
                                checked against GET …/portal/clients.
    PARTNER_UI_MY_CLIENTS_015 — CLIENT / ARR AT SIGNING / CLIENT SINCE sort both ways and reset.
    PARTNER_UI_MY_CLIENTS_016 — every client-detail tab opens and renders its sections.
    PARTNER_UI_SECURITY_COMPLIANCE_001 — another partner's client is not visible by URL.

Read-only, on the shared partner (PARTNER_CHANNEL_EMAIL), whose clients come from won deals —
the E2E deal-lifecycle TCs add one per run. A client row is keyed by its tenant id, which
the CLIENT column prints on this build.
"""

import datetime
import re

import pytest
from loguru import logger

from locators.blazeup.partner.clients_locators import ClientsLocators
from pages.blazeup.partner.clients_page import ClientsPage
from utils.log_helper import async_step
from utils.sorting import icu_sort_key


async def _open(clients: ClientsPage) -> list[dict[str, str]]:
    await clients.open()
    await clients.wait_ready()
    rows = await clients.rows()
    if not rows:
        pytest.skip("BLOCKED: the partner has no client yet — run an E2E deal lifecycle first")
    return rows


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_clients_002(make_partner_page):
    """PARTNER_UI_MY_CLIENTS_002: My Clients lists the partner's post-close clients.

    The counters, the table and the pager must tell the same story: every client row is
    counted, every row carries a known status, and the Active counter equals the ACTIVE rows.
    """
    clients = make_partner_page(ClientsPage)

    async with async_step("Setup: open My Clients (/clients)"):
        rows = await _open(clients)

    async with async_step("[1/3] The page shows the four counters and the client table") as s:
        for label in ClientsPage.COUNTER_CARDS:
            value = await clients.counter(label)
            s.check(f"counter '{label}'", "<number>", value, ok=value is not None)
        s.check("columns", list(ClientsPage.TABLE_HEADERS), await clients.column_headers())

    async with async_step("[2/3] Every client row is listed and carries a known status") as s:
        total = await clients.counter("Total clients")
        s.check("rows = 'Total clients'", total, len(rows))
        s.check("rows = pager total", await clients.pagination_total(), len(rows))
        bad = [r.get("CLIENT") for r in rows if r.get("STATUS") not in ClientsPage.STATUSES]
        s.check("STATUS of every row", list(ClientsPage.STATUSES), bad or "<all known>", ok=not bad)
        empty = [
            r.get("CLIENT")
            for r in rows
            if not r.get("CLIENT SINCE") or not r.get("ARR AT SIGNING")
        ]
        s.check(
            "CLIENT SINCE + ARR AT SIGNING filled",
            "<all rows>",
            empty or "<all rows>",
            ok=not empty,
        )

    async with async_step("[3/3] The Active counter equals the ACTIVE rows") as s:
        active = sum(1 for r in rows if r.get("STATUS") == "ACTIVE")
        s.check("'Active clients'", active, await clients.counter("Active clients"))

    logger.info("RESULT: My Clients lists {} client(s)", len(rows))


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_clients_003(make_partner_page):
    """PARTNER_UI_MY_CLIENTS_003: client detail shows ARR, renewal, usage, tickets and CSM.

    Soft-collect: every part of the client card is checked, so one run lists every gap.
    """
    clients = make_partner_page(ClientsPage)
    gaps: list[str] = []

    async with async_step("Setup: open My Clients and the first client's detail"):
        rows = await _open(clients)
        # The CLIENT column shows the client's name; the detail route carries the tenant id.
        tenant = await clients.open_client(rows[0]["CLIENT"])

    async with async_step(
        "[1/5] The detail page opens on the client with its tabs", soft=gaps
    ) as s:
        text = await clients.main_text()
        s.check("client id on the page", tenant, tenant if tenant in text else "<absent>")
        missing = [t for t in ClientsPage.DETAIL_TABS if t not in text]
        s.check("tabs", list(ClientsPage.DETAIL_TABS), missing or "<all present>", ok=not missing)

    async with async_step("[2/5] ARR is shown", soft=gaps) as s:
        s.check(
            "ARR at signing",
            "<amount>",
            await clients.arr_at_signing() or "<absent>",
            ok=bool(await clients.arr_at_signing()),
        )

    async with async_step("[3/5] Health score and Support tickets load", soft=gaps) as s:
        for section in ("Health score", "Support tickets"):
            failed = await clients.section_load_error(section)
            s.check(
                section,
                "<loaded>",
                "Couldn't load this section" if failed else "<loaded>",
                ok=not failed,
            )

    async with async_step("[4/5] The renewal date and the CSM are shown", soft=gaps) as s:
        text = await clients.main_text()
        s.check(
            "renewal",
            "<renewal date>",
            "<shown>" if "Renew" in text else "<absent>",
            ok="Renew" in text,
        )
        csm = "CSM" in text or "Customer Success" in text
        s.check("CSM", "<CSM name>", "<shown>" if csm else "<absent>", ok=csm)

    async with async_step("[5/5] The Usage tab shows the client's usage", soft=gaps) as s:
        await clients.open_detail_tab("Usage")
        empty = await clients.usage_empty()
        s.check(
            "usage",
            "<usage data>",
            "Usage isn't available yet" if empty else "<shown>",
            ok=not empty,
        )

    assert not gaps, f"Gaps on the client detail of {tenant}:\n  - " + "\n  - ".join(gaps)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_clients_008(make_partner_page):
    """PARTNER_UI_MY_CLIENTS_008: Quick filter Status keeps only clients of that status.

    For each Quick Filter status (Active / Suspended / Churned) the list keeps only rows
    whose STATUS badge matches, and as many as that status's counter card shows. Each status
    starts from a freshly opened page so filters never stack. Soft-collect: one wrong status
    does not hide the others. Re-scoped 2026-10-26 from "Health: At risk" — the Quick Filter
    no longer offers Health and the table has no health column.
    """
    clients = make_partner_page(ClientsPage)
    gaps: list[str] = []

    async with async_step("Setup: open My Clients; read the status counter cards") as s:
        before = await _open(clients)
        counts = {
            status: await clients.counter(card)
            for status, (_, card) in ClientsPage.QUICK_FILTER_STATUS.items()
        }
        s.check("counter cards", "<all read>", counts, ok=None not in counts.values())

    for n, (status, (badge, _)) in enumerate(ClientsPage.QUICK_FILTER_STATUS.items(), start=1):
        async with async_step(
            f"[{n}/3] Quick Filter → Status: {status} keeps only {badge} clients", soft=gaps
        ) as s:
            if n > 1:
                await clients.open()
                await clients.wait_ready()
            await clients.apply_quick_filter(status)
            rows = await clients.rows()
            shown = await clients.pagination_total() if rows else 0
            others = [f"{r['CLIENT']}: {r.get('STATUS')}" for r in rows if r.get("STATUS") != badge]
            s.check(f"rows not {badge}", "[]", others or "[]", ok=not others)
            s.check(f"clients listed ({status})", counts[status], shown)

    logger.info("Status quick filter checked against {} client(s): {}", len(before), counts)
    assert not gaps, "Status quick filter gaps:\n  - " + "\n  - ".join(gaps)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_clients_009(make_partner_page):
    """PARTNER_UI_MY_CLIENTS_009: searching a client by name keeps only matching clients.

    Negative in the same TC: a name matching nothing leaves no client row. The name searched
    is the one the CLIENT column prints, i.e. what a user would type.
    """
    clients = make_partner_page(ClientsPage)
    gaps: list[str] = []

    async with async_step("Setup: open My Clients"):
        rows = await _open(clients)
        name = rows[-1]["CLIENT"]

    async with async_step(f"[1/2] Search '{name}' → only that client is listed", soft=gaps) as s:
        await clients.search(name)
        found = [r["CLIENT"] for r in await clients.rows()]
        s.check("rows", [name], found, ok=bool(found) and all(name in f for f in found))
        if not found:
            logger.info("Empty state: {}", await clients.empty_state_text())

    async with async_step(
        "[2/2] Search a name matching nothing → no client is listed", soft=gaps
    ) as s:
        await clients.search("zz-no-such-client")
        s.check("rows", 0, len(await clients.rows()))

    assert not gaps, "Gaps on the client search:\n  - " + "\n  - ".join(gaps)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_001(make_partner_page, sa_partners_client):
    """PARTNER_UI_SECURITY_COMPLIANCE_001: another partner's client is not visible in the portal.

    The portal opens a client by URL (/clients/<tenant id>), so the cross-partner vector is a
    guessed or shared link. Another partner's tenant must answer exactly like a tenant that
    does not exist — no data, and no "exists but not yours" difference to probe with.
    """
    clients = make_partner_page(ClientsPage)

    async with async_step(
        "Setup: own clients (UI) + one tenant attributed to another partner (SA API)"
    ):
        # Tenant ids from the list request: the CLIENT column shows the company name since
        # 2026-11-03 (it used to show the tenant id), and a name in the URL is "not found".
        api = await clients.open_with_api()
        if not api:
            pytest.skip("BLOCKED: the partner has no client yet — run an E2E deal lifecycle first")
        mine = [str(c["clientTenantId"]) for c in api if c.get("clientTenantId")]
        rows = (
            await sa_partners_client.list_attributions(params={"status": "active", "limit": 100})
        ).json()
        foreign = next(
            (
                a["clientTenantId"]
                for a in rows.get("data") or []
                if a.get("clientTenantId") not in mine
            ),
            None,
        )
        if not foreign:
            pytest.skip("BLOCKED: no tenant attributed to another partner found on staging")
        logger.info("SETUP: own clients {} · foreign tenant {}", mine, foreign)

    async with async_step("[1/3] The partner's own client opens (control)") as s:
        await clients.open_client_url(mine[0])
        s.check(
            "own client",
            "<detail page>",
            "<not found>" if await clients.client_not_found() else "<detail page>",
            ok=not await clients.client_not_found(),
        )

    async with async_step(
        f"[2/3] Another partner's client ({foreign}) by URL → not found, no data"
    ) as s:
        await clients.open_client_url(foreign)
        text = await clients.main_text()
        s.check(
            "message",
            "This client was not found.",
            "<shown>" if await clients.client_not_found() else text[:120],
            ok=await clients.client_not_found(),
        )
        leaked = [
            w for w in ("ARR at signing", "Client information", "Commission terms") if w in text
        ]
        s.check("client data shown", "[]", leaked or "[]", ok=not leaked)
        foreign_text = text.replace(foreign, "<id>")

    async with async_step("[3/3] A made-up id answers the same — no existence oracle") as s:
        ghost = "999999"
        await clients.open_client_url(ghost)
        ghost_text = (await clients.main_text()).replace(ghost, "<id>")
        s.check(
            "same page as for a foreign tenant",
            foreign_text,
            ghost_text,
            ok=ghost_text == foreign_text,
        )


def _contiguous(values: list[str]) -> bool:
    """True when equal values sit next to each other (what Group By does — no headers)."""
    seen: list[str] = []
    for v in values:
        if not seen or seen[-1] != v:
            if v in seen:
                return False
            seen.append(v)
    return True


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_clients_014(make_partner_page):
    """PARTNER_UI_MY_CLIENTS_014: Group By Source and Filter More Options narrow the list right.

    The expected rows come from the GET …/portal/clients the page loads. Steps soft-collect.
    """
    clients = make_partner_page(ClientsPage)
    gaps: list[str] = []
    src = ClientsLocators.SOURCE_LABELS

    async with async_step("Setup: open My Clients and read the clients it loads"):
        api = await clients.open_with_api()
        if not api:
            pytest.skip("BLOCKED: the partner has no client yet — run an E2E deal lifecycle first")
        total = len(api)
        sources = {src.get(c.get("source"), c.get("source")) for c in api}
        logger.info("clients API: {} rows, sources {}", total, sorted(sources))

    def n_with(**match) -> int:
        return sum(all(src.get(c.get(k), c.get(k)) in v for k, v in match.items()) for c in api)

    async with async_step(
        "[1/5] Group By Source → same clients, each source in one block", soft=gaps
    ) as s:
        await clients.group_by("Source")
        values = await clients.column("SOURCE")
        s.check(
            "URL ?group=", "<set>", clients.url_param("group"), ok=bool(clients.url_param("group"))
        )
        s.check("rows", total, len(values))
        s.check("SOURCE forms blocks", "<grouped>", values, ok=_contiguous(values))

    async with async_step("[2/5] A reload keeps the grouping", soft=gaps) as s:
        await clients.reload()
        values = await clients.column("SOURCE")
        s.check("SOURCE forms blocks after reload", "<grouped>", values, ok=_contiguous(values))

    async with async_step(
        "[3/5] More Options · Source = Referral → only Referral clients", soft=gaps
    ) as s:
        await clients.group_by("None")
        await clients.set_more_filter("Source", ["Referral"])
        values = await clients.column("SOURCE")
        s.check("rows", n_with(source={"Referral"}), len(values))
        s.check(
            "SOURCE of every row",
            "Referral",
            sorted(set(values)) or "<none>",
            ok=set(values) <= {"Referral"},
        )
        s.check("Filter button", "1 Filter", await clients.filter_button_text())

    async with async_step(
        "[4/5] + Co-sell, + Billing = Direct → the union, still Direct only", soft=gaps
    ) as s:
        await clients.set_more_filter("Source", ["Co-sell"])
        await clients.set_more_filter("Billing", ["Direct"])
        rows = await clients.rows()
        want = n_with(source={"Referral", "Co-sell"}, billingModel={"Direct"})
        s.check("rows", want, len(rows))
        s.check(
            "SOURCE of every row",
            "Referral | Co-sell",
            sorted({r.get("SOURCE") for r in rows}) or "<none>",
            ok={r.get("SOURCE") for r in rows} <= {"Referral", "Co-sell"},
        )
        s.check(
            "BILLING of every row",
            "Direct",
            sorted({r.get("BILLING") for r in rows}) or "<none>",
            ok={r.get("BILLING") for r in rows} <= {"Direct"},
        )

    async with async_step("[5/5] Clear both filters → every client is back", soft=gaps) as s:
        await clients.set_more_filter("Source", None)
        await clients.set_more_filter("Billing", None)
        s.check("rows", total, len(await clients.rows()))
        s.check("Filter button", "Filter", await clients.filter_button_text())

    assert not gaps, "Group By / More Options gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: Group By Source and More Options filters narrow My Clients correctly")


def _amount(text: str) -> float | None:
    m = re.search(r"([\d,]+(?:\.\d+)?)", text or "")
    return float(m.group(1).replace(",", "")) if m else None


def _date(text: str) -> datetime.date | None:
    m = re.search(r"(\d{1,2}) ([A-Z][a-z]{2}),? (\d{4})", text or "")
    return datetime.datetime.strptime(" ".join(m.groups()), "%d %b %Y").date() if m else None


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_clients_015(make_partner_page):
    """PARTNER_UI_MY_CLIENTS_015: CLIENT / ARR AT SIGNING / CLIENT SINCE sort both ways; a 3rd click resets.

    Sorting is server-side (?sort=<key>:<dir>). CLIENT is expected in alphabetical order
    regardless of case (as the Team page sorts); ARR by the amount shown; CLIENT SINCE by
    date. Steps soft-collect.
    """
    clients = make_partner_page(ClientsPage)
    gaps: list[str] = []

    async with async_step("Setup: open My Clients (default order)"):
        rows = await _open(clients)
        default = [r["CLIENT"] for r in rows]

    checks = (
        (
            "CLIENT",
            lambda vals, rev: vals == sorted(vals, key=icu_sort_key, reverse=rev),
            lambda v: v,
        ),
        ("ARR AT SIGNING", None, _amount),
        ("CLIENT SINCE", None, _date),
    )
    for n, (header, ordered, parse) in enumerate(checks, start=1):
        async with async_step(f"[{n}/4] {header}: ascending, then descending", soft=gaps) as s:
            for direction, reverse in (("asc", False), ("desc", True)):
                aria = await clients.sort_by(header)
                values = await clients.column(header)
                logger.info("{} {}: {}", header, direction, values)
                key = ClientsLocators.SORT_KEYS[header]
                s.check(
                    f"URL ?sort= ({direction})", f"{key}%3A{direction}", clients.url_param("sort")
                )
                s.check(
                    f"aria-sort ({direction})", "ascending" if not reverse else "descending", aria
                )
                parsed = [parse(v) for v in values]
                ok = (
                    ordered(values, reverse)
                    if ordered
                    else (None not in parsed and parsed == sorted(parsed, reverse=reverse))
                )
                s.check(
                    f"{header} in {direction} order", "<sorted>", values, ok=bool(values) and ok
                )
            await clients.sort_by(header)  # third click: back to the default order

    async with async_step("[4/4] A third click resets to the default order", soft=gaps) as s:
        s.check("URL ?sort=", None, clients.url_param("sort"))
        s.check("order", default, await clients.column("CLIENT"))

    assert not gaps, "Sort gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: My Clients sorts both ways and resets")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_clients_016(make_partner_page):
    """PARTNER_UI_MY_CLIENTS_016: every client-detail tab opens, is selected and renders its sections.

    Steps soft-collect so one run names every tab that misses a section or fails to load.
    """
    clients = make_partner_page(ClientsPage)
    gaps: list[str] = []

    async with async_step("Setup: open the first client's detail"):
        rows = await _open(clients)
        tenant = await clients.open_client(rows[0]["CLIENT"])
        since = _date(rows[0].get("CLIENT SINCE", ""))

    for n, (tab, sections) in enumerate(ClientsLocators.DETAIL_TAB_SECTIONS.items(), start=1):
        async with async_step(
            f"[{n}/4] {tab}: selected, its sections render, nothing fails", soft=gaps
        ) as s:
            await clients.open_detail_tab(tab)
            s.check(f"{tab} selected", True, await clients.detail_tab_selected(tab))
            text = await clients.main_text()
            missing = [sec for sec in sections if sec not in text]
            s.check(f"{tab} sections", list(sections), missing or "<all shown>", ok=not missing)
            s.check(f"{tab} load error", False, ClientsLocators.SECTION_LOAD_ERROR in text)
            if tab == "Company profile" and since:
                created = _date(text[text.find("Created") :])
                s.check(
                    "Created = Client since",
                    since.isoformat(),
                    created.isoformat() if created else "<none>",
                )

    assert not gaps, f"Client detail gaps ({tenant}):\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every client-detail tab of {} renders", tenant)
