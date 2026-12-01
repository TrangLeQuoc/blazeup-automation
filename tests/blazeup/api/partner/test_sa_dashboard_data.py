"""Partner Dashboard Data API — partner-portal dashboard KPIs (service: sa-partners-api).

Maps to the Partner Platform test plan: PARTNER_API_DASHBOARD_DATA_*.

``GET /sa-partners-api/v1/partner/portal/dashboard`` is a PARTNER-PORTAL endpoint
(needs a partner JWT, not the SA token). The session is minted self-contained from
the SA side via ``utils.partner_portal.mint_partner_session``. No billing plan
involved, so no sa-plans dependency.
"""

from datetime import UTC, datetime, timedelta

import pytest
from loguru import logger

from api_clients.blazeup.admin.partner.sa_partners_client import SaPartnersClient
from utils.data_factory import make_deal
from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session, portal_client

_SENSITIVE = ("password", "token", "secret", "pwd", "credential")

# The v26 aggregate (BE guide "Partner Auth Hardening + My Clients and Dashboard APIs" §3).
# Measured 2026-10-15: these are the sections and the EXACT keys the endpoint returns. The
# counts are asserted as an exact set, not a subset — an unexpected deal status is a value
# the UI has no tile for, and a missing one is a tile that silently renders nothing.
_SECTIONS = ("partner", "deals", "commissions", "pipeline", "clients")
_DEAL_STATUSES = ("registered", "approved", "in_progress", "won", "lost", "expired", "rejected")
_COMMISSION_KEYS = (
    "totalEarnedCents",
    "earnedYtdCents",
    "totalPendingCents",
    "totalPaidCents",
    "clawbackExposureCents",
)
_PIPELINE_KEYS = ("openCount", "openEstimatedAcvCents", "closingCount")
_LIFECYCLE_STATES = ("active", "suspended", "churned")
# The programme tier ladder, bottom to top (PRD §2.1; SA analytics Tier Distribution).
_TIERS = ("registered", "select", "advanced", "premier")
# `data.tier` as shipped 2026-10-22 (measured live).
_TIER_KEYS = (
    "current",
    "projectedTier",
    "nextTier",
    "arrCents",
    "remainingToNextCents",
    "progressPct",
    "currency",
)
# "Open" is exactly these three statuses (BE guide §3, `pipeline.openCount`).
_OPEN_STATUSES = ("registered", "approved", "in_progress")
# §5 "Coming next": the partner object will be trimmed to an allow-list. Until then these
# SA-only fields ride along on a partner-facing response.
_SA_ONLY = (
    "internalNotes",
    "assignedSaUserId",
    "approvalChain",
    "approvalRequesterId",
    "requiredApprovers",
    "approvers",
    "approvedBy",
)


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_001(referral_portal):
    """PARTNER_API_DASHBOARD_DATA_001: partner dashboard stats - KPI schema is returned.

    Contract on ``GET /sa-partners-api/v1/partner/portal/dashboard`` (partner JWT):
    returns HTTP 200 with the envelope ``{statusCode, data{}, message}`` where ``data``
    carries the dashboard KPI sections (``partner`` with tier/status/openDealsCount,
    ``deals``, ``commissions``), leaking no sensitive field.

    Negative: the endpoint takes no params, so there is no invalid-input negative;
    the no-token / wrong-token 401 belongs to the Auth & Access Control feature.
    Idempotency: GET is read-only → N/A.
    """
    async with async_step(
        "Setup: the fixed Referral partner's portal session (create+approve partner, invite, login)"
    ):
        portal, pid, _uid = referral_portal
        logger.info("SETUP: partner-portal session for partner {}", pid)

    async with async_step("[1/2] GET the partner dashboard") as s:
        resp = await portal.get_dashboard()
        body = resp.json()
        data = body.get("data") or {}
        s.check("body statusCode", 200, body.get("statusCode"))
        s.check(
            "data",
            "<non-empty object>",
            f"{type(data).__name__}, sections={sorted(data)}",
            ok=isinstance(data, dict) and bool(data),
        )
        assert isinstance(data, dict) and data, "dashboard `data` must be a non-empty object"

    async with async_step(
        "[2/2] Verify the KPI schema (partner / deals / commissions) + no leak"
    ) as s:
        sections = ("partner", "deals", "commissions")
        missing = [x for x in sections if x not in data]
        s.check(
            f"KPI sections {list(sections)}",
            "<all present>",
            f"missing {missing}" if missing else "<all present>",
            ok=not missing,
        )
        assert not missing, f"dashboard must include the KPI sections {missing}"
        p = data["partner"]
        s.check("partner section", "<object>", type(p).__name__, ok=isinstance(p, dict) and bool(p))
        s.check("partner.tier", "<present>", p.get("tier"), ok=bool(p.get("tier")))
        s.check("partner.status", "<present>", p.get("status"), ok=bool(p.get("status")))
        s.check(
            "partner.openDealsCount",
            "<present>",
            p.get("openDealsCount"),
            ok="openDealsCount" in p,
        )
        leaked = [k for k in p if any(w in str(k).lower() for w in _SENSITIVE)]
        s.check("sensitive keys", "<none leaked>", leaked or "<none leaked>", ok=not leaked)

    logger.info("RESULT: partner dashboard KPI schema verified")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_004(referral_portal):
    """PARTNER_API_DASHBOARD_DATA_004: dashboard aggregate contract - five sections, exact keys.

    The v26 dashboard is ONE call that feeds every tile, so its shape is the contract the
    whole screen is built on. _001 proved three sections exist; this pins all five and their
    EXACT key sets: an unexpected deal status is a value with no tile to render it, a missing
    one is a tile that silently shows nothing. Every count must be a non-negative integer —
    a null or a string would render as "NaN".

    Negative: the endpoint takes no parameters, so there is no invalid-input negative; the
    no-token / wrong-token 401 belongs to the Auth & Access Control feature.
    Idempotency: GET is read-only → N/A.
    """
    gaps: list[str] = []

    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal
        logger.info("SETUP: partner={}", pid)

    async with async_step("[1/4] All five documented sections are present") as s:
        data = ((await portal.get_dashboard()).json() or {}).get("data") or {}
        missing = [x for x in _SECTIONS if x not in data]
        s.check(
            f"{len(_SECTIONS)} dashboard sections",
            "<all present>",
            f"missing {missing}, returned {sorted(data)}" if missing else sorted(data),
            ok=not missing,
        )
        assert not missing, f"the dashboard is missing {missing}"  # sections read below

    async with async_step("[2/4] `deals` carries exactly the documented statuses", soft=gaps) as s:
        deals = data["deals"]
        extra = sorted(set(deals) - set(_DEAL_STATUSES))
        absent = sorted(set(_DEAL_STATUSES) - set(deals))
        # Undocumented keys have no funnel tile to render into; confirm with BE.
        s.check(
            "`deals` status keys",
            f"exactly {sorted(_DEAL_STATUSES)}",
            f"extra={extra}, missing={absent}" if (extra or absent) else sorted(deals),
            ok=not extra and not absent,
        )

    async with async_step(
        "[3/4] `commissions`, `pipeline` and `clients` match too", soft=gaps
    ) as s:
        for name, expected in (
            ("commissions", _COMMISSION_KEYS),
            ("pipeline", _PIPELINE_KEYS),
        ):
            diff = sorted(set(expected) ^ set(data[name]))
            s.check(
                f"`{name}` keys",
                "<exactly the documented set>",
                f"differ by {diff}" if diff else "<exactly the documented set>",
                ok=not diff,
            )
        clients = data["clients"]
        absent_keys = [k for k in ("total", "activeTotal", "byLifecycleState") if k not in clients]
        s.check(
            "`clients` keys",
            "total + activeTotal + byLifecycleState",
            f"missing {absent_keys}, has {sorted(clients)}" if absent_keys else "<all present>",
            ok=not absent_keys,
        )
        states = sorted(set(_LIFECYCLE_STATES) ^ set(clients.get("byLifecycleState") or {}))
        s.check(
            "`clients.byLifecycleState`",
            f"exactly {sorted(_LIFECYCLE_STATES)}",
            f"differ by {states}" if states else "<exactly the documented states>",
            ok=not states,
        )

    async with async_step("[4/4] Every count is a non-negative integer", soft=gaps) as s:
        numeric = {
            **{f"deals.{k}": v for k, v in data["deals"].items()},
            **{f"commissions.{k}": v for k, v in data["commissions"].items()},
            **{f"pipeline.{k}": v for k, v in data["pipeline"].items()},
            "clients.total": data["clients"].get("total"),
            "clients.activeTotal": data["clients"].get("activeTotal"),
        }
        # A non-int would render as NaN in the tile.
        not_int = [
            f"{p}={v!r}"
            for p, v in numeric.items()
            if not isinstance(v, int) or isinstance(v, bool)
        ]
        negative = [
            f"{p}={v}"
            for p, v in numeric.items()
            if isinstance(v, int)
            and not isinstance(v, bool)
            and v < 0
            and p != "commissions.clawbackExposureCents"
        ]
        s.check(
            f"{len(numeric)} counters are integers",
            "<all int>",
            not_int or "<all int>",
            ok=not not_int,
        )
        s.check(
            f"{len(numeric)} counters are non-negative",
            "<all >= 0>",
            negative or "<all >= 0>",
            ok=not negative,
        )

    assert not gaps, "Dashboard aggregate contract gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the dashboard returns five sections with exactly the documented keys")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_005(sa_deals_client, referral_portal):
    """PARTNER_API_DASHBOARD_DATA_005: dashboard pipeline agrees with itself and with reality.

    The whole reason this endpoint exists is that the browser used to compute these tiles
    from one page of deals and got them wrong. So the numbers must be internally consistent:
    `pipeline.openCount` equals `partner.openDealsCount` (two tiles, one truth),
    `openCount` equals the three open statuses added up, and `closingCount` is a SUBSET of
    `deals.in_progress` — the BE guide is explicit that it must never be added to the deal
    counts. Registering one real deal then proves the aggregate is computed live rather than
    served stale.
    """
    gaps: list[str] = []

    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal
        plan_id = await sa_deals_client.pick_billing_plan_id()
        logger.info("SETUP: partner={} plan={}", pid, plan_id)

    async with async_step("[1/4] The partner reads its pipeline: an open count >= 0") as s:
        before = ((await portal.get_dashboard()).json() or {}).get("data") or {}
        n = before["pipeline"]["openCount"]
        s.check(
            "pipeline.openCount",
            "<int >= 0>",
            n,
            ok=isinstance(n, int) and not isinstance(n, bool) and n >= 0,
        )

    async with async_step(
        "[2/4] `openCount` and `partner.openDealsCount` are one truth", soft=gaps
    ) as s:
        # Two tiles on one screen must not disagree; confirm with BE.
        s.check(
            "pipeline.openCount == partner.openDealsCount",
            before["pipeline"]["openCount"],
            before["partner"].get("openDealsCount"),
        )

    async with async_step("[3/4] Registering one deal moves the aggregate by exactly one") as s:
        await sa_deals_client.register_deal(make_deal(pid, plan_id))
        after = ((await portal.get_dashboard()).json() or {}).get("data") or {}
        # A stale aggregate would not move at all.
        s.check(
            "deals.registered",
            before["deals"]["registered"] + 1,
            after["deals"]["registered"],
        )
        s.check(
            "pipeline.openCount",
            before["pipeline"]["openCount"] + 1,
            after["pipeline"]["openCount"],
        )

    async with async_step(
        "[4/4] openCount is the open statuses, closingCount a subset", soft=gaps
    ) as s:
        open_sum = sum(after["deals"][x] for x in _OPEN_STATUSES)
        # 'open' means registered+approved+in_progress; confirm with BE.
        s.check(
            "pipeline.openCount == sum(open statuses)", open_sum, after["pipeline"]["openCount"]
        )
        # closingCount is a SUBSET of in_progress, never added to the deal counts.
        s.check(
            "pipeline.closingCount",
            f"<= deals.in_progress ({after['deals']['in_progress']})",
            after["pipeline"]["closingCount"],
            ok=after["pipeline"]["closingCount"] <= after["deals"]["in_progress"],
        )
        s.check(
            "pipeline.openCount == partner.openDealsCount (after the write)",
            after["pipeline"]["openCount"],
            after["partner"].get("openDealsCount"),
        )

    assert not gaps, "Dashboard pipeline consistency gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the dashboard pipeline agrees with itself and moves with real deals")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_006(referral_portal):
    """PARTNER_API_DASHBOARD_DATA_006: the dashboard tier block - contract, ladder and the partner's position.

    ``data.tier`` is what the portal's Tier & Performance panel renders ("T12M ARR",
    "<amount> more to <next tier>", the progress bar). Asserts the block is complete and
    typed, the tier names sit on the programme ladder with ``nextTier`` one rung above
    ``current``, the block agrees with the partner's own tier label, and the position on the
    ladder is consistent: at the top (no next tier) nothing is left to go and progress is
    100; below it, a positive amount is still to go and progress is under 100.

    Runs on the fixed Referral partner since 2026-11-02 (a fresh partner can no longer sign
    in without the emailed activation link), so the exact starting values of a brand-new
    partner (Registered, ARR 0, progress 0) are no longer asserted.

    History: until 2026-10-22 this TC was a guard asserting the block was ABSENT (BE withheld
    tier while the mixed-currency calculation was being fixed). On 2026-10-22 the BE shipped
    the block with an explicit ``currency`` and the FE rebuilt the panel on it; the guard was
    rewritten into this contract test (team decision 2026-10-22).

    Negative: GET with no parameters — no invalid-input surface. Idempotency: read-only, N/A.
    """
    gaps: list[str] = []

    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal
        logger.info("SETUP: partner={}", pid)

    async with async_step(
        "[1/4] The dashboard carries a tier block with every field typed", soft=gaps
    ) as s:
        data = ((await portal.get_dashboard()).json() or {}).get("data") or {}
        tier = data.get("tier")
        s.check("data.tier", "<object>", type(tier).__name__, ok=isinstance(tier, dict))
        tier = tier if isinstance(tier, dict) else {}
        missing = [k for k in _TIER_KEYS if k not in tier]
        s.check(
            "tier keys",
            list(_TIER_KEYS),
            f"missing: {missing}" if missing else "<all present>",
            ok=not missing,
        )
        for key in ("arrCents", "remainingToNextCents"):
            v = tier.get(key)
            s.check(
                key,
                "<int cents >= 0>",
                v,
                ok=isinstance(v, int) and not isinstance(v, bool) and v >= 0,
            )
        pct = tier.get("progressPct")
        s.check(
            "progressPct",
            "number in 0..100",
            pct,
            ok=isinstance(pct, (int, float)) and not isinstance(pct, bool) and 0 <= pct <= 100,
        )
        ccy = tier.get("currency")
        s.check(
            "currency",
            "<ISO 4217 code>",
            ccy,
            ok=isinstance(ccy, str) and len(ccy) == 3 and ccy.isupper(),
        )

    async with async_step(
        "[2/4] Tier names are on the ladder; nextTier is one rung above current", soft=gaps
    ) as s:
        current, projected, nxt = (
            tier.get("current"),
            tier.get("projectedTier"),
            tier.get("nextTier"),
        )
        s.check("current", f"one of {_TIERS}", current, ok=current in _TIERS)
        s.check("projectedTier", f"one of {_TIERS}", projected, ok=projected in _TIERS)
        if current in _TIERS:
            i = _TIERS.index(current)
            # Top of the ladder has no next tier.
            want = _TIERS[i + 1] if i + 1 < len(_TIERS) else None
            s.check("nextTier", want, nxt)

    async with async_step(
        "[3/4] The tier block agrees with the partner's tier label", soft=gaps
    ) as s:
        label = (data.get("partner") or {}).get("tier")
        # The profile badge renders this label; it must not contradict the tier panel.
        s.check("partner.tier", "<present>", label, ok=bool(label))
        s.check(
            "tier.current",
            f"same as partner.tier ({label})",
            current,
            ok=bool(label) and current == label,
        )

    async with async_step(
        "[4/4] The position on the ladder is consistent (top: nothing left; else: some)",
        soft=gaps,
    ) as s:
        rem, pct = tier.get("remainingToNextCents"), tier.get("progressPct")
        if nxt is None:
            s.check("remainingToNextCents (top tier)", 0, rem)
            s.check("progressPct (top tier)", 100, pct)
        else:
            s.check(
                f"remainingToNextCents (to {nxt})", "> 0", rem, ok=isinstance(rem, int) and rem > 0
            )
            s.check(
                f"progressPct (to {nxt})",
                "< 100",
                pct,
                ok=isinstance(pct, (int, float)) and pct < 100,
            )

    assert not gaps, "Tier-block contract gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the dashboard tier block is complete, on the ladder and consistent")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_007(referral_portal):
    """PARTNER_API_DASHBOARD_DATA_007: dashboard commission totals obey their own arithmetic.

    Five money tiles that the UI must not combine. `earnedYtdCents` and `totalPaidCents` are
    BOTH year-to-date but counted on different clocks — one by accrual date, one by payment
    date — so a commission accrued in December and paid in January lands in different years in
    each. Subtracting them is meaningless, which the FE guide warns about; what IS always true
    is that year-to-date earnings cannot exceed lifetime earnings. That invariant holds at
    every value, including the zeros staging returns today.
    """
    gaps: list[str] = []

    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal
        logger.info("SETUP: partner={}", pid)

    async with async_step("[1/3] All five commission totals are present as integers") as s:
        data = ((await portal.get_dashboard()).json() or {}).get("data") or {}
        comm = data["commissions"]
        missing = [k for k in _COMMISSION_KEYS if k not in comm]
        s.check(
            f"{len(_COMMISSION_KEYS)} commission totals",
            "<all present>",
            f"missing {missing}, has {sorted(comm)}" if missing else "<all present>",
            ok=not missing,
        )
        assert not missing, f"`commissions` is missing {missing}"  # values read below
        bad = [k for k in _COMMISSION_KEYS if not isinstance(comm[k], int)]
        s.check(
            "totals are integers (minor units)",
            "<all int>",
            bad or "<all int>",
            ok=not bad,
        )

    async with async_step("[2/3] Year-to-date earnings never exceed lifetime", soft=gaps) as s:
        # Year-to-date is a subset of all time, so this cannot happen; confirm with BE.
        s.check(
            "earnedYtdCents",
            f"<= totalEarnedCents ({comm['totalEarnedCents']})",
            comm["earnedYtdCents"],
            ok=comm["earnedYtdCents"] <= comm["totalEarnedCents"],
        )

    async with async_step(
        "[3/3] Amounts are minor units with no currency to assume", soft=gaps
    ) as s:
        unnamed = [k for k in _COMMISSION_KEYS if not k.endswith("Cents")]
        s.check(
            "total keys end in `Cents` (the unit is obvious)",
            "<all>",
            unnamed or "<all>",
            ok=not unnamed,
        )
        # Documented gap (§3): the dashboard carries NO currency code even though a partner can
        # hold deals in several currencies. Logged as reality so the FE never hard-codes `$`.
        if "currency" in comm:
            logger.info(
                "commissions now carries a currency ({!r}) — the FE may format against it",
                comm["currency"],
            )
        else:
            logger.info(
                "no currency code on the commission totals (known gap §3) — the FE must not "
                "hard-code a symbol here"
            )
        negative = {k: comm[k] for k in ("totalPendingCents", "totalPaidCents") if comm[k] < 0}
        s.check(
            "pending/paid totals",
            "<non-negative (no status combination allows negative)>",
            negative or "<non-negative>",
            ok=not negative,
        )

    assert not gaps, "Dashboard commission arithmetic gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the dashboard commission totals obey their documented arithmetic")


