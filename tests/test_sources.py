"""The cited pages: the listing, the age check, and reading a fetched page for a quote.

Nothing here fetches. ``tools/check_sources.py`` does, once a month, in its own workflow.
"""

from __future__ import annotations

import json
import warnings
from datetime import date, timedelta

from preflight.rules import builtin_rules
from preflight.sources import (
    DATA_FILES,
    MAX_AGE,
    Citation,
    citations,
    feed_url,
    normalise,
    page_text,
    quote_present,
    stale,
)


def test_every_data_file_and_rule_is_in_the_listing() -> None:
    cited = citations()
    origins = {citation.origin for citation in cited}
    assert set(DATA_FILES) <= origins
    assert origins >= {f"rules/{rule.origin}" for rule in builtin_rules()}
    assert all(citation.url.startswith("https://") for citation in cited)
    quoted = [citation for citation in cited if citation.quote]
    assert len(quoted) == len(builtin_rules())  # one quoted source per rule, see_also unquoted
    assert len({citation.url for citation in cited}) < len(cited)  # pages are shared


def test_no_citation_is_older_than_the_pack_allows() -> None:
    """Warns rather than fails: a stale date is a reminder to compare, not a broken build."""
    old = stale(citations(), date.today())
    if old:
        listed = ", ".join(f"{c.origin} ({c.checked})" for c in old)
        warnings.warn(
            f"{len(old)} citation(s) last compared with their page more than {MAX_AGE.days} "
            f"days ago; re-read the page and update the date: {listed}",
            stacklevel=2,
        )


def test_stale_is_strictly_older_than_the_maximum() -> None:
    checked = date(2026, 1, 1)
    citation = Citation(url="https://x.example", checked=checked, origin="x.yaml")
    assert stale([citation], checked + MAX_AGE) == []
    assert stale([citation], checked + MAX_AGE + timedelta(days=1)) == [citation]
    assert stale([citation], checked, max_age=timedelta(0)) == []


def test_apple_documentation_pages_are_fetched_as_their_json_feed() -> None:
    assert feed_url(
        "https://developer.apple.com/documentation/bundleresources/privacy-manifest-files"
    ) == (
        "https://developer.apple.com/tutorials/data/documentation/bundleresources/"
        "privacy-manifest-files.json"
    )
    assert feed_url("https://developer.apple.com/documentation/uikit/x/") == (
        "https://developer.apple.com/tutorials/data/documentation/uikit/x.json"
    )
    for other in (
        "https://developer.apple.com/support/third-party-SDK-requirements/",
        "https://developer.apple.com/app-store/review/guidelines/",
        "https://developer.apple.com/news/?id=3d8a9yyh",
    ):
        assert feed_url(other) == other


def test_normalise_ignores_whitespace_runs_and_typographic_quotes() -> None:
    assert normalise("  your framework’s\n  bundle ") == "your framework's bundle"
    assert normalise("“quoted”") == '"quoted"'
    assert quote_present("framework's bundle", "root of your framework’s\nbundle.")
    assert not quote_present("frameworks bundle", "your framework's bundle")


def test_page_text_reads_a_docc_feed_including_reference_titles() -> None:
    feed = {
        "primaryContentSections": [
            {
                "kind": "content",
                "content": [
                    {"type": "heading", "text": "Discussion"},
                    {
                        "type": "paragraph",
                        "inlineContent": [
                            {"type": "text", "text": "Set "},
                            {"type": "codeVoice", "code": "NSPrivacyTracking"},
                            {"type": "text", "text": " to true. See "},
                            {"type": "reference", "identifier": "doc://x/ATT"},
                            {"type": "text", "text": "."},
                        ],
                    },
                ],
            }
        ],
        "references": {"doc://x/ATT": {"title": "AppTrackingTransparency", "kind": "symbol"}},
    }
    body = json.dumps(feed).encode()
    text = page_text("https://developer.apple.com/documentation/x/y", body)
    assert quote_present("Set NSPrivacyTracking to true. See AppTrackingTransparency.", text)
    assert "Discussion" in text


def test_page_text_strips_html_and_scripts() -> None:
    html = (
        b"<html><head><script>var x = 'hidden';</script></head><body><h1>Guidelines</h1>"
        b"<p>Multitasking apps <b>may</b> only use background services.</p></body></html>"
    )
    text = page_text("https://developer.apple.com/app-store/review/guidelines/", html)
    assert quote_present("Multitasking apps may only use background services.", text)
    assert "hidden" not in text
