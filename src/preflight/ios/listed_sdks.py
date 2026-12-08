"""Embedded frameworks that are on Apple's list of SDKs required to ship a privacy manifest."""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

from preflight.data import load
from preflight.model import Component, Finding, FindingKind

DATA_FILE = "privacy_impacting_sdks.yaml"
KIND: FindingKind = "listed-sdk-without-manifest"


@dataclass(frozen=True)
class SdkList:
    source: str
    entries: dict[str, str]
    """Lower-cased framework name to the entry as Apple spells it."""

    def lookup(self, bundle_name: str) -> str | None:
        return self.entries.get(bundle_name.removesuffix(".framework").lower())


@cache
def sdk_list() -> SdkList:
    data = load(DATA_FILE)
    entries: dict[str, str] = {}
    for entry in data["sdks"]:
        for name in str(entry).split(" / "):
            entries[name.lower()] = str(entry)
    return SdkList(source=str(data["source"]["url"]), entries=entries)


def check(components: list[Component]) -> list[Finding]:
    """A finding for every embedded framework named after a listed SDK and shipped bare."""
    table = sdk_list()
    findings: list[Finding] = []
    for component in components:
        if component.kind != "framework" or component.privacy_manifest is not None:
            continue
        entry = table.lookup(component.name)
        if entry is None:
            continue
        findings.append(
            Finding(
                kind=KIND,
                message=(
                    f"{component.path} is {entry!r} on Apple's list of SDKs that must ship a "
                    "privacy manifest, and has none"
                ),
                component=component.path,
                binary=component.binary.path if component.binary else None,
                sdk=entry,
                source=table.source,
            )
        )
    return findings