@pytest.mark.api
@pytest.mark.regression
@pytest.mark.be_gap  # BUG-API-046: SA-only approval fields on the partner surface
async def test_partner_api_dashboard_data_008(referral_portal):
    """PARTNER_API_DASHBOARD_DATA_008: the dashboard partner object must not carry SA-only fields.

    FAILS BY DESIGN while the partner object is untrimmed. The dashboard embeds the whole
    partner document, so internal workflow state travels to a partner-facing screen:
    `approvalChain`, `approvalRequesterId` and `requiredApprovers` tell a partner who inside
    BlazeUp reviews it and how many approvals its application needed. The BE guide §5 lists
    "profile and dashboard `partner` object trimmed to an allow-list" as planned work, so this
    TC is the regression guard that turns green the moment that ships.

    _001 already covers credential-shaped leaks (password/token/secret); this is about
    internal SA workflow fields, which are not secrets but are nobody's business but SA's.
    """
    gaps: list[str] = []

    async with async_step("Setup: the fixed Referral partner's portal session"):
        portal, pid, _uid = referral_portal
        logger.info("SETUP: partner={}", pid)

    async with async_step("[1/3] Read the dashboard partner object") as s:
        data = ((await portal.get_dashboard()).json() or {}).get("data") or {}
        partner = data.get("partner") or {}
        s.check(
            "dashboard partner object",
            "<present>",
            f"{len(partner)} field(s)" if partner else "<missing>",
            ok=bool(partner),
        )

    async with async_step("[2/3] No SA-only workflow field reaches the partner", soft=gaps) as s:
        # Approval workflow state (who reviews this partner, how many approvals it
        # needed) is internal. BE guide §5 plans an allow-list; confirm with BE.
        found = [f for f in _SA_ONLY if f in partner]
        s.check("SA-only workflow fields", "<none>", found or "<none>", ok=not found)

    async with async_step("[3/3] No raw database bookkeeping either", soft=gaps) as s:
        # A partner surface should carry a mapped view, not the raw document.
        raw = [f for f in ("__v", "schemaVersion") if f in partner]
        s.check("storage-level fields", "<none>", raw or "<none>", ok=not raw)

    assert not gaps, "Dashboard partner-object exposure gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the dashboard partner object carries only partner-facing fields")


