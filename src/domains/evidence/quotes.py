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
#: "₹5 per ₹1,000" is another way to write 0.5%.
_PER_AMOUNT = re.compile(
    r"(\d[\d,]*(?:\.\d+)?)\s*(?:/-)?\s*(?:per|for every|for each|/)\s*(?:₹|rs\.?|inr)?\s*(\d[\d,]*)",
    re.IGNORECASE,
)
_PAISE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:p|ps|paise|paisa)\b", re.IGNORECASE)
#: Words that nearly every fee has, so they don't tell which fee is meant.
_COMMON_WORDS = {"fees", "charge", "charges", "with", "from", "each", "other", "your", "transaction"}
#: Characters around a quote, without spaces, in which the name of its fee has to stand.
NEAR_BEFORE, NEAR_AFTER = 300, 100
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

    def names_near(self, quote: str, name: str) -> bool:
        """Tells whether a word of the fee's name stands in the quote or close to it.

        Short quotes such as "No charges" can be on a page many times.
        """
        words = {
            bare
            for word in re.findall(r"[^\W\d_]{4,}", decoded(name))
            if (bare := _bare(word)) not in _COMMON_WORDS
        }
        if not words:
            return True
        wanted = _bare(quote)
        start = self._bare.find(wanted)
        while start >= 0:
            end = start + len(wanted) + NEAR_AFTER
            around = self._bare[max(0, start - NEAR_BEFORE) : end]
            if any(word in around for word in words):
                return True
            start = self._bare.find(wanted, start + 1)
        return False


def figures_in(quote: str) -> set[float]:
    """Returns every figure a quote gives, e.g. {2, 99, 150000} for "2% (min ₹99), 1.5 lakh"."""
    figures: set[float] = set()
    for digits, scale in _NUMBER.findall(unicodedata.normalize("NFKC", quote)):
        number = float(digits.replace(",", ""))
        figures.add(number)
        if scale:
            word = scale.lower()
            figures.add(round(number * (_SCALE.get(word) or _SCALE[word[:2]]), 4))
    for part, whole in _PER_AMOUNT.findall(quote):
        if amount := float(whole.replace(",", "")):
            figures.add(round(float(part.replace(",", "")) / amount * 100, 4))
    figures.update(round(float(paise) / 100, 4) for paise in _PAISE.findall(quote))
    if _ZERO.search(quote):
        figures.add(0.0)
    return figures
