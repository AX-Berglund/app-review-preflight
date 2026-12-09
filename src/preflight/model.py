"""Cross-store data model for what a build contains.

Platform-specific analysers (iOS today, Android later) fill the same structures, so the
rules, the release diff and the intake pack never need to know which store an artefact is
bound for. Fields a platform does not have stay empty rather than being renamed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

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