# ── SA partner analytics — GET /v1/sa/partner-analytics (BE guide §4.3, PR #148) ───────
# The SA twin of the partner dashboard: one aggregated read, because the SA Analytics page
# used to compute these figures in the browser from the first 100 partners and deals and
# was wrong past that. Measured 2026-10-20 — every documented property held.
_ANALYTICS_SECTIONS = (
    "generatedAt",
    "reportingCurrency",
    "range",
    "scopes",
    "partners",
    "topPartners",
    "deals",
    "commissions",
)
# Which figures follow `from`/`to` and which are always "now". Documented as fixed, so the
# exact mapping is the contract: a tile labelled "current" that silently follows the date
# filter (or the reverse) would mislead the reader of the page.
_ANALYTICS_SCOPES = {
    "partners": "snapshot",
    "topPartners": "snapshot",
    "deals": "range",
    "commissionsPending": "range",
    "commissionsClawbackExposure": "snapshot",
}
# Only these may be shown about another partner in the leaderboard.
_TOP_PARTNER_FIELDS = {"id", "name", "code", "tier", "type", "status", "tierArrCents"}


def _iso_ms(moment: datetime) -> str:
    """UTC ISO-8601 with milliseconds and a `Z` offset — the precision createdAt carries."""
    return moment.strftime("%Y-%m-%dT%H:%M:%S.") + f"{moment.microsecond // 1000:03d}Z"


