"""Fixed partner test members — portal users activated once by hand and reused every run.

Read from the ``test_members`` block of ``config/blazeup/config.yaml``. Only the plus-tag is
committed; the mailbox is ``<local>+<tag>@<domain>`` of ``PROVISION_ADMIN_EMAIL`` (.env), so
no personal address is in git. No password is stored: a test resets the member through the
SA API, which hands back a temp password.
"""

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

_CONFIG_FILE = Path(__file__).resolve().parents[1] / "config" / "blazeup" / "config.yaml"


@dataclass(frozen=True)
class TestMember:
    """One fixed portal user of a partner."""

    __test__ = False  # not a pytest class

    partner: str  # config key, e.g. "channel"
    partner_id: str
    email: str
    role: str


def plus_address(base_email: str, tag: str) -> str:
    """``trang.le@x.com`` + ``qa-member-1`` → ``trang.le+qa-member-1@x.com`` (any +tag replaced)."""
    local, sep, domain = (base_email or "").partition("@")
    if not (local and sep and domain):
        raise ValueError(f"not an e-mail address: {base_email!r}")
    return f"{local.split('+', 1)[0]}+{tag}@{domain}"


@lru_cache(maxsize=1)
def _block() -> dict[str, Any]:
    data = yaml.safe_load(_CONFIG_FILE.read_text(encoding="utf-8")) or {}
    return data.get("test_members") or {}


def partners_with_members() -> list[str]:
    """Config keys of the partners that have at least one member configured."""
    return [key for key, cfg in _block().items() if isinstance(cfg, dict) and cfg.get("members")]


def partner_id_of(partner: str) -> str:
    """The configured partner id of ``partner`` (e.g. ``"referral"``), or ``""``."""
    cfg = _block().get(partner)
    return str(cfg.get("partner_id") or "") if isinstance(cfg, dict) else ""


def run_on() -> str:
    """The partner the member tests run against (``test_members.run_on``)."""
    return str(_block().get("run_on") or "")


def pick_member(base_email: str, *, role: str | None = None, index: int = 0) -> TestMember | None:
    """The ``index``-th member (optionally of one ``role``) of the ``run_on`` partner, or None."""
    members = members_of(run_on(), base_email, role=role)
    return members[index] if index < len(members) else None


def members_of(partner: str, base_email: str, *, role: str | None = None) -> list[TestMember]:
    """The fixed members of ``partner`` (optionally only one ``role``); ``[]`` when none."""
    cfg = _block().get(partner) or {}
    members = [
        TestMember(
            partner=partner,
            partner_id=str(cfg.get("partner_id") or ""),
            email=plus_address(base_email, str(m["tag"])),
            role=str(m["role"]),
        )
        for m in cfg.get("members") or []
    ]
    return [m for m in members if role is None or m.role == role]
