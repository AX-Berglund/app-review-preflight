"""Required-reason API use in a binary against the privacy manifest that covers it.

Apple's rule, from the page cited in the data file: for each executable or dynamic library
in an app that uses a required-reason API, the bundle that includes it needs a privacy
manifest reporting the category with at least one approved reason. A framework's manifest
covers the framework's binary and nothing else; the app's manifest covers the app's own
executable, including whatever static libraries were linked into it, and any bare dynamic
library placed directly in the app bundle.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from preflight.data import load
from preflight.ios.macho import MachOImports
from preflight.model import ApiUse, Component, Finding, FindingKind, PrivacyManifest

DATA_FILE = "required_reason_apis.yaml"
KIND: FindingKind = "required-reason-api-undeclared"

_BUNDLE_KINDS = {"app", "framework", "extension"}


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
    """One finding per binary and category that no covering manifest declares with a reason."""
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
            message += _elsewhere(use.type, covering, components)
            findings.append(
                Finding(
                    kind=KIND,
                    message=message,
                    component=component.path,
                    binary=binary.path,
                    category=use.type,
                    symbols=symbols,
                    selectors=selectors,
                    manifest=manifest.path if manifest else None,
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
    """The innermost app, framework or extension that ``path`` sits in."""
    enclosing = [c for c in components if c.kind in _BUNDLE_KINDS and path.startswith(c.path + "/")]
    return max(enclosing, key=lambda c: len(c.path), default=None)


def _elsewhere(category: str, covering: Component | None, components: list[Component]) -> str:
    """Note a resource bundle inside the covering bundle that declares the category.

    Static SDKs ship their manifest that way. It is useful to know, and it is not what
    Apple's rule asks for: the manifest has to sit in the bundle that includes the binary.
    A resource bundle inside some other framework within ``covering`` belongs to that
    framework and says nothing about this binary.
    """
    if covering is None:
        return ""
    declared_in = [
        c.privacy_manifest.path
        for c in components
        if c.kind == "resource_bundle"
        and c.privacy_manifest is not None
        and _enclosing_bundle(c.path, components) is covering
        and category in _declared(c.privacy_manifest)
    ]
    if not declared_in:
        return ""
    return (
        f"; declared in {', '.join(declared_in)}, a resource bundle manifest, "
        "which does not cover this binary"
    )


def _evidence(symbols: list[str], selectors: list[str]) -> str:
    return ", ".join(symbols + [f"selector {s}" for s in selectors])
