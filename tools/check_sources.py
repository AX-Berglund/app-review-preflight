#!/usr/bin/env python3
"""Fetch every page the data files and rules cite, and say what no longer holds.

Run by ``.github/workflows/sources.yml`` once a month and on demand; not part of the test
suite, which stays offline. Prints a Markdown report (the workflow files it as an issue) and
exits 1 when a cited page is gone or a rule's quote is no longer on its page. A citation older
than the pack allows is listed as well, without failing: ``tests/test_sources.py`` warns about
those on every run.

Usage: ``uv run python tools/check_sources.py [--today YYYY-MM-DD]``
"""

from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date

from preflight.sources import (
    MAX_AGE,
    Citation,
    citations,
    feed_url,
    page_text,
    quote_present,
    stale,
)

USER_AGENT = "app-review-preflight-sources/1 (+https://github.com/AX-Berglund/app-review-preflight)"
TIMEOUT = 30


@dataclass(kw_only=True)
class Fetched:
    url: str
    status: int
    body: bytes = b""
    error: str = ""


def fetch(url: str) -> Fetched:
    request = urllib.request.Request(feed_url(url), headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310
            return Fetched(url=url, status=response.status, body=response.read())
    except urllib.error.HTTPError as exc:
        return Fetched(url=url, status=exc.code, error=str(exc))
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return Fetched(url=url, status=0, error=str(exc))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    args = parser.parse_args(argv)

    cited = citations()
    pages: dict[str, Fetched] = {}
    for citation in cited:
        if citation.url not in pages:
            pages[citation.url] = fetch(citation.url)

    gone = [page for page in pages.values() if page.status != 200]
    moved: list[Citation] = []
    for citation in cited:
        page = pages[citation.url]
        if (
            citation.quote
            and page.status == 200
            and not quote_present(citation.quote, page_text(citation.url, page.body))
        ):
            moved.append(citation)
    old = stale(cited, args.today)

    print(f"# Cited sources, checked {args.today}\n")
    print(f"{len(pages)} distinct pages cited by {len(cited)} citations.\n")
    if gone:
        print("## Pages that no longer answer\n")
        for page in gone:
            cites = sorted({c.origin for c in cited if c.url == page.url})
            status = f"HTTP {page.status}" if page.status else page.error
            print(f"- {page.url} ({status}), cited by {', '.join(cites)}")
        print()
    if moved:
        print("## Quotes no longer on their page\n")
        for citation in moved:
            print(f"- `{citation.origin}` quotes {citation.url}:\n  > {citation.quote}")
        print()
    if old:
        print(f"## Citations older than {MAX_AGE.days} days\n")
        for citation in old:
            print(f"- `{citation.origin}`: {citation.url}, last checked {citation.checked}")
        print()
    if not (gone or moved or old):
        print("Every cited page answers, every quote is on its page, nothing is stale.")
    return 1 if gone or moved else 0


if __name__ == "__main__":
    sys.exit(main())
