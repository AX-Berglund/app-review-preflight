"""Cross-store data model for what a build contains.

Platform-specific analysers (iOS today, Android later) fill the same structures, so the
rules, the release diff and the intake pack never need to know which store an artefact is
bound for. Fields a platform does not have stay empty rather than being renamed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal, cast, get_args

Platform = Literal["ios", "android"]

ComponentKind = Literal["app", "embedded_app", "framework", "dylib", "extension", "resource_bundle"]

FindingKind = Literal[
    "required-reason-api-undeclared",
    "manifest-in-nested-resource-bundle",
    "listed-sdk-without-manifest",
    "listed-sdk-manifest-in-nested-resource-bundle",
]

# 2: components gained `binary`, the inventory gained `findings`.
# 3: findings gained `declared_in` and the kind `manifest-in-nested-resource-bundle`.
# 4: the component kind `embedded_app`, an app bundle nested in the app (watchOS app, App Clip).
# 5: the finding kind `listed-sdk-manifest-in-nested-resource-bundle`.
SCHEMA_VERSION = 5


class InventoryFormatError(ValueError):
    """The data is not an inventory this version of preflight reads."""


@dataclass(kw_only=True)
class CollectedDataType:
    """One declared data type: an NSPrivacyCollectedDataTypes entry on iOS."""

    type: str
    linked: bool | None = None
    tracking: bool | None = None
    purposes: list[str] = field(default_factory=list)


@dataclass(kw_only=True)
class AccessedApi:
    """One required-reason API category and the reason codes claimed for it."""

    type: str
    reasons: list[str] = field(default_factory=list)


@dataclass(kw_only=True)
class PrivacyManifest:
    """A privacy manifest as declared, before any comparison with behaviour."""

    path: str
    tracking: bool | None = None
    tracking_domains: list[str] = field(default_factory=list)
    collected_data_types: list[CollectedDataType] = field(default_factory=list)
    accessed_api_types: list[AccessedApi] = field(default_factory=list)


@dataclass(kw_only=True)
class ApiUse:
    """One required-reason API category a binary touches, with the evidence for it."""

    type: str
    symbols: list[str] = field(default_factory=list)
    selectors: list[str] = field(default_factory=list)


@dataclass(kw_only=True)
class Binary:
    """A component's executable code, as far as the symbol scan reads it."""

    path: str
    architectures: list[str] = field(default_factory=list)
    imported_symbols: int = 0
    selectors: int = 0
    required_reason_apis: list[ApiUse] = field(default_factory=list)


@dataclass(kw_only=True)
class Component:
    """A bundle inside the artefact: the app itself, an embedded framework, an extension.

    An ``embedded_app`` is a second app bundle nested in the first, a watchOS app under
    ``Watch/`` or an App Clip under ``AppClips/``: it has its own identity, executable and
    manifest, and the rules must be able to tell it from the app the artefact is for.
    """

    kind: ComponentKind
    name: str
    path: str
    identifier: str | None = None
    version: str | None = None
    privacy_manifest: PrivacyManifest | None = None
    binary: Binary | None = None


@dataclass(kw_only=True)
class Finding:
    """Something observed in the artefact that its declarations do not account for.

    A finding states a fact and cites the page the expectation comes from; it is not a
    verdict. ``symbols`` and ``selectors`` are the evidence seen in ``binary``;
    ``manifest`` is the privacy manifest that should have covered it, or None if the
    bundle has none. ``declared_in`` names manifests of resource bundles nested in that
    bundle: for a required-reason finding those that declare the category, for a listed SDK
    any that exist. When it is non-empty the finding is the lower-grade kind of its check,
    ``manifest-in-nested-resource-bundle`` or ``listed-sdk-manifest-in-nested-resource-bundle``,
    rather than an undeclared use or a missing manifest.
    """

    kind: FindingKind
    message: str
    component: str
    source: str
    binary: str | None = None
    category: str | None = None
    symbols: list[str] = field(default_factory=list)
    selectors: list[str] = field(default_factory=list)
    manifest: str | None = None
    declared_in: list[str] = field(default_factory=list)
    sdk: str | None = None


@dataclass(kw_only=True)
class AppInfo:
    """What the main bundle declares about itself."""

    identifier: str | None = None
    name: str | None = None
    version: str | None = None
    build: str | None = None
    minimum_os: str | None = None
    sdk: str | None = None
    toolchain: str | None = None
    # iOS: NS*UsageDescription strings. Android will use `permissions` instead.
    purpose_strings: dict[str, str] = field(default_factory=dict)
    permissions: list[str] = field(default_factory=list)
    background_modes: list[str] = field(default_factory=list)
    url_schemes: list[str] = field(default_factory=list)
    queried_schemes: list[str] = field(default_factory=list)
    ad_network_ids: int = 0
    uses_non_exempt_encryption: bool | None = None


