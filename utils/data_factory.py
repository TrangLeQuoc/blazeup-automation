"""Test data factories — generate unique, identifiable payloads with Faker.

Why factories instead of hard-coded data:
  * Uniqueness  — uniqueness-sensitive fields (email, domain, prospect name) carry a
    uuid ``_token``, so records never collide on "already exists" across runs OR in
    parallel (-n auto). (Faker's ``.unique`` only dedupes within one process, so it
    repeats across separate runs — avoid it for anything the BE persists.)
  * Identifiable — names/emails carry the ``QA-AUTO`` prefix, so automation data
    is easy to spot and bulk-clean on shared environments.
  * Overridable — pass kwargs to pin any field you want to assert on, e.g.
    ``make_user(email="fixed@x.com")``.

Usage::

    from utils.data_factory import make_user
    payload = make_user()                      # all random + tagged
    payload = make_user(department="Finance")  # override one field

These return plain dicts. ADJUST the fields to match each real API contract when
the endpoints are finalized — the structure here is a sensible starting point,
not a guarantee of the backend schema.
"""

import uuid
from typing import Any

from faker import Faker

# Module-level generator. For cross-run-unique values use ``_token`` (below), not
# ``_fake.unique`` — the latter only dedupes within a single process.
_fake = Faker()


def company_name(label: str) -> str:
    """A unique PROSPECT company name: 'QA-AUTO <label> <token>'."""
    return f"QA-AUTO {label} {_token(12)}"


def partner_name(label: str) -> str:
    """A unique PARTNER organisation name: 'QA-AUTO <label> <token>'."""
    return f"QA-AUTO {label} {_token(12)}"


# Prefix stamped onto human-readable fields so QA automation data is easy to
# find and clean up (e.g. filter tenants whose name starts with "QA-AUTO").
QA_AUTO_PREFIX = "QA-AUTO"


def tag(text: str) -> str:
    """Prefix a human-readable label so it's recognizable as automation data."""
    return f"{QA_AUTO_PREFIX} {text}"


def valid_phone() -> str:
    """Return a libphonenumber-valid E.164 phone number.

    The BE validates phone numbers strictly. A random ``"+1"+msisdn`` often yields
    an invalid area code → flaky 400 ("phone must be a valid phone number"). Phone
    is not a uniqueness key, so a known-good constant is the safe, deterministic
    choice across all factories.
    """
    return "+14155552671"


def phone_detail(country_code: str = "US") -> dict[str, str]:
    """Return a phone as the nested ``PhoneDetail`` object the BE now requires.

    sa-partners-api changed its phone fields (CreatePartnerDto.phone,
    CreateDealDto.prospectPhone, PartnerContactDto.phone) from a flat E.164 string
    to a ``{"number", "countryCode"}`` object; a plain string now 400s with
    "nested property phone must be either object or array". ``number`` is the local
    subscriber number, ``countryCode`` an ISO 3166-1 alpha-2 code — 4155552671 / US
    is the known-good San Francisco number matching :func:`valid_phone`.
    """
    return {"number": "4155552671", "countryCode": country_code}


def _token(n: int = 12) -> str:
    """Short high-entropy token that is unique ACROSS runs (uuid-based, not pool-based).

    This is the safe uniqueness primitive for anything the BE persists and rejects on
    repeat: unlike Faker's ``.unique`` (in-memory, per-process, small pool → repeats
    across runs) a uuid slice never collides between runs, and never raises
    ``UniquenessException`` when a pool is exhausted.
    """
    return uuid.uuid4().hex[:n]


def unique_email(domain: str = "mailinator.com") -> str:
    """Return an email unique ACROSS runs (not just within one process), tagged for cleanup.

    Faker's ``.unique`` only dedupes within a single process, and ``user_name()`` draws
    from a small pool — so across separate runs the SAME address recurs. Because created
    records persist on staging, the BE then rejects the re-used address with 400
    "already exists" (this is what flaked partner/deal setups). A short uuid token makes
    the local-part globally unique; the readable username keeps it identifiable and '+'
    tagging keeps it one real inbox.
    """
    return f"qa.auto+{_fake.user_name()}-{_token()}@{domain}"


