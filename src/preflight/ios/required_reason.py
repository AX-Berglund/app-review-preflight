"""Required-reason API use in a binary against the privacy manifest that covers it.

Apple's rule, from the page cited in the data file: for each executable or dynamic library
in an app that uses a required-reason API, the bundle that includes it needs a privacy
manifest reporting the category with at least one approved reason. A framework's manifest
covers the framework's binary and nothing else; the app's manifest covers the app's own
executable, including whatever static libraries were linked into it, and any bare dynamic
library placed directly in the app bundle. An app embedded in the app (a watchOS app, an
App Clip) is a bundle of its own in the same sense: its manifest covers its executable and
what sits directly in it, and the containing app's manifest does not.

Swift packages ship their manifest as a package resource, and Xcode copies it into a
``<Package>_<Target>.bundle``: next to the app executable for a static product, inside the
generated ``*_PackageProduct.framework`` for a dynamic one. Read literally, neither is the
bundle root Apple names; read by intent, the declaration is there, one level down. Such a
case is a finding of its own kind, so a rule can weigh it instead of this module deciding
(decision 12 in ``docs/decisions.md``).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from preflight.data import load
from preflight.ios.macho import MachOImports
from preflight.model import ApiUse, Component, Finding, FindingKind, PrivacyManifest

DATA_FILE = "required_reason_apis.yaml"
KIND: FindingKind = "required-reason-api-undeclared"
NESTED_KIND: FindingKind = "manifest-in-nested-resource-bundle"

_BUNDLE_KINDS = {"app", "embedded_app", "framework", "extension"}


@dataclass(frozen=True)
class Category:
    type: str
    name: str
    reasons: tuple[str, ...]
    symbols: frozenset[str]
    selectors: frozenset[str]


@dataclass(frozen=True)
class Table:
    source: str
    categories: tuple[Category, ...]

    def evidence_for(self, types: set[str]) -> tuple[frozenset[str], frozenset[str]]:
        """Every symbol and selector that belongs to one of ``types``."""
        symbols: frozenset[str] = frozenset()
        selectors: frozenset[str] = frozenset()
        for category in self.categories:
            if category.type in types:
                symbols |= category.symbols
                selectors |= category.selectors
        return symbols, selectors


@cache
def table() -> Table:
    data = load(DATA_FILE)
    return Table(
        source=str(data["source"]["url"]),
        categories=tuple(
            Category(
                type=str(entry["type"]),
                name=str(entry["name"]),
                reasons=tuple(str(reason) for reason in entry["reasons"]),
                symbols=frozenset(s for api in entry["apis"] for s in api.get("symbols", [])),
                selectors=frozenset(s for api in entry["apis"] for s in api.get("selectors", [])),
            )
            for entry in data["categories"]
        ),
    )


def api_uses(imports: MachOImports) -> list[ApiUse]:
    """The categories ``imports`` touches, with the symbols and selectors that show it."""
    uses: list[ApiUse] = []
    for category in table().categories:
        symbols = sorted(imports.symbols & category.symbols)
        selectors = sorted(imports.selectors & category.selectors)
        if symbols or selectors:
            uses.append(ApiUse(type=category.type, symbols=symbols, selectors=selectors))
    return uses


def reconcile(components: list[Component]) -> list[Finding]:
    """One finding per binary and category that no covering manifest declares with a reason.

    The finding is ``manifest-in-nested-resource-bundle`` when a resource bundle inside the
    covering bundle declares the category, ``required-reason-api-undeclared`` otherwise.
    """
    findings: list[Finding] = []
    for component in components:
        binary = component.binary
        if binary is None or not binary.required_reason_apis:
            continue
        covering = _covering_bundle(component, components)
        manifest = covering.privacy_manifest if covering else None
        declared = _declared(manifest)
        reasonless = (
            {api.type for api in manifest.accessed_api_types} - declared if manifest else set()
        )
        covered_symbols, covered_selectors = table().evidence_for(declared)

        for use in binary.required_reason_apis:
            if use.type in declared:
                continue
            # A symbol Apple lists under two categories (getattrlist and friends) is
            # accounted for once either category is declared.
            symbols = [s for s in use.symbols if s not in covered_symbols]
            selectors = [s for s in use.selectors if s not in covered_selectors]
            if not symbols and not selectors:
                continue
            message = f"{binary.path} uses {use.type} ({_evidence(symbols, selectors)}); "
            if manifest is None:
                where = covering.path if covering else "the artefact"
                message += f"no privacy manifest in {where} covers it"
            elif use.type in reasonless:
                message += f"{manifest.path} declares it without a reason code"
            else:
                message += f"{manifest.path} does not declare it"
            declared_in: list[str] = []
            if covering is not None:
                declared_in = _nested_declarations(use.type, covering, components)
                if declared_in:
                    noun = "a resource bundle" if len(declared_in) == 1 else "resource bundles"
                    message += f"; declared in {', '.join(declared_in)}, {noun} nested in "
                    message += covering.path
            findings.append(
                Finding(
                    kind=NESTED_KIND if declared_in else KIND,
                    message=message,
                    component=component.path,
                    binary=binary.path,
                    category=use.type,
                    symbols=symbols,
                    selectors=selectors,
                    manifest=manifest.path if manifest else None,
                    declared_in=declared_in,
                    source=table().source,
                )
            )
    return findings


def _declared(manifest: PrivacyManifest | None) -> set[str]:
    if manifest is None:
        return set()
    return {api.type for api in manifest.accessed_api_types if api.reasons}


def _covering_bundle(component: Component, components: list[Component]) -> Component | None:
    """The bundle whose manifest must report the component's API use."""
    if component.kind != "dylib":
        return component
    return _enclosing_bundle(component.path, components)


def _enclosing_bundle(path: str, components: list[Component]) -> Component | None:
    """The innermost app, embedded app, framework or extension that ``path`` sits in."""
    enclosing = [c for c in components if c.kind in _BUNDLE_KINDS and path.startswith(c.path + "/")]
    return max(enclosing, key=lambda c: len(c.path), default=None)


def _nested_declarations(
    category: str, covering: Component, components: list[Component]
) -> list[str]:
    """Manifests of resource bundles directly inside ``covering`` that declare ``category``.

    That is where Xcode puts a Swift package's manifest. A resource bundle inside some
    other framework within ``covering`` belongs to that framework and says nothing about
    this binary.
    """
    return [
        c.privacy_manifest.path
        for c in components
        if c.kind == "resource_bundle"
        and c.privacy_manifest is not None
        and _enclosing_bundle(c.path, components) is covering
        and category in _declared(c.privacy_manifest)
    ]


def _evidence(symbols: list[str], selectors: list[str]) -> str:
    return ", ".join(symbols + [f"selector {s}" for s in selectors])
