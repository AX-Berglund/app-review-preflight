"""Run rules over an inventory: facts in, cited verdicts out.

Each rule names a subject (findings, privacy manifests, purpose strings, background modes,
or the app itself) and conditions on it. Every subject that meets the conditions becomes one
verdict carrying the rule's severity and citation, the facts that matched with their paths
into the inventory's JSON, and a message assembled from those facts. Nothing here reads the
rule's text as code: the matcher is the closed set of conditions in ``preflight.rules.model``
(decision 15 in ``docs/decisions.md``).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass

from preflight.model import AppInfo, Inventory
from preflight.rules.model import (
    SEVERITIES,
    AppIdentity,
    AppMatch,
    BackgroundModeMatch,
    Fact,
    FindingMatch,
    ManifestMatch,
    Match,
    PurposeStringMatch,
    Report,
    Rule,
    Verdict,
)


def check(inventory: Inventory, rules: Sequence[Rule]) -> Report:
    """Apply every rule whose platform matches the inventory's; worst verdicts first."""
    applicable = [rule for rule in rules if inventory.platform in rule.platforms]
    verdicts: list[Verdict] = []
    for rule in applicable:
        verdicts.extend(_apply(rule, inventory))
    verdicts.sort(key=lambda verdict: SEVERITIES.index(verdict.severity))  # stable within one
    app = inventory.app
    return Report(
        platform=inventory.platform,
        source=inventory.source,
        app=AppIdentity(
            identifier=app.identifier, name=app.name, version=app.version, build=app.build
        ),
        rules=applicable,
        verdicts=verdicts,
        schema_version=inventory.schema_version,
    )


@dataclass(kw_only=True)
class _Subject:
    facts: list[Fact]
    clause: str
    component: str | None = None


def _apply(rule: Rule, inventory: Inventory) -> list[Verdict]:
    guard = _app_guard(rule.match.app, inventory.app)
    if guard is None:
        return []
    guard_facts, guard_clauses = guard
    return [
        Verdict(
            rule=rule.id,
            severity=rule.severity,
            title=rule.title,
            message="; ".join(([subject.clause] if subject.clause else []) + guard_clauses),
            facts=subject.facts + guard_facts,
            requirement=rule.requirement,
            source=rule.source,
            component=subject.component,
        )
        for subject in _subjects(rule.match, inventory)
    ]


def _subjects(match: Match, inventory: Inventory) -> list[_Subject]:
    if match.finding is not None:
        return _findings(match.finding, inventory)
    if match.manifest is not None:
        return _manifests(match.manifest, inventory)
    if match.purpose_string is not None:
        return _purpose_strings(match.purpose_string, inventory.app)
    if match.background_mode is not None:
        return _background_modes(match.background_mode, inventory.app)
    return [_Subject(facts=[], clause="")]  # the app itself; the guard supplies the message


def _findings(match: FindingMatch, inventory: Inventory) -> list[_Subject]:
    kinds = {component.path: component.kind for component in inventory.components}
    names = {component.path: component.name for component in inventory.components}
    subjects: list[_Subject] = []
    for index, finding in enumerate(inventory.findings):
        if match.kind and finding.kind not in match.kind:
            continue
        if match.component_kind and kinds.get(finding.component) not in match.component_kind:
            continue
        if match.component_name and not match.component_name.search(
            names.get(finding.component, "")
        ):
            continue
        if match.category and finding.category not in match.category:
            continue
        if match.sdk and finding.sdk not in match.sdk:
            continue
        subjects.append(
            _Subject(
                facts=[Fact(path=f"findings[{index}]", value=asdict(finding))],
                clause=finding.message,
                component=finding.component,
            )
        )
    return subjects


