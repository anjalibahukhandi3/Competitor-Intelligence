"""Compares two versions of a page's markdown, line by line.

Lines that are on the page for the first time, or no longer on it, have
changed. That alone misses a price that moves: when Pro goes from $49 to $99
and another plan already costs $99, no line is new. So prices, and the points
of a list, are also compared by where they stand.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

_PRICE = re.compile(
    r"(?:[$€£¥₹]|\b(?:rs|inr|usd|eur|gbp)\b\.?)\s*\d|\d\s*(?:[%€£¥₹]|(?:usd|inr|eur|gbp|rupees|dollars|euros)\b)",
    re.IGNORECASE,
)
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")
#: A point of a list that says something; one that is only a link is a menu entry.
_POINT = re.compile(r"^\s*(?:[-*+•✓✔✅❌✗]|\d+\.)\s+(?!\[[^\]]*\]\([^)]*\)\s*$)\S")
#: Characters of a heading or label shown in front of a price.
_NAME_LIMIT = 80


def has_price(line: str) -> bool:
    """Tells whether a line gives an amount of money or a percentage."""
    return _PRICE.search(line) is not None


@dataclass(frozen=True)
class _Line:
    text: str
    heading: str | None  # the heading it stands under
    label: str | None  # the last line before it without a price, such as a plan's name

    def shown(self) -> str:
        """The line, with the plan in front of a price that stands by itself."""
        if not has_price(self.text) or len(self.text) > _NAME_LIMIT:
            return self.text
        names = [name[:_NAME_LIMIT] for name in dict.fromkeys((self.heading, self.label)) if name]
        return f"{' > '.join(names)}: {self.text.strip()}" if names else self.text


def _read(text: str) -> list[_Line]:
    lines = []
    heading = label = None
    for raw in text.splitlines():
        if not raw.strip():
            continue
        if found := _HEADING.match(raw):
            heading = found.group(1)
            # A heading with a price in it changes with the price.
            lines.append(_Line(raw, None, None))
            label = heading
            continue
        lines.append(_Line(raw, heading, label))
        if not has_price(raw):
            label = raw.strip()
    return lines


def _moved(lines: Sequence[_Line], others: Sequence[_Line]) -> set[int]:
    """Returns the positions of prices and points that do not stand there in the other version.

    A heading or label that only one version has says nothing about what moved,
    so renaming a section does not make everything in it look new.
    """
    names = {line.heading for line in others} | {line.label for line in others}
    own_names = {line.heading for line in lines} | {line.label for line in lines}
    shared = names & own_names

    def place(line: _Line) -> tuple:
        # Prices are counted: two plans at $99 are not the same as one.
        heading = line.heading if line.heading in shared else None
        if has_price(line.text):
            return line.text, heading, line.label if line.label in shared else None
        return line.text, heading

    available = Counter(place(line) for line in others)
    moved = set()
    for position, line in enumerate(lines):
        price = has_price(line.text)
        if not price and not _POINT.match(line.text):
            continue
        key = place(line)
        if not available[key]:
            moved.add(position)
        elif price:
            available[key] -= 1
    return moved


def diff_lines(old: str, new: str) -> tuple[list[str], list[str]]:
    """Returns the lines that were added and removed, each in the order of its page."""
    before, after = _read(old), _read(new)
    return _only_in(after, before), _only_in(before, after)


def _only_in(lines: list[_Line], others: list[_Line]) -> list[str]:
    known = {line.text for line in others}
    moved = _moved(lines, others)
    return [line.shown() for position, line in enumerate(lines) if line.text not in known or position in moved]


def pick_lines(lines: Sequence[str], max_lines: int, max_characters: int | None = None) -> list[str]:
    """Chooses the lines to show when there is no room for all, those with prices first.

    The chosen lines keep their order, and a last line says how many are missing.
    """
    order: Iterable[int] = sorted(range(len(lines)), key=lambda i: not has_price(lines[i]))
    chosen: list[int] = []
    room = max_characters
    for position in order:
        if len(chosen) == max_lines:
            break
        if room is not None:
            if len(lines[position]) + 3 > room:
                continue
            room -= len(lines[position]) + 3  # "+ " and the line break
        chosen.append(position)
    picked = [lines[position] for position in sorted(chosen)]
    if missing := len(lines) - len(picked):
        picked.append(f"… and {missing} more line{'s' if missing > 1 else ''}")
    return picked


def shorten_line(line: str, limit: int) -> str:
    """Cuts a very long line, keeping the part around its first price."""
    if len(line) <= limit:
        return line
    price = _PRICE.search(line)
    size = limit - 2  # room for the marks that something is missing
    start = max(0, min(price.start() - size // 2, len(line) - size)) if price else 0
    end = start + size
    return f"{'…' if start else ''}{line[start:end]}{'…' if end < len(line) else ''}"
