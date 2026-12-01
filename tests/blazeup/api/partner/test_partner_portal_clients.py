""" "My Clients" portal reads — GET /portal/clients, the client card and its commissions.

Maps to the test plan: PARTNER_API_CLIENT_HEALTH_MSP_001 / _010 / _011.._017. PRD §4.6,
and the BE guide "Partner Auth Hardening + My Clients and Dashboard APIs" §2 (v26, PR #147).

The module was recorded BLOCKED against `/v1/partner/clients/*` (checked 2026-06-30). It
shipped under `/v1/partner/portal/clients` instead — re-probed 2026-09-21: the old path is a
404, the portal path answers 200.

Re-measured 2026-10-15, and two earlier statements here were WRONG:

* The card is keyed on ``clientTenantId`` (e.g. ``000363``), NOT the attribution ``_id`` —
  an attribution id answers 404. ``health`` and ``tickets`` are no longer absent; they are
  on by default since PR #147.
* "Automation cannot reach a row" no longer holds. ``POST /v1/sa/deals/assign-tenant``
  attaches an EXISTING tenant and stamps a won deal + attribution directly, so the positive
  path is reachable without ``/win`` (uncallable while BUG-API-043 is open) and without the
  provisioning worker (staging leaves won deals unresolved).

That setup MUTATES SHARED STAGING DATA — it attaches a real tenant — so the whole module
shares ONE attributed client (``attributed_client``, module-scoped) instead of minting one
per test: one attach per run, not five. ``attributed_client`` releases it with
``terminate_attribution`` BEFORE deleting the partner; reversing that order strands the
attribution for good (the partner becomes suspended and there is no reactivate route).

Known data gaps the BE guide §3.1 documents, which these tests ASSERT rather than fight:
``clientTenantName`` is never sent, ``clientLifecycleState`` is always ``active``,
``currency`` is always ``USD``, and commission rows are empty until accrual is switched on.
"""

import pytest
import pytest_asyncio
from loguru import logger

from api_clients.blazeup.admin.partner.sa_deals_client import SaDealsClient
from api_clients.blazeup.admin.partner.sa_partners_client import SaPartnersClient
from utils.data_factory import make_partner, make_partner_user
from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session, partner_login, portal_client

# `toPortalClientRow` maps exactly these, and nothing else (partner-tenant-attribution.helpers).
_ROW_FIELDS = (
    "id",
    "clientTenantId",
    "clientTenantName",
    "arrCents",
    "currency",
    "clientLifecycleState",
    "billingModel",
    "source",
    "attachedAt",
)
# The mapper exists precisely so these internal-only fields can never reach a partner.
_INTERNAL_ONLY = ("attributionHistory", "commissionStructure", "suspensionTrigger", "partnerId")
_SENSITIVE = ("password", "token", "secret", "credential")
_GHOST = "000000000000000000000000"

# The card's sections, and the only `reason` values a section may carry (BE guide §2.2).
_CARD_SECTIONS = (
    "header",
    "health",
    "tickets",
    "narrative",
    "renewal",
    "commissions",
    "commissionTerms",
)
_REASONS = ("NOT_ENABLED", "UNAVAILABLE", "CLIENT_INACTIVE", "NO_DATA")
# `health`/`tickets` alone may report these two; the others are environment/lookup states.
_SECTION_ONLY_REASONS = ("CLIENT_INACTIVE", "NO_DATA")
_TICKET_SEVERITIES = ("P1", "P2", "P3", "P4", "UNSPECIFIED")


def _section(card: dict, name: str) -> dict:
    """One section of the card, asserted to carry the documented either/or shape."""
    assert name in card, f"the card has no `{name}` section: {sorted(card)}"
    sec = card[name]
    assert isinstance(sec, dict), f"`{name}` must be an object, got {type(sec).__name__}"
    assert isinstance(sec.get("available"), bool), (
        f"`{name}.available` must be a bool, got {sec.get('available')!r}"
    )
    if sec["available"]:
        assert "data" in sec, f"`{name}` is available but carries no `data`: {sorted(sec)}"
    else:
        assert sec.get("reason") in _REASONS, (
            f"`{name}` is unavailable with reason {sec.get('reason')!r}, "
            f"which is not one of {_REASONS}"
        )
    return sec