def _manifests(match: ManifestMatch, inventory: Inventory) -> list[_Subject]:
    subjects: list[_Subject] = []
    for index, component in enumerate(inventory.components):
        manifest = component.privacy_manifest
        if manifest is None:
            continue
        if match.component_kind and component.kind not in match.component_kind:
            continue
        base = f"components[{index}].privacy_manifest"
        facts: list[Fact] = []
        clauses: list[str] = []
        if match.tracking is not None:
            if manifest.tracking is not match.tracking:
                continue
            facts.append(Fact(path=f"{base}.tracking", value=manifest.tracking))
            clauses.append(f"declares NSPrivacyTracking {_plist_bool(manifest.tracking)}")
        if match.has_tracking_domains is not None:
            if bool(manifest.tracking_domains) != match.has_tracking_domains:
                continue
            facts.append(
                Fact(path=f"{base}.tracking_domains", value=list(manifest.tracking_domains))
            )
            if manifest.tracking_domains:
                domains = ", ".join(manifest.tracking_domains)
                clauses.append(
                    f"lists {len(manifest.tracking_domains)} tracking domain(s): {domains}"
                )
            else:
                clauses.append("lists no tracking domains")
        if not facts:
            facts.append(Fact(path=base, value=asdict(manifest)))
            clauses.append("is a privacy manifest")
        subjects.append(
            _Subject(
                facts=facts,
                clause=f"{manifest.path} {' and '.join(clauses)}",
                component=component.path,
            )
        )
    return subjects


def _purpose_strings(match: PurposeStringMatch, app: AppInfo) -> list[_Subject]:
    subjects: list[_Subject] = []
    for key, text in app.purpose_strings.items():
        if match.key and key not in match.key:
            continue
        if match.text_matches and not any(pattern.search(text) for pattern in match.text_matches):
            continue
        clause = f"{key} is empty" if not text.strip() else f"{key} reads {text!r}"
        subjects.append(
            _Subject(facts=[Fact(path=f"app.purpose_strings.{key}", value=text)], clause=clause)
        )
    return subjects


def _background_modes(match: BackgroundModeMatch, app: AppInfo) -> list[_Subject]:
    return [
        _Subject(
            facts=[Fact(path=f"app.background_modes[{index}]", value=mode)],
            clause=f"UIBackgroundModes declares {mode}",
        )
        for index, mode in enumerate(app.background_modes)
        if not match.name or mode in match.name
    ]


def _app_guard(match: AppMatch | None, app: AppInfo) -> tuple[list[Fact], list[str]] | None:
    """The facts and clauses of the app conditions, or None when one of them fails."""
    facts: list[Fact] = []
    clauses: list[str] = []
    if match is None:
        return facts, clauses
    for key in match.purpose_string_present:
        if key not in app.purpose_strings:
            return None
        facts.append(Fact(path=f"app.purpose_strings.{key}", value=app.purpose_strings[key]))
        clauses.append(f"Info.plist sets {key}")
    for key in match.purpose_string_absent:
        if key in app.purpose_strings:
            return None
        facts.append(Fact(path=f"app.purpose_strings.{key}", value=None))
        clauses.append(f"Info.plist has no {key}")
    if match.uses_non_exempt_encryption is not None:
        wanted = match.uses_non_exempt_encryption
        declared = app.uses_non_exempt_encryption
        if declared is not (None if wanted == "undeclared" else wanted):
            return None
        facts.append(Fact(path="app.uses_non_exempt_encryption", value=declared))
        clauses.append(
            "ITSAppUsesNonExemptEncryption is not set in Info.plist"
            if declared is None
            else f"ITSAppUsesNonExemptEncryption is {_plist_bool(declared)}"
        )
    if match.has_background_modes is not None:
        if bool(app.background_modes) != match.has_background_modes:
            return None
        facts.append(Fact(path="app.background_modes", value=list(app.background_modes)))
        clauses.append(
            f"UIBackgroundModes declares {', '.join(app.background_modes)}"
            if app.background_modes
            else "Info.plist has no UIBackgroundModes"
        )
    return facts, clauses


def _plist_bool(value: bool | None) -> str:
    return "undeclared" if value is None else ("true" if value else "false")
