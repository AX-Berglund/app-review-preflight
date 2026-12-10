"""The intake pack: one Markdown document a reviewer reads instead of the build.

The pack is assembled from the three fact bases preflight already produces, the inventory,
the rule report and, when a previous build is given, the release diff, and puts them in the
order a legal or privacy reviewer reads rather than the order the tool computes them: what
needs a decision first, then what changed, then what the build declares, then everything
else as an appendix. It is a rendering, not a fourth fact base: it has no model, no JSON and
no schema version of its own (decision 21 in ``docs/decisions.md``).

Two rules hold for every sentence here. Nothing says more than the inventory supports: a
value the scan could not read is written as unknown, and what the scan cannot see at all is
listed at the end of the document. And every statement keeps its provenance: the path in
the build, the Info.plist or manifest key, and for a verdict the path into the inventory
JSON that ``preflight scan --format json`` writes.

Apple's own key names are translated into the words a reviewer uses
(``NSPrivacyCollectedDataTypeEmailAddress`` is "email address") by the small vocabularies
below; the key itself stays in the text so the translation can be checked. A key the
vocabulary does not know is shown as it is.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date
from typing import Any

from preflight import __version__
from preflight.diff import KINDS, Change, ChangeKind, Diff
from preflight.ios.required_reason import table as api_table
from preflight.model import Inventory, Platform
from preflight.rules.model import SEVERITIES, Fact, Report, Severity, Verdict

# --- the document -----------------------------------------------------------------------------

DECISIONS = "What needs a decision"
CHANGES = "What changed since the previous build"
DECLARES = "What the build declares"
APPENDIX = "Appendix: everything in the build"

SECTION_TITLES = (DECISIONS, CHANGES, DECLARES, APPENDIX)
"""The level-two headings, in order; the changes section appears only with a previous build."""


def render_intake(
    inventory: Inventory,
    report: Report,
    diff: Diff | None = None,
    *,
    today: date | None = None,
    tool_version: str = __version__,
) -> str:
    """The intake pack for ``inventory``, with the verdicts in ``report`` and, when given, the
    ``diff`` from the previous build to this one. ``today`` is the generation date; it is a
    parameter so that the document can be reproduced."""
    generated = today or date.today()
    sections: list[list[str]] = [_decisions(report, inventory)]
    if diff is not None:
        sections.append(_changes(diff))
    sections.append(_declares(inventory))
    sections.append(_appendix(inventory))

    lines = _header(inventory, diff, generated, tool_version)
    for number, section in enumerate(sections, start=1):
        lines.append("")
        lines.append(f"## {number}. {section[0]}")
        lines.extend(section[1:])
    return "\n".join(lines).rstrip("\n") + "\n"


def _header(
    inventory: Inventory, diff: Diff | None, generated: date, tool_version: str
) -> list[str]:
    app = inventory.app
    release = _release(app.version, app.build)
    lines = [
        f"# Intake pack: {app.name or app.identifier or 'unnamed app'} {release}".rstrip(),
        "",
        f"- **App:** {app.name or 'name not declared'} "
        f"(`{app.identifier or 'identifier not declared'}`)",
        f"- **Version:** {release}",
        f"- **Platform:** {_platform(inventory.platform)}, "
        f"minimum OS {app.minimum_os or 'not declared'}",
        f"- **Built with:** {_built_with(inventory.platform, app.sdk, app.toolchain)}",
        f"- **Build:** `{inventory.source}`",
    ]
    if diff is not None:
        lines.append(
            f"- **Previous build:** `{diff.old.source}`, "
            f"{_release(diff.old.version, diff.old.build)}"
        )
    lines.append(f"- **Generated:** {generated.isoformat()} by preflight {tool_version}")
    lines.append("")
    lines.append(
        "Everything below was read from the build itself: its property lists, its privacy "
        "manifests and the symbol tables of its executables. Nothing comes from source code, "
        "a running app, the App Store Connect forms or a questionnaire. Section 1 lists what "
        "needs a decision before this build is submitted, worst first, each item with the "
        "Apple page the requirement stands on. The remaining sections are the changes since "
        "the previous build (when one was given), the declarations as the build makes them, and "
        "the full inventory. What the scan cannot see is listed at the end."
    )
    return lines


def _release(version: str | None, build: str | None) -> str:
    if version is None and build is None:
        return "version not declared"
    return f"{version or 'version not declared'} (build {build or 'not declared'})"


def _platform(platform: Platform) -> str:
    return {"ios": "iOS", "android": "Android"}[platform]


def _built_with(platform: Platform, sdk: str | None, toolchain: str | None) -> str:
    tool = "Xcode" if platform == "ios" else "toolchain"
    return f"SDK {sdk or 'not declared'}, {tool} {toolchain or 'not declared'}"


# --- 1. what needs a decision -----------------------------------------------------------------

_SEVERITY_HEADINGS: dict[Severity, str] = {
    "blocker": "Blockers",
    "warning": "Warnings",
    "question": "Questions for the reviewer",
}

_SEVERITY_PREFIX: dict[Severity, str] = {"blocker": "B", "warning": "W", "question": "Q"}


def _decisions(report: Report, inventory: Inventory) -> list[str]:
    lines = [
        DECISIONS,
        "",
        "A **blocker** is a gap for which Apple has written that it refuses the upload. A "
        "**warning** is a declaration in the build that contradicts a sentence of Apple's, with "
        "no documented refusal. A **question** is something only a person who knows the app can "
        "answer; the tool takes no position on it. Each item names the rule it comes from, the "
        "facts in the build it rests on, and the page the requirement is written on.",
    ]
    if not report.verdicts:
        lines.append("")
        lines.append(
            f"None of the {len(report.rules)} rules that ran matched this build. That is what "
            "the rules can see, not a clean bill: the limits are listed at the end of the "
            "document."
        )
        return lines
    counts = ", ".join(
        _n(report.count(severity), severity) for severity in SEVERITIES if report.count(severity)
    )
    lines.append("")
    lines.append(
        f"{_n(len(report.verdicts), 'item')} from {_n(len(report.rules), 'rule')}: {counts}."
    )
    for severity in SEVERITIES:
        verdicts = [v for v in report.verdicts if v.severity == severity]
        if not verdicts:
            continue
        lines.append("")
        lines.append(f"### {_SEVERITY_HEADINGS[severity]} ({len(verdicts)})")
        for index, verdict in enumerate(verdicts, start=1):
            lines.append("")
            lines.extend(_verdict(f"{_SEVERITY_PREFIX[severity]}{index}", verdict, inventory))
    return lines


def _verdict(label: str, verdict: Verdict, inventory: Inventory) -> list[str]:
    lines = [f"#### {label}. {verdict.title}", "", verdict.message.rstrip(".") + "."]
    if verdict.component:
        lines.append("")
        lines.append(f"- **Where:** `{verdict.component}`")
    else:
        lines.append("")
        lines.append("- **Where:** the app's Info.plist")
    for fact in verdict.facts:
        lines.extend(f"- {line}" for line in _fact_lines(fact, inventory))
    lines.append(f"- **In the inventory:** {', '.join(f'`{fact.path}`' for fact in verdict.facts)}")
    lines.append("")
    lines.append(f"**Requirement.** {verdict.requirement}")
    lines.append("")
    lines.append(f"**Source.** {_citation(verdict)}")
    if verdict.source.quote:
        lines.append("")
        lines.append(f"> {verdict.source.quote}")
    lines.append("")
    lines.append(f"Rule `{verdict.rule}`.")
    return lines


def _citation(verdict: Verdict) -> str:
    source = verdict.source
    where = f", section {source.section}" if source.section else ""
    return f"<{source.url}>{where} (compared with the page on {source.last_checked})."


def _fact_lines(fact: Fact, inventory: Inventory) -> list[str]:
    """The facts a verdict rests on, one line each, in the reviewer's words."""
    value = fact.value
    if isinstance(value, dict) and "kind" in value and "component" in value:
        return _finding_lines(value)
    if fact.path.endswith(".tracking") and isinstance(value, bool):
        return [f"**Declares:** `NSPrivacyTracking` {_plist_bool(value)}"]
    if fact.path.endswith(".tracking_domains") and isinstance(value, list):
        domains = ", ".join(f"`{d}`" for d in value) or "none"
        return [f"**Tracking domains listed:** {domains}"]
    if fact.path.endswith(".privacy_manifest") and isinstance(value, dict):
        return [f"**Privacy manifest:** `{value.get('path', '?')}`"]
    if fact.path.startswith("app.purpose_strings."):
        key = fact.path.removeprefix("app.purpose_strings.")
        if value is None:
            return [f"**Not in Info.plist:** `{key}` ({_purpose_key(key)})"]
        text = "empty" if not str(value).strip() else f"“{value}”"
        return [f"**Purpose string** `{key}` ({_purpose_key(key)}): {text}"]
    if fact.path == "app.uses_non_exempt_encryption":
        declared = value if isinstance(value, bool) else None
        return [f"**Declares:** `ITSAppUsesNonExemptEncryption` {_plist_bool(declared)}"]
    if fact.path.startswith("app.background_modes"):
        modes = value if isinstance(value, list) else [value]
        return [f"**Background mode:** {_background_mode(str(mode))}" for mode in modes]
    return [f"**{fact.path}:** {value!r}"]  # pragma: no cover - the engine writes no other path


