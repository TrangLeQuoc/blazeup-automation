"""Sort keys that match how the portal orders text.

The portal sorts with the browser's ``localeCompare`` (ICU), not plain string order:
punctuation before digits before letters, case and accents ignored. Measured on the Team
page 2026-10-29 ("khoa.nguyen@…" before "khoa.nguyen1@…").
"""

import unicodedata

# ICU order for ASCII punctuation; all of it sorts before digits, digits before letters.
_ICU_PUNCT = "_-,;:!?.'\"()[]{}@*/\\&#%`^+<=>|~$"


def icu_sort_key(value: str) -> list[tuple[int, int | str]]:
    """Key that orders strings like ``localeCompare`` (accents compare as their base)."""
    base = unicodedata.normalize("NFD", value.lower())
    key: list[tuple[int, int | str]] = []
    for ch in base:
        if unicodedata.combining(ch):
            continue
        if ch.isdigit():
            key.append((1, ch))
        elif ch.isalpha():
            key.append((2, ch))
        elif ch.isspace():
            key.append((0, -1))  # ICU: whitespace sorts before every punctuation mark
        else:
            key.append((0, _ICU_PUNCT.find(ch) if ch in _ICU_PUNCT else len(_ICU_PUNCT)))
    return key
