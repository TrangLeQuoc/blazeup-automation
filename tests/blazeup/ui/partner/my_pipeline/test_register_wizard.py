"""Partner Portal — Register-a-Deal wizard, step 1 (UI, MY_PIPELINE).

    PARTNER_UI_MY_PIPELINE_001 — enter valid company details → wizard advances to
                                 the next step and preserves the company data.
    PARTNER_UI_MY_PIPELINE_002 — leave company name blank → the wizard blocks
                                 advancing (required-field guard).

The wizard validates by DISABLING "Next" until the step's required fields are
filled (there is no inline error text on this build — see locator notes). These
tests exercise the modal only (open → fill/validate → advance/back); they do NOT
submit, so they create no deal and need no cleanup (and are unaffected by the
deals-list BE defect blocking _024/_025).
"""

import asyncio
import contextlib
import re
import time

import pytest
import pytest_asyncio
from loguru import logger

from api_clients.blazeup.partner.auth_client import PartnerAuthClient
from config.settings import Settings
from pages.blazeup.partner.partner_shell_page import PartnerShellPage
from pages.blazeup.partner.register_deal_wizard import RegisterDealWizard
from utils.data_factory import (
    company_name,
    make_deal,
    unique_domain,
    unique_email,
    unique_tenant_domain,
)
from utils.log_helper import async_step
from utils.login_helpers import login_api
from utils.partner_portal import portal_client
from utils.partner_rules import DEAL_TYPE_LABELS, RuleNotSpecified, expected_deal_type

_fake_company = "QA-AUTO Wizard Co"


async def _wait_captured(page, captured: dict, timeout_ms: int = 30_000) -> None:
    """Wait until the response listener filled *captured*, instead of sleeping.

    The register POST is captured by a ``page.on("response")`` handler, so the test has
    a precise signal for "the answer arrived" — a flat sleep was both a guess and a
    guaranteed cost. Tolerant on timeout: the caller asserts on *captured* and its
    message is the useful evidence.
    """
    deadline = time.perf_counter() + timeout_ms / 1000
    while time.perf_counter() < deadline:
        if captured:
            return
        await page.wait_for_timeout(200)


# Subdomain labels to probe for a RESERVED one (check-domain available=false).
_DOMAIN_CANDIDATES = ("test", "demo", "acme", "staging", "sales", "production")


async def _classify_domains(settings: Settings) -> tuple[str | None, str | None]:
    """Return (taken_label, available_label) via the partner check-domain API.

    Proves — independently of the UI — which subdomain label is already reserved
    (available=false) vs free (available=true), so the UI warning assertion is not
    circular.
    """
    api = str(settings.api_base_url).rstrip("/")
    pbase = str(settings.partner_base_url).rstrip("/")
    token = await login_api(
        api,
        pbase,
        settings.partner_channel_email,
        settings.partner_channel_password,
        auth_cls=PartnerAuthClient,
        totp_secret=settings.partner_channel_totp_secret,
    )
    # Origin = the PARTNER app: this call is made on behalf of the portal UI, not the
    # SA app that portal_client() defaults to.
    client = portal_client(settings, token, app_origin=pbase)
    taken = available = None
    try:
        for label in _DOMAIN_CANDIDATES:
            resp = await client.check_domain(label, expected_status=None)
            data = resp.json().get("data") or {}
            if data.get("available") is False and taken is None:
                taken = label
            if data.get("available") is True and available is None:
                available = label
    finally:
        await client.close()
    return taken, available


@pytest_asyncio.fixture(scope="session", loop_scope="session")
async def reserved_domains(settings: Settings) -> tuple[str | None, str | None]:
    """(taken, available) subdomain labels — probed ONCE, before any portal login.

    This MUST NOT run from inside a test that already has a logged-in portal page.
    The partner refresh token is single-use/rotating, so the API login inside
    ``_classify_domains`` invalidates the token the browser is holding and the next
    navigation bounces to /login. That is exactly what failed _004 and _005 in
    run_20261009_144113: the UI logged in at 14:54:15, this probe re-logged in at
    14:54:18, and /deals redirected to /login at 14:54:22.

    A session-scoped fixture is created before any function-scoped page fixture, so
    the API login always happens first — and the six check-domain calls run once for
    the whole session instead of once per test.
    """
    return await _classify_domains(settings)


