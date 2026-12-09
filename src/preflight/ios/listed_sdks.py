"""Embedded frameworks that are on Apple's list of SDKs required to ship a privacy manifest.

Xcode names a dynamically linked Swift package product ``<Name>_<hash>_PackageProduct.framework``
and copies the package's resources, privacy manifest included, into a ``<Package>_<Target>.bundle``
inside it rather than to the framework root Apple's text names. The lookup therefore reads the
SDK name in front of the hash, and a listed framework whose only manifest is in such a nested
bundle is a finding of its own kind, for a rule to weigh instead of this module (decision 13 in
``docs/decisions.md``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache

from preflight.data import load
from preflight.ios.bundles import nested_resource_bundles
from preflight.model import Component, Finding, FindingKind

DATA_FILE = "privacy_impacting_sdks.yaml"
KIND: FindingKind = "listed-sdk-without-manifest"
NESTED_KIND: FindingKind = "listed-sdk-manifest-in-nested-resource-bundle"

# The hash is a signed hexadecimal number: Alamofire_-213FC01918BCE467_PackageProduct.
_PACKAGE_PRODUCT = re.compile(r"^(?P<name>.+)_-?[0-9A-Fa-f]+_PackageProduct$")


def sdk_name(bundle_name: str) -> str:
    """The SDK name a framework's file name stands for.

    ``Alamofire.framework`` is ``Alamofire``, and so is
    ``Alamofire_-213FC01918BCE467_PackageProduct.framework``, the name Xcode gives the
    framework it builds for a dynamically linked Swift package product.
    """
    stem = bundle_name.removesuffix(".framework")
    match = _PACKAGE_PRODUCT.match(stem)
    return match["name"] if match else stem


@dataclass(frozen=True)
class SdkList:
    source: str
    entries: dict[str, str]
    """Lower-cased framework name to the entry as Apple spells it."""

    def lookup(self, bundle_name: str) -> str | None:
        return self.entries.get(sdk_name(bundle_name).lower())


@cache
def sdk_list() -> SdkList:
    data = load(DATA_FILE)
    entries: dict[str, str] = {}
    for entry in data["sdks"]:
        for name in str(entry).split(" / "):
            entries[name.lower()] = str(entry)
    return SdkList(source=str(data["source"]["url"]), entries=entries)


def check(components: list[Component]) -> list[Finding]:
    """A finding for every embedded framework named after a listed SDK and shipped bare.

    The finding is ``listed-sdk-manifest-in-nested-resource-bundle`` when a resource bundle
    directly inside the framework ships a manifest, ``listed-sdk-without-manifest`` when
    nothing in the framework does.
    """
    table = sdk_list()
    findings: list[Finding] = []
    for component in components:
        if component.kind != "framework" or component.privacy_manifest is not None:
            continue
        entry = table.lookup(component.name)
        if entry is None:
            continue
        nested = [
            c.privacy_manifest.path
            for c in nested_resource_bundles(component, components)
            if c.privacy_manifest is not None
        ]
        message = (
            f"{component.path} is {entry!r} on Apple's list of SDKs that must ship a privacy "
            "manifest, and has none"
        )
        if nested:
            where = (
                f"a manifest sits in {nested[0]}, a resource bundle"
                if len(nested) == 1
                else f"manifests sit in {', '.join(nested)}, resource bundles"
            )
            message += f" at its root; {where} nested in {component.path}"
        findings.append(
            Finding(
                kind=NESTED_KIND if nested else KIND,
                message=message,
                component=component.path,
                binary=component.binary.path if component.binary else None,
                declared_in=nested,
                sdk=entry,
                source=table.source,
            )
        )
    return findings