async def _analytics(sa_partners_client, **params) -> dict:
    return (await sa_partners_client.get_partner_analytics(params=params or None)).json()["data"]


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_009(sa_partners_client):
    """PARTNER_API_DASHBOARD_DATA_009: SA analytics envelope - sections, scopes and self-consistent partner counts.

    The page is built on this one call, so its shape is the contract. Beyond presence, the
    partner breakdowns must each add back up to the total — three tiles that each sum to a
    different number would be three different truths about the same programme — and the
    leaderboard must expose only the documented non-sensitive fields about OTHER partners.

    Read-only, SA-wide. Negative: _013 (invalid query) and _014 (wrong token).
    Idempotency: GET is read-only → N/A.
    """
    gaps: list[str] = []

    async with async_step("[1/5] All eight documented sections are present") as s:
        data = await _analytics(sa_partners_client)
        missing = [k for k in _ANALYTICS_SECTIONS if k not in data]
        s.check(
            f"{len(_ANALYTICS_SECTIONS)} analytics sections",
            "<all present>",
            f"missing {missing}, returned {sorted(data)}" if missing else sorted(data),
            ok=not missing,
        )
        assert not missing, f"analytics is missing {missing}"  # sections read below

    async with async_step("[2/5] No params means all time, reported in USD", soft=gaps) as s:
        s.check("range (no from/to)", {"from": None, "to": None, "allTime": True}, data["range"])
        s.check("reportingCurrency", "USD", data["reportingCurrency"])
        try:
            generated = datetime.fromisoformat(data["generatedAt"].replace("Z", "+00:00"))
            age = abs((datetime.now(UTC) - generated).total_seconds())
            # A stale/cached figure set would sit far from now.
            s.check(
                "generatedAt freshness",
                "<= 300s from now",
                f"{data['generatedAt']} ({age:.0f}s away)",
                ok=age <= 300,
            )
        except (ValueError, AttributeError):
            s.check("generatedAt", "<ISO timestamp>", data.get("generatedAt"), ok=False)

    async with async_step("[3/5] `scopes` maps every figure exactly as documented", soft=gaps) as s:
        # A mismatch would label a tile 'current' while it follows the date filter,
        # or the reverse; confirm with BE.
        s.check("scopes", _ANALYTICS_SCOPES, data["scopes"])

    async with async_step(
        "[4/5] Every partner breakdown adds back up to the total", soft=gaps
    ) as s:
        partners = data["partners"]
        total = partners.get("total")
        # Two tiles reporting a different programme size is the failure here.
        for key in ("byStatus", "byTier", "byType"):
            s.check(f"sum(partners.{key}) == total", total, sum((partners.get(key) or {}).values()))
        s.check(
            "partners.activeCount == byStatus.active",
            (partners.get("byStatus") or {}).get("active"),
            partners.get("activeCount"),
        )

    async with async_step(
        "[5/5] The leaderboard is sorted and exposes no sensitive field", soft=gaps
    ) as s:
        top = data["topPartners"]
        items = top.get("items") or []
        s.check(
            "topPartners row count",
            f"<= limit ({top.get('limit')})",
            len(items),
            ok=len(items) <= (top.get("limit") or 0),
        )
        arr = [i.get("tierArrCents") for i in items]
        s.check(
            "sorted by tierArrCents descending",
            "<descending>",
            arr,
            ok=arr == sorted(arr, reverse=True),
        )
        # Only the documented non-sensitive fields may be shown about OTHER partners.
        extra = next(
            (sorted(set(i) - _TOP_PARTNER_FIELDS) for i in items if set(i) - _TOP_PARTNER_FIELDS),
            [],
        )
        s.check(
            "leaderboard row fields",
            "<documented set only>",
            extra or "<documented set only>",
            ok=not extra,
        )

    assert not gaps, "SA analytics envelope gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the SA analytics envelope is complete and its partner counts agree")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_010(sa_partners_client):
    """PARTNER_API_DASHBOARD_DATA_010: SA analytics money is per currency - one row each, never summed.

    The reason PR #148 exists: a VND 2.4bn deal used to be read as $2.4bn. Analytics therefore
    reports won ACV as ONE ROW PER CURRENCY with no conversion. This holds the rows to their
    own arithmetic — one row per currency, each average equal to its total over its count,
    the documented ordering — and reconciles the counts with the funnel, so a row cannot be
    double-counted or lost. Won deals with no stored currency (everything before PR #148) form
    a `currency: null` row, which is a legitimate value and must sort like any other.
    """
    gaps: list[str] = []

    async with async_step("[1/4] Read the per-currency won-ACV rows"):
        data = await _analytics(sa_partners_client)
        rows = data["deals"].get("wonAcvByCurrency") or []
        funnel = data["deals"].get("funnel") or {}
        logger.info("READ {} currency row(s): {}", len(rows), [r.get("currency") for r in rows])

    async with async_step("[2/4] One row per currency, each internally consistent", soft=gaps) as s:
        codes = [r.get("currency") for r in rows]
        s.check("currency rows", "<one per currency>", codes, ok=len(codes) == len(set(codes)))
        for row in rows:
            cur = row.get("currency")
            count, total, avg = row.get("wonCount"), row.get("totalCents"), row.get("averageCents")
            s.check(f"[{cur}] wonCount", "<> 0", count, ok=bool(count))
            if count:
                s.check(
                    f"[{cur}] averageCents",
                    f"totalCents/wonCount = {total / count:.2f} (±1)",
                    avg,
                    ok=abs(avg - total / count) <= 1,
                )

    async with async_step(
        "[3/4] Rows are ordered by wonCount, ties by currency code", soft=gaps
    ) as s:
        expected = sorted(rows, key=lambda r: (-(r.get("wonCount") or 0), str(r.get("currency"))))
        # A null-currency row is a legitimate value and sorts like any other.
        s.check(
            "row order (wonCount desc, ties by code)",
            [r.get("currency") for r in expected],
            [r.get("currency") for r in rows],
        )

    async with async_step(
        "[4/4] The rows reconcile with the funnel — nothing lost or doubled", soft=gaps
    ) as s:
        counted = sum(r.get("wonCount") or 0 for r in rows)
        expected = (funnel.get("won") or 0) + (funnel.get("excludedDirectAttach") or 0)
        # A mismatch means a won deal is missing from, or doubled in, the per-currency report.
        s.check("Σ wonCount == funnel.won + excludedDirectAttach", expected, counted)
        null_rows = [
            r for r in data["commissions"].get("byCurrency") or [] if r.get("currency") is None
        ]
        # The guide reserves the null-currency row for wonAcvByCurrency only.
        s.check(
            "commissions.byCurrency null-currency rows",
            0,
            len(null_rows),
        )

    assert not gaps, "SA analytics per-currency gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: won ACV is reported per currency and reconciles with the funnel")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_011(sa_partners_client):
    """PARTNER_API_DASHBOARD_DATA_011: SA analytics funnel is cumulative and its rates are honest fractions.

    Each funnel step is a subset of the one before, so registered ≥ approved ≥ closed ≥ won.
    The three rates must be exactly what those counts imply — recomputed here, not trusted —
    as fractions 0–1 rounded to 4 decimals. And a rate with nothing to divide by must be
    `null`, not 0: "0% win rate" and "no deals closed yet" are different statements, and the
    page is told to show the second one as "n/a".
    """
    gaps: list[str] = []

    async with async_step("[1/3] The funnel steps are cumulative", soft=gaps) as s:
        funnel = (await _analytics(sa_partners_client))["deals"]["funnel"]
        steps = [funnel.get(k) for k in ("registered", "approved", "closed", "won")]
        # A later step outnumbering an earlier one breaks the funnel; confirm with BE.
        s.check(
            "registered >= approved >= closed >= won",
            "<non-increasing>",
            steps,
            ok=steps == sorted(steps, reverse=True),
        )

    async with async_step("[2/3] Each rate is exactly what its counts imply", soft=gaps) as s:
        for rate, num, den in (
            ("approvalRate", "approved", "registered"),
            ("winRate", "won", "closed"),
            ("overallRate", "won", "registered"),
        ):
            value, n, d = funnel.get(rate), funnel.get(num), funnel.get(den)
            expected = None if not d else round(n / d, 4)
            s.check(f"{rate} = {num}/{den} ({n}/{d})", expected, value)
            if value is not None:
                s.check(f"{rate} range", "0..1", value, ok=0 <= value <= 1)

    async with async_step(
        "[3/3] A window with no deals reports null rates, not 0%", soft=gaps
    ) as s:
        empty = (await _analytics(sa_partners_client, to="2000-01-02"))["deals"]["funnel"]
        # Nothing to divide by must be null so the page shows 'n/a', not a misleading 0%.
        for rate in ("approvalRate", "winRate", "overallRate"):
            s.check(f"{rate} (empty window)", None, empty.get(rate))

    assert not gaps, "SA analytics funnel gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: the funnel is cumulative and its rates are exact, null when undefined")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_012(sa_partners_client, sa_deals_client, seeded_partner):
    """PARTNER_API_DASHBOARD_DATA_012: SA analytics date range - from inclusive, to exclusive, scopes honoured.

    "July to September" is `from=2026-07-01&to=2026-10-01`, so a boundary in the wrong
    direction double-counts or drops a whole day at every month edge. The boundary is proven
    on a deal registered by this test, at its exact `createdAt`, with windows one millisecond
    wide — narrow enough that no other deal on staging can land in them. The scopes are held
    too: deals follow the range, partner counts must not.
    """
    gaps: list[str] = []

    async with async_step("[1/5] Setup: register one deal and read its exact createdAt"):
        partner = await seeded_partner(approve=True)
        plan_id = await sa_deals_client.pick_billing_plan_id()
        deal = (await sa_deals_client.register_deal(make_deal(partner.partner_id, plan_id))).data
        created = datetime.strptime(deal["createdAt"], "%Y-%m-%dT%H:%M:%S.%fZ")
        one_ms = timedelta(milliseconds=1)
        logger.info("SETUP: deal={} createdAt={}", deal.get("_id"), deal["createdAt"])

    async with async_step(
        "[2/5] `from` is INCLUSIVE — a window starting at createdAt counts it"
    ) as s:
        inside = await _analytics(
            sa_partners_client, **{"from": _iso_ms(created), "to": _iso_ms(created + one_ms)}
        )
        s.check(
            "deals.total in [createdAt, createdAt+1ms)",
            ">= 1 (the deal is counted)",
            inside["deals"]["total"],
            ok=inside["deals"]["total"] >= 1,
        )

    async with async_step(
        "[3/5] `to` is EXCLUSIVE — a window ending at createdAt does not", soft=gaps
    ) as s:
        before = await _analytics(
            sa_partners_client, **{"from": _iso_ms(created - one_ms), "to": _iso_ms(created)}
        )
        # Otherwise a month-end boundary counts the first moment of the next month twice.
        s.check("deals.total in [createdAt-1ms, createdAt)", 0, before["deals"]["total"])

    async with async_step("[4/5] An offset is converted to UTC, and echoed in UTC", soft=gaps) as s:
        rng = (await _analytics(sa_partners_client, **{"from": "2026-10-01T00:00:00+07:00"}))[
            "range"
        ]
        # A Vietnam-time filter would otherwise be off by seven hours.
        s.check(
            "range.from (from=2026-10-01T00:00:00+07:00)",
            "2026-09-30T17:00:00.000Z",
            rng.get("from"),
        )
        s.check("range.allTime", False, bool(rng.get("allTime")))

    async with async_step("[5/5] Deals follow the range; partner counts do not", soft=gaps) as s:
        all_time = await _analytics(sa_partners_client)
        # Partners are a SNAPSHOT; deals are range-scoped.
        s.check(
            "partners.total (1ms window vs all-time)",
            all_time["partners"]["total"],
            inside["partners"]["total"],
        )
        s.check(
            "deals.total (1ms window)",
            f"< all-time ({all_time['deals']['total']})",
            inside["deals"]["total"],
            ok=inside["deals"]["total"] < all_time["deals"]["total"],
        )

    assert not gaps, "SA analytics date-range gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: from is inclusive, to is exclusive, and each figure keeps its scope")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_013(sa_partners_client):
    """PARTNER_API_DASHBOARD_DATA_013: SA analytics invalid query - rejected with the correct code.

    Negative counterpart of _009.._012. A refused query is the only safe answer to a bad
    filter: a date the BE silently reinterprets (a date-time with no offset read as local
    time, or a reversed range read as empty) would render plausible but wrong figures. Both
    edges of `topLimit` are also proven ACCEPTED, so the refusals are a range check rather
    than a broken parameter. All cases run and failures are collected.
    """
    gaps: list[str] = []

    async with async_step(
        "[1/3] `topLimit` outside 1..50 is refused; both edges accepted", soft=gaps
    ) as s:
        for value in (0, 51, "abc"):
            r = await sa_partners_client.get_partner_analytics(
                params={"topLimit": value}, expected_status=None
            )
            s.check(f"HTTP status (topLimit={value!r})", 400, r.status_code)
        # The edges of the documented range must be accepted and respected.
        for value in (1, 50):
            r = await sa_partners_client.get_partner_analytics(
                params={"topLimit": value}, expected_status=None
            )
            items = (((r.json() or {}).get("data") or {}).get("topPartners") or {}).get("items")
            s.check(f"HTTP status (topLimit={value})", 200, r.status_code)
            s.check(
                f"leaderboard rows (topLimit={value})",
                f"<= {value}",
                len(items or []),
                ok=len(items or []) <= value,
            )

    async with async_step("[2/3] A malformed or offset-less date is refused", soft=gaps) as s:
        # Accepting these would force the BE to guess what the caller meant.
        for label, value in (
            ("impossible month", "2026-13-01"),
            ("non-ISO order", "01/07/2026"),
            ("date-time with NO offset", "2026-07-01T00:00:00"),
        ):
            r = await sa_partners_client.get_partner_analytics(
                params={"from": value}, expected_status=None
            )
            s.check(f"HTTP status (from={value!r}, {label})", 400, r.status_code)

    async with async_step(
        "[3/3] An impossible range is refused, not read as empty", soft=gaps
    ) as s:
        # A zero result here would look like a real, empty period.
        for label, params in (
            ("reversed range", {"from": "2026-10-01", "to": "2026-07-01"}),
            ("empty range (from == to)", {"from": "2026-07-01", "to": "2026-07-01"}),
            ("before 2000-01-01", {"from": "1999-12-31"}),
            ("after 2100-01-01", {"to": "2100-01-02"}),
        ):
            r = await sa_partners_client.get_partner_analytics(params=params, expected_status=None)
            s.check(f"HTTP status ({label})", 400, r.status_code)

    assert not gaps, "SA analytics validation gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid analytics query refused with 400")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_dashboard_data_014(settings, referral_portal):
    """PARTNER_API_DASHBOARD_DATA_014: SA analytics is not reachable with a partner token or none.

    Negative. The analytics read spans EVERY partner — the leaderboard alone names other
    partners and their ARR — so it must be closed to anything but an SA token. A partner who
    could read it would see its competitors' standing in the programme.
    """
    gaps: list[str] = []

    async with async_step("[1/3] Setup: a partner-portal session"):
        portal, pid, _uid = referral_portal
        logger.info("SETUP: partner={}", pid)

    async with async_step("[2/3] A PARTNER token is refused", soft=gaps) as s:
        r = await portal.get(SaPartnersClient.PARTNER_ANALYTICS_PATH, expected_status=None)
        # A partner reading it would see every other partner's ARR and standing.
        s.check(
            "HTTP status (partner token)",
            "401/403",
            r.status_code,
            ok=r.status_code in (401, 403),
        )

    async with async_step("[3/3] No token at all is refused", soft=gaps) as s:
        anon = portal_client(settings)
        r = await anon.get(SaPartnersClient.PARTNER_ANALYTICS_PATH, expected_status=None)
        s.check("HTTP status (no token)", 401, r.status_code)

    assert not gaps, "SA analytics access-control gaps:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: SA analytics answers to an SA token only")