def _finding_lines(finding: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    if finding.get("binary"):
        lines.append(f"**Executable:** `{finding['binary']}`")
    if finding.get("category"):
        lines.append(f"**API category:** {_api_category(str(finding['category']))}")
    evidence = _evidence(finding.get("symbols", []), finding.get("selectors", []))
    if evidence:
        lines.append(f"**Seen in the executable:** {evidence}")
    if finding.get("sdk"):
        lines.append(f"**On Apple's SDK list as:** {finding['sdk']}")
    if finding.get("manifest"):
        lines.append(f"**Manifest that should declare it:** `{finding['manifest']}`")
    elif finding.get("category"):
        lines.append(f"**Manifest that should declare it:** none in `{finding['component']}`")
    else:
        lines.append(f"**Privacy manifest:** none at the root of `{finding['component']}`")
    if finding.get("declared_in"):
        nested = ", ".join(f"`{m}`" for m in finding["declared_in"])
        lines.append(f"**Declared one level down, in:** {nested}")
    if finding.get("source"):
        lines.append(f"**Apple's list:** <{finding['source']}>")
    return lines


# --- 2. what changed --------------------------------------------------------------------------

_CHANGE_HEADINGS: dict[ChangeKind, str] = {
    "identity": "App identity",
    "build-environment": "Build environment",
    "purpose-strings": "What the user is told when asked for access",
    "permissions": "Permissions",
    "background-modes": "Background activity",
    "url-schemes": "URL schemes the app registers",
    "queried-schemes": "Other apps this app checks for",
    "ad-networks": "Advertising networks",
    "encryption": "Encryption export declaration",
    "components": "Frameworks, extensions and bundles",
    "privacy-manifests": "Privacy manifests",
    "tracking": "Tracking",
    "collected-data": "Collected data",
    "accessed-apis": "Required-reason API declarations",
    "findings": "Gaps between declarations and the executables",
}

_LABEL_KINDS: frozenset[ChangeKind] = frozenset({"tracking", "collected-data"})
"""The change kinds after which the App Privacy labels in App Store Connect need updating."""


def _changes(diff: Diff) -> list[str]:
    lines = [
        CHANGES,
        "",
        f"Compared with `{diff.old.source}`, {_release(diff.old.version, diff.old.build)}. "
        "Every difference between the two builds in the classes the diff reads is listed; a "
        "class with no difference is left out. The diff states what differs, not whether it "
        "matters.",
    ]
    if not diff.changes:
        lines.append("")
        lines.append("No differences between the two builds.")
        return lines
    lines.append("")
    lines.append(f"{_n(len(diff.changes), 'change')}.")
    if any(change.kind in _LABEL_KINDS for change in diff.changes):
        lines.append("")
        lines.append(
            "**The App Privacy labels in App Store Connect need updating.** This build changes "
            "what the privacy manifests declare about collected data or tracking (the Tracking "
            "and Collected data items below), and the labels are entered by hand from those "
            "declarations."
        )
    for kind in KINDS:
        changes = [c for c in diff.changes if c.kind == kind]
        if not changes:
            continue
        lines.append("")
        lines.append(f"### {_CHANGE_HEADINGS[kind]}")
        lines.append("")
        lines.extend(f"- {_change_sentence(change)}" for change in changes)
    return lines


_IDENTITY_FIELDS = {
    "identifier": "bundle identifier",
    "name": "display name",
    "version": "version",
    "build": "build number",
}
_ENVIRONMENT_FIELDS = {"minimum_os": "minimum OS", "sdk": "SDK", "toolchain": "toolchain"}


def _change_sentence(change: Change) -> str:
    bundle = f"`{change.component}`" if change.component else "the app"
    match change.kind:
        case "identity":
            field = _IDENTITY_FIELDS.get(change.key, change.key)
            return f"The {field} changed from {_quoted(change.before)} to {_quoted(change.after)}."
        case "build-environment":
            field = _ENVIRONMENT_FIELDS.get(change.key, change.key)
            return f"The {field} changed from {_quoted(change.before)} to {_quoted(change.after)}."
        case "purpose-strings":
            what = _purpose_key(change.key)
            if change.op == "added":
                return (
                    f"The app now asks for {what}, telling the user: “{change.after}” "
                    f"(`{change.key}`)."
                )
            if change.op == "removed":
                return (
                    f"The app no longer carries a purpose string for {what}; it read "
                    f"“{change.before}” (`{change.key}`)."
                )
            return (
                f"The text shown when asking for {what} changed from “{change.before}” to "
                f"“{change.after}” (`{change.key}`)."
            )
        case "permissions":
            verb = "now requests" if change.op == "added" else "no longer requests"
            return f"The app {verb} the permission `{change.key}`."
        case "background-modes":
            what = _background_mode(change.key)
            if change.op == "added":
                return f"The app may now {what} (`UIBackgroundModes` gained `{change.key}`)."
            return (
                f"The app no longer declares that it may {what} "
                f"(`UIBackgroundModes` lost `{change.key}`)."
            )
        case "url-schemes":
            verb = "now registers" if change.op == "added" else "no longer registers"
            return f"The app {verb} the URL scheme `{change.key}://`."
        case "queried-schemes":
            verb = "may now check" if change.op == "added" else "no longer checks"
            return (
                f"The app {verb} whether an app handling `{change.key}://` is installed "
                "(`LSApplicationQueriesSchemes`)."
            )
        case "ad-networks":
            return (
                f"The number of advertising networks declared (`SKAdNetworkItems`) changed from "
                f"{_plain(change.before)} to {_plain(change.after)}."
            )
        case "encryption":
            return (
                f"The app now {_encryption(_as_bool(change.after))} "
                f"(`ITSAppUsesNonExemptEncryption` {_plist_bool(_as_bool(change.after))}, "
                f"was {_plist_bool(_as_bool(change.before))})."
            )
        case "components":
            return _component_sentence(change)
        case "privacy-manifests":
            if change.op == "added":
                return f"{bundle} now ships a privacy manifest (`{change.key}`)."
            return f"{bundle} no longer ships a privacy manifest (it had `{change.key}`)."
        case "tracking":
            if change.key == "tracking":
                return _tracking_flag_sentence(bundle, change)
            verb = "now lists" if change.op == "added" else "no longer lists"
            return f"{bundle} {verb} `{change.key}` as a tracking domain."
        case "collected-data":
            return _collected_data_sentence(change, bundle)
        case "accessed-apis":
            return _accessed_api_sentence(change, bundle)
        case "findings":
            finding = change.after if change.op == "added" else change.before
            message = finding.get("message", "") if isinstance(finding, dict) else ""
            verb = "Appeared" if change.op == "added" else "Resolved"
            return f"**{verb}:** {message.rstrip('.')}."
    return f"{change.op} {change.key}"  # pragma: no cover - every kind is matched above


def _tracking_flag_sentence(bundle: str, change: Change) -> str:
    now, was = _as_bool(change.after), _as_bool(change.before)
    if now is None:
        return f"{bundle} no longer declares `NSPrivacyTracking` (was {_plist_bool(was)})."
    since = "not declared before" if was is None else f"was {_plist_bool(was)}"
    return f"{bundle} now declares `NSPrivacyTracking` {_plist_bool(now)} ({since})."


def _component_sentence(change: Change) -> str:
    before = change.before if isinstance(change.before, dict) else {}
    after = change.after if isinstance(change.after, dict) else {}
    if change.op == "changed":
        parts = []
        parts = [
            f"{field} from {_quoted(before.get(field))} to {_quoted(after.get(field))}"
            for field in ("identifier", "version")
            if before.get(field) != after.get(field)
        ]
        return f"`{change.key}` changed {' and '.join(parts)}."
    summary = after if change.op == "added" else before
    kind = _component_kind(str(summary.get("kind", "component")))
    identity = _identity(summary.get("identifier"), summary.get("version"))
    if change.op == "added":
        return f"Added: {kind} `{change.key}` {identity}."
    return f"Removed: {kind} `{change.key}` {identity}."


def _collected_data_sentence(change: Change, bundle: str) -> str:
    before = change.before if isinstance(change.before, dict) else {}
    after = change.after if isinstance(change.after, dict) else {}
    what = _data_type(change.key)
    if change.op == "changed":
        parts = []
        for flag, label in (("linked", "linked to the user"), ("tracking", "used for tracking")):
            was, now = _as_bool(before.get(flag)), _as_bool(after.get(flag))
            if was != now:
                parts.append(f"{label}: {_yes_no(was)}, now {_yes_no(now)}")
        if before.get("purposes") != after.get("purposes"):
            was_for, now_for = _purposes(before.get("purposes")), _purposes(after.get("purposes"))
            parts.append(f"purposes: {was_for}, now {now_for}")
        return f"The declaration of {bundle} for {what} changed: {'; '.join(parts)}."
    item = after if change.op == "added" else before
    description = (
        f"{what}, {_linked(_as_bool(item.get('linked')))}, "
        f"{_tracking_use(_as_bool(item.get('tracking')))}, for {_purposes(item.get('purposes'))}"
    )
    if change.op == "added":
        return f"{bundle} now declares that it collects {description}."
    return f"{bundle} no longer declares that it collects {description}."


def _accessed_api_sentence(change: Change, bundle: str) -> str:
    what = _api_category(change.key)
    if change.op == "changed":
        return (
            f"{bundle}'s reasons for using {what} changed from {_codes(change.before)} to "
            f"{_codes(change.after)}."
        )
    codes = change.after if change.op == "added" else change.before
    if change.op == "added":
        return f"{bundle} now declares that it uses {what}, with reason {_codes(codes)}."
    return f"{bundle} no longer declares that it uses {what} (reason was {_codes(codes)})."


# --- 3. what the build declares ---------------------------------------------------------------


def _declares(inventory: Inventory) -> list[str]:
    app = inventory.app
    lines = [DECLARES]

    lines += ["", "### What the user is told when asked for access", ""]
    if app.purpose_strings:
        lines.append(
            "The purpose strings in the app's Info.plist, shown by the system when the app first "
            "asks for each resource."
        )
        lines.append("")
        lines.extend(
            _table(
                ("Access to", "What the user reads", "Info.plist key"),
                [
                    (_purpose_key(key), text if text.strip() else "(empty)", f"`{key}`")
                    for key, text in app.purpose_strings.items()
                ],
            )
        )
    else:
        lines.append("The app's Info.plist carries no purpose strings.")

    if app.permissions:
        lines += ["", "### Permissions", ""]
        lines.extend(f"- `{permission}`" for permission in app.permissions)

    manifests = [(c, c.privacy_manifest) for c in inventory.components if c.privacy_manifest]
    without = [c for c in inventory.components if c.privacy_manifest is None]

    lines += ["", "### Tracking", ""]
    if manifests:
        lines.append(
            "What each privacy manifest in the build declares under `NSPrivacyTracking` and "
            "`NSPrivacyTrackingDomains`. Tracking in Apple's sense is linking data collected in "
            "the app with data from other companies' apps, websites or offline properties for "
            "targeted advertising or advertising measurement, or sharing it with a data broker."
        )
        lines.append("")
        lines.extend(
            _table(
                ("Privacy manifest", "Declares tracking", "Tracking domains"),
                [
                    (
                        f"`{manifest.path}`",
                        _tri(manifest.tracking, unset="key not set"),
                        ", ".join(f"`{d}`" for d in manifest.tracking_domains) or "none",
                    )
                    for _, manifest in manifests
                ],
            )
        )
    else:
        lines.append("No bundle in the build ships a privacy manifest.")
    if without:
        lines.append("")
        lines.append(
            f"{len(without)} of {len(inventory.components)} bundles ship no privacy manifest and "
            "so declare nothing here; they are marked in the appendix."
        )

    lines += ["", "### Collected data", ""]
    data_rows = [
        (
            _data_type(item.type),
            f"`{component.path}`",
            _yes_no(item.linked),
            _yes_no(item.tracking),
            _purposes(item.purposes),
        )
        for component, manifest in manifests
        for item in manifest.collected_data_types
    ]
    if data_rows:
        lines.append(
            "The data types the privacy manifests declare under `NSPrivacyCollectedDataTypes`."
        )
        lines.append("")
        lines.extend(
            _table(
                ("Data type", "Declared by", "Linked to the user", "Used for tracking", "Purposes"),
                data_rows,
            )
        )
    else:
        lines.append("No privacy manifest in the build declares a collected data type.")

    lines += ["", "### Required-reason API declarations", ""]
    api_rows = [
        (_api_category(api.type), f"`{component.path}`", _codes(api.reasons))
        for component, manifest in manifests
        for api in manifest.accessed_api_types
    ]
    if api_rows:
        lines.append(
            "The API categories the privacy manifests declare under `NSPrivacyAccessedAPITypes`, "
            "with the reason codes claimed. Whether a reason code is the right one for the use is "
            "a judgment the tool does not make."
        )
        lines.append("")
        lines.extend(_table(("API category", "Declared by", "Reason codes"), api_rows))
    else:
        lines.append("No privacy manifest in the build declares a required-reason API category.")

    lines += ["", "### Background activity", ""]
    if app.background_modes:
        lines.append("The app declares under `UIBackgroundModes` that it may:")
        lines.append("")
        lines.extend(f"- {_background_mode(mode)} (`{mode}`)" for mode in app.background_modes)
    else:
        lines.append("The app declares no background modes.")

    lines += ["", "### URL schemes", ""]
    registered = ", ".join(f"`{s}://`" for s in app.url_schemes) or "none"
    queried = ", ".join(f"`{s}://`" for s in app.queried_schemes) or "none"
    lines.append(f"- **Registers** (other apps can open this one with): {registered}")
    lines.append(f"- **May check for** (`LSApplicationQueriesSchemes`): {queried}")

    lines += ["", "### Advertising networks", ""]
    lines.append(
        f"{_n(app.ad_network_ids, 'advertising network identifier')} declared under "
        "`SKAdNetworkItems`."
    )

    lines += ["", "### Encryption export declaration", ""]
    declared = app.uses_non_exempt_encryption
    lines.append(
        f"`ITSAppUsesNonExemptEncryption` is {_plist_bool(declared)}: the app "
        f"{_encryption(declared)}."
    )
    return lines


# --- 4. appendix ------------------------------------------------------------------------------


def _appendix(inventory: Inventory) -> list[str]:
    lines = [APPENDIX]

    lines += ["", f"### Components ({len(inventory.components)})", ""]
    lines.append(
        "Every bundle in the build: the app, any app embedded in it, and its frameworks, "
        "dynamic libraries, extensions and resource bundles, with what its Info.plist says it is "
        "and whether it ships a privacy manifest."
    )
    lines.append("")
    lines.extend(
        _table(
            ("Kind", "Path", "Identifier", "Version", "Privacy manifest"),
            [
                (
                    _component_kind(component.kind),
                    f"`{component.path}`",
                    f"`{component.identifier}`" if component.identifier else "unknown",
                    component.version or "unknown",
                    "yes" if component.privacy_manifest else "no",
                )
                for component in inventory.components
            ],
        )
    )

    uses = [
        (component, use)
        for component in inventory.components
        if component.binary
        for use in component.binary.required_reason_apis
    ]
    lines += ["", "### Required-reason API use seen in the executables", ""]
    if uses:
        lines.append(
            "For every executable the scan could read, the required-reason API categories its "
            "symbol table shows it uses, declared or not. Section 1 lists the uses that no "
            "covering manifest declares."
        )
        lines.append("")
        lines.extend(
            _table(
                ("Executable", "API category", "Seen in the executable"),
                [
                    (
                        f"`{component.binary.path}`" if component.binary else "?",
                        _api_category(use.type),
                        _evidence(use.symbols, use.selectors),
                    )
                    for component, use in uses
                ],
            )
        )
    else:
        lines.append("No executable the scan could read uses a required-reason API.")

    lines += ["", f"### Scan warnings ({len(inventory.warnings)})", ""]
    if inventory.warnings:
        lines.append(
            "What the scanner could not read. These parts of the build are not covered by the "
            "sections above."
        )
        lines.append("")
        lines.extend(f"- {warning}" for warning in inventory.warnings)
    else:
        lines.append("The scanner read every file it looked for.")

    lines += ["", "### What the scan cannot see", ""]
    lines.extend(f"- {sentence}" for sentence in _LIMITS)
    return lines


_LIMITS = (
    "A symbol table shows that an executable imports an API, not which code calls it: a static "
    "library linked into the app appears as the app's own use, and the SDK is not named.",
    "An API reached without an import or a selector string, such as a name assembled at run "
    "time, leaves no trace in the executable.",
    "Whether a declared reason code is the right one for the use is a judgment the tool does "
    "not make.",
    "SDK signatures, the second half of Apple's listed-SDK requirement, are not checked.",
    "Whether App Store Connect accepts a privacy manifest in a resource bundle nested one level "
    "below where Apple's text places it is not known; the rules ask rather than decide.",
    "Purpose strings, background modes, URL schemes, advertising networks and the encryption "
    "declaration are read from the app's own Info.plist; those of an embedded app or an "
    "extension are not read.",
    "Nothing here comes from the source code, a running app, the App Store Connect forms or the "
    "privacy policy; what those say is for the reviewer to compare with this document.",
)


# --- vocabulary: Apple's keys in a reviewer's words ------------------------------------------

_PURPOSE_KEYS = {
    "NSCameraUsageDescription": "the camera",
    "NSMicrophoneUsageDescription": "the microphone",
    "NSLocationWhenInUseUsageDescription": "location while the app is in use",
    "NSLocationAlwaysAndWhenInUseUsageDescription": "location at all times",
    "NSLocationAlwaysUsageDescription": "location at all times (legacy key)",
    "NSLocationUsageDescription": "location (legacy key)",
    "NSContactsUsageDescription": "contacts",
    "NSCalendarsUsageDescription": "calendars (legacy key)",
    "NSCalendarsFullAccessUsageDescription": "full access to calendars",
    "NSCalendarsWriteOnlyAccessUsageDescription": "adding events to calendars",
    "NSRemindersUsageDescription": "reminders (legacy key)",
    "NSRemindersFullAccessUsageDescription": "full access to reminders",
    "NSPhotoLibraryUsageDescription": "the photo library",
    "NSPhotoLibraryAddUsageDescription": "adding to the photo library",
    "NSMotionUsageDescription": "motion and fitness data",
    "NSHealthShareUsageDescription": "reading health data",
    "NSHealthUpdateUsageDescription": "writing health data",
    "NSHealthClinicalHealthRecordsShareUsageDescription": "clinical health records",
    "NSBluetoothAlwaysUsageDescription": "Bluetooth",
    "NSBluetoothPeripheralUsageDescription": "Bluetooth (legacy key)",
    "NSLocalNetworkUsageDescription": "devices on the local network",
    "NSFaceIDUsageDescription": "Face ID",
    "NSSpeechRecognitionUsageDescription": "speech recognition",
    "NSUserTrackingUsageDescription": "permission to track (App Tracking Transparency)",
    "NSSiriUsageDescription": "Siri",
    "NSAppleMusicUsageDescription": "the media library",
    "NSHomeKitUsageDescription": "HomeKit",
    "NSNFCReaderUsageDescription": "NFC",
    "NSNearbyInteractionUsageDescription": "nearby interaction with other devices",
    "NSFocusStatusUsageDescription": "Focus status",
    "NSFallDetectionUsageDescription": "fall detection",
    "NSSensorKitUsageDescription": "SensorKit sensor data",
    "NSIdentityUsageDescription": "identity documents in Wallet",
    "NSGKFriendListUsageDescription": "the Game Center friend list",
    "NSVoIPUsageDescription": "VoIP",
    "NSVideoSubscriberAccountUsageDescription": "the TV provider account",
    "NSWorldSensingUsageDescription": "world sensing",
    "NSHandsTrackingUsageDescription": "hand tracking",
}

_BACKGROUND_MODES = {
    "audio": "play or record audio in the background",
    "location": "receive location updates in the background",
    "voip": "receive internet calls",
    "fetch": "fetch content in the background",
    "remote-notification": "process push notifications that arrive in the background",
    "processing": "run longer tasks while the device is idle",
    "newsstand-content": "download Newsstand content",
    "external-accessory": "keep talking to an external accessory",
    "bluetooth-central": "keep talking to Bluetooth accessories",
    "bluetooth-peripheral": "act as a Bluetooth accessory",
    "nearby-interaction": "keep interacting with nearby devices",
    "push-to-talk": "receive push-to-talk audio",
    "network-authentication": "authenticate to a network",
}

_DATA_TYPES = {
    "Name": "name",
    "EmailAddress": "email address",
    "PhoneNumber": "phone number",
    "PhysicalAddress": "physical address",
    "OtherUserContactInfo": "other contact information",
    "Health": "health data",
    "Fitness": "fitness data",
    "PaymentInfo": "payment information",
    "CreditInfo": "credit information",
    "OtherFinancialInfo": "other financial information",
    "PreciseLocation": "precise location",
    "CoarseLocation": "coarse location",
    "SensitiveInfo": "sensitive information",
    "Contacts": "contacts",
    "EmailsOrTextMessages": "emails or text messages",
    "PhotosorVideos": "photos or videos",
    "AudioData": "audio data",
    "GameplayContent": "gameplay content",
    "CustomerSupport": "customer support content",
    "OtherUserContent": "other user content",
    "BrowsingHistory": "browsing history",
    "SearchHistory": "search history",
    "UserID": "user ID",
    "DeviceID": "device ID",
    "PurchaseHistory": "purchase history",
    "ProductInteraction": "product interaction",
    "AdvertisingData": "advertising data",
    "OtherUsageData": "other usage data",
    "CrashData": "crash data",
    "PerformanceData": "performance data",
    "OtherDiagnosticData": "other diagnostic data",
    "EnvironmentScanning": "environment scanning",
    "Hands": "hands",
    "Head": "head",
    "OtherDataTypes": "other data types",
}

_PURPOSES = {
    "ThirdPartyAdvertising": "third-party advertising",
    "DeveloperAdvertising": "the developer's own advertising or marketing",
    "Analytics": "analytics",
    "ProductPersonalization": "product personalisation",
    "AppFunctionality": "app functionality",
    "Other": "other purposes",
}

_COMPONENT_KINDS = {
    "app": "app",
    "embedded_app": "embedded app",
    "framework": "framework",
    "dylib": "dynamic library",
    "extension": "extension",
    "resource_bundle": "resource bundle",
}

_DATA_TYPE_PREFIX = "NSPrivacyCollectedDataType"
_PURPOSE_PREFIX = "NSPrivacyCollectedDataTypePurpose"
_CAMEL = re.compile(r"(?<=[a-z])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")


def _purpose_key(key: str) -> str:
    return _PURPOSE_KEYS.get(key, f"`{key}`")


def _background_mode(mode: str) -> str:
    return _BACKGROUND_MODES.get(mode, f"run in the background for `{mode}`")


def _data_type(name: str) -> str:
    """``NSPrivacyCollectedDataTypeEmailAddress`` as "email address (`NSPrivacy...`)"."""
    short = name.removeprefix(_DATA_TYPE_PREFIX)
    words = _DATA_TYPES.get(short)
    if words is None:
        words = _CAMEL.sub(" ", short).lower() if short and short != name else name
    return f"{words} (`{name}`)"


def _purposes(value: object) -> str:
    if not isinstance(value, list) or not value:
        return "no purpose given"
    return ", ".join(_PURPOSES.get(str(p).removeprefix(_PURPOSE_PREFIX), f"`{p}`") for p in value)


def _api_category(name: str) -> str:
    """``NSPrivacyAccessedAPICategoryFileTimestamp`` as "file timestamp APIs (`NSPrivacy...`)"."""
    for category in api_table().categories:
        if category.type == name:
            return f"{category.name.lower()} APIs (`{name}`)"
    return f"`{name}`"


def _component_kind(kind: str) -> str:
    return _COMPONENT_KINDS.get(kind, kind)


def _encryption(value: bool | None) -> str:
    """What the app says about export compliance, as a verb phrase after "the app"."""
    if value is None:
        return "makes no declaration about export compliance"
    if value:
        return "declares that it uses encryption that is not exempt from export compliance"
    return "declares that it uses no encryption that would need export compliance documents"


def _linked(value: bool | None) -> str:
    if value is None:
        return "linked to the user: not stated"
    return "linked to the user" if value else "not linked to the user"


def _tracking_use(value: bool | None) -> str:
    if value is None:
        return "used for tracking: not stated"
    return "used for tracking" if value else "not used for tracking"


def _identity(identifier: object, version: object) -> str:
    parts = [f"`{identifier}`" if identifier else "identifier unknown"]
    parts.append(f"version {version}" if version else "version unknown")
    return f"({', '.join(parts)})"


# --- small helpers ----------------------------------------------------------------------------


def _table(headers: tuple[str, ...], rows: Iterable[tuple[str, ...]]) -> list[str]:
    lines = [
        "| " + " | ".join(_cell(h) for h in headers) + " |",
        "|" + "|".join("---" for _ in headers) + "|",
    ]
    lines.extend("| " + " | ".join(_cell(c) for c in row) + " |" for row in rows)
    return lines


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip() or " "


def _evidence(symbols: Iterable[object], selectors: Iterable[object]) -> str:
    return ", ".join([f"`{s}`" for s in symbols] + [f"selector `{s}`" for s in selectors])


def _codes(value: object) -> str:
    if not isinstance(value, list) or not value:
        return "no reason given"
    return ", ".join(f"`{code}`" for code in value)


def _n(count: int, singular: str) -> str:
    return f"{count} {singular}" if count == 1 else f"{count} {singular}s"


def _quoted(value: object) -> str:
    return "not declared" if value is None else f"“{value}”"


def _plain(value: object) -> str:
    return "not declared" if value is None else str(value)


def _as_bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _plist_bool(value: bool | None) -> str:
    return "not set" if value is None else ("true" if value else "false")


def _tri(value: bool | None, *, unset: str) -> str:
    return unset if value is None else ("yes" if value else "no")


def _yes_no(value: bool | None) -> str:
    return _tri(value, unset="not stated")


__all__ = ["SECTION_TITLES", "render_intake"]
