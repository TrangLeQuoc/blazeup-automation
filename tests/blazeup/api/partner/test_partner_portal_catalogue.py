"""Partner portal catalogue reads — modules + team certifications (service: sa-partners-api).

Maps to the test plan: PARTNER_API_PARTNER_PORTAL_007 / _008. PRD §4.8 (certifications) and
the module catalogue the deal wizard reads.

Two endpoints, one TC pair, because both are plain partner-scoped reads with the same envelope
and neither needs the other's setup.
"""

import pytest
from loguru import logger

from utils.log_helper import async_step
from utils.partner_portal import mint_partner_session

# From the 400 body when an unknown value is sent — the spec's own lists.
_CERT_STATUSES = ("active", "expired", "revoked")
_CERT_TYPE = "sales_certified"
_SENSITIVE = ("password", "token", "secret", "credential")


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
async def test_partner_api_partner_portal_007(
    referral_portal, sa_partners_client, created_resources
):
    """PARTNER_API_PARTNER_PORTAL_007: partner reads the module catalogue and its team's certs.

    GET /portal/modules and GET /portal/team/certifications. The certification leg is proven by
    effect: the team list is empty, SA grants a certification, and the same call then returns
    it — so the endpoint is shown to reflect state rather than to answer 200.

    Precondition: an ACTIVE partner with a portal session and no certifications yet.
    """
    async with async_step("[1/6] Setup: the fixed Referral partner's portal session"):
        portal, partner_id, user_id = referral_portal
        logger.info("SETUP: partner={} sessionUser={}", partner_id, user_id)

    async with async_step("[2/6] GET the module catalogue → a valid, non-empty page") as s:
        body = _envelope(await portal.get_modules())
        rows = body["data"]
        s.check("total", "> 0 (wizard has modules to offer)", body["total"], ok=body["total"] > 0)
        bad = [r for r in rows if not (r.get("_id") and r.get("name"))]
        s.check(f"{len(rows)} module row(s)", "<_id + name set>", bad or "<all ok>", ok=not bad)
        assert rows, "precondition: the module catalogue holds a row"  # step 3 reads rows[0]

    async with async_step("[3/6] The `name` filter narrows to the matching module") as s:
        target = rows[0]["name"]
        body = _envelope(await portal.get_modules(params={"name": target}))
        wrong = sorted({m.get("name") for m in body["data"] if m.get("name") != target})
        s.check(f"rows (name={target!r})", ">= 1", len(body["data"]), ok=bool(body["data"]))
        s.check("name of every row", target, wrong or target, ok=not wrong)

    async with async_step("[4/6] The team certification list is readable") as s:
        body = _envelope(await portal.get_team_certifications())
        before = body["total"]
        s.check("total", "<int >= 0>", before, ok=isinstance(before, int) and before >= 0)

    async with async_step("[5/6] SA grants a certification → it appears in the team list") as s:
        await sa_partners_client.grant_certification(user_id, certification_type=_CERT_TYPE)
        created_resources.add(  # the shared account keeps no QA certification
            lambda: sa_partners_client.revoke_certification(
                user_id, _CERT_TYPE, reason="QA-AUTO cleanup", expected_status=(200, 404)
            )
        )
        body = _envelope(await portal.get_team_certifications(params={"limit": 100}))
        # A re-grant renews the user's existing certificate, so the total moves by 0 or 1.
        s.check(
            "total (after the grant)",
            f"{before} or {before + 1}",
            body["total"],
            ok=body["total"] in (before, before + 1),
        )
        cert = next(
            (
                c
                for c in body["data"]
                if str(c.get("userId")) == str(user_id) and c.get("certificationType") == _CERT_TYPE
            ),
            None,
        )
        assert cert, "the granted certification must be listed"  # read below
        missing = [
            f
            for f in ("_id", "partnerId", "userId", "certificationType", "status", "earnedAt")
            if f not in cert
        ]
        s.check("required fields", "<all present>", missing or "<all present>", ok=not missing)
        s.check("certificationType", _CERT_TYPE, cert.get("certificationType"))
        s.check(
            "status",
            f"one of {_CERT_STATUSES}",
            cert.get("status"),
            ok=cert.get("status") in _CERT_STATUSES,
        )
        s.check("partnerId", str(partner_id), str(cert.get("partnerId")))
        leaked = sorted(k for k in cert if any(w.lower() in k.lower() for w in _SENSITIVE))
        s.check("credential keys", "<none>", leaked or "<none>", ok=not leaked)

    async with async_step("[6/6] Both certification filters narrow the result") as s:
        for param, value in (("status", cert["status"]), ("certificationType", _CERT_TYPE)):
            body = _envelope(await portal.get_team_certifications(params={param: value}))
            wrong = sorted({c.get(param) for c in body["data"] if c.get(param) != value})
            s.check(f"rows ({param}={value!r})", ">= 1", len(body["data"]), ok=bool(body["data"]))
            s.check(f"{param} of every row", value, wrong or value, ok=not wrong)

    logger.info("RESULT: module catalogue and team certifications verified by effect")


