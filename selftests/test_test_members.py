"""utils.test_members — fixed partner members resolved from config, no address committed."""

from pathlib import Path

import pytest

from utils import test_members as tm

_BASE = "someone@example.com"


def test_plus_address_adds_and_replaces_the_tag():
    assert tm.plus_address(_BASE, "qa-member-1") == "someone+qa-member-1@example.com"
    assert tm.plus_address("someone+old@example.com", "new") == "someone+new@example.com"


@pytest.mark.parametrize("bad", ["", "no-at-sign", "@example.com", "someone@"])
def test_plus_address_rejects_a_non_address(bad):
    with pytest.raises(ValueError):
        tm.plus_address(bad, "tag")


@pytest.mark.parametrize(
    ("partner", "partner_id", "tags"),
    [
        ("channel", "6a44cdb6ce54e808583d0006", ["qa-member-1", "qa-member-2", "qa-member-3"]),
        ("referral", "6adecfba45ad682428b6df2a", ["qa-member-4", "qa-member-5", "qa-member-6"]),
    ],
)
def test_each_partner_has_one_member_per_role(partner, partner_id, tags):
    members = tm.members_of(partner, _BASE)
    assert [m.role for m in members] == ["viewer", "finance", "sales"]
    assert [m.email for m in members] == [f"someone+{t}@example.com" for t in tags]
    assert {m.partner_id for m in members} == {partner_id}


def test_role_filter_and_unknown_partner():
    assert [m.email for m in tm.members_of("channel", _BASE, role="sales")] == [
        "someone+qa-member-3@example.com"
    ]
    assert tm.members_of("no-such-partner", _BASE) == []


def test_partners_with_members():
    # suspend_target (2026-11-27): kept only for PARTNER_API_AUTH_ACCESS_CONTROL_014.
    assert sorted(tm.partners_with_members()) == ["channel", "referral", "suspend_target"]


def test_pick_member_uses_the_run_on_partner():
    assert tm.run_on() == "referral"
    assert tm.pick_member(_BASE).email == "someone+qa-member-4@example.com"
    assert tm.pick_member(_BASE, role="sales").email == "someone+qa-member-6@example.com"
    assert tm.pick_member(_BASE, role="sales", index=1) is None


def test_no_personal_address_is_committed():
    block = Path("config/blazeup/config.yaml").read_text(encoding="utf-8")
    start = block.index("test_members:")
    assert "@" not in block[start : block.index("\n\n", start)]
