"""Cross-store data model for what a build contains.

Platform-specific analysers (iOS today, Android later) fill the same structures, so the
rules, the release diff and the intake pack never need to know which store an artefact is
bound for. Fields a platform does not have stay empty rather than being renamed.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Platform = Literal["ios", "android"]

ComponentKind = Literal["app", "framework", "dylib", "extension", "resource_bundle"]

SCHEMA_VERSION = 1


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
class Component:
    """A bundle inside the artefact: the app itself, an embedded framework, an extension."""

    kind: ComponentKind
    name: str
    path: str
    identifier: str | None = None
    version: str | None = None
    privacy_manifest: PrivacyManifest | None = None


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
    warnings: list[str] = field(default_factory=list)
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