def unique_domain(tld: str = "com") -> str:
    """Return a syntactically-valid domain unique ACROSS runs (for tenantDomain etc.).

    ``fake.unique.domain_name()`` repeats across runs (same reason as ``unique_email``);
    a persisted tenant domain then collides. The ``qa-auto-`` label keeps it identifiable
    and bulk-cleanable, and the uuid token guarantees global uniqueness.
    """
    return f"qa-auto-{_token(10)}.{tld}"


def unique_tenant_domain() -> str:
    """Return a bare subdomain LABEL for ``tenantDomain`` — no dots, no TLD.

    The BE validates this field as "lowercase letters, numbers and hyphens only (e.g.
    'saigon-logistics'), not beginning or ending with a hyphen", so a dotted domain like
    ``qa-auto-1234.com`` is REFUSED with 400 (verified live 2026-10-08). The UI tests
    already stripped the TLD by hand (``unique_domain().split(".")[0]``); this names the
    rule once so the API payloads stop disagreeing with it.
    """
    return unique_domain().split(".")[0]


def make_user(**overrides: Any) -> dict[str, Any]:
    """Build a user/employee creation payload."""
    data: dict[str, Any] = {
        "first_name": _fake.first_name(),
        "last_name": _fake.last_name(),
        "email": unique_email(),
        "phone": valid_phone(),
        "department": _fake.job(),
        "title": _fake.job(),
    }
    data.update(overrides)
    return data


def make_tenant(**overrides: Any) -> dict[str, Any]:
    """Build a tenant/organization creation payload."""
    data: dict[str, Any] = {
        "name": tag(_fake.company()),
        "domain": unique_domain(),
        "admin_email": unique_email(),
        "country": _fake.country_code(),
    }
    data.update(overrides)
    return data


def make_partner(**overrides: Any) -> dict[str, Any]:
    """Build a partner-creation payload matching ``CreatePartnerDto`` (sa-partners-api).

    Required by the API: ``name``, ``email``, ``type`` (one of
    channel / referral / msp / system_integrator). The rest are optional but
    populated so the created record is realistic. Pass overrides to vary fields,
    e.g. ``make_partner(type="referral")``.
    """
    data: dict[str, Any] = {
        "name": tag(_fake.company()),
        "email": unique_email(),
        "type": "channel",
        "phone": phone_detail(),
        "website": _fake.url(),
    }
    data.update(overrides)
    return data


def make_partner_user(partner_id: str, **overrides: Any) -> dict[str, Any]:
    """Build a partner-portal user invite payload matching ``InvitePartnerUserDto``.

    Required by the API: ``partnerId``, ``email``, ``firstName``, ``lastName``.
    ``role`` ∈ admin / sales / finance / viewer (defaults to admin).
    """
    data: dict[str, Any] = {
        "partnerId": partner_id,
        "email": unique_email(),
        "firstName": _fake.first_name(),
        "lastName": _fake.last_name(),
        "role": "admin",
    }
    data.update(overrides)
    return data


def make_prospect(**overrides: Any) -> dict[str, Any]:
    """Build a UNIQUE prospect identity (``prospectName`` + ``prospectEmail``).

    Deal-conflict detection keys on the prospect identity, so the name MUST be
    unique per test. A plain ``fake.company()`` is NOT unique — two conflict tests
    running in parallel (``-n auto``) can generate the same name and contaminate
    each other (a deal in test A flags against a deal in test B). A uuid ``_token``
    guarantees no repeat within OR across runs (``fake.unique`` only dedupes within
    one process, so it repeats across runs — see ``_token``).

    Reuse the SAME returned dict for both partners in a conflict test to create
    the intended same-prospect collision (the shared token makes both names equal)::

        prospect = make_prospect()
        await client.register_deal(make_deal(p1, plan, **prospect))
        await client.register_deal(make_deal(p2, plan, **prospect))  # flagged
    """
    data: dict[str, Any] = {
        "prospectName": tag(f"{_fake.company()} Prospect {_token(8)}"),
        "prospectEmail": unique_email(),
    }
    data.update(overrides)
    return data