async def _open_deals(shell: PartnerShellPage) -> None:
    await shell.open("deals")
    await shell.wait_ready("deals")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_001(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_001: valid company details advance the wizard + preserve data.

    Plan-vs-live: the plan says "advances to the contact step", but on the live
    wizard the primary contact is part of step 1 ("Register company"); a valid
    step 1 advances to step 2 ("Deal info"). This drives the real wizard.
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)
    company = company_name("Wizard Co")
    domain = unique_domain().split(".")[0]  # the Domain field is a bare subdomain label
    contact_name = "QA-AUTO Contact"
    contact_email = unique_email()

    async with async_step("Setup: open Deals and launch the Register-a-Deal wizard"):
        await _open_deals(shell)
        await wiz.open()
        assert await wiz.step_text() == "Step 1 of 3", "wizard should open on step 1 of 3"

    async with async_step(
        "[1/3] Enter company details + contact; verify each field holds the value"
    ) as s:
        await wiz.fill_company(company, domain)
        await wiz.select_first_country()
        await wiz.fill_contact(contact_name, contact_email)
        await wiz.wait_step("Step 1 of 3")  # hold so the filled step-1 form is visible on video
        # Echo: each field actually accepted the entered value (no silent mutation/clear).
        s.check("company name", company, await wiz.company_value())
        s.check("domain", domain, await wiz.domain_value())
        s.check("contact name", contact_name, await wiz.contact_name_value())
        s.check("contact email", contact_email, await wiz.contact_email_value())
        s.check("country selected", True, await wiz.country_selected())
        # Required-completeness: with all required fields filled, Next is enabled.
        s.check("Next enabled", True, await wiz.next_enabled())

    async with async_step("[2/3] Click Next → wizard advances to the next step") as s:
        await wiz.click_next()
        await wiz.wait_step("Step 2 of 3")  # wait for the transition + hold for the video
        s.check("step", "Step 2 of 3", await wiz.step_text())
        # Light check that it landed on the Deal-info CONTENT (a step-2-only field),
        # not just that the counter changed. Deep Deal-info testing is _008–_012.
        s.check("Deal info content visible", True, await wiz.deal_info_visible())

    async with async_step("[3/3] Company data is preserved (go Back → company name intact)") as s:
        await wiz.click_back()
        await wiz.wait_step("Step 1 of 3")  # wait for the transition + hold for the video
        s.check("step after Back", "Step 1 of 3", await wiz.step_text())
        s.check("company name after Back", company, await wiz.company_value())

    logger.info("RESULT: valid company details advance the wizard and preserve the data")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_002(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_002: blank company name blocks the wizard from advancing.

    Negative counterpart of _001. Plan wording is "required field error is shown";
    on this build the wizard enforces required fields by DISABLING "Next" (no inline
    error text), so the assertion is: with company name blank, the wizard cannot
    advance; filling it enables advancing — proving company name is required.
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)
    domain = unique_domain().split(".")[0]  # the Domain field is a bare subdomain label
    contact_name = "QA-AUTO Contact"
    contact_email = unique_email()

    async with async_step("Setup: open Deals and launch the Register-a-Deal wizard"):
        await _open_deals(shell)
        await wiz.open()

    async with async_step("[1/2] Only company name blank (others filled) → cannot advance") as s:
        await wiz.fill_company(None, domain)  # company name left blank
        await wiz.select_first_country()
        await wiz.fill_contact(contact_name, contact_email)
        # Isolate the cause: the OTHER required fields are all filled, and company is truly blank,
        # so Next being disabled is attributable ONLY to the missing company name.
        s.check("company name (blank)", "", await wiz.company_value())
        s.check("domain", domain, await wiz.domain_value())
        s.check("country selected", True, await wiz.country_selected())
        s.check("contact name", contact_name, await wiz.contact_name_value())
        s.check("contact email", contact_email, await wiz.contact_email_value())
        s.check("Next enabled", False, await wiz.next_enabled())
        s.check("step", "Step 1 of 3", await wiz.step_text())

    async with async_step("[2/2] Fill the company name → advancing becomes possible") as s:
        await wiz.fill_company("QA-AUTO Now Valid", unique_domain().split(".")[0])
        s.check("Next enabled (company filled)", True, await wiz.next_enabled())

    logger.info(
        "RESULT: blank company name blocks advancing; providing it unblocks — required enforced"
    )


