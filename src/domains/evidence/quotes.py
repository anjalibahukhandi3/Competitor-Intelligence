"""Checks that what the AI reports really stands on the page."""

from __future__ import annotations

import re
import unicodedata

from src.ai.text import decoded

#: Shorter quotes could be found by chance on any page.
MIN_QUOTE_LENGTH = 6

_IGNORED = re.compile(r"[\s|*_#`\\>~]+")
_NUMBER = re.compile(
    r"(?<!\d)(?<!\d[.,])(\d[\d,]*(?:\.\d+)?|(?<!\w)\.\d+)\s*(lakhs?|lacs?|crores?|cr\b|k\b|thousand|million|mn\b)?",
    re.IGNORECASE,
)
_ZERO = re.compile(r"\b(free|nil|zero|no|none|waived|not charged)\b", re.IGNORECASE)
_SCALE = {"la": 1e5, "cr": 1e7, "k": 1e3, "th": 1e3, "mi": 1e6, "mn": 1e6}
_DASHES = str.maketrans({"–": "-", "—": "-", "−": "-", "’": "'", "‘": "'", "“": '"', "”": '"'})


def _bare(text: str) -> str:
    """Removes what differs between a page and a copy of it: spaces, case and table lines."""
    return _IGNORED.sub("", unicodedata.normalize("NFKC", decoded(text)).translate(_DASHES)).casefold()


class PageText:
    """The text of one page, ready to look up many quotes."""

    def __init__(self, text: str) -> None:
        self._bare = _bare(text)

    def contains(self, quote: str) -> bool:
        """Tells whether the page has these exact words."""
        wanted = _bare(quote)
        return len(wanted) >= MIN_QUOTE_LENGTH and wanted in self._bare


def figures_in(quote: str) -> set[float]:
    """Returns every figure a quote gives, e.g. {2, 99, 150000} for "2% (min ₹99), 1.5 lakh"."""
    figures: set[float] = set()
    for digits, scale in _NUMBER.findall(unicodedata.normalize("NFKC", quote)):
        number = float(digits.replace(",", ""))
        figures.add(number)
        if scale:
            word = scale.lower()
            figures.add(round(number * (_SCALE.get(word) or _SCALE[word[:2]]), 4))
    if _ZERO.search(quote):
        figures.add(0.0)
    return figures