def make_territory(partner_id: str, **overrides: Any) -> dict[str, Any]:
    """Build a territory-assignment payload matching ``CreateTerritoryDto`` (sa-partners-api).

    Required by the API: ``partnerId``, ``label``, ``countries`` (ISO 3166-1 alpha-2).
    ``exclusivityType`` ∈ exclusive / preferred / open (defaults ``preferred`` so the
    factory does not trigger cross-partner exclusive conflicts by default). Pass
    ``exclusivityType="exclusive"`` + a specific ``countries`` to test conflicts.
    """
    data: dict[str, Any] = {
        "partnerId": partner_id,
        "label": tag(f"{_fake.last_name()} Territory"),
        "countries": ["US"],
        "verticals": ["technology"],
        "exclusivityType": "preferred",
        "exclusivityStartDate": "2026-01-01",
        "exclusivityEndDate": "2026-12-31",
        "notes": tag(_fake.sentence()),
    }
    data.update(overrides)
    return data


def make_deal(partner_id: str, plan_id: str, **overrides: Any) -> dict[str, Any]:
    """Build a deal-registration payload matching ``CreateDealDto`` (sa-partners-api).

    Required by the API: ``dealType`` (referral / reseller / co_sell), ``tenantDomain``,
    ``prospectName``, ``prospectCountry``, ``estimatedAcvCents``, ``numberOfEmployee``,
    ``expectedCloseDate``, plus ``planId`` (a published catalog plan).

    ``billingCycle`` and ``currency`` are sent ONLY when there is no ``planId``. Contract
    change deployed 2026-10-20 (between 11:24 and 16:02): with a catalog plan "the catalog
    plan decides the billing cycle and currency", and sending either one is refused 400
    "An existing plan already sets the billing cycle and currency". Until then both were
    required, which is why every call site used to send them.

    An explicit override still wins (``overrides`` is applied last), so a negative TC can
    send ``currency=`` / ``billingCycle=`` alongside a plan on purpose.
    """
    data: dict[str, Any] = {
        "partnerId": partner_id,
        "planId": plan_id,
        "dealType": "referral",
        "tenantDomain": unique_tenant_domain(),
        "prospectName": tag(f"{_fake.company()} Opportunity {_token(8)}"),
        "prospectEmail": unique_email(),
        "prospectPhone": phone_detail(),
        "prospectCountry": "US",
        "estimatedAcvCents": _fake.random_int(min=1_000_00, max=5_000_000_00),
        # The seat count is checked again at win (2026-11-03): above the plan's cap the
        # provisioning refuses it — 422 "This plan does not support overage — max 50 seats".
        # Kept inside the smallest cap seen so a win never fails on random data.
        "numberOfEmployee": _fake.random_int(min=10, max=50),
        "expectedCloseDate": "2026-12-31",
        "notes": tag(_fake.sentence()),
    }
    if not plan_id:
        # No catalog plan → the deal carries its own billing terms (custom / inline plan).
        data.update(currency="USD", billingCycle="annual")
    data.update(overrides)
    return data


