"""Build an :class:`~preflight.model.Inventory` from an iOS application bundle.

Everything here is read from the bundle as shipped: ``Info.plist`` files and
``PrivacyInfo.xcprivacy`` manifests of the app, its embedded frameworks, app extensions
and resource bundles. Static libraries linked into the main executable leave no bundle
behind, so they are invisible to this pass; the Mach-O symbol scan covers them later.
Privacy manifests of static SDKs distributed through Swift Package Manager usually travel
in a ``*.bundle`` resource bundle, which is why those are inventoried too.
"""

from __future__ import annotations

import plistlib
from pathlib import Path
from typing import Any

from preflight.model import (
    AccessedApi,
    AppInfo,
    CollectedDataType,
    Component,
    ComponentKind,
    Inventory,
    PrivacyManifest,
)

INFO_PLIST = "Info.plist"
PRIVACY_MANIFEST = "PrivacyInfo.xcprivacy"

_NESTED: tuple[tuple[str, ComponentKind], ...] = (
    ("*.framework", "framework"),
    ("*.dylib", "dylib"),
    ("*.appex", "extension"),
    ("*.bundle", "resource_bundle"),
)


def scan_bundle(app: Path, source: Path) -> Inventory:
    """Inventory the ``.app`` directory ``app``; ``source`` is what the user pointed at."""
    warnings: list[str] = []
    info = _read_plist(app / INFO_PLIST, app, warnings)
    if info is None:
        warnings.append(f"{app.name}: no readable {INFO_PLIST}; app fields are empty")
        info = {}

    components = [
        Component(
            kind="app",
            name=app.name,
            path=app.name,
            identifier=_str(info.get("CFBundleIdentifier")),
            version=_str(info.get("CFBundleShortVersionString")),
            privacy_manifest=_read_manifest(app, app, warnings),
        )
    ]
    for pattern, kind in _NESTED:
        for path in sorted(p for p in app.rglob(pattern) if p != app):
            components.append(_component(app, path, kind, warnings))

    return Inventory(
        platform="ios",
        source=str(source),
        app=_app_info(info),
        components=components,
        warnings=warnings,
    )


def _component(app: Path, path: Path, kind: ComponentKind, warnings: list[str]) -> Component:
    rel = str(path.relative_to(app.parent))
    if kind == "dylib":
        return Component(kind=kind, name=path.name, path=rel)
    info = _read_plist(path / INFO_PLIST, app, warnings)
    if info is None:
        warnings.append(f"{rel}: no readable {INFO_PLIST}; identifier and version unknown")
        info = {}
    return Component(
        kind=kind,
        name=path.name,
        path=rel,
        identifier=_str(info.get("CFBundleIdentifier")),
        version=_str(info.get("CFBundleShortVersionString")),
        privacy_manifest=_read_manifest(app, path, warnings),
    )


def _app_info(info: dict[str, Any]) -> AppInfo:
    purpose_strings = {
        key: value
        for key, value in sorted(info.items())
        if key.startswith("NS") and key.endswith("UsageDescription") and isinstance(value, str)
    }
    url_schemes = sorted(
        {
            scheme
            for url_type in _dicts(info.get("CFBundleURLTypes"))
            for scheme in _strs(url_type.get("CFBundleURLSchemes"))
        }
    )
    return AppInfo(
        identifier=_str(info.get("CFBundleIdentifier")),
        name=_str(info.get("CFBundleDisplayName")) or _str(info.get("CFBundleName")),
        version=_str(info.get("CFBundleShortVersionString")),
        build=_str(info.get("CFBundleVersion")),
        minimum_os=_str(info.get("MinimumOSVersion")),
        sdk=_str(info.get("DTSDKName")),
        toolchain=_str(info.get("DTXcode")),
        purpose_strings=purpose_strings,
        background_modes=_strs(info.get("UIBackgroundModes")),
        url_schemes=url_schemes,
        queried_schemes=_strs(info.get("LSApplicationQueriesSchemes")),
        ad_network_ids=len(_dicts(info.get("SKAdNetworkItems"))),
        uses_non_exempt_encryption=_bool(info.get("ITSAppUsesNonExemptEncryption")),
    )


def _read_manifest(app: Path, bundle: Path, warnings: list[str]) -> PrivacyManifest | None:
    path = bundle / PRIVACY_MANIFEST
    if not path.is_file():
        return None
    data = _read_plist(path, app, warnings)
    if data is None:
        return None
    return PrivacyManifest(
        path=str(path.relative_to(app.parent)),
        tracking=_bool(data.get("NSPrivacyTracking")),
        tracking_domains=_strs(data.get("NSPrivacyTrackingDomains")),
        collected_data_types=[
            CollectedDataType(
                type=_str(entry.get("NSPrivacyCollectedDataType")) or "",
                linked=_bool(entry.get("NSPrivacyCollectedDataTypeLinked")),
                tracking=_bool(entry.get("NSPrivacyCollectedDataTypeTracking")),
                purposes=_strs(entry.get("NSPrivacyCollectedDataTypePurposes")),
            )
            for entry in _dicts(data.get("NSPrivacyCollectedDataTypes"))
        ],
        accessed_api_types=[
            AccessedApi(
                type=_str(entry.get("NSPrivacyAccessedAPIType")) or "",
                reasons=_strs(entry.get("NSPrivacyAccessedAPITypeReasons")),
            )
            for entry in _dicts(data.get("NSPrivacyAccessedAPITypes"))
        ],
    )


def _read_plist(path: Path, app: Path, warnings: list[str]) -> dict[str, Any] | None:
    """Return the plist at ``path`` as a dict, or None (with a warning) if it cannot be read."""
    if not path.is_file():
        return None
    try:
        with path.open("rb") as handle:
            data = plistlib.load(handle)
    except (plistlib.InvalidFileException, ValueError, OSError) as exc:
        warnings.append(f"{path.relative_to(app.parent)}: unreadable plist ({exc})")
        return None
    if not isinstance(data, dict):
        warnings.append(f"{path.relative_to(app.parent)}: plist root is not a dictionary")
        return None
    return {str(key): value for key, value in data.items()}


def _str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _strs(value: object) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


def _dicts(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [{str(k): v for k, v in item.items()} for item in value if isinstance(item, dict)]