@dataclass(kw_only=True)
class Inventory:
    """Everything the analyser could establish about one artefact, with what it could not."""

    platform: Platform
    source: str
    app: AppInfo
    components: list[Component] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: object) -> Inventory:
        """Rebuild an inventory from :meth:`to_dict` output, such as a saved JSON scan.

        Reads this version's schema and no other: an inventory written at a different
        ``schema_version`` is refused, not upgraded in place (decision 13 in
        ``docs/decisions.md``). Values are taken as written; a field of the wrong type
        falls back to its default the way an unexpected plist value does in the scan.
        """
        top = _mapping(data, "inventory")
        if "platform" not in top or "schema_version" not in top:
            raise InventoryFormatError("not a preflight inventory: no platform or schema_version")
        version = top["schema_version"]
        if version != SCHEMA_VERSION:
            raise InventoryFormatError(
                f"written with schema version {version}; this version of preflight reads "
                f"version {SCHEMA_VERSION} only. Scan the artefact again, or diff with the "
                "preflight that wrote it."
            )
        return cls(
            platform=cast(Platform, _one_of(top["platform"], get_args(Platform), "platform")),
            source=_str(top, "source") or "",
            app=_app_info(_mapping(top.get("app", {}), "app")),
            components=[_component(c) for c in _mappings(top.get("components", []), "components")],
            findings=[_finding(f) for f in _mappings(top.get("findings", []), "findings")],
            warnings=_strs(top, "warnings"),
            schema_version=version,
        )


def _app_info(d: dict[str, Any]) -> AppInfo:
    purpose_strings = _mapping(d.get("purpose_strings", {}), "purpose_strings")
    return AppInfo(
        identifier=_str(d, "identifier"),
        name=_str(d, "name"),
        version=_str(d, "version"),
        build=_str(d, "build"),
        minimum_os=_str(d, "minimum_os"),
        sdk=_str(d, "sdk"),
        toolchain=_str(d, "toolchain"),
        purpose_strings={k: v for k, v in purpose_strings.items() if isinstance(v, str)},
        permissions=_strs(d, "permissions"),
        background_modes=_strs(d, "background_modes"),
        url_schemes=_strs(d, "url_schemes"),
        queried_schemes=_strs(d, "queried_schemes"),
        ad_network_ids=_int(d, "ad_network_ids"),
        uses_non_exempt_encryption=_bool(d, "uses_non_exempt_encryption"),
    )


def _component(d: dict[str, Any]) -> Component:
    manifest = d.get("privacy_manifest")
    binary = d.get("binary")
    return Component(
        kind=cast(ComponentKind, _one_of(d.get("kind"), get_args(ComponentKind), "component kind")),
        name=_str(d, "name") or "",
        path=_str(d, "path") or "",
        identifier=_str(d, "identifier"),
        version=_str(d, "version"),
        privacy_manifest=None if manifest is None else _manifest(_mapping(manifest, "manifest")),
        binary=None if binary is None else _binary(_mapping(binary, "binary")),
    )


def _manifest(d: dict[str, Any]) -> PrivacyManifest:
    return PrivacyManifest(
        path=_str(d, "path") or "",
        tracking=_bool(d, "tracking"),
        tracking_domains=_strs(d, "tracking_domains"),
        collected_data_types=[
            CollectedDataType(
                type=_str(e, "type") or "",
                linked=_bool(e, "linked"),
                tracking=_bool(e, "tracking"),
                purposes=_strs(e, "purposes"),
            )
            for e in _mappings(d.get("collected_data_types", []), "collected_data_types")
        ],
        accessed_api_types=[
            AccessedApi(type=_str(e, "type") or "", reasons=_strs(e, "reasons"))
            for e in _mappings(d.get("accessed_api_types", []), "accessed_api_types")
        ],
    )


def _binary(d: dict[str, Any]) -> Binary:
    return Binary(
        path=_str(d, "path") or "",
        architectures=_strs(d, "architectures"),
        imported_symbols=_int(d, "imported_symbols"),
        selectors=_int(d, "selectors"),
        required_reason_apis=[
            ApiUse(
                type=_str(u, "type") or "",
                symbols=_strs(u, "symbols"),
                selectors=_strs(u, "selectors"),
            )
            for u in _mappings(d.get("required_reason_apis", []), "required_reason_apis")
        ],
    )


def _finding(d: dict[str, Any]) -> Finding:
    return Finding(
        kind=cast(FindingKind, _one_of(d.get("kind"), get_args(FindingKind), "finding kind")),
        message=_str(d, "message") or "",
        component=_str(d, "component") or "",
        source=_str(d, "source") or "",
        binary=_str(d, "binary"),
        category=_str(d, "category"),
        symbols=_strs(d, "symbols"),
        selectors=_strs(d, "selectors"),
        manifest=_str(d, "manifest"),
        declared_in=_strs(d, "declared_in"),
        sdk=_str(d, "sdk"),
    )


def _mapping(value: object, what: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise InventoryFormatError(f"{what}: expected an object, got {type(value).__name__}")
    return {str(k): v for k, v in value.items()}


def _mappings(value: object, what: str) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        raise InventoryFormatError(f"{what}: expected a list, got {type(value).__name__}")
    return [_mapping(item, what) for item in value]


def _one_of(value: object, choices: tuple[str, ...], what: str) -> str:
    if not isinstance(value, str) or value not in choices:
        raise InventoryFormatError(f"{what}: {value!r} is not one of {', '.join(choices)}")
    return value


def _str(d: dict[str, Any], key: str) -> str | None:
    value = d.get(key)
    return value if isinstance(value, str) else None


def _bool(d: dict[str, Any], key: str) -> bool | None:
    value = d.get(key)
    return value if isinstance(value, bool) else None


def _int(d: dict[str, Any], key: str) -> int:
    value = d.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def _strs(d: dict[str, Any], key: str) -> list[str]:
    value = d.get(key)
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []
