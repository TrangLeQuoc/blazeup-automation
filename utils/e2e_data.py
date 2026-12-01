"""Data for the deal-lifecycle E2E journeys (tests/blazeup/e2e/partner/).

The journeys run on the SHARED partner account and delete nothing, so what they create
stays on staging for a person to open on the UI. The prospect values (company, tenant
domain, seats, ACV, website, industry) come from the ``e2e.deal`` block of
``config/blazeup/config.yaml``; each run appends ONE token to the unique ones so repeated
runs never collide (the BE rejects a repeated tenant domain / admin email).

The tenant admin is the person in ``PROVISION_ADMIN_*`` (.env) — the same one the
provisioning TCs use — with the email plus-addressed per run, so the credentials mail of
every provisioned tenant lands in a real inbox without committing anyone's address.
"""

import uuid
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from utils.data_factory import make_deal, make_win_intake, unique_email
from utils.partner_rules import PartnerTypeRule, rule_for

_CONFIG_FILE = Path(__file__).resolve().parents[1] / "config" / "blazeup" / "config.yaml"


@dataclass(frozen=True)
class JourneyAccount:
    """One fixed partner account the journey runs on, and the partner type it must be."""

    label: str  # "Reseller" / "Referral" — what the TC is about
    api_type: str  # partner.type the account must have ("channel", "referral")
    email: str | None
    password: str | None
    totp_secret: str | None

    @property
    def rule(self) -> PartnerTypeRule:
        return rule_for(self.api_type)

    @property
    def missing(self) -> str:
        """'' when usable, else which .env variables are unset."""
        if self.email and self.password:
            return ""
        prefix = "PARTNER_CHANNEL_" if self.api_type == "channel" else "PARTNER_REFERRAL_"
        return f"{prefix}EMAIL / {prefix}PASSWORD not set in .env"


def journey_account(settings: Any, partner_type: str) -> JourneyAccount:
    """The fixed account for *partner_type*: 'channel' (Reseller deals) or 'referral'."""
    if partner_type == "channel":
        return JourneyAccount(
            "Reseller",
            "channel",
            settings.partner_channel_email,
            settings.partner_channel_password,
            settings.partner_channel_totp_secret,
        )
    if partner_type == "referral":
        return JourneyAccount(
            "Referral",
            "referral",
            settings.partner_referral_email,
            settings.partner_referral_password,
            settings.partner_referral_totp_secret,
        )
    raise ValueError(f"no fixed E2E account for partner type {partner_type!r}")


@lru_cache(maxsize=1)
def e2e_deal() -> dict[str, Any]:
    """The ``e2e.deal`` block of config.yaml (raises when it is missing)."""
    data = yaml.safe_load(_CONFIG_FILE.read_text(encoding="utf-8")) or {}
    block = (data.get("e2e") or {}).get("deal")
    if not block:
        raise RuntimeError(f"{_CONFIG_FILE.name}: the `e2e.deal` block is missing")
    return block


def run_token() -> str:
    """One token per journey run — appended to every unique field of that run."""
    return uuid.uuid4().hex[:6]


def prospect_company(token: str) -> str:
    return f"{e2e_deal()['company']} {token}"


def tenant_domain(token: str) -> str:
    """Bare subdomain label — the BE refuses a dotted domain (``unique_tenant_domain``)."""
    return f"{e2e_deal()['domain']}-{token}"


def acv_amount(key: str) -> int:
    """``estimated_acv_usd`` / ``actual_acv_usd`` in whole units of the plan's currency.

    The ``*AcvCents`` fields carry WHOLE units of the deal's plan currency, not cents (team
    decision 2026-11-03, docs/blazeup/PRD_CHANGES_vi.md D2) — 1200 on an INR plan is ₹1,200.
    """
    return int(e2e_deal()[key])


def admin_email(settings: Any, token: str) -> str:
    """``<PROVISION_ADMIN local>+e2e-<token>@<domain>``, or a throwaway inbox when unset."""
    email = settings.provision_admin_email
    if not email:
        return unique_email()
    local, _, domain = email.partition("@")
    return f"{local.split('+', 1)[0]}+e2e-{token}@{domain}"


def admin_phone(settings: Any) -> dict[str, str]:
    """``PhoneDetail`` of the tenant admin (ISO alpha-2 country, national-format number)."""
    return {
        "number": settings.provision_admin_phone or "4155552671",
        "countryCode": settings.provision_admin_country if settings.provision_admin_phone else "US",
    }


def plan_max_seats(plan: dict[str, Any]) -> int | None:
    """The most seats *plan* sells — the top ``maxSeats`` of its seat tiers; None = no cap."""
    caps = [tier.get("maxSeats") for tier in plan.get("seatTiers") or []]
    if not caps or any(cap is None for cap in caps):
        return None
    return max(int(cap) for cap in caps)


def e2e_seats(plan: dict[str, Any] | None) -> int:
    """The journey's seats (``e2e.deal.seats``), capped at what *plan* allows.

    The journey takes the first plan the portal offers, and that plan changes on staging. A
    plan without overage refuses provisioning above its top tier at Mark as Won (422
    "This plan does not support overage — max 2 seats", 2026-10-29), after the deal was
    already registered and approved — so the seats are fitted to the plan up front.
    """
    wanted = int(e2e_deal().get("seats", 10))
    cap = plan_max_seats(plan or {})
    return min(wanted, cap) if cap else wanted


def make_e2e_deal(
    plan_id: str,
    token: str,
    settings: Any,
    *,
    deal_type: str = "referral",
    seats: int | None = None,
) -> dict[str, Any]:
    """Partner-portal registration body for the journey's deal (``CreateDealDto``).

    ``deal_type`` is the one the partner's type fixes (``utils.partner_rules``) — what the
    portal wizard would send. ``partnerId`` is dropped — the portal takes it from the JWT.
    ``seats`` defaults to ``e2e.deal.seats`` — pass :func:`e2e_seats` of the plan.
    """
    d = e2e_deal()
    body = make_deal(
        None,
        plan_id,
        dealType=deal_type,
        prospectName=prospect_company(token),
        tenantDomain=tenant_domain(token),
        prospectEmail=admin_email(settings, token),
        prospectPhone=admin_phone(settings),
        prospectCountry=d.get("country", "VN"),
        numberOfEmployee=seats or int(d.get("seats", 10)),
        estimatedAcvCents=acv_amount("estimated_acv_usd"),
        notes=f"QA-AUTO E2E deal lifecycle ({token})",
    )
    body.pop("partnerId", None)
    return body


def make_e2e_win(
    plan_id: str, token: str, settings: Any, *, industry_id: str, seats: int | None = None
) -> dict[str, Any]:
    """``WinDealDto`` for the journey's deal — same tenant domain and seats it registered."""
    d = e2e_deal()
    domain = tenant_domain(token)
    return make_win_intake(
        plan_id,
        tenant_domain=domain,
        industry_id=industry_id,
        companyName=prospect_company(token),
        companyWebsite=d.get("website") or f"https://{domain}.example.com",
        adminFirstName=settings.provision_admin_first_name or "QA-AUTO",
        adminLastName=settings.provision_admin_last_name or "E2E Admin",
        adminEmail=admin_email(settings, token),
        adminPhoneNumber=admin_phone(settings),
        numberOfEmployee=seats or int(d.get("seats", 10)),
        country=d.get("country", "VN"),
        actualAcvCents=acv_amount("actual_acv_usd"),
        notes=f"QA-AUTO E2E win ({token})",
    )