# Domains violating the field rule "letters, numbers, and hyphens only — no dots or symbols"
# (the Domain field is a bare subdomain label, e.g. "my-company"). NOTE: a dot-less label like
# "notadomain" is VALID under this rule, so it must not be listed here.
_INVALID_DOMAINS = ("@@@", "ab cd", "acme.com", "http://x.com")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_003(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_003: an invalid domain must be rejected with a format error.

    Negative. With valid company/contact and a domain that breaks the field rule
    (letters, numbers, hyphens only — no dots or symbols), the wizard must reject it:
    block Next or flag the field (inline "Use letters, numbers, and hyphens only…").
    All cases run (collected).
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the wizard with valid company/country/contact"):
        await _open_deals(shell)
        await wiz.open()
        await wiz.fill_company("QA-AUTO Domain Neg", unique_domain().split(".")[0])
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", unique_email())

    async with async_step(
        "[1/1] Each malformed domain must be rejected (block Next / flag field)"
    ) as s:
        # Accepted = the field kept the garbage AND Next stays enabled, unflagged. Confirm with FE.
        for bad in _INVALID_DOMAINS:
            await wiz.fill_domain(bad)
            held = await wiz.domain_value()  # what the field actually kept
            rejected = (not await wiz.next_enabled()) or await wiz.domain_aria_invalid()
            s.check(
                f"domain {bad!r}",
                "rejected (Next disabled or field flagged)",
                "rejected" if rejected else f"accepted (kept {held!r})",
                ok=rejected,
            )

    logger.info("RESULT: domain-format validation enforced on the register wizard")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_004(make_partner_page, reserved_domains):
    """PARTNER_UI_MY_PIPELINE_004: an already-reserved domain shows an inline active-account warning.

    Entering a subdomain already reserved by another active deal must surface an
    inline warning (the deal would enter the conflict queue on submit). A free
    domain shows no warning (control). The reserved/free state is proven via the
    check-domain API first, so the UI assertion is not circular. UI-only (no submit).
    """
    taken, available = reserved_domains
    if not taken:
        pytest.skip(
            f"BLOCKED: no reserved (available=false) domain among {_DOMAIN_CANDIDATES} to drive "
            f"the warning — cannot exercise the inline active-account warning."
        )
    available = available or unique_domain().split(".")[0]  # a definitely-free label (no dots)
    logger.info("Proven via check-domain API: taken={!r}, available={!r}", taken, available)

    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the wizard with valid company/country/contact"):
        await _open_deals(shell)
        await wiz.open()
        await wiz.fill_company("QA-AUTO Domain Warn", available)  # placeholder; overwritten below
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", unique_email())

    async with async_step(
        "[1/2] Enter the RESERVED domain → inline active-account warning shows"
    ) as s:
        await wiz.fill_domain(taken)
        warning = await wiz.wait_domain_warning()
        s.check(
            f"warning for {taken!r} (API: available=false)",
            "<inline warning>",
            warning or "<none>",
            ok=bool(warning),
        )

    async with async_step("[2/2] Enter an AVAILABLE domain → no warning (control)") as s:
        await wiz.fill_domain(available)
        await wiz.wait_domain_warning_cleared()
        text = await wiz.domain_warning_text()
        s.check(f"warning for {available!r} (available)", "<none>", text or "<none>", ok=text == "")

    logger.info("RESULT: reserved domain warns (conflict queue); available domain does not")


@pytest.mark.ui
@pytest.mark.regression
# BUG-UI-034 (check-domain did not flag a domain another partner's deal holds) — fixed,
# closed 2026-10-29: the wizard shows the conflict warning again.
async def test_partner_ui_my_pipeline_005(
    make_partner_page, partner_authenticated_page, seeded_partner, sa_deals_client
):
    """PARTNER_UI_MY_PIPELINE_005: submit the full wizard on a RESERVED domain (conflict path).

    Another partner's active deal holds a fresh domain (registered over the SA API); the
    shared partner then registers the same domain through the whole wizard (company +
    contact, deal info: plan / seats / expected close date) and SUBMITS. Asserts the
    "reserved by another active deal" warning, that it does NOT block the wizard (PRD
    §4.4: warn, still submit, the deal goes to the conflict queue) and that the deal is
    created. Teardown rejects both deals.

    Why not a fixed label such as "test": since 2026-10-05 a label that already exists as
    a tenant / DNS record answers "This domain is already taken" and DISABLES Next — a
    different rule, not the conflict path (run_20261026_151133: "test" → "Domain already
    exists in DNS.").
    """
    page = partner_authenticated_page
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)
    domain = unique_tenant_domain()
    deal_ids: list[str] = []

    async with async_step("Setup: another partner's active deal reserves a fresh domain"):
        other = await seeded_partner(approve=True)
        plan_id = await sa_deals_client.pick_billing_plan_id()
        held = await sa_deals_client.register_deal(
            make_deal(other.partner_id, plan_id, tenantDomain=domain)
        )
        deal_ids.append(held.deal_id)
        logger.info(
            "domain {!r} held by deal {} (partner {})", domain, held.deal_id, other.partner_id
        )

    try:
        await _submit_on_reserved_domain(page, shell, wiz, domain, deal_ids)
    finally:
        for deal_id in deal_ids:
            with contextlib.suppress(Exception):
                await sa_deals_client.reject_deal(
                    deal_id, review_notes="QA-AUTO conflict-path cleanup", expected_status=None
                )
                logger.info("TEARDOWN: deal {} rejected", deal_id)


