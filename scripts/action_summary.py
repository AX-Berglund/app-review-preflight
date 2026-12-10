"""Write the GitHub Action's step summary and its outputs from one preflight run.

Reads the JSON report ``preflight check --format json`` wrote and, when the Action had a
previous build to compare with, the JSON diff; appends a short Markdown summary to the
file ``--summary`` names (``$GITHUB_STEP_SUMMARY``: the counts by severity, every verdict
in one line, the diff's changes by class) and the counts to the file ``--outputs`` names
(``$GITHUB_OUTPUT``). Without those two options both go to standard output. The script runs
inside the Action's own environment, so it reads preflight's vocabularies rather than
carrying copies of them.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from preflight.diff import KINDS
from preflight.render import HEADINGS
from preflight.rules import SEVERITIES

OUTPUTS = {"blocker": "blockers", "warning": "warnings", "question": "questions"}
"""The Action's output for each severity."""

_MARKDOWN = re.compile(r"([\\`*_|<>\[\]])")


def summary(report: dict[str, Any], diff: dict[str, Any] | None, sarif: str) -> str:
    """The step summary: what was checked, how it came out, and what changed."""
    app = report["app"]
    verdicts = report["verdicts"]
    counts = Counter(verdict["severity"] for verdict in verdicts)
    title = f"{app.get('name') or '?'} {app.get('version') or '?'} ({app.get('build') or '?'})"
    lines = [
        f"## preflight: {title}",
        "",
        f"{len(verdicts)} verdict(s) from {len(report['rules'])} rule(s) on "
        f"`{report['source']}`; SARIF written to `{sarif}`.",
        "",
        "| Severity | Count |",
        "|---|---|",
        *(f"| {severity} | {counts.get(severity, 0)} |" for severity in SEVERITIES),
    ]
    if verdicts:
        lines.append("")
        lines.extend(
            f"- **{verdict['severity']}** `{verdict['rule']}`: {_escape(verdict['message'])}"
            for verdict in verdicts
        )
    if diff is not None:
        changes = diff["changes"]
        by_kind = Counter(change["kind"] for change in changes)
        lines += ["", f"### Changes since the previous build ({len(changes)})", ""]
        if changes:
            lines += ["| Class | Changes |", "|---|---|"]
            lines.extend(
                f"| {HEADINGS[kind]} | {by_kind[kind]} |" for kind in KINDS if by_kind[kind]
            )
        else:
            lines.append("No changes.")
    return "\n".join(lines) + "\n"


def outputs(report: dict[str, Any]) -> dict[str, str]:
    """The Action's outputs, one count per severity, as ``name=value`` pairs want them."""
    counts = Counter(verdict["severity"] for verdict in report["verdicts"])
    return {OUTPUTS[severity]: str(counts.get(severity, 0)) for severity in SEVERITIES}


def _escape(text: str) -> str:
    """Text as Markdown shows it, so a symbol name's underscores do not become italics."""
    return _MARKDOWN.sub(r"\\\1", text)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--report", required=True, type=Path, help="the JSON report")
    parser.add_argument("--diff", type=Path, help="the JSON diff, when there was a previous build")
    parser.add_argument("--sarif", required=True, help="where the SARIF file was written")
    parser.add_argument(
        "--summary", type=Path, help="append the summary here ($GITHUB_STEP_SUMMARY)"
    )
    parser.add_argument("--outputs", type=Path, help="append the outputs here ($GITHUB_OUTPUT)")
    args = parser.parse_args(argv)

    report = json.loads(args.report.read_text(encoding="utf-8"))
    diff = None if args.diff is None else json.loads(args.diff.read_text(encoding="utf-8"))
    text = summary(report, diff, args.sarif)
    pairs = "".join(f"{name}={value}\n" for name, value in outputs(report).items())
    if args.summary is None:
        sys.stdout.write(text)
    else:
        with args.summary.open("a", encoding="utf-8") as handle:
            handle.write(text)
    if args.outputs is None:
        sys.stdout.write(pairs)
    else:
        with args.outputs.open("a", encoding="utf-8") as handle:
            handle.write(pairs)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
