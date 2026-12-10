"""Every page the shipped data and rules cite, and the day each was last compared with it.

The data files carry a source URL and a ``retrieved`` date; each rule carries a source URL,
a quote and a ``last_checked`` date, and further pages under ``see_also``. This module lists
them all as one kind of thing, says which are older than the pack allows, and knows how to
read a fetched page well enough to find a quote in it. Nothing here touches the network: the
test suite uses the listing and the age check offline, and ``tools/check_sources.py`` fetches.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import date, timedelta
from html.parser import HTMLParser
from typing import Any

from preflight.data import load
from preflight.rules import builtin_rules

DATA_FILES = ("required_reason_apis.yaml", "privacy_impacting_sdks.yaml")

MAX_AGE = timedelta(days=180)
"""How long a quote may go without being compared with its page before the test suite warns."""

_DOCC = re.compile(r"^https://developer\.apple\.com/documentation/(?P<path>[^?#]+?)/?$")


@dataclass(frozen=True, kw_only=True)
class Citation:
    """One cited page: where it is, who cites it, and when it was last compared."""

    url: str
    checked: date
    origin: str
    """The data file or rule file that cites the page."""
    quote: str | None = None
    """The sentence the citing rule quotes, when the page is a rule's source."""


def citations() -> list[Citation]:
    """Every page cited by the data files and the shipped rules, in file order."""
    found: list[Citation] = []
    for name in DATA_FILES:
        source = load(name)["source"]
        checked = date.fromisoformat(str(source["retrieved"]))
        for key in ("url", "article"):
            if key in source:
                found.append(Citation(url=str(source[key]), checked=checked, origin=name))
    for rule in builtin_rules():
        checked = date.fromisoformat(rule.source.last_checked)
        origin = f"rules/{rule.origin}"
        found.append(
            Citation(url=rule.source.url, checked=checked, origin=origin, quote=rule.source.quote)
        )
        found.extend(Citation(url=url, checked=checked, origin=origin) for url in rule.see_also)
    return found


def stale(cited: list[Citation], today: date, max_age: timedelta = MAX_AGE) -> list[Citation]:
    """The citations compared with their page more than ``max_age`` before ``today``."""
    return [citation for citation in cited if today - citation.checked > max_age]


def feed_url(url: str) -> str:
    """The URL to fetch for ``url``.

    Apple's documentation pages are rendered in the browser from a JSON feed; the HTML
    answers 200 for any path, the feed answers 404 for a page that is gone and carries the
    text. Every other URL is fetched as it is.
    """
    match = _DOCC.match(url)
    if match is None:
        return url
    return f"https://developer.apple.com/tutorials/data/documentation/{match['path']}.json"


def page_text(url: str, body: bytes) -> str:
    """The readable text of a fetched page: the feed's strings, or the HTML without tags."""
    text = body.decode("utf-8", errors="replace")
    if feed_url(url) != url:
        return _docc_text(json.loads(text))
    return _html_text(text)


def quote_present(quote: str, text: str) -> bool:
    """Whether ``quote`` occurs in ``text``, ignoring whitespace runs and typographic quotes."""
    return normalise(quote) in normalise(text)


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.translate(_QUOTES)
    return re.sub(r"\s+", " ", text).strip()


_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})

_INLINE = frozenset(
    {
        "text",
        "codeVoice",
        "reference",
        "emphasis",
        "strong",
        "newTerm",
        "inlineHead",
        "link",
        "image",
        "subscript",
        "superscript",
        "strikethrough",
    }
)


def _docc_text(feed: Any) -> str:
    """The strings of a DocC feed in document order; block elements separated by newlines.

    A ``reference`` carries no text of its own: its title lives in the feed's ``references``
    table, and that title is what the page shows, so it is what a quote contains.
    """
    references = feed.get("references", {}) if isinstance(feed, dict) else {}
    pieces: list[str] = []
    _walk(feed, references, pieces)
    return "".join(pieces)


def _walk(node: Any, references: dict[str, Any], out: list[str]) -> None:
    if isinstance(node, dict):
        kind = node.get("type")
        if kind == "text":
            out.append(str(node.get("text", "")))
            return
        if kind == "codeVoice":
            out.append(str(node.get("code", "")))
            return
        if kind == "reference":
            reference = references.get(str(node.get("identifier")), {})
            out.append(str(reference.get("title", "")) if isinstance(reference, dict) else "")
            return
        if kind == "heading":
            out.append(str(node.get("text", "")))
        for value in node.values():
            _walk(value, references, out)
        if isinstance(kind, str) and kind not in _INLINE:
            out.append("\n")
    elif isinstance(node, list):
        for item in node:
            _walk(item, references, out)


class _Text(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.pieces: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skip += 1
        self.pieces.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style") and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip:
            self.pieces.append(data)


def _html_text(html: str) -> str:
    parser = _Text()
    parser.feed(html)
    return "".join(parser.pieces)