async def _submit_on_reserved_domain(page, shell, wiz, domain: str, deal_ids: list[str]) -> None:
    """Steps of _005 — the wizard on a domain another partner's active deal holds."""
    submitted: dict = {}

    async def _on_resp(r):
        if r.request.method == "POST" and "/deals" in r.url:
            body = None
            try:
                body = await r.json()
            except Exception:  # noqa: BLE001 — best-effort capture
                body = None
            submitted.update(status=r.status, url=r.url, body=body)

    page.on("response", lambda r: asyncio.create_task(_on_resp(r)))

    async with async_step("Setup: open wizard; fill step 1 with a RESERVED domain") as s:
        await _open_deals(shell)
        await wiz.open()
        await wiz.fill_company(f"QA-AUTO Conflict {domain}", domain)
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", unique_email())
        warning = await wiz.wait_domain_warning()
        s.check(
            f"conflict warning for {domain!r}",
            "reserved by another active deal",
            warning or "<none>",
            ok=bool(re.search(r"reserved|active deal|conflict", warning, re.I)),
        )

    async with async_step("[1/3] The warning does not block: advance to Deal info") as s:
        enabled = await wiz.next_enabled()
        s.check("Next enabled on a reserved domain", True, enabled)
        await wiz.click_next()
        await wiz.wait_step("Step 2 of 3")

    async with async_step("[2/3] Fill Deal info (plan, seats, expected close date)") as s:
        await wiz.pick_first_plan()
        await wiz.fill_seats(10)
        await wiz.pick_expected_close_date()
        enabled = await wiz.next_enabled()
        s.check("Next enabled (Deal info complete)", True, enabled)
        assert enabled, "Next must be enabled to reach the Summary"  # clicked below
        await wiz.click_next()
        await wiz.wait_step("Step 3 of 3")

    async with async_step("[3/3] Submit the deal") as s:
        label = await wiz.submit()
        await _wait_captured(page, submitted)
        # The register POST is the only proof a deal was submitted. There used to be a
        # page-text fallback ("success" / "registered" / … anywhere on the page) — the deals
        # list behind the wizard always shows "Registered" status badges, so it PASSED this TC
        # on 2026-10-14 while no request had been sent at all (the click had landed on the
        # stepper and gone back to step 1).
        s.check(
            f"register POST after '{label}'",
            "200 | 201 | 202",
            submitted.get("status", "<not sent>"),
            ok=submitted.get("status") in (200, 201, 202),
        )
        data = submitted.get("body") or {}
        deal_id = data.get("data", {}).get("_id") if isinstance(data, dict) else None
        s.check("dealId", "<recorded>", deal_id, ok=bool(deal_id))
        if deal_id:
            deal_ids.append(deal_id)

    logger.info("RESULT: full wizard submitted on a domain another partner's deal holds")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_006(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_006: blank contact email blocks the wizard (required-field guard).

    Negative counterpart (contact email). With every OTHER required field filled and
    only the contact email blank, the wizard cannot advance (Next stays disabled);
    filling the email enables advancing — proving the email is required. (This build
    enforces required fields by disabling Next; no inline error text.)
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)
    domain = unique_domain().split(".")[
        0
    ]  # the Domain field is a bare subdomain label.split(".")[0]
    contact_name = "QA-AUTO Contact"

    async with async_step("Setup: open the wizard"):
        await _open_deals(shell)
        await wiz.open()

    async with async_step("[1/2] Only contact email blank (others filled) → cannot advance") as s:
        await wiz.fill_company("QA-AUTO Email Req", domain)
        await wiz.select_first_country()
        await wiz.fill_contact(contact_name, "")  # email left blank
        company = await wiz.company_value()
        s.check("company name", "<filled>", company, ok=bool(company))
        s.check("domain", domain, await wiz.domain_value())
        s.check("country selected", True, await wiz.country_selected())
        s.check("contact name", contact_name, await wiz.contact_name_value())
        s.check("contact email (blank)", "", await wiz.contact_email_value())
        s.check("Next enabled", False, await wiz.next_enabled())

    async with async_step("[2/2] Fill a valid email → advancing becomes possible") as s:
        await wiz.fill_email(unique_email())
        s.check("Next enabled (email filled)", True, await wiz.next_enabled())

    logger.info("RESULT: blank contact email blocks advancing; a valid email unblocks")


