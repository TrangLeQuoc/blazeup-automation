"""The LLM summary must not read as a verdict on failures the model never saw.

The model is only ever shown the UNKNOWN signatures — everything else is already
rule-classified — but the prompt used to ask it for an "overall verdict for the whole
run", and it obliged. On 2026-10-14 it was given 1 of 20 causes (a network reset) and
answered "No UI or application bugs were detected in this run" while 18 app/test defects
sat in the same report. A reader skimming the top line would have closed the run as clean.
"""

import pytest

from utils import ai_triage


class _G:
    def __init__(self, category, index=0):
        self.category = category
        self.signature = f"sig-{index}"
        self.evidence = f"FAIL | something {index}"
        self.reason = ""
        self.recommendation = ""
        self.tcs = [f"TC-120602{index:02d}"]

    @property
    def count(self):
        return len(self.tcs)


def _classify(monkeypatch, groups, reply_summary="Looks like a transient network error."):
    monkeypatch.setattr(
        ai_triage,
        "call_ai",
        lambda *a, **k: (
            '{"classifications": [{"index": 0, "category": "env_auth", "reason": "r", '
            f'"recommendation": "a"}}], "summary": "{reply_summary}"}}'
        ),
    )
    return ai_triage.classify_unknown_groups(groups, provider="x", model="y", settings=None)


def test_the_contract_forbids_a_whole_run_verdict():
    contract = ai_triage.OUTPUT_CONTRACT
    assert "verdict for the whole run" not in contract.lower(), (
        "asking for a run-wide verdict is what produced the misleading summary"
    )
    assert "THESE signatures only" in contract
    assert "never a statement that nothing else is wrong" in contract


def test_a_partial_summary_states_what_it_covers(monkeypatch):
    groups = [_G("unknown", 0)] + [_G("app_bug", i) for i in range(1, 20)]
    summary = _classify(monkeypatch, groups)
    assert "1 of 20 distinct cause(s)" in summary
    assert "NOT covered by this sentence" in summary
    assert "Looks like a transient network error." in summary


def test_a_full_coverage_summary_is_left_alone(monkeypatch):
    summary = _classify(monkeypatch, [_G("unknown", 0)])
    assert summary == "Looks like a transient network error."


def test_nothing_to_classify_says_so_without_claiming_the_run_is_clean():
    summary = ai_triage.classify_unknown_groups(
        [_G("app_bug", 1)], provider="x", model="y", settings=None
    )
    # It may say the LLM was not needed; it may NOT imply the run found nothing.
    assert "rule-classified" in summary
    assert "matched known causes" in summary
    for claim in ("no bugs", "no defects", "nothing", "clean", "no issues"):
        assert claim not in summary.lower(), f"summary must not imply the run is clean: {claim!r}"


@pytest.mark.parametrize("dropped_total", [ai_triage._MAX_LLM_SIGNATURES + 3])
def test_the_ceiling_note_survives_the_scope_prefix(monkeypatch, dropped_total):
    groups = [_G("unknown", i) for i in range(dropped_total)]
    summary = _classify(monkeypatch, groups)
    assert "exceeded the" in summary and "ceiling" in summary
