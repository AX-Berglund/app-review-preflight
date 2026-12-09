"""Human-readable rendering of an inventory. JSON is ``Inventory.to_dict`` and nothing else."""

from __future__ import annotations

from preflight.model import Binary, Inventory, PrivacyManifest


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