# Malformed emails that an email-format validation must reject.
_INVALID_EMAILS = ("notanemail", "abc@", "abc@x", "a b@x.com")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_007(make_partner_page):
    """PARTNER_UI_MY_PIPELINE_007: a malformed contact email must be rejected with a format error.

    Negative (fail-by-design). With valid company/domain/country/contact-name and a
    malformed email, the wizard SHOULD reject it (block Next or flag the field). On
    this build it does NOT: every malformed email (even 'notanemail' / 'a b@x.com')
    is accepted — Next stays enabled and the field is not flagged. No email-format
    validation, so this asserts the correct behaviour and fails until FE adds it.
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the wizard with valid company/country/contact-name"):
        await _open_deals(shell)
        await wiz.open()
        await wiz.fill_company("QA-AUTO Email Neg", unique_domain().split(".")[0])
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", "placeholder@example.com")

    async with async_step(
        "[1/1] Each malformed email must be rejected (block Next / flag field)"
    ) as s:
        # Accepted = no email-format validation on the register wizard. Confirm with FE.
        for bad in _INVALID_EMAILS:
            await wiz.fill_email(bad)
            held = await wiz.contact_email_value()
            rejected = (not await wiz.next_enabled()) or await wiz.email_aria_invalid()
            s.check(
                f"email {bad!r}",
                "rejected (Next disabled or field flagged)",
                "rejected" if rejected else f"accepted (kept {held!r})",
                ok=rejected,
            )

    logger.info("RESULT: email-format validation enforced on the register wizard")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_008(make_partner_page, partner_profile):
    """PARTNER_UI_MY_PIPELINE_008: deal type follows the partner type and persists to the summary.

    The wizard fixes the deal type FROM THE PARTNER TYPE (requirement 2.2, mapped once in
    ``utils.partner_rules``): a Channel partner (= Reseller/VAR) gets "Reseller", a Referral
    partner gets "Referral". The expected value is looked up for the account under test —
    never hard-coded — must be the only deal type offered on Deal info (a read-only badge),
    and must persist to the Summary. No submit.

    History: until 2026-10-09 the wizard showed a fixed "Referral" for every partner and this
    TC hard-coded that word. From 2026-10-13 the Channel test partner (PAR-016854) gets
    "Reseller" — which is what requirement 2.2 says — so the hard-coded word broke, not the
    product.
    """
    try:
        rule = expected_deal_type(partner_profile.get("type"))
    except RuleNotSpecified as exc:
        pytest.skip(f"BLOCKED: {exc}")
    expected = rule.deal_type_label
    others = [label for code, label in DEAL_TYPE_LABELS.items() if code != rule.deal_type]
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the wizard; complete step 1"):
        logger.info(
            "SETUP: partner {} is {} → expected deal type {!r} ({})",
            partner_profile.get("code"),
            rule.sa_label,
            expected,
            rule.evidence,
        )
        await _open_deals(shell)
        await wiz.open()
        await wiz.fill_company("QA-AUTO DealType", unique_domain().split(".")[0])
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", unique_email())

    async with async_step(
        "[1/3] Deal info shows the deal type fixed by the partner type (req 2.2), no other offered"
    ) as s:
        await wiz.click_next()
        await wiz.wait_step("Step 2 of 3")
        # Requirement 2.2: rule.requirement_type for a rule.sa_label partner.
        await s.check_visible(
            f"deal type {expected!r} ({rule.sa_label} partner)",
            wiz.dialog().get_by_text(expected, exact=False).first,
        )
        offered = [
            label for label in others if await wiz.dialog().get_by_text(label, exact=False).count()
        ]
        s.check("other deal types offered", "<none>", offered or "<none>", ok=not offered)

    async with async_step("[2/3] Complete Deal info and continue to the Summary"):
        await wiz.pick_first_plan()
        await wiz.fill_seats(10)
        await wiz.pick_expected_close_date()
        await wiz.click_next()
        await wiz.wait_step("Step 3 of 3")

    async with async_step("[3/3] Summary persists that deal type") as s:
        summary = wiz.dialog()
        await s.check_visible(
            "summary 'Deal type' row", summary.get_by_text("Deal type", exact=False).first
        )
        await s.check_visible(
            f"summary deal type {expected!r}", summary.get_by_text(expected, exact=False).first
        )

    logger.info("RESULT: deal type follows the partner type and persists to the summary")


# Money as the wizard prints it: an optional currency sign/code, then digits ("₹24,000").
_MONEY = r"[^\d\s]*\s?([\d,]+(?:\.\d+)?)"
# Any field naming the END CLIENT's price — a reseller deal must not carry one (PRD §1.2).
_END_CLIENT_PRICE_RE = re.compile(r"end[\s-]?client price|customer price|resale price", re.I)


def _money(text: str, label: str) -> float | None:
    m = re.search(re.escape(label) + r"\s+" + _MONEY, text)
    return float(m.group(1).replace(",", "")) if m else None


async def _reseller_wizard_to_deal_info(shell, wiz, partner_profile) -> None:
    """Skip unless THIS partner registers reseller deals; open the wizard on Deal info."""
    try:
        rule = expected_deal_type(partner_profile.get("type"))
    except RuleNotSpecified as exc:
        pytest.skip(f"BLOCKED: {exc}")
    if rule.deal_type != "reseller":
        pytest.skip(
            f"BLOCKED: the UI partner is {rule.sa_label} — its deals are "
            f"{rule.deal_type_label}, not Reseller (requirement 2.2)"
        )
    await _open_deals(shell)
    await wiz.open()
    await wiz.fill_company("QA-AUTO Reseller", unique_domain().split(".")[0])
    await wiz.select_first_country()
    await wiz.fill_contact("QA-AUTO Contact", unique_email())
    await wiz.click_next()
    await wiz.wait_step("Step 2 of 3")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_009(make_partner_page, partner_profile):
    """PARTNER_UI_MY_PIPELINE_009: a reseller deal offers the reseller billing path.

    The partner type fixes the deal type (requirement 2.2), so "choose reseller" means: a
    Channel (Reseller/VAR) partner's wizard is on Reseller, and the deal is priced on the
    reseller model — a MARGIN on year-1 ACV, not a referral fee. Read up to the Summary; no
    submit, so no deal is created.
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the wizard and complete step 1"):
        await _reseller_wizard_to_deal_info(shell, wiz, partner_profile)

    async with async_step("[1/3] Deal info is a Reseller deal; picking a plan prices it") as s:
        s.check(
            "deal type",
            "RESELLER",
            "RESELLER" if "RESELLER" in await wiz.dialog_text() else await wiz.dialog_text(),
        )
        await wiz.pick_first_plan()
        await wiz.fill_seats(10)
        text = await wiz.dialog_text()
        s.check(
            "billing cycle set",
            "<a cycle>",
            "SELECT A PLAN FIRST" in text and "<unset>" or "<set>",
            ok="SELECT A PLAN FIRST" not in text,
        )
        s.check(
            "Estimated ACV",
            "<amount>",
            _money(text, "Estimated ACV"),
            ok=bool(_money(text, "Estimated ACV")),
        )

    async with async_step("[2/3] The Summary prices the deal on the reseller MARGIN model") as s:
        await wiz.pick_expected_close_date()
        await wiz.click_next()
        await wiz.wait_step("Step 3 of 3")
        text = await wiz.dialog_text()
        for phrase in ("Deal type Reseller", "Margin on Year-1 ACV", "Model Margin"):
            s.check(
                f"'{phrase}'",
                "<shown>",
                "<shown>" if phrase in text else "<absent>",
                ok=phrase in text,
            )

    async with async_step("[3/3] Estimated commission = margin rate × Estimated ACV") as s:
        acv = _money(text, "Estimated ACV")
        commission = _money(text, "ESTIMATED COMMISSION")
        rate_m = re.search(r"Rate\s+(\d+(?:\.\d+)?)%", text)
        rate = float(rate_m.group(1)) / 100 if rate_m else None
        expected = round(acv * rate, 2) if acv and rate else None
        s.check("rate", "<n %>", rate_m.group(0) if rate_m else "<absent>", ok=bool(rate_m))
        s.check(
            f"commission ({rate} × {acv})",
            expected,
            commission,
            ok=expected is not None
            and commission is not None
            and abs(commission - expected) < 0.01,
        )


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_023(make_partner_page, partner_profile):
    """PARTNER_UI_MY_PIPELINE_023: a reseller deal has NO end-client price field.

    PRD §1.2 / Scenario B: the reseller sets its own end-client price outside BlazeUp — the
    platform must never ask for or store it. Checked on Deal info and on the Summary; no
    submit, so no deal is created. (API twin: PARTNER_API_PARTNER_ACCOUNT_MANAGEMENT_006/016.)
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the wizard and complete step 1"):
        await _reseller_wizard_to_deal_info(shell, wiz, partner_profile)

    async with async_step("[1/2] Deal info of the reseller deal asks no end-client price") as s:
        await wiz.pick_first_plan()
        await wiz.fill_seats(10)
        await wiz.pick_expected_close_date()
        hit = _END_CLIENT_PRICE_RE.search(await wiz.dialog_text())
        s.check(
            "end-client price field", "<absent>", hit.group(0) if hit else "<absent>", ok=not hit
        )

    async with async_step("[2/2] The Summary shows no end-client price") as s:
        await wiz.click_next()
        await wiz.wait_step("Step 3 of 3")
        text = await wiz.dialog_text()
        s.check(
            "deal type",
            "Reseller",
            "Reseller" if "Deal type Reseller" in text else "<other>",
            ok="Deal type Reseller" in text,
        )
        hit = _END_CLIENT_PRICE_RE.search(text)
        s.check("end-client price", "<absent>", hit.group(0) if hit else "<absent>", ok=not hit)


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_011(make_partner_page, partner_profile):
    """PARTNER_UI_MY_PIPELINE_011: the Summary step displays all entered data.

    Fills the wizard with known unique values (company / domain / contact name /
    email) plus deal info, reaches the Summary, and asserts every entered value is
    shown for review. Verified at the Summary step (pre-submit); no submit → no
    deal is created.
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)
    token = unique_domain().split(".")[0]  # unique subdomain label (no dots)
    company = f"QA-AUTO Summary {token}"
    domain = token
    contact_name = f"QA Contact {token}"
    contact_email = unique_email()

    async with async_step("Setup: fill the wizard (step 1 + Deal info) with known data"):
        await _open_deals(shell)
        await wiz.open()
        await wiz.fill_company(company, domain)
        await wiz.select_first_country()
        await wiz.fill_contact(contact_name, contact_email)
        await wiz.click_next()
        await wiz.wait_step("Step 2 of 3")
        await wiz.pick_first_plan()
        await wiz.fill_seats(10)
        await wiz.pick_expected_close_date()
        await wiz.click_next()
        await wiz.wait_step("Step 3 of 3")

    async with async_step("[1/2] Summary shows the entered COMPANY + CONTACT values") as s:
        summary = wiz.dialog()
        entered = {
            "company name": company,
            "domain": domain,
            "contact name": contact_name,
            "contact email": contact_email,
        }
        await s.check_all_visible(
            "entered values on summary",
            entered.values(),
            lambda v: summary.get_by_text(v, exact=False).first,
        )

    async with async_step(
        "[2/2] Summary shows the DEAL section fields (type, plan, close date)"
    ) as s:
        # The deal type is whatever requirement 2.2 gives THIS partner (utils.partner_rules) —
        # a hard-coded "Referral" broke when the Channel test partner rightly got "Reseller".
        try:
            deal_type = expected_deal_type(partner_profile.get("type")).deal_type_label
        except RuleNotSpecified as exc:
            pytest.skip(f"BLOCKED: {exc}")
        await s.check_all_visible(
            "deal section on summary",
            ("Deal type", deal_type, "Expected close date", "Plan source", "Country"),
            lambda v: summary.get_by_text(v, exact=False).first,
        )

    logger.info("RESULT: the review Summary displays all entered data")


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_my_pipeline_012(make_partner_page, partner_authenticated_page):
    """PARTNER_UI_MY_PIPELINE_012: a valid deal registration returns a success response within 2s.

    Performance: submits the full wizard with a valid (available) domain and asserts
    the register API responds 2xx within 2000 ms (measured from the request's own
    network timing — server + network round-trip, excluding UI render).

    Side-effect: submitting creates a real deal (no delete API — see _005 note). The
    created deal id is logged for manual lookup.
    """
    page = partner_authenticated_page
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    result: dict = {}

    async def _on_resp(r):
        if r.request.method == "POST" and "/deals" in r.url:
            body = None
            try:
                body = await r.json()
            except Exception:  # noqa: BLE001 — best-effort
                body = None
            t = r.request.timing or {}
            dur = t.get("responseEnd", -1) - t.get("requestStart", -1)
            result.update(status=r.status, dur_ms=dur, body=body, url=r.url)

    page.on("response", lambda r: asyncio.create_task(_on_resp(r)))

    async with async_step("Setup: fill the full wizard with a valid (available) domain"):
        await _open_deals(shell)
        await wiz.open()
        await wiz.fill_company(company_name("Perf"), unique_domain().split(".")[0])
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", unique_email())
        await wiz.click_next()
        await wiz.wait_step("Step 2 of 3")
        await wiz.pick_first_plan()
        await wiz.fill_seats(10)
        await wiz.pick_expected_close_date()
        await wiz.click_next()
        await wiz.wait_step("Step 3 of 3")

    async with async_step("[1/2] Submit the deal") as s:
        await wiz.submit()
        await _wait_captured(page, result)
        s.check(
            "register POST",
            "200 | 201 | 202",
            result.get("status", "<not captured>"),
            ok=result.get("status") in (200, 201, 202),
        )
        deal_id = (result.get("body") or {}).get("data", {}).get("_id")
        s.check("dealId", "<recorded>", deal_id, ok=True)

    async with async_step("[2/2] Success response within 2 seconds") as s:
        # Over budget: re-run to rule out a staging blip before filing.
        dur = result.get("dur_ms", -1)
        s.check(
            "register response time (ms)",
            "0 < t < 2000",
            round(dur) if dur > 0 else f"unmeasurable ({dur})",
            ok=0 < dur < 2000,
        )

    logger.info("RESULT: valid deal registration succeeded with a sub-2s response")


