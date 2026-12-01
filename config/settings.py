"""Runtime settings loaded from environment variables and .env files."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import AliasChoices, AnyHttpUrl, Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _resolve_env_file() -> Path:
    """Return the single merged-domain .env (``config/blazeup/.env``).

    The suite used to be split per domain (blazeup_admin / blazeup_partner), but
    the two share one API gateway, so they are merged into a single ``blazeup``
    domain. The SA/admin actor and the partner actor are distinguished by
    ``ADMIN_*`` / ``PARTNER_CHANNEL_*`` / ``PARTNER_REFERRAL_*`` keys inside this one
    file — not separate files.
    """
    return _PROJECT_ROOT / "config" / "blazeup" / ".env"


class Settings(BaseSettings):
    """Typed configuration for UI, API, browser, and report settings."""

    model_config = SettingsConfigDict(
        env_file=_resolve_env_file(),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Required — set in config/blazeup/.env (see .env.example). The API gateway
    # is shared; the UI origin + credentials differ per actor (SA vs partner).
    # No default on purpose: a missing .env should fail fast.
    api_base_url: AnyHttpUrl = Field(..., description="API root, e.g. https://api.stg.blazeup.ai")
    admin_base_url: AnyHttpUrl = Field(..., description="SA UI root, e.g. https://stgsa.blazeup.ai")
    admin_email: str | None = Field(default=None)
    admin_password: str | None = Field(default=None)
    # Second SA actor, used ONLY to approve what the first one created. The approval
    # chain forbids the requester from approving its own record (PRD partner-approval
    # FSM), so seeding creates with admin_* and approves with admin2_*. Optional: when
    # unset, approvals fall back to the creating account, which only works while the
    # chain is off (Required approvers = 0).
    admin2_email: str | None = Field(default=None)
    admin2_password: str | None = Field(default=None)
    # Third SA actor — a SECOND approver, so a chain of 2 non-creating approvers can be
    # tested (one approved, the other pending). Optional: those TCs report BLOCKED without it.
    admin3_email: str | None = Field(default=None)
    admin3_password: str | None = Field(default=None)
    # Partner actor — optional (only needed for direct partner-login tests; the
    # current partner-portal tests mint a throwaway partner from the SA side).
    partner_base_url: AnyHttpUrl | None = Field(
        default=None, description="Partner portal UI root, e.g. https://stgpartners.blazeup.ai"
    )
    # The default portal account — a CHANNEL partner (its deals are Reseller, req 2.2). Every
    # portal test signs in as it. Renamed from PARTNER_EMAIL / _PASSWORD / _TOTP_SECRET on
    # 2026-10-26; the old names are still read as a fallback so an older .env keeps working.
    partner_channel_email: str | None = Field(
        default=None, validation_alias=AliasChoices("PARTNER_CHANNEL_EMAIL", "PARTNER_EMAIL")
    )
    partner_channel_password: str | None = Field(
        default=None,
        validation_alias=AliasChoices("PARTNER_CHANNEL_PASSWORD", "PARTNER_PASSWORD"),
    )
    # TOTP shared secret (base32) for the partner portal's two-factor step. The
    # portal added 2FA (email+password → 6-digit TOTP from an authenticator app).
    # Put the enrolment "setup key" here (config/blazeup/.env, gitignored) so the
    # login helper can generate the current code with pyotp. Optional: when unset,
    # the login flow behaves as the pre-2FA single-step form.
    partner_channel_totp_secret: str | None = Field(
        default=None,
        validation_alias=AliasChoices("PARTNER_CHANNEL_TOTP_SECRET", "PARTNER_TOTP_SECRET"),
    )
    # Second fixed partner account, of type REFERRAL — tests that depend on the partner type
    # run once per account (the Channel account above → Reseller deals, this one → Referral).
    # Optional: when unset, the Referral TCs report BLOCKED.
    partner_referral_email: str | None = Field(default=None)
    partner_referral_password: str | None = Field(default=None)
    partner_referral_totp_secret: str | None = Field(default=None)
    # A fixed NON-ADMIN (Viewer) member of the Channel partner — for role-dependent TCs
    # (viewer permissions, the non-admin 2FA disable flow) now that a throwaway member can
    # no longer be minted (invites mail an activation link). Kept with 2FA OFF: leave the
    # TOTP secret empty unless the account is enrolled. Optional: those TCs are BLOCKED
    # without it. Never disable / lock / reset it in a test.
    partner_viewer_email: str | None = Field(default=None)
    partner_viewer_password: str | None = Field(default=None)
    partner_viewer_totp_secret: str | None = Field(default=None)
    # Tenant admin for the deal-win provisioning TC (PARTNER_API_TENANT_PROVISIONING_
    # ATTRIBUTION_002). Provisioning mails the new tenant's credentials / confirmation to
    # this address, so it must be a REAL mailbox someone reads — never a throwaway. The TC
    # plus-addresses it per run (local+prov-<id>@domain) so every tenant gets a unique
    # admin email that still lands in the same inbox. Personal data: keep it in the
    # gitignored .env, never in code.
    provision_admin_email: str | None = Field(default=None)
    provision_admin_first_name: str | None = Field(default=None)
    provision_admin_last_name: str | None = Field(default=None)
    # National format as you dial it locally, e.g. 0987654321 (BE's own DTO example).
    provision_admin_phone: str | None = Field(default=None)
    # ISO 3166-1 alpha-2 — NOT a dial code: BE validates PhoneDetail.countryCode and the
    # tenant `country` as alpha-2 ('VN'). One value drives the tenant country, the admin
    # phone's countryCode and the prospect country, so the three can never disagree.
    provision_admin_country: str = Field(default="VN", pattern=r"^[A-Z]{2}$")
    # Internal `x-api-key` of sa-partners-api — the only credential the BE's temporary
    # `POST /v1/sa/admin/test-payment-event` accepts (an SA bearer token gets 403 "This api
    # only for backend communication"). Secret: gitignored .env only. Optional: without it
    # the commission-accrual TCs report BLOCKED before they provision anything.
    sa_internal_api_key: str | None = Field(default=None)
    headless: bool = Field(default=True)
    browser: Literal["chromium", "firefox", "webkit"] = Field(default="chromium")
    slow_mo: int = Field(default=0, ge=0)
    default_response_time_ms: int = Field(default=30000, gt=0)
    viewport_width: int = Field(default=1440, gt=0)
    viewport_height: int = Field(default=900, gt=0)

    # ── AI failure-triage (utils/ai_triage.py) ──────────────────────────────
    # Provider-agnostic by design: switch backends via AI_PROVIDER. Only the
    # selected provider's key is required. Keys live in the gitignored .env.
    ai_provider: Literal["gemini", "groq", "ollama"] = Field(default="gemini")
    ai_model: str = Field(default="gemini-2.0-flash")
    gemini_api_key: str | None = Field(default=None)
    groq_api_key: str | None = Field(default=None)
    ollama_base_url: AnyHttpUrl = Field(default="http://localhost:11434")

    # ── Back-compat aliases ──────────────────────────────────────────────────
    # Most code drives the SA/admin actor, so the generic names resolve to the
    # admin_* values. Partner-scoped code uses the partner_* fields explicitly.
    @property
    def base_url(self) -> AnyHttpUrl:
        return self.admin_base_url

    @property
    def test_email(self) -> str | None:
        return self.admin_email

    @property
    def test_password(self) -> str | None:
        return self.admin_password

    @model_validator(mode="after")
    def _check_url_confusion(self) -> "Settings":
        """Fail fast when api_base_url is accidentally identical to a UI origin.

        Catches the copy-paste mistake where a *_BASE_URL and API_BASE_URL are
        set to the exact same value in .env, which would cause all API calls to
        hit the UI server and return HTML instead of JSON. API and UI may
        legitimately share a hostname with different paths — only an exact
        full-URL match is rejected.
        """
        api = str(self.api_base_url).rstrip("/")
        for name, url in (
            ("admin_base_url", self.admin_base_url),
            ("partner_base_url", self.partner_base_url),
        ):
            if url is not None and str(url).rstrip("/") == api:
                raise ValueError(
                    f"api_base_url is identical to {name} ({url}). "
                    "API_BASE_URL must point to the API root, not a UI root."
                )
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance for the test session."""

    return Settings()
