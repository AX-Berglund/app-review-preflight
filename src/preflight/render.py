"""Human-readable rendering of an inventory, of a diff and of a rule report.

JSON is ``Inventory.to_dict``, ``Diff.to_dict`` and ``Report.to_dict``, nothing else.
"""

from __future__ import annotations

from preflight.diff import KINDS, Change, ChangeKind, Diff, Side
from preflight.model import Binary, Inventory, PrivacyManifest
from preflight.rules.model import SEVERITIES, Report


def render_text(inventory: Inventory) -> str:
    app = inventory.app
    lines = [
        f"{app.name or '?'}  {app.identifier or '?'}  "
        f"version {app.version or '?'} ({app.build or '?'})",
        f"  platform {inventory.platform}   min OS {app.minimum_os or '?'}   "
        f"SDK {app.sdk or '?'}   Xcode {app.toolchain or '?'}",
        f"  purpose strings {len(app.purpose_strings)}   background modes "
        f"{', '.join(app.background_modes) or 'none'}   ad network IDs {app.ad_network_ids}",
        f"  URL schemes {', '.join(app.url_schemes) or 'none'}   "
        f"queried schemes {', '.join(app.queried_schemes) or 'none'}",
        f"  non-exempt encryption {_tri(app.uses_non_exempt_encryption)}",
    ]
    if app.purpose_strings:
        lines.append("")
        lines.append("Purpose strings")
        for key, text in app.purpose_strings.items():
            lines.append(f"  {key}: {text}")

    lines.append("")
    lines.append(f"Components ({len(inventory.components)})")
    width = max(len(c.kind) for c in inventory.components)
    for component in inventory.components:
        manifest = "manifest" if component.privacy_manifest else "no manifest"
        lines.append(
            f"  {component.kind:<{width}}  {component.path}  "
            f"{component.identifier or '?'}  {component.version or '?'}  [{manifest}]"
        )

    binaries = [c.binary for c in inventory.components if c.binary]
    if binaries:
        lines.append("")
        lines.append(f"Binaries ({len(binaries)})")
        for binary in binaries:
            lines.extend(_binary_lines(binary))

    manifests = [c for c in inventory.components if c.privacy_manifest]
    if manifests:
        lines.append("")
        lines.append(f"Privacy manifests ({len(manifests)})")
        for component in manifests:
            assert component.privacy_manifest is not None
            lines.extend(_manifest_lines(component.path, component.privacy_manifest))

    if inventory.findings:
        lines.append("")
        lines.append(f"Findings ({len(inventory.findings)})")
        for finding in inventory.findings:
            lines.append(f"  {finding.kind}: {finding.message}")
            lines.append(f"      source: {finding.source}")

    if inventory.warnings:
        lines.append("")
        lines.append(f"Warnings ({len(inventory.warnings)})")
        lines.extend(f"  {warning}" for warning in inventory.warnings)
    return "\n".join(lines) + "\n"


def _binary_lines(binary: Binary) -> list[str]:
    lines = [
        f"  {binary.path}: {', '.join(binary.architectures)}; "
        f"{binary.imported_symbols} imported symbol(s), {binary.selectors} selector(s)"
    ]
    for use in binary.required_reason_apis:
        evidence = use.symbols + [f"selector {s}" for s in use.selectors]
        lines.append(f"      uses {use.type} via {', '.join(evidence)}")
    return lines


def _manifest_lines(path: str, manifest: PrivacyManifest) -> list[str]:
    lines = [
        f"  {path}: tracking {_tri(manifest.tracking)}, "
        f"{len(manifest.tracking_domains)} tracking domain(s), "
        f"{len(manifest.collected_data_types)} data type(s), "
        f"{len(manifest.accessed_api_types)} required-reason API(s)"
    ]
    for domain in manifest.tracking_domains:
        lines.append(f"      tracks via {domain}")
    for item in manifest.collected_data_types:
        flags = []
        if item.linked:
            flags.append("linked")
        if item.tracking:
            flags.append("tracking")
        suffix = f" ({', '.join(flags)})" if flags else ""
        purposes = ", ".join(item.purposes) or "no purpose given"
        lines.append(f"      collects {item.type}{suffix}: {purposes}")
    for api in manifest.accessed_api_types:
        lines.append(f"      accesses {api.type}: {', '.join(api.reasons) or 'no reason given'}")
    return lines


def _tri(value: bool | None) -> str:
    return "undeclared" if value is None else ("yes" if value else "no")


HEADINGS: dict[ChangeKind, str] = {
    "identity": "Identity",
    "build-environment": "Build environment",
    "purpose-strings": "Purpose strings",
    "permissions": "Permissions",
    "background-modes": "Background modes",
    "url-schemes": "URL schemes",
    "queried-schemes": "Queried URL schemes",
    "ad-networks": "Ad networks",
    "encryption": "Encryption",
    "components": "Components",
    "privacy-manifests": "Privacy manifests",
    "tracking": "Tracking",
    "collected-data": "Collected data types",
    "accessed-apis": "Accessed API categories",
    "findings": "Findings",
}
"""Each change class as the text output and the GitHub Action's summary head it."""


