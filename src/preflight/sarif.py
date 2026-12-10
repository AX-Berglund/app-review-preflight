"""A rule report as SARIF 2.1.0, so verdicts land in a code-scanning tab.

One document, one run, one tool: ``preflight`` with its version and home page. Every rule
that ran becomes a ``reportingDescriptor`` carrying the rule's title, requirement,
rationale and citation, so a code-scanning alert shows the Apple page without a second
lookup; every verdict becomes a ``result`` with the rule's id and index, a level, the
engine's message and one location, the path inside the artefact the verdict is about.
There are no source lines in a built archive, so a location has no ``region``.

This is the only place in preflight that knows the format: ``render.py`` renders text and
``Report.to_dict`` is preflight's own JSON. The level mapping is decision 22 and the location
strategy decision 23 in ``docs/decisions.md``.
"""

from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import quote

from preflight import __version__
from preflight.model import Inventory
from preflight.rules.model import Report, Rule, Severity, Verdict

SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
VERSION = "2.1.0"
TOOL_NAME = "preflight"
INFORMATION_URI = "https://github.com/AX-Berglund/app-review-preflight"

LEVELS: dict[Severity, str] = {"blocker": "error", "warning": "warning", "question": "note"}
"""Decision 22: a blocker is what a code-scanning tab calls an error (the store has written
that it refuses the upload), a warning stays a warning, and a question is a note, the level
that never fails a check and asks to be read rather than fixed."""

FINGERPRINT = "preflight/v1"
"""The ``partialFingerprints`` key: a hash of the rule, the location and the message, so the
same verdict on the next build matches the same alert however the inventory's lists are
ordered. The version suffix changes when the inputs to the hash do."""

# The characters RFC 3986 lets stand unescaped in a path segment, plus the separator.
_URI_SAFE = "/:@!$&'()*+,;="


def to_sarif(report: Report, inventory: Inventory) -> dict[str, Any]:
    """The SARIF document for ``report``, located in ``inventory``'s artefact."""
    index = {rule.id: position for position, rule in enumerate(report.rules)}
    return {
        "$schema": SCHEMA,
        "version": VERSION,
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": TOOL_NAME,
                        "version": __version__,
                        "informationUri": INFORMATION_URI,
                        "rules": [_descriptor(rule) for rule in report.rules],
                    }
                },
                "results": [
                    _result(verdict, index[verdict.rule], inventory) for verdict in report.verdicts
                ],
                "properties": {
                    "platform": report.platform,
                    "source": report.source,
                    "app": {
                        "identifier": report.app.identifier,
                        "name": report.app.name,
                        "version": report.app.version,
                        "build": report.app.build,
                    },
                    "schema_version": report.schema_version,
                },
            }
        ],
    }


def _descriptor(rule: Rule) -> dict[str, Any]:
    """One rule as a ``reportingDescriptor``: what it asks, why, and where that is written."""
    source = rule.source
    where = source.url if source.section is None else f"{source.url}, section {source.section}"
    checked = f"compared with the page on {source.last_checked}"
    text = [rule.requirement, rule.rationale, f"Source: {where} ({checked})."]
    markdown = [
        rule.requirement,
        rule.rationale,
        f"**Source.** <{source.url}>"
        + ("" if source.section is None else f", section {source.section}")
        + f" ({checked}).",
    ]
    if source.quote is not None:
        text.append(f'"{source.quote}"')
        markdown.append(f"> {source.quote}")
    return {
        "id": rule.id,
        "shortDescription": {"text": rule.title},
        "fullDescription": {"text": rule.requirement},
        "help": {"text": "\n\n".join(text), "markdown": "\n\n".join(markdown)},
        "helpUri": source.url,
        "defaultConfiguration": {"level": LEVELS[rule.severity]},
        "properties": {"severity": rule.severity},
    }


def _result(verdict: Verdict, rule_index: int, inventory: Inventory) -> dict[str, Any]:
    path = _location(verdict, inventory)
    digest = hashlib.sha256(f"{verdict.rule}\0{path}\0{verdict.message}".encode()).hexdigest()
    return {
        "ruleId": verdict.rule,
        "ruleIndex": rule_index,
        "level": LEVELS[verdict.severity],
        "message": {"text": verdict.message},
        "locations": [
            {"physicalLocation": {"artifactLocation": {"uri": quote(path, safe=_URI_SAFE)}}}
        ],
        "partialFingerprints": {FINGERPRINT: digest},
        "properties": {
            "severity": verdict.severity,
            "facts": [fact.path for fact in verdict.facts],
        },
    }


def _location(verdict: Verdict, inventory: Inventory) -> str:
    """The path inside the artefact the verdict is about (decision 23).

    A verdict's first fact is its subject; guard facts follow it. A finding that reports an
    API category is located at the binary that uses it; a finding about a bundle (a listed
    SDK shipped without a manifest) at that bundle. A privacy manifest fact is located at the
    manifest. A purpose string, a background mode and the app's own declarations are located
    at the app's Info.plist, where they are written.
    """
    subject = verdict.facts[0] if verdict.facts else None
    if (
        subject is not None
        and subject.path.startswith("findings[")
        and isinstance(subject.value, dict)
    ):
        finding: dict[str, Any] = subject.value
        binary = finding.get("binary") if finding.get("category") else None
        return str(binary or finding.get("component") or verdict.component)
    if (
        subject is not None
        and subject.path.startswith("components[")
        and verdict.component is not None
    ):
        for component in inventory.components:
            if component.path == verdict.component and component.privacy_manifest is not None:
                return component.privacy_manifest.path
        return verdict.component
    return _info_plist(inventory)


def _info_plist(inventory: Inventory) -> str:
    for component in inventory.components:
        if component.kind == "app":
            return f"{component.path}/Info.plist"
    return "Info.plist"  # an inventory without its app bundle: the plist is still the subject
