"""The rule pack's data model: rules in, verdicts out.

A rule is a store requirement with a checkable artefact, the page it is written on, and a
declarative description of the inventory facts it applies to. A verdict is one application
of a rule: the rule's severity and citation, the facts that matched with their paths into
the inventory, and a one-line message assembled from those facts. The rule pack is the one
layer of preflight that says what a fact means; the inventory and the diff state facts.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any, Literal, get_args

from preflight.model import SCHEMA_VERSION, ComponentKind, FindingKind, Platform

Severity = Literal["blocker", "warning", "question"]
"""``blocker``: the store has documented that it rejects or does not accept the artefact as
it is. ``warning``: the artefact is inconsistent with the store's text, with no documented
automated rejection. ``question``: something a reviewer must answer; never a verdict."""

SEVERITIES: tuple[Severity, ...] = get_args(Severity)
"""Worst first."""

Encryption = Literal[True, False, "undeclared"]


@dataclass(frozen=True, kw_only=True)
class Source:
    """Where a requirement is written down, and when the rule was last compared with it."""

    url: str
    last_checked: str
    quote: str | None = None
    section: str | None = None


@dataclass(frozen=True, kw_only=True)
class FindingMatch:
    """Conditions on a finding; an empty tuple or None means no condition."""

    kind: tuple[FindingKind, ...] = ()
    component_kind: tuple[ComponentKind, ...] = ()
    component_name: re.Pattern[str] | None = None
    category: tuple[str, ...] = ()
    sdk: tuple[str, ...] = ()


@dataclass(frozen=True, kw_only=True)
class ManifestMatch:
    """Conditions on a privacy manifest, of any bundle in the artefact."""

    tracking: bool | None = None
    has_tracking_domains: bool | None = None
    component_kind: tuple[ComponentKind, ...] = ()


@dataclass(frozen=True, kw_only=True)
class PurposeStringMatch:
    """Conditions on a purpose string of the app's Info.plist."""

    key: tuple[str, ...] = ()
    text_matches: tuple[re.Pattern[str], ...] = ()


@dataclass(frozen=True, kw_only=True)
class BackgroundModeMatch:
    """Conditions on a mode listed in the app's UIBackgroundModes."""

    name: tuple[str, ...] = ()


@dataclass(frozen=True, kw_only=True)
class AppMatch:
    """Conditions on the app's own Info.plist facts; all must hold."""

    purpose_string_present: tuple[str, ...] = ()
    purpose_string_absent: tuple[str, ...] = ()
    uses_non_exempt_encryption: Encryption | None = None
    has_background_modes: bool | None = None


@dataclass(frozen=True, kw_only=True)
class Match:
    """What a rule applies to.

    Exactly one of ``finding``, ``manifest``, ``purpose_string`` and ``background_mode`` is
    the subject: every subject that meets all of its conditions is one verdict. ``app`` is a
    guard, conditions on the app that must hold for the rule to apply at all; with no
    subject, the app itself is the subject and the rule yields one verdict.
    """

    finding: FindingMatch | None = None
    manifest: ManifestMatch | None = None
    purpose_string: PurposeStringMatch | None = None
    background_mode: BackgroundModeMatch | None = None
    app: AppMatch | None = None


@dataclass(frozen=True, kw_only=True)
class Rule:
    """One rule, as loaded from its file."""

    id: str
    title: str
    platforms: tuple[Platform, ...]
    severity: Severity
    requirement: str
    source: Source
    rationale: str
    match: Match
    see_also: tuple[str, ...] = ()
    origin: str
    """The file the rule was read from: its name for a shipped rule, the path for a user's."""

    def to_dict(self) -> dict[str, Any]:
        """The rule as a report describes it: everything but the matcher."""
        return {
            "id": self.id,
            "title": self.title,
            "platform": list(self.platforms),
            "severity": self.severity,
            "requirement": self.requirement,
            "source": asdict(self.source),
            "see_also": list(self.see_also),
            "rationale": self.rationale,
            "origin": self.origin,
        }


@dataclass(kw_only=True)
class Fact:
    """One inventory value a rule matched, at its path in the inventory's JSON form.

    ``path`` is written the way the JSON reads: ``findings[2]``,
    ``components[3].privacy_manifest.tracking``,
    ``app.purpose_strings.NSCameraUsageDescription``. ``value`` is what sits there, or None
    when the rule matched its absence.
    """

    path: str
    value: Any = None


@dataclass(kw_only=True)
class Verdict:
    """One application of a rule to one subject."""

    rule: str
    severity: Severity
    title: str
    message: str
    facts: list[Fact]
    requirement: str
    source: Source
    component: str | None = None


@dataclass(kw_only=True)
class AppIdentity:
    """What the checked build calls itself."""

    identifier: str | None = None
    name: str | None = None
    version: str | None = None
    build: str | None = None


@dataclass(kw_only=True)
class Report:
    """Every verdict the rules produced on one inventory, worst severity first."""

    platform: Platform
    source: str
    app: AppIdentity
    rules: list[Rule] = field(default_factory=list)
    """The rules that ran: those loaded whose platform matched the inventory's."""
    verdicts: list[Verdict] = field(default_factory=list)
    # The inventory schema the facts were read at; fact paths follow it.
    schema_version: int = SCHEMA_VERSION

    def count(self, severity: Severity) -> int:
        return sum(1 for verdict in self.verdicts if verdict.severity == severity)

    def worst(self) -> Severity | None:
        """The most severe verdict's severity, or None when there is none."""
        return self.verdicts[0].severity if self.verdicts else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "platform": self.platform,
            "source": self.source,
            "app": asdict(self.app),
            "rules": [rule.to_dict() for rule in self.rules],
            "verdicts": [asdict(verdict) for verdict in self.verdicts],
            "schema_version": self.schema_version,
        }
