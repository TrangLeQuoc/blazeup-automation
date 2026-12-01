"""Pytest hooks used by the automation framework."""

from collections.abc import Generator
from typing import Any

import pytest
from loguru import logger


def _suite_labels(test_path: str) -> tuple[str, str] | None:
    """Derive (parentSuite, suite) for the Allure hierarchy from a test file path.

    ``…/tests/<domain>/api/partner/test_x.py``  -> ("API", "partner")
    ``…/tests/<domain>/ui/partner/my_pipeline/…`` -> ("UI", "my_pipeline")
    ``…/tests/<domain>/ui/partner_sa/…``          -> ("UI", "partner_sa")

    parentSuite = API / UI (the layer folder); suite = the feature folder directly
    containing the test file. Returns ``None`` for paths outside api/ui so those
    keep Allure's default grouping.
    """
    parts = test_path.replace("\\", "/").split("/")
    for layer, label in (("api", "API"), ("ui", "UI")):
        if layer in parts:
            feature = parts[-2] if len(parts) >= 2 else label
            return label, feature
    return None


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Give Allure a consistent 2-level suite tree derived from the test path.

    Without this, Allure's default suite is the raw package path, so the flat
    ``api/partner`` folder shows as ONE suite while the per-feature ``ui/*``
    folders fan out into many — an asymmetric ``Suites`` tab. Setting explicit
    ``parentSuite`` (API/UI) + ``suite`` (feature) normalises both layers into
    ``API ▸ partner`` / ``UI ▸ my_pipeline`` / … while preserving per-feature detail.
    """
    try:
        import allure
    except ImportError:  # allure-pytest not installed → nothing to label
        return
    for item in items:
        labels = _suite_labels(str(getattr(item, "path", None) or item.fspath))
        if labels is None:
            continue
        parent, feature = labels
        item.add_marker(allure.label("parentSuite", parent))
        item.add_marker(allure.label("suite", feature))


# Staging throttles partner-user invites per SA account ("Too many invitations sent. Try
# again later.", 429 invite_rate_limited — seen 2026-11-02, still on after several minutes).
# That is the environment refusing a SETUP step, never the feature under test: the verdict
# is BLOCKED, wherever in the suite the invite was sent from.
INVITE_RATE_LIMITED = "invite_rate_limited"


def _invite_rate_limit_is_blocked(report: pytest.TestReport, call: pytest.CallInfo[Any]) -> None:
    """Turn a failure caused by the invite rate limit into a BLOCKED skip, in place."""
    if not (report.failed and call.excinfo) or INVITE_RATE_LIMITED not in str(call.excinfo.value):
        return
    reason = (
        "BLOCKED: staging rate-limits partner-user invites (429 invite_rate_limited "
        "'Too many invitations sent') — rerun later"
    )
    path, lineno, _ = report.location
    report.outcome = "skipped"
    report.longrepr = (str(path), (lineno or 0) + 1, f"Skipped: {reason}")
    logger.warning("{} → {}", report.nodeid, reason)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[Any]) -> Generator[None]:
    """Expose test-phase reports to async fixtures and log failure details.

    Sets ``item.rep_<when>`` (setup / call / teardown) so fixtures can inspect
    the outcome during teardown (e.g. for screenshot-on-fail handling).

    For the *call* phase, also writes the full failure traceback at DEBUG level
    so it lands in the detailed log file without cluttering the terminal.
    """
    outcome = yield
    report = outcome.get_result()
    _invite_rate_limit_is_blocked(report, call)
    setattr(item, f"rep_{report.when}", report)

    if report.when == "call" and report.failed and report.longrepr:
        longrepr_text = (
            report.longreprtext if hasattr(report, "longreprtext") else str(report.longrepr)
        )
        logger.debug(
            "Failure traceback for {}:\n{}",
            item.nodeid,
            longrepr_text,
        )
