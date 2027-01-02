"""Prepares the markdown of a web page for the AI."""

from __future__ import annotations

import html
import re
from urllib.parse import urljoin, urlsplit

#: Characters of one page sent to the AI.
PAGE_TEXT_LIMIT = 120_000

_LABEL = r"\[((?:\\.|[^\[\]\\])*)\]"
_TARGET = r"\(((?:[^()\n]|\([^()\n]*\))*)\)"
_IMAGE = re.compile("!" + _LABEL + _TARGET, re.DOTALL)
_LINK = re.compile(_LABEL + _TARGET, re.DOTALL)


def decoded(text: str) -> str:
    """Turns "&amp;" and the like into characters, also when a site encoded them twice."""
    return html.unescape(html.unescape(text))


def readable_text(markdown: str) -> str:
    """Keeps what a visitor reads: link and image texts stay, their addresses go."""
    text = _LINK.sub(r"\1", _IMAGE.sub(r"\1", markdown))
    lines = (line.rstrip() for line in decoded(text).splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def linked_hosts(markdown: str, limit: int = 40) -> list[str]:
    """Lists the sites a page links to or loads pictures from, in order of appearance.

    They hint at the tools a company uses, which is lost with the addresses.
    """
    hosts: dict[str, None] = {}
    for address in re.findall(r"https?://[^\s()<>\"\]]+", markdown):
        try:
            host = urlsplit(address).hostname
        except ValueError:
            continue
        if host:
            hosts.setdefault(host.removeprefix("www."))
    return list(hosts)[:limit]


#: Link texts that lead to a company's own openings, the most direct ones first.
_CAREERS = (
    re.compile(r"(see |view |all |current )*(open|job) (positions?|roles?|openings?)", re.IGNORECASE),
    re.compile(r"careers?( at .+| page)?|jobs( at .+)?|work (with|for) us|join (us|our team)|we.re hiring!?", re.IGNORECASE),
)


def careers_link(markdown: str, website: str) -> str | None:
    """Returns the address of the jobs page that a homepage links to."""
    links = [
        (readable_text(label), target.split()[0])
        for label, target in _LINK.findall(_IMAGE.sub("", markdown))
        if target.strip()
    ]
    for wanted in _CAREERS:
        for label, target in links:
            address = urljoin(website, target)
            # LinkedIn shows its jobs to signed-in people only.
            if (
                wanted.fullmatch(label.strip(" *_→>\n"))
                and address.startswith(("https://", "http://"))
                and not is_same_site(address, "https://linkedin.com")
            ):
                return address
    return None


def same_page(first: str, second: str) -> bool:
    """Tells whether two pages show a visitor the same text."""
    return readable_text(first).split() == readable_text(second).split()


def is_same_site(address: str, website: str) -> bool:
    """Tells whether an address belongs to a website or one of its subdomains."""
    try:
        host = (urlsplit(address).hostname or "").removeprefix("www.")
        site = (urlsplit(website).hostname or "").removeprefix("www.")
    except ValueError:
        return False
    return bool(site) and (host == site or host.endswith(f".{site}"))