@pytest.mark.ui
@pytest.mark.regression
@pytest.mark.mobile
async def test_partner_ui_my_pipeline_013(make_partner_page, partner_authenticated_page):
    """PARTNER_UI_MY_PIPELINE_013: the deal registration flow finishes under 90s on mobile.

    Performance/mobile: the ``mobile`` marker gives a 375×812 context (viewport + video
    match), so the full register wizard runs at mobile width; asserts the whole flow
    (open wizard → submitted) finishes under 90 seconds and the register succeeds.

    Side-effect: submitting creates a real deal (no delete API — see _005; deal id
    logged).
    """
    page = partner_authenticated_page
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    result: dict = {}

    async def _on_resp(r):
        if r.request.method == "POST" and "/deals" in r.url:
            body = None
            try:
                body = await r.json()
            except Exception:  # noqa: BLE001 — best-effort
                body = None
            result.update(status=r.status, body=body, url=r.url, t_resp=time.perf_counter())

    page.on("response", lambda r: asyncio.create_task(_on_resp(r)))

    await _open_deals(shell)
    t0 = time.perf_counter()  # start of the registration flow

    async with async_step("[1/3] Mobile: open wizard + fill step 1"):
        await wiz.open()
        await wiz.fill_company(
            f"QA-AUTO Mobile {unique_domain().split('.')[0]}", unique_domain().split(".")[0]
        )
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", unique_email())
        await wiz.click_next()
        await wiz.wait_step("Step 2 of 3", hold_ms=200)

    async with async_step("[2/3] Mobile: fill Deal info → Summary"):
        await wiz.pick_first_plan()
        await wiz.fill_seats(10)
        await wiz.pick_expected_close_date()
        await wiz.click_next()
        await wiz.wait_step("Step 3 of 3", hold_ms=200)

    async with async_step("[3/3] Mobile: submit → flow finishes under 90s") as s:
        await wiz.submit()
        await _wait_captured(page, result)
        s.check(
            "register POST",
            "200 | 201 | 202",
            result.get("status", "<not captured>"),
            ok=result.get("status") in (200, 201, 202),
        )
        deal_id = (result.get("body") or {}).get("data", {}).get("_id")
        s.check("dealId", "<recorded>", deal_id, ok=True)
        elapsed = result["t_resp"] - t0 if result else None
        s.check(
            "flow time (s)",
            "< 90",
            round(elapsed, 1) if elapsed is not None else "<not finished>",
            ok=elapsed is not None and elapsed < 90,
        )

    logger.info("RESULT: mobile deal registration flow completed under 90 seconds")