def make_custom_plan_deal(
    partner_id: str,
    module: dict[str, str],
    *,
    currency: str = "USD",
    plan_currency: str = "USD",
    **overrides: Any,
) -> dict[str, Any]:
    """A deal on a CUSTOM (inline) plan — the only path where the deal carries `currency`.

    Since 2026-10-20 a catalog plan (``planId``) decides the billing cycle and currency and
    any client-sent value is refused 400. Here there is no ``planId``: ``isCustomPlan`` is
    true, the plan is described inline, and ``billingCycle`` + ``currency`` are REQUIRED.
    The BE publishes a sa-plans plan-create event and registers the deal with
    ``planId=null``; measured 2026-10-20, eleven such deals left the plan catalog's total
    unchanged, so this does not pollute the catalog other tests pick plans from.

    ``module`` is one ``{_id, name}`` from ``SaDealsClient.pick_plan_module()``.
    ``currency`` is the DEAL's; ``plan_currency`` is the inline plan's ``preferredCurrency``.
    """
    data = make_deal(partner_id, "", **overrides)
    data.pop("planId", None)
    data.update(
        isCustomPlan=True,
        currency=currency,
        billingCycle="annual",
        plan={
            "numberOfEmployee": data["numberOfEmployee"],
            "preferredCurrency": plan_currency,
            "budgetCents": 1_000_000,
            "modules": [{"_id": module["_id"], "name": module["name"]}],
        },
    )
    data.update(overrides)
    return data


# "Information Technology" in the SA industry catalog (25 rows, probed 2026-10-19). Only a
# fallback for call sites with no client to look the catalog up with — prefer
# SaDealsClient.pick_industry_id(), which survives the catalog being re-seeded.
_FALLBACK_INDUSTRY_ID = "21"


def make_win_intake(
    plan_id: str,
    tenant_domain: str | None = None,
    industry_id: str | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    """Build a ``WinDealDto`` body (POST /v1/sa/deals/{id}/win).

    ``tenantDomain`` is the DEAL's own domain when ``tenant_domain`` is
    passed, so registration and win never disagree (the BE takes ``dto.tenantDomain`` over
    the deal's, so a mismatch would provision a tenant under a domain nobody registered),
    and ``adminPhoneNumber`` is always sent — the win requires it (the UI's "reuse prospect
    phone" fallback does not fire). countryCode is ISO alpha-2, like every PhoneDetail.

    ``industry_id`` is an id from the SA industry catalog
    (``SaDealsClient.pick_industry_id()``), NOT a label: the DTO documents "Industry id
    from sa catalog". This used to send the literal "Technology", which the catalog does
    not contain, and the BE answered 422 ``[PARTNER_NOT_ACTIVE]`` — a message about a
    different thing entirely (2026-10-19). The fallback below keeps old call sites working;
    pass the looked-up id whenever a client is at hand.
    """
    data: dict[str, Any] = {
        "companyWebsite": "https://qa-auto-win.example.com",
        "industry": industry_id or _FALLBACK_INDUSTRY_ID,
        "adminFirstName": "QA",
        "adminLastName": "AutoWin",
        # Unique per call, for the same reason as tenantDomain below. A win now PROVISIONS a
        # real tenant (first seen working on staging 2026-10-20), and the admin email must be
        # unique across tenants: with the old fixed "qa.auto+win@mailinator.com" every win
        # after the first answered 409 "[EMAIL_CONFLICT] The admin email is already used by
        # another tenant".
        "adminEmail": unique_email(),
        "companyName": "QA-AUTO Won Co",
        # A bare LABEL, never a dotted domain: the BE refuses "qa-auto-won.example.com"
        # with 400 "not valid … lowercase letters, numbers and hyphens only" (2026-10-08).
        # Unique per call so a second run never collides with the tenant the first one won.
        "tenantDomain": tenant_domain or unique_tenant_domain(),
        # National-format number + ISO alpha-2 matching `country` below.
        "adminPhoneNumber": {"number": "4155552671", "countryCode": "US"},
        "planId": plan_id,
        "billingCycle": "annual",
        "numberOfEmployee": 42,
        "region": "asia-southeast1",
        "country": "US",
        "actualAcvCents": 7_500_000,
        "notes": "QA-AUTO win",
    }
    data.update(overrides)
    return data
