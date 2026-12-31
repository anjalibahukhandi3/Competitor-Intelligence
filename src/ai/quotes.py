"""Checks that what the AI reports really stands on the page."""

from __future__ import annotations

import re
import unicodedata
from bisect import bisect_left, bisect_right

from src.ai.text import decoded

#: Shorter quotes could be found by chance on any page.
MIN_QUOTE_LENGTH = 6

_IGNORED = re.compile(r"[\s|*_#`\\>~:]+")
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
_COMMON_WORDS = {
    "fees", "charge", "charges", "with", "from", "each", "other", "your", "transaction",
    "bank", "card", "account", "customer", "service",
}
_SCALE = {"la": 1e5, "cr": 1e7, "k": 1e3, "th": 1e3, "mi": 1e6, "mn": 1e6}
_DASHES = str.maketrans({"–": "-", "—": "-", "−": "-", "’": "'", "‘": "'", "“": '"', "”": '"'})


def _bare(text: str) -> str:
    """Removes what differs between a page and a copy of it: spaces, case, colons and table lines."""
    return _IGNORED.sub("", unicodedata.normalize("NFKC", decoded(text)).translate(_DASHES)).casefold()


class PageText:
    """The text of one page, ready to look up many quotes."""

    def __init__(self, text: str) -> None:
        self._lines: list[tuple[str, str]] = []  # As written, and bare.
        self._ends: list[int] = []  # Where each line ends in the bare text.
        end = 0
        for line in decoded(text).splitlines():
            if bare := _bare(line):
                end += len(bare)
                self._lines.append((line.strip(), bare))
                self._ends.append(end)
        self._bare = "".join(bare for _, bare in self._lines)

    def contains(self, quote: str) -> bool:
        """Tells whether the page has these exact words."""
        wanted = _bare(quote)
        return len(wanted) >= MIN_QUOTE_LENGTH and wanted in self._bare

    def names_near(self, quote: str, name: str) -> bool:
        """Tells whether the quote stands where the page speaks about this fee.

        Short quotes such as "No charges" can be on a page many times. The
        rarest word of the name, or half of its words, has to be in the quote,
        its row, the heading above, or the two lines before in running text.
        """
        words = {
            bare
            for word in re.findall(r"[^\W\d_]{4,}", decoded(name))
            if (bare := _bare(word)) not in _COMMON_WORDS
        }
        if not words:
            return True
        counts = {word: self._bare.count(word) for word in words}
        present = [word for word in words if counts[word]]
        if not present:
            return False
        rarest = min(present, key=lambda word: (counts[word], word))

        wanted = _bare(quote)
        start = self._bare.find(wanted)
        while start >= 0:
            context = self._context(start, start + len(wanted))
            if rarest in context or 2 * sum(word in context for word in words) >= len(words):
                return True
            start = self._bare.find(wanted, start + 1)
        return False

    def _context(self, start: int, end: int) -> str:
        """Returns the lines a quote stands on with what introduces them, bare."""
        first, last = bisect_right(self._ends, start), bisect_left(self._ends, end)
        lines = [bare for _, bare in self._lines[first : last + 1]]
        if not self._lines[first][0].startswith("|"):
            lines += [bare for line, bare in self._lines[max(0, first - 2) : first] if not line.startswith("|")]
        heading = next(
            (bare for line, bare in reversed(self._lines[:first]) if line.startswith("#")), ""
        )
        return "\n".join([*lines, heading])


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