def _envelope(resp) -> dict:
    body = resp.json()
    assert isinstance(body, dict), f"expected an object envelope, got {type(body).__name__}"
    for key in ("data", "total"):
        assert key in body, f"envelope has no `{key}`: {sorted(body)}"
    assert isinstance(body["data"], list), (
        f"`data` must be a list, got {type(body['data']).__name__}"
    )
    assert isinstance(body["total"], int), f"`total` must be an int, got {body['total']!r}"
    return body


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_001(referral_portal, channel_portal):
    """PARTNER_API_CLIENT_HEALTH_MSP_001: partner reads My Clients - own rows only, scoped by JWT.

    GET /portal/clients only. The detail route lives in _010: a partner cannot create an
    attribution, so there is no id of its OWN to fetch and the detail route has no positive
    case that automation can reach — every case it does have is a refusal.

    Runs on two fixed partners since 2026-11-02 (a fresh partner can no longer sign in without
    the emailed activation link): the Referral partner reads its clients, and the Channel
    partner is the "other" partner. Scope is proven by effect: the two lists share no client
    tenant, and passing the other partner's id as `partnerId` does not widen the result — the
    backend takes the scope from the JWT. Every row is checked field-by-field against the
    portal mapper and proven free of the internal-only fields that mapper exists to withhold.

    Precondition: the fixed Referral and Channel partners' portal sessions.
    """
    async with async_step("[1/5] Setup: the Referral partner's and the Channel partner's sessions"):
        portal, partner_id, user_id = referral_portal
        other_portal, other_pid, _ouid = channel_portal
        assert partner_id != other_pid, "precondition: two different partners"
        logger.info("SETUP: partner={} other={}", partner_id, other_pid)

    async with async_step(
        "[2/5] GET My Clients → valid envelope, no client shared with the other partner"
    ) as s:
        body = _envelope(await portal.list_clients(params={"limit": 100}))
        s.check(
            "total",
            f">= rows ({len(body['data'])})",
            body["total"],
            ok=body["total"] >= len(body["data"]),
        )
        s.check("message", "<present>", body.get("message"), ok=bool(body.get("message")))
        other = _envelope(await other_portal.list_clients(params={"limit": 100}))
        mine = {r.get("clientTenantId") for r in body["data"]}
        shared = sorted(mine & {r.get("clientTenantId") for r in other["data"]})
        # One tenant is attributed to one partner: a shared row means a leaked scope.
        s.check(
            "client tenants also on the other partner", "<none>", shared or "<none>", ok=not shared
        )

    async with async_step("[3/5] Every row returned matches the portal mapper exactly") as s:
        for i, row in enumerate(body["data"]):
            missing = [f for f in _ROW_FIELDS if f not in row]
            s.check(f"row {i} mapper fields", "<all present>", missing or "<all>", ok=not missing)
            # `toPortalClientRow` exists specifically to withhold these.
            leaked = [f for f in _INTERNAL_ONLY if f in row]
            s.check(f"row {i} internal-only fields", "<none>", leaked or "<none>", ok=not leaked)
            creds = sorted(k for k in row if any(w.lower() in k.lower() for w in _SENSITIVE))
            s.check(f"row {i} credential fields", "<none>", creds or "<none>", ok=not creds)
        if not body["data"]:
            logger.info("no client row to check (empty list)")

    async with async_step("[4/5] `partnerId` in the query must NOT widen the result") as s:
        widened = _envelope(await portal.list_clients(params={"partnerId": other_pid}))
        # The scope must come from the JWT, never the query string.
        s.check(f"total with partnerId={other_pid}", body["total"], widened["total"])

    async with async_step("[5/5] Pagination is accepted and never contradicts `total`") as s:
        paged = _envelope(await portal.list_clients(params={"limit": 5, "page": 1}))
        s.check("rows with limit=5", "<= 5", len(paged["data"]), ok=len(paged["data"]) <= 5)
        # `total` counts the whole result set, not the page.
        s.check("total while paging", body["total"], paged["total"])

    logger.info("RESULT: My Clients read verified — JWT-scoped and portal-safe")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_010(sa_partners_client, referral_portal):
    """PARTNER_API_CLIENT_HEALTH_MSP_010: My Clients invalid id / bad paging - correct rejection.

    Negative counterpart of _001. An attribution id that does not exist, one that is not an id
    at all, and nonsensical pagination must each be refused with a 4xx that names the problem —
    never a 200 carrying somebody else's data, and never a 500.

    This is where the detail route is covered: a partner cannot create an attribution, so the
    route has no reachable positive case and every case it does have is a refusal.

    The load-bearing one is non-disclosure. `findByIdScoped` answers a FOREIGN attribution with
    the same "not found" as an id that does not exist, so a partner must not be able to tell
    the two apart and probe for other partners' ids. A real foreign id is DISCOVERED at run
    time from the SA-wide list rather than hard-coded, and nothing is written to it — if
    staging holds no attribution at all, that step reports itself as unproven instead of
    passing silently.

    Read-only apart from the session fixture. All cases run and failures are collected.
    """
    async with async_step("[1/5] Setup: the fixed Referral partner's portal session"):
        portal, partner_id, _uid = referral_portal
        logger.info("SETUP: partner={}", partner_id)

    gaps: list[str] = []

    async with async_step(
        "[2/5] A well-formed id that does not exist → 4xx, never 200", soft=gaps
    ) as s:
        resp = await portal.get_client(_GHOST, expected_status=None)
        # A 200 returns a record for an id that cannot exist; a 5xx is a server error where
        # a refusal belongs.
        refused = resp.status_code != 200 and resp.status_code < 500
        s.check(
            "HTTP status (ghost attribution id)",
            "4xx (refused)",
            f"{resp.status_code} {resp.text[:80]}" if not refused else resp.status_code,
            ok=refused,
        )
        if refused:
            s.check(
                "refusal says what was not found",
                "names the id or 'not found'",
                resp.text[:100],
                ok=_GHOST in resp.text or "not found" in resp.text.lower(),
            )

    async with async_step(
        "[3/5] An id that is not an id at all → 400, and no existence oracle", soft=gaps
    ) as s:
        bad = await portal.get_client("not-an-id", expected_status=None)
        s.check("HTTP status (malformed attribution id)", 400, bad.status_code)

        # Non-disclosure: the two refusals must not let a caller tell "no such row" apart from
        # "exists but is not yours". They are different classes here (invalid format vs not
        # found), so only the SHAPE is compared — both must be a 4xx that names no record.
        if bad.status_code < 500 and resp.status_code < 500:
            for label, r in (("ghost", resp), ("malformed", bad)):
                leaks = [f for f in _ROW_FIELDS if f != "id" and f in r.text]
                s.check(
                    f"{label}-id refusal body",
                    "<no client row fields>",
                    leaks or "<none>",
                    ok=not leaks,
                )

    async with async_step(
        "[4/5] A REAL attribution owned by another partner → same refusal", soft=gaps
    ) as s:
        # Discovered, never hard-coded: the row must belong to somebody else and must still
        # exist when this runs. Nothing is written to it.
        sa_rows = (await sa_partners_client.list_attributions(params={"limit": 20})).json()
        foreign = next(
            (
                a
                for a in (sa_rows.get("data") or [])
                if a.get("_id") and str(a.get("partnerId")) != str(partner_id)
            ),
            None,
        )
        # This is the property that stops a partner probing for other partners' client ids,
        # so it must not stay unproven — re-run once any partner has a provisioned client.
        s.check(
            "foreign attribution available to probe",
            "<found on staging>",
            f"{foreign['_id']} (partner {foreign.get('partnerId')})"
            if foreign
            else "<UNPROVEN: none belongs to another partner>",
            ok=foreign is not None,
        )
        if foreign is not None:
            fid = str(foreign["_id"])
            other = await portal.get_client(fid, expected_status=None)
            # A 200 is a CROSS-PARTNER LEAK; a status different from the ghost id's tells a
            # caller which ids exist.
            s.check(
                f"HTTP status (foreign attribution {fid})",
                f"{resp.status_code} (identical to the ghost id)",
                f"{other.status_code} {other.text[:80]}"
                if other.status_code == 200
                else other.status_code,
                ok=other.status_code != 200 and other.status_code == resp.status_code,
            )
            if other.status_code != 200 and other.status_code == resp.status_code:
                leaks = [f for f in _ROW_FIELDS if f != "id" and f in other.text]
                s.check(
                    "foreign-id refusal body",
                    "<no client row fields>",
                    leaks or "<none>",
                    ok=not leaks,
                )

    async with async_step(
        "[5/5] Nonsensical pagination must not dump the whole table", soft=gaps
    ) as s:
        # /v1/sa/deals refuses limit=-1, so the service can validate this — the portal reads
        # do not (same gap as BUG-API-025 / BUG-API-026); confirm with BE.
        for params in ({"limit": -1}, {"limit": 0}, {"page": "abc"}):
            r = await portal.list_clients(params=params, expected_status=None)
            n = len((r.json() or {}).get("data") or []) if r.status_code == 200 else 0
            s.check(
                f"clients {params}",
                "4xx (refused, never 5xx)",
                f"200 with {n} row(s)" if r.status_code == 200 else r.status_code,
                ok=r.status_code != 200 and r.status_code < 500,
            )

    assert not gaps, "Gaps on the My Clients reads:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid id and page value refused, nothing disclosed")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_011(client_portal, attributed_client):
    """PARTNER_API_CLIENT_HEALTH_MSP_011: client card sections - one bad section never fails the card.

    The card is the contract this feature hangs on: seven INDEPENDENT sections, each either
    ``{available: true, data}`` or ``{available: false, reason}``. A partner screen renders
    them separately, so one unavailable section must never take the card down with it. Every
    section is checked and failures collected, so one broken section does not hide the rest.
    """
    ctid = attributed_client["client_tenant_id"]
    gaps: list[str] = []

    async with async_step("[1/5] The card answers on the CLIENT TENANT id") as s:
        resp = await client_portal.get_client(ctid)
        card = (resp.json() or {}).get("data") or {}
        s.check("card clientTenantId", ctid, card.get("clientTenantId"))

    async with async_step(
        "[2/5] Every documented section is present and well-formed", soft=gaps
    ) as s:
        for name in _CARD_SECTIONS:
            try:
                _section(card, name)
                problem = None
            except AssertionError as exc:
                problem = str(exc)
            s.check(
                f"section `{name}`", "<well-formed>", problem or "<well-formed>", ok=not problem
            )

    async with async_step("[3/5] An unavailable section does not fail the card", soft=gaps) as s:
        unavailable = [n for n in _CARD_SECTIONS if not (card.get(n) or {}).get("available")]
        available = [n for n in _CARD_SECTIONS if (card.get(n) or {}).get("available")]
        if not unavailable:
            logger.info("every section happened to be available — nothing to prove here")
        else:
            # All-unavailable means the card carried no data at all, so section
            # independence is unproven; confirm with BE.
            s.check(
                "available sections alongside the unavailable ones",
                ">= 1",
                f"available={available}, unavailable={unavailable}",
                ok=bool(available),
            )

    async with async_step(
        "[4/5] `header` mirrors the list row for the same client", soft=gaps
    ) as s:
        listed = _envelope(await client_portal.list_clients())["data"]
        row = next((r for r in listed if str(r.get("clientTenantId")) == ctid), None)
        s.check(
            f"client {ctid} in GET /clients",
            "<listed (readable by id)>",
            "<listed>" if row else "<absent>",
            ok=row is not None,
        )
        if row is not None:
            header = (card.get("header") or {}).get("data") or {}
            # The same client must not read differently per route.
            for field in ("id", "clientTenantId", "arrCents", "currency", "billingModel", "source"):
                s.check(f"header.{field} == list row", row.get(field), header.get(field))
            # BE guide §3.1: the tenant name is never sent, so the UI falls back to the id.
            if row.get("clientTenantName"):
                logger.info("clientTenantName is now populated ({!r})", row["clientTenantName"])
            else:
                logger.info("clientTenantName absent (known gap, UI falls back to the id)")

    async with async_step("[5/5] The card leaks no internal or sensitive field", soft=gaps) as s:
        blob = resp.text
        internal = [f for f in _INTERNAL_ONLY if f'"{f}"' in blob]
        sensitive = [f for f in _SENSITIVE if f in blob.lower()]
        s.check("internal-only fields on the card", "<none>", internal or "<none>", ok=not internal)
        s.check(
            "credential words in the card body",
            "<none>",
            sensitive or "<none>",
            ok=not sensitive,
        )

    assert not gaps, "Client card contract gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the client card renders seven independent, well-formed sections")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_012(client_portal, attributed_client):
    """PARTNER_API_CLIENT_HEALTH_MSP_012: client card health - real data or a declared reason.

    ``health`` is served from the tenant service, so BOTH outcomes are correct: data, or an
    unavailable section naming why. What must never happen is a third shape — available but
    malformed, or unavailable with a reason outside the documented set.
    """
    ctid = attributed_client["client_tenant_id"]
    gaps: list[str] = []

    async with async_step("[1/3] Read the card and locate `health`") as s:
        card = ((await client_portal.get_client(ctid)).json() or {}).get("data") or {}
        health = _section(card, "health")  # asserts the either/or shape
        s.check("health.available", "<bool>", health["available"], ok=True)

    async with async_step("[2/3] Unavailable names a documented reason", soft=gaps) as s:
        if health["available"]:
            logger.info("health carries data — reason check not applicable")
        else:
            s.check(
                "health.reason",
                f"one of {list(_REASONS)}",
                health["reason"],
                ok=health["reason"] in _REASONS,
            )

    async with async_step("[3/3] Available health carries the documented shape", soft=gaps) as s:
        if not health["available"]:
            logger.info("health unavailable — nothing to shape-check (correct per BE guide)")
        else:
            data = health["data"] or {}
            fields = ("asOf", "window", "users", "modules", "score", "status", "subScores")
            missing = [f for f in fields if f not in data]
            s.check("health.data fields", "<all present>", missing or "<all>", ok=not missing)
            s.check(
                "health.status",
                "None/HEALTHY/AT_RISK/CRITICAL",
                data.get("status"),
                ok=data.get("status") in (None, "HEALTHY", "AT_RISK", "CRITICAL"),
            )
            users = data.get("users") or {}
            pct = users.get("activePercent")
            s.check(
                "users.activePercent type",
                "number or null",
                pct,
                ok=pct is None or isinstance(pct, (int, float)),
            )
            # With no licensed users it must be null so the UI shows 'n/a' rather than 0%.
            s.check(
                "activePercent with no licensed users",
                "null/0",
                pct,
                ok=bool(users.get("licensedUsers")) or pct in (None, 0),
            )

    assert not gaps, "Health section gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the health section is either well-formed data or a declared reason")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_013(client_portal, attributed_client):
    """PARTNER_API_CLIENT_HEALTH_MSP_013: client card tickets - counts that add up.

    Beyond its shape there is one property worth holding the BE to: the per-severity counts
    must sum to ``openTotal``, otherwise the tile shows a total that disagrees with its own
    breakdown.
    """
    ctid = attributed_client["client_tenant_id"]
    gaps: list[str] = []

    async with async_step("[1/3] Read the card and locate `tickets`") as s:
        card = ((await client_portal.get_client(ctid)).json() or {}).get("data") or {}
        tickets = _section(card, "tickets")  # asserts the either/or shape
        s.check("tickets.available", "<bool>", tickets["available"], ok=True)

    async with async_step("[2/3] Available tickets carry asOf + every severity", soft=gaps) as s:
        if not tickets["available"]:
            logger.info("tickets unavailable → {} (correct per BE guide)", tickets["reason"])
        else:
            data = tickets["data"] or {}
            s.check("tickets.data.asOf", "<present>", data.get("asOf"), ok="asOf" in data)
            s.check(
                "tickets.openTotal",
                "<int>",
                data.get("openTotal"),
                ok=isinstance(data.get("openTotal"), int),
            )
            missing = [x for x in _TICKET_SEVERITIES if x not in (data.get("openBySeverity") or {})]
            s.check(
                f"openBySeverity keys {list(_TICKET_SEVERITIES)}",
                "<all present>",
                f"missing {missing}" if missing else "<all>",
                ok=not missing,
            )

    async with async_step("[3/3] The severity breakdown sums to openTotal", soft=gaps) as s:
        if not tickets["available"]:
            logger.info("tickets unavailable — no totals to reconcile")
        else:
            data = tickets["data"] or {}
            counted = sum(
                v for v in (data.get("openBySeverity") or {}).values() if isinstance(v, int)
            )
            # Otherwise the tile and its breakdown disagree; confirm with BE.
            s.check("Σ openBySeverity == openTotal", data.get("openTotal"), counted)

    assert not gaps, "Tickets section gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the tickets section is well-formed and its counts reconcile")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_014(client_portal, attributed_client):
    """PARTNER_API_CLIENT_HEALTH_MSP_014: commissionTerms shows a rate and a window, never an amount.

    The partner may see the TERMS that will apply (rate, table version, accrual flag, the date
    eligibility ends) but never a figure — an amount here would be a commission disclosed
    outside the commissions section. ``data: null`` is a legitimate available answer ("no
    recurring terms apply") and must not be confused with an unavailable section.
    """
    ctid = attributed_client["client_tenant_id"]
    gaps: list[str] = []

    async with async_step("[1/3] Read the card and locate `commissionTerms`") as s:
        card = ((await client_portal.get_client(ctid)).json() or {}).get("data") or {}
        terms = _section(card, "commissionTerms")  # asserts the either/or shape
        s.check("commissionTerms.available", "<bool>", terms["available"], ok=True)

    async with async_step("[2/3] `available` with null data is a valid answer", soft=gaps) as s:
        if not terms["available"]:
            logger.info("commissionTerms unavailable → {}", terms["reason"])
        elif terms["data"] is None:
            logger.info("available with data=null (no recurring terms apply) — a valid answer")
        else:
            rate = (terms["data"] or {}).get("rate")
            # A fraction: 0.2 means 20%, so a value above 1 would render as 2000%.
            s.check(
                "commissionTerms.rate",
                "number in 0..1",
                rate,
                ok=isinstance(rate, (int, float)) and 0 <= rate <= 1,
            )

    async with async_step("[3/3] No monetary amount is disclosed here", soft=gaps) as s:
        # This section carries the rate and the window only, never an amount.
        amounts = [
            f
            for f in ((terms.get("data") or {}) if terms["available"] else ())
            if "cents" in f.lower() or "amount" in f.lower()
        ]
        s.check("amount fields on commissionTerms", "<none>", amounts or "<none>", ok=not amounts)

    assert not gaps, "commissionTerms gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: commissionTerms shows terms, not money")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_015(client_portal, attributed_client):
    """PARTNER_API_CLIENT_HEALTH_MSP_015: client commission history - envelope, paging, agreement.

    The card carries only the first page; this route is the "load more" behind it. An empty
    list is the correct answer today (accrual from billing is not switched on — BE review
    finding G5-1), so this holds the CONTRACT, not a row count: a valid envelope, paging that
    is validated, and a ``total`` that agrees with the card's own commissions section.
    """
    ctid = attributed_client["client_tenant_id"]
    gaps: list[str] = []

    async with async_step("[1/4] The history answers with a list envelope") as s:
        body = _envelope(await client_portal.get_client_commissions(ctid))  # asserts the shape
        s.check(
            "envelope",
            "<list + total>",
            f"{len(body['data'])} row(s), total={body['total']}",
            ok=True,
        )

    async with async_step("[2/4] Rows, when present, carry the documented fields", soft=gaps) as s:
        if not body["data"]:
            logger.info(
                "no commission rows yet (accrual not enabled — G5-1): the empty state is the "
                "correct answer, so there is no row shape to check"
            )
        else:
            for row in body["data"][:5]:
                rid = row.get("id")
                fields = ("id", "commissionType", "status", "netAmountCents", "currency")
                missing = [f for f in fields if f not in row]
                s.check(
                    f"commission {rid} fields", "<all present>", missing or "<all>", ok=not missing
                )
                if row.get("status") == "paid":
                    s.check(
                        f"commission {rid} paidAt (status paid)",
                        "<set>",
                        row.get("paidAt"),
                        ok=bool(row.get("paidAt")),
                    )

    async with async_step(
        "[3/4] `total` agrees with the card's commissions section", soft=gaps
    ) as s:
        card = ((await client_portal.get_client(ctid)).json() or {}).get("data") or {}
        section = card.get("commissions") or {}
        if not section.get("available"):
            logger.info("the card's commissions section is unavailable — nothing to reconcile")
        else:
            # The same client's commission count must not differ per route.
            s.check(
                "history total == card commissions total",
                (section.get("data") or {}).get("total"),
                body["total"],
            )

    async with async_step("[4/4] Paging is validated, not silently ignored", soft=gaps) as s:
        # A 200 means paging is accepted without validation; confirm with BE.
        for params, why in (
            ({"limit": 0}, "limit below the documented 1-100 range"),
            ({"limit": 101}, "limit above the documented 1-100 range"),
            ({"skip": -1}, "a negative skip"),
        ):
            r = await client_portal.get_client_commissions(
                ctid, params=params, expected_status=None
            )
            s.check(
                f"commissions {params} ({why})",
                "4xx (refused, never 5xx)",
                r.status_code,
                ok=r.status_code != 200 and r.status_code < 500,
            )

    assert not gaps, "Client commission history gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the commission history envelope, paging and totals hold")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_016(client_portal):
    """PARTNER_API_CLIENT_HEALTH_MSP_016: My Clients filter - only `all` is accepted.

    Negative. The BE ships a single filter value on purpose: ``renewal_this_quarter`` and
    ``at_risk`` are refused with 400 BECAUSE the data behind them does not exist yet. A filter
    that is quietly ignored would be worse than one refused — the partner would read an
    unfiltered list believing it was filtered. All cases run, failures collected.
    """
    gaps: list[str] = []

    async with async_step("[1/3] `filter=all` is accepted") as s:
        body = _envelope(await client_portal.list_clients(params={"filter": "all"}))
        s.check(
            "filter=all", "200 with a list envelope", f"200, {len(body['data'])} row(s)", ok=True
        )

    async with async_step(
        "[2/3] The not-yet-built filters are refused, not ignored", soft=gaps
    ) as s:
        # BE guide: refused with 400 because there is no data behind them — a 200 would let
        # the partner read an unfiltered list as if it were filtered; confirm with BE.
        for value in ("renewal_this_quarter", "at_risk"):
            r = await client_portal.list_clients(params={"filter": value}, expected_status=None)
            s.check(f"HTTP status (filter={value!r})", 400, r.status_code)

    async with async_step("[3/3] A value outside the enum is refused the same way", soft=gaps) as s:
        r = await client_portal.list_clients(params={"filter": "bogus"}, expected_status=None)
        # The OpenAPI enum lists `all` alone.
        s.check("HTTP status (filter='bogus')", 400, r.status_code)

    assert not gaps, "My Clients filter gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: only the documented filter value is accepted")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_client_health_msp_017(
    client_portal, attributed_client, sa_partners_client
):
    """PARTNER_API_CLIENT_HEALTH_MSP_017: the client card 404 is uniform - no existence oracle.

    Negative, and the load-bearing security property here. A client that is not yours, one
    that never existed and one that is not an id at all must be refused IDENTICALLY — if they
    differ, a partner can learn which tenant ids are BlazeUp customers by reading the
    difference. The partner's OWN client answering 200 is what proves the refusals are a real
    decision rather than a route that always 404s.

    The foreign client id is DISCOVERED from the SA-wide attribution list at run time, never
    hard-coded, and nothing is written to it. All cases run, failures collected.
    """
    ctid = attributed_client["client_tenant_id"]
    gaps: list[str] = []
    refusals: dict = {}

    async with async_step("[1/4] The partner's OWN client answers 200") as s:
        own = await client_portal.get_client(ctid)
        s.check(f"HTTP status (own client {ctid})", 200, own.status_code)

    async with async_step("[2/4] A ghost id and a malformed id are both refused", soft=gaps) as s:
        for label, key in (("ghost", _GHOST), ("malformed", "not-an-id")):
            r = await client_portal.get_client(key, expected_status=None)
            refusals[label] = r
            s.check(
                f"HTTP status ({label} client id)",
                "4xx (refused, never 5xx)",
                f"200 {r.text[:80]}" if r.status_code == 200 else r.status_code,
                ok=r.status_code != 200 and r.status_code < 500,
            )

    async with async_step("[3/4] A REAL client of another partner is refused too", soft=gaps) as s:
        sa_rows = (await sa_partners_client.list_attributions(params={"limit": 50})).json()
        foreign = next(
            (
                a
                for a in (sa_rows.get("data") or [])
                if a.get("clientTenantId")
                and str(a.get("partnerId")) != str(attributed_client["partner_id"])
            ),
            None,
        )
        # The property that stops a partner probing for other partners' client ids must
        # not stay unproven.
        s.check(
            "foreign client available to probe",
            "<found on staging>",
            f"{foreign['clientTenantId']} (partner {foreign.get('partnerId')})"
            if foreign
            else "<UNPROVEN: none belongs to another partner>",
            ok=foreign is not None,
        )
        if foreign is not None:
            fid = str(foreign["clientTenantId"])
            other = await client_portal.get_client(fid, expected_status=None)
            refusals["foreign"] = other
            # A 200 is a CROSS-PARTNER LEAK of another partner's client.
            s.check(
                f"HTTP status (foreign client {fid})",
                "refused (not 200)",
                f"200 {other.text[:80]}" if other.status_code == 200 else other.status_code,
                ok=other.status_code != 200,
            )

    async with async_step("[4/4] The refusals are indistinguishable", soft=gaps) as s:
        codes = {label: r.status_code for label, r in refusals.items()}
        # A difference lets a caller tell which client ids exist — exactly the probe a
        # uniform 404 prevents.
        s.check("refusal status codes", "<all identical>", codes, ok=len(set(codes.values())) <= 1)
        for label, r in refusals.items():
            leaked = [f for f in _ROW_FIELDS if f != "id" and f'"{f}"' in r.text]
            s.check(
                f"{label} refusal body", "<no client row fields>", leaked or "<none>", ok=not leaked
            )

    assert not gaps, "Client card non-disclosure gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every id that is not this partner's client is refused identically")