@pytest.mark.api
@pytest.mark.regression
async def test_partner_api_partner_portal_008(referral_portal):
    """PARTNER_API_PARTNER_PORTAL_008: portal catalogue invalid input - correct rejection.

    Negative counterpart of _007: values outside an enum, a filter that matches nothing, bad
    pagination, and the `groupByCategory` view.

    `groupByCategory=true` is a documented feature rather than an edge case, but it is asserted
    here because what it returns is unusable — see the note on BUG-API-026.

    All cases run and failures are collected.
    """
    async with async_step("[1/5] Setup: the fixed Referral partner's portal session"):
        portal, partner_id, _uid = referral_portal
        logger.info("SETUP: partner={}", partner_id)

    gaps: list[str] = []

    async with async_step("[2/5] Certification values outside an enum → 400", soft=gaps) as s:
        for param, allowed in (("status", _CERT_STATUSES), ("certificationType", None)):
            resp = await portal.get_team_certifications(
                params={param: "bogus"}, expected_status=None
            )
            s.check(f"HTTP status ({param}=bogus)", 400, resp.status_code)
            if resp.status_code == 400 and allowed:
                missing = [v for v in allowed if v not in resp.text]
                s.check(
                    f"allowed {param} values listed", "<all>", missing or "<all>", ok=not missing
                )

    async with async_step(
        "[3/5] A module name that matches nothing → 200, empty page", soft=gaps
    ) as s:
        resp = await portal.get_modules(
            params={"name": "QA-AUTO no such module"}, expected_status=None
        )
        s.check("HTTP status (unmatched name)", 200, resp.status_code)
        if resp.status_code == 200:
            s.check("rows (unmatched name)", 0, len(_envelope(resp)["data"]))

    async with async_step(
        "[4/5] Bad pagination on modules → 400, never the whole table", soft=gaps
    ) as s:
        # /v1/sa/deals refuses limit=-1, so the service knows how to validate this.
        # BUG-API-026, confirm with BE.
        for params in ({"limit": -1}, {"limit": 0}, {"page": "abc"}):
            resp = await portal.get_modules(params=params, expected_status=None)
            actual = (
                f"{resp.status_code} with {len(resp.json().get('data') or [])} row(s)"
                if resp.status_code < 400
                else resp.status_code
            )
            s.check(f"modules {params}", 400, actual, ok=resp.status_code == 400)

    async with async_step("[5/5] groupByCategory must return usable rows", soft=gaps) as s:
        # A row that is only {"_id": "undefined"} is a JS value leaking into the response —
        # no category name, no members. BUG-API-026, confirm with BE.
        body = _envelope(await portal.get_modules(params={"groupByCategory": "true"}))
        broken = [m for m in body["data"] if str(m.get("_id")) == "undefined" or len(m) <= 1]
        s.check(
            f"{len(body['data'])} grouped row(s)",
            '<usable (not {"_id": "undefined"})>',
            f"{len(broken)} broken" if broken else "<all usable>",
            ok=not broken,
        )

    assert not gaps, "Gaps on the portal catalogue reads:\n  - " + "\n  - ".join(gaps)
    logger.info("RESULT: every invalid input refused, grouped view usable")
