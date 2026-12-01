"""utils.sorting.icu_sort_key must order names the way the portal's localeCompare (ICU) does."""

import random

from utils.sorting import icu_sort_key

# Chromium's [...].sort((a, b) => a.localeCompare(b)), measured 2026-11-26.
_CHROME_ORDER = [
    "Acme  Corp",
    "Acme Corp",
    "acme corp 2",
    "Ácme Z",
    "Acme_Corp",
    "Acme-Corp",
    "Acme.Corp",
    "acme(x)",
    "Acme1",
    "AcmeCorp",
]


def test_whitespace_sorts_before_punctuation():
    # Before 2026-11-26 a space sorted AFTER every punctuation mark, so "Acme Corp" was
    # expected after "Acme-Corp" and a correct UI order failed the sort assertion.
    assert sorted(["Acme-Corp", "Acme_Corp", "Acme Corp"], key=icu_sort_key)[0] == "Acme Corp"


def test_matches_chrome_locale_compare():
    shuffled = random.Random(7).sample(_CHROME_ORDER, len(_CHROME_ORDER))
    assert sorted(shuffled, key=icu_sort_key) == _CHROME_ORDER