# What step 2 prints once a plan is picked: "Estimated ACV <money> Rate (<tier>) <n>%
# [Bonus program <n>%] Projected commission (Total rate x Estimated ACV) <money>".
# The bonus line appeared 2026-11-03 (Advanced tier: 15% + 3%); "Total rate" is their sum.
_PROJECTED_LABEL = "Projected commission (Total rate x Estimated ACV)"


def _projection(text: str) -> tuple[float | None, float | None, float | None]:
    """(Estimated ACV, TOTAL rate as a fraction, projected commission) read from step 2."""
    rate = re.search(r"Rate \([^)]*\)\s+(\d+(?:\.\d+)?)%", text)
    bonus = re.search(r"Bonus program\s+(\d+(?:\.\d+)?)%", text)
    total = float(rate.group(1)) + (float(bonus.group(1)) if bonus else 0) if rate else None
    return (
        _money(text, "Estimated ACV"),
        total / 100 if total is not None else None,
        _money(text, _PROJECTED_LABEL),
    )


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_commissions_001(make_partner_page):
    """PARTNER_UI_COMMISSIONS_001: the commission projection updates live as the deal value changes.

    PRD §4.4: while registering, the partner sees what the deal would earn. The ACV is not
    typed directly on this build — it is plan price × granted seats — so the value is
    changed through the seats, and the projection must follow without leaving the step.
    No submit, so no deal is created.
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the wizard, complete step 1, pick a plan"):
        await _open_deals(shell)
        await wiz.open()
        await wiz.fill_company("QA-AUTO Projection", unique_domain().split(".")[0])
        await wiz.select_first_country()
        await wiz.fill_contact("QA-AUTO Contact", unique_email())
        await wiz.click_next()
        await wiz.wait_step("Step 2 of 3")
        await wiz.pick_first_plan()

    async with async_step("[1/2] 10 seats → the projection = rate × Estimated ACV") as s:
        await wiz.fill_seats(10)
        acv1, rate, proj1 = _projection(await wiz.dialog_text())
        s.check("Estimated ACV", "<amount>", acv1, ok=bool(acv1))
        s.check("rate", "<n %>", rate, ok=bool(rate))
        expected1 = round(acv1 * rate, 2) if acv1 and rate else None
        s.check(
            "projected commission",
            expected1,
            proj1,
            ok=expected1 is not None and proj1 is not None and abs(proj1 - expected1) < 0.01,
        )

    async with async_step("[2/2] 20 seats → ACV doubles and the projection follows, live") as s:
        await wiz.fill_seats(20)
        acv2, rate2, proj2 = _projection(await wiz.dialog_text())
        s.check(
            "Estimated ACV (×2)",
            acv1 * 2 if acv1 else None,
            acv2,
            ok=bool(acv1 and acv2) and abs(acv2 - acv1 * 2) < 0.01,
        )
        expected2 = round(acv2 * rate2, 2) if acv2 and rate2 else None
        s.check(
            "projected commission",
            expected2,
            proj2,
            ok=expected2 is not None and proj2 is not None and abs(proj2 - expected2) < 0.01,
        )
        s.check("still on step 2", "Step 2 of 3", await wiz.step_text())


# PRD R7 (PDPA/PDPL) minimises prospect data to domain + name + email. QA decision 2026-10-27
# (BUG-UI-032 closed as not a bug): Country is also required — it prices the plan per country
# (base price + discount), drives the conflict check and the tenant region — and every other
# prospect field may be shown as long as it stays OPTIONAL. A required field is the one whose
# label carries "*" ("Country*" vs "Headcount", probed 2026-10-27).
_REQUIRED_PROSPECT_FIELDS = ("Company name", "Domain", "Country", "Full name", "Email")
_OPTIONAL_PROSPECT_FIELDS = ("Headcount", "Logo URL", "Phone", "Title")


def _required(text: str, label: str) -> bool:
    return re.search(rf"(?<![A-Za-z]){re.escape(label)}\s*\*", text) is not None


@pytest.mark.ui
@pytest.mark.regression
async def test_partner_ui_security_compliance_003(make_partner_page):
    """PARTNER_UI_SECURITY_COMPLIANCE_003: the wizard REQUIRES only the agreed prospect data.

    PRD risk R7 (PDPA/PDPL — partners in Vietnam/UAE) minimises prospect data at registration.
    Agreed scope (QA, 2026-10-27): company name, domain, country, contact name and email are
    required; any other prospect field on step 1 must be optional. Read-only — nothing is
    submitted.
    """
    shell = make_partner_page(PartnerShellPage)
    wiz = make_partner_page(RegisterDealWizard)

    async with async_step("Setup: open the wizard on step 1 (the prospect form)"):
        await _open_deals(shell)
        await wiz.open()

    async with async_step(
        "[1/2] Company name, domain, country, contact name and email are asked as required"
    ) as s:
        text = await wiz.dialog_text()
        not_required = [f for f in _REQUIRED_PROSPECT_FIELDS if not _required(text, f)]
        s.check(
            "required fields (label marked *)",
            list(_REQUIRED_PROSPECT_FIELDS),
            not_required and f"not required / absent: {not_required}" or "<all required>",
            ok=not not_required,
        )

    async with async_step("[2/2] Every other prospect field is optional") as s:
        forced = [f for f in _OPTIONAL_PROSPECT_FIELDS if _required(text, f)]
        s.check("optional fields marked required", "[]", forced or "[]", ok=not forced)