def render_diff_text(diff: Diff) -> str:
    """One section per change kind that has changes, in the order ``KINDS`` fixes."""
    old, new = diff.old, diff.new
    lines = [
        f"{new.name or old.name or '?'}  {new.identifier or old.identifier or '?'}  "
        f"{_release(old)} -> {_release(new)}",
        f"  old  {old.source}",
        f"  new  {new.source}",
    ]
    if not diff.changes:
        lines.append("  no changes")
        return "\n".join(lines) + "\n"
    lines.append(f"  {len(diff.changes)} change(s)")
    for kind in KINDS:
        changes = [c for c in diff.changes if c.kind == kind]
        if not changes:
            continue
        lines.append("")
        lines.append(HEADINGS[kind])
        lines.extend(f"  {_change_line(change)}" for change in changes)
    return "\n".join(lines) + "\n"


def _release(side: Side) -> str:
    return f"{side.version or '?'} ({side.build or '?'})"


def _change_line(change: Change) -> str:
    op = f"{change.op:<8}"
    where = f"{change.component}  " if change.component else ""
    match change.kind:
        case "encryption":
            return (
                f"{change.key}: {_tri(_as_bool(change.before))} -> {_tri(_as_bool(change.after))}"
            )
        case "identity" | "build-environment" | "ad-networks":
            return f"{change.key}: {_plain(change.before)} -> {_plain(change.after)}"
        case "purpose-strings":
            if change.op == "changed":
                return f"{op} {change.key}: {_plain(change.before)} -> {_plain(change.after)}"
            text = change.before if change.op == "removed" else change.after
            return f"{op} {change.key}: {_plain(text)}"
        case "permissions" | "background-modes" | "url-schemes" | "queried-schemes":
            return f"{op} {change.key}"
        case "components":
            return f"{op} {_component_line(change)}"
        case "privacy-manifests":
            return f"{op} {change.key}"
        case "tracking":
            if change.key == "tracking":
                return (
                    f"{where}tracking: {_tri(_as_bool(change.before))} -> "
                    f"{_tri(_as_bool(change.after))}"
                )
            return f"{where}{change.op} domain {change.key}"
        case "collected-data":
            return f"{where}{change.op} {_data_type_line(change)}"
        case "accessed-apis":
            return f"{where}{change.op} {_accessed_api_line(change)}"
        case "findings":
            finding = change.after if change.op == "added" else change.before
            verb = "appeared" if change.op == "added" else "resolved"
            message = finding.get("message", "") if isinstance(finding, dict) else ""
            return f"{verb}  {change.key}: {message}"
    return f"{op} {change.key}"  # pragma: no cover - every kind is matched above


def _component_line(change: Change) -> str:
    before = change.before if isinstance(change.before, dict) else {}
    after = change.after if isinstance(change.after, dict) else {}
    if change.op == "changed":
        parts = [
            f"{field} {_plain(before.get(field))} -> {_plain(after.get(field))}"
            for field in ("identifier", "version")
            if before.get(field) != after.get(field)
        ]
        return f"{change.key}: {', '.join(parts)}"
    summary = after if change.op == "added" else before
    return (
        f"{_plain(summary.get('kind'))}  {change.key}  {_plain(summary.get('identifier'))}  "
        f"{_plain(summary.get('version'))}"
    )


def _data_type_line(change: Change) -> str:
    before = change.before if isinstance(change.before, dict) else {}
    after = change.after if isinstance(change.after, dict) else {}
    if change.op == "changed":
        parts = []
        for flag in ("linked", "tracking"):
            was, now = _as_bool(before.get(flag)), _as_bool(after.get(flag))
            if was != now:
                parts.append(f"{flag} {_tri(was)} -> {_tri(now)}")
        if before.get("purposes") != after.get("purposes"):
            parts.append(
                f"purposes {_joined(before.get('purposes'))} -> {_joined(after.get('purposes'))}"
            )
        return f"{change.key}: {'; '.join(parts)}"
    item = after if change.op == "added" else before
    flags = [flag for flag in ("linked", "tracking") if item.get(flag)]
    suffix = f" ({', '.join(flags)})" if flags else ""
    return f"{change.key}{suffix}: {_joined(item.get('purposes')) or 'no purpose given'}"


def _accessed_api_line(change: Change) -> str:
    if change.op == "changed":
        return f"{change.key}: {_joined(change.before)} -> {_joined(change.after)}"
    reasons = change.after if change.op == "added" else change.before
    return f"{change.key}: {_joined(reasons) or 'no reason given'}"


def _plain(value: object) -> str:
    return "?" if value is None else str(value)


def _as_bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _joined(value: object) -> str:
    return ", ".join(str(item) for item in value) if isinstance(value, list) else ""


def render_report_text(report: Report) -> str:
    """The build, the rules that ran, then every verdict with its facts and citation."""
    app = report.app
    counts = [
        f"{report.count(severity)} {severity}" for severity in SEVERITIES if report.count(severity)
    ]
    summary = f"{len(report.verdicts)} verdict(s): {', '.join(counts)}" if counts else "no verdicts"
    lines = [
        f"{app.name or '?'}  {app.identifier or '?'}  "
        f"version {app.version or '?'} ({app.build or '?'})",
        f"  platform {report.platform}   {report.source}",
        f"  {len(report.rules)} rule(s)   {summary}",
    ]
    for verdict in report.verdicts:
        lines.append("")
        lines.append(f"{verdict.severity:<8}  {verdict.rule}  {verdict.title}")
        lines.append(f"  {verdict.message}")
        lines.append(f"  facts: {', '.join(fact.path for fact in verdict.facts)}")
        lines.append(f"  requirement: {verdict.requirement}")
        source = verdict.source
        where = f"  section: {source.section}" if source.section else ""
        lines.append(f"  source: {source.url}{where}  (checked {source.last_checked})")
    return "\n".join(lines) + "\n"
