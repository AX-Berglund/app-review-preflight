"""The release diff: what changed between two builds, in the classes a reviewer reads.

A diff is a fact base like the inventories it is computed from. Every change says what
differed and how, never whether it matters: which changes are material, and what a
reviewer should do about them, is for the rule pack. Warnings are not diffed, because they
describe what the scanner could not read rather than what the build contains.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal, get_args

from preflight.model import (
    SCHEMA_VERSION,
    AppInfo,
    CollectedDataType,
    Component,
    Finding,
    Inventory,
    Platform,
    PrivacyManifest,
)

ChangeKind = Literal[
    "identity",  # identifier, name, version, build
    "build-environment",  # minimum OS, SDK, toolchain
    "purpose-strings",  # one per Info.plist key, added, removed or reworded
    "permissions",  # one per permission (Android)
    "background-modes",  # one per mode
    "url-schemes",  # one per scheme the app registers
    "queried-schemes",  # one per scheme the app may query
    "ad-networks",  # the SKAdNetwork identifier count
    "encryption",  # the non-exempt encryption declaration
    "components",  # one per bundle added, removed, or with a new identifier or version
    "privacy-manifests",  # one per manifest added or removed
    "tracking",  # a manifest's tracking flag, and one per tracking domain
    "collected-data",  # one per declared data type
    "accessed-apis",  # one per required-reason API category
    "findings",  # one per finding that appeared or resolved
]
"""The classes a change falls in, in the order the text output lists them."""

ChangeOp = Literal["added", "removed", "changed"]

KINDS: tuple[ChangeKind, ...] = get_args(ChangeKind)

Value = str | int | bool | list[str] | dict[str, Any] | None
"""What ``before`` and ``after`` hold; which shape depends on the kind, see :class:`Change`."""


@dataclass(kw_only=True)
class Change:
    """One difference between two builds.

    ``key`` names the thing that changed within its kind: a field name for the scalar kinds
    (``identity``, ``build-environment``, ``ad-networks``, ``encryption``, and the
    ``tracking`` flag), the Info.plist key for a purpose string, the element itself for the
    list kinds, a bundle path for ``components`` and a manifest path for
    ``privacy-manifests``, the data type or API category for the manifest kinds, and the
    finding kind for ``findings``. ``component`` is the bundle a component, manifest or
    finding change belongs to, and None for app-level changes.

    ``before`` and ``after`` hold the value on each side, None where the side has none: the
    scalar for scalar kinds, the element for list kinds, ``{kind, identifier, version}`` for
    a component, ``{linked, tracking, purposes}`` for a collected data type, the reason
    codes for an accessed API category, and the whole finding for a finding.
    """

    kind: ChangeKind
    op: ChangeOp
    key: str
    before: Value = None
    after: Value = None
    component: str | None = None


@dataclass(kw_only=True)
class Side:
    """Which build one side of the diff is: where it was read from and what it calls itself."""

    source: str
    identifier: str | None = None
    name: str | None = None
    version: str | None = None
    build: str | None = None


@dataclass(kw_only=True)
class Diff:
    """Every change between two inventories of the same platform, grouped by kind."""

    platform: Platform
    old: Side
    new: Side
    changes: list[Change]
    # The inventory schema both sides were read at; the diff's shape follows it.
    schema_version: int = SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DiffError(ValueError):
    """The two inventories cannot be compared."""


def diff_inventories(old: Inventory, new: Inventory) -> Diff:
    """Compare two inventories; ``old`` is the build that shipped, ``new`` the candidate."""
    if old.platform != new.platform:
        raise DiffError(f"cannot compare an {old.platform} build with an {new.platform} build")
    if old.schema_version != new.schema_version:
        raise DiffError(
            f"cannot compare inventories of schema versions {old.schema_version} and "
            f"{new.schema_version}"
        )
    changes = _app_changes(old.app, new.app)
    changes += _component_changes(old.components, new.components)
    changes += _finding_changes(
        old.findings, new.findings, _root(old.components), _root(new.components)
    )
    changes.sort(key=lambda change: KINDS.index(change.kind))  # stable: order within a kind holds
    return Diff(
        platform=old.platform,
        old=_side(old),
        new=_side(new),
        changes=changes,
        schema_version=old.schema_version,
    )


def _side(inventory: Inventory) -> Side:
    app = inventory.app
    return Side(
        source=inventory.source,
        identifier=app.identifier,
        name=app.name,
        version=app.version,
        build=app.build,
    )


_SCALARS: tuple[tuple[ChangeKind, str], ...] = (
    ("identity", "identifier"),
    ("identity", "name"),
    ("identity", "version"),
    ("identity", "build"),
    ("build-environment", "minimum_os"),
    ("build-environment", "sdk"),
    ("build-environment", "toolchain"),
    ("ad-networks", "ad_network_ids"),
    ("encryption", "uses_non_exempt_encryption"),
)

_LISTS: tuple[tuple[ChangeKind, str], ...] = (
    ("permissions", "permissions"),
    ("background-modes", "background_modes"),
    ("url-schemes", "url_schemes"),
    ("queried-schemes", "queried_schemes"),
)


def _app_changes(old: AppInfo, new: AppInfo) -> list[Change]:
    changes: list[Change] = []
    for kind, name in _SCALARS:
        before, after = getattr(old, name), getattr(new, name)
        if before != after:
            changes.append(Change(kind=kind, op="changed", key=name, before=before, after=after))
    changes += _text_changes("purpose-strings", old.purpose_strings, new.purpose_strings)
    for kind, name in _LISTS:
        changes += _list_changes(kind, getattr(old, name), getattr(new, name))
    return changes


def _text_changes(kind: ChangeKind, old: dict[str, str], new: dict[str, str]) -> list[Change]:
    changes = [
        Change(kind=kind, op="added", key=key, after=new[key])
        for key in sorted(new.keys() - old.keys())
    ]
    changes += [
        Change(kind=kind, op="removed", key=key, before=old[key])
        for key in sorted(old.keys() - new.keys())
    ]
    changes += [
        Change(kind=kind, op="changed", key=key, before=old[key], after=new[key])
        for key in sorted(old.keys() & new.keys())
        if old[key] != new[key]
    ]
    return changes


def _list_changes(
    kind: ChangeKind, old: list[str], new: list[str], component: str | None = None
) -> list[Change]:
    changes = [
        Change(kind=kind, op="added", key=item, after=item, component=component)
        for item in sorted(set(new) - set(old))
    ]
    changes += [
        Change(kind=kind, op="removed", key=item, before=item, component=component)
        for item in sorted(set(old) - set(new))
    ]
    return changes


def _component_changes(old: list[Component], new: list[Component]) -> list[Change]:
    # Bundles are matched by their path inside the app bundle, so a renamed or white-label
    # .app compares its contents instead of reporting every bundle removed and added again.
    # The app bundle itself is matched by kind; its identity is reported once, as `identity`.
    old_root, new_root = _root(old), _root(new)
    before = {_relative(c.path, old_root): c for c in old}
    after = {_relative(c.path, new_root): c for c in new}
    changes: list[Change] = []
    for rel in sorted(after.keys() - before.keys()):
        path = after[rel].path
        changes.append(
            Change(
                kind="components", op="added", key=path, after=_summary(after[rel]), component=path
            )
        )
    for rel in sorted(before.keys() - after.keys()):
        path = before[rel].path
        changes.append(
            Change(
                kind="components",
                op="removed",
                key=path,
                before=_summary(before[rel]),
                component=path,
            )
        )
    for rel in sorted(before.keys() & after.keys()):
        was, now = _summary(before[rel]), _summary(after[rel])
        if was != now and after[rel].kind != "app":
            path = after[rel].path
            changes.append(
                Change(
                    kind="components", op="changed", key=path, before=was, after=now, component=path
                )
            )
    # A manifest is diffed for every bundle on either side: an SDK that arrives with one
    # brings its declarations into the diff, and one that leaves takes them out.
    for rel in sorted(before.keys() | after.keys()):
        component = after[rel] if rel in after else before[rel]
        old_manifest = before[rel].privacy_manifest if rel in before else None
        new_manifest = after[rel].privacy_manifest if rel in after else None
        changes += _manifest_changes(component.path, old_manifest, new_manifest)
    return changes


def _root(components: list[Component]) -> str | None:
    return next((c.path for c in components if c.kind == "app"), None)


def _relative(path: str, root: str | None) -> str:
    """``path`` inside the app bundle at ``root``; the bundle itself is the empty string."""
    if root is None:
        return path
    if path == root:
        return ""
    return path.removeprefix(root + "/")


def _summary(component: Component) -> dict[str, Any]:
    return {
        "kind": component.kind,
        "identifier": component.identifier,
        "version": component.version,
    }


def _manifest_changes(
    component: str, old: PrivacyManifest | None, new: PrivacyManifest | None
) -> list[Change]:
    if old is None and new is None:
        return []
    changes: list[Change] = []
    if old is None and new is not None:
        changes.append(
            Change(
                kind="privacy-manifests",
                op="added",
                key=new.path,
                after=new.path,
                component=component,
            )
        )
    if new is None and old is not None:
        changes.append(
            Change(
                kind="privacy-manifests",
                op="removed",
                key=old.path,
                before=old.path,
                component=component,
            )
        )
    old = old or PrivacyManifest(path="")
    new = new or PrivacyManifest(path="")
    if old.tracking != new.tracking:
        changes.append(
            Change(
                kind="tracking",
                op="changed",
                key="tracking",
                before=old.tracking,
                after=new.tracking,
                component=component,
            )
        )
    changes += _list_changes("tracking", old.tracking_domains, new.tracking_domains, component)
    changes += _keyed_changes(
        "collected-data",
        {d.type: _data_type(d) for d in old.collected_data_types},
        {d.type: _data_type(d) for d in new.collected_data_types},
        component,
    )
    changes += _keyed_changes(
        "accessed-apis",
        {a.type: list(a.reasons) for a in old.accessed_api_types},
        {a.type: list(a.reasons) for a in new.accessed_api_types},
        component,
    )
    return changes


def _data_type(item: CollectedDataType) -> dict[str, Any]:
    return {"linked": item.linked, "tracking": item.tracking, "purposes": list(item.purposes)}


def _keyed_changes(
    kind: ChangeKind, old: dict[str, Value], new: dict[str, Value], component: str | None
) -> list[Change]:
    changes = [
        Change(kind=kind, op="added", key=key, after=new[key], component=component)
        for key in sorted(new.keys() - old.keys())
    ]
    changes += [
        Change(kind=kind, op="removed", key=key, before=old[key], component=component)
        for key in sorted(old.keys() - new.keys())
    ]
    changes += [
        Change(
            kind=kind, op="changed", key=key, before=old[key], after=new[key], component=component
        )
        for key in sorted(old.keys() & new.keys())
        if old[key] != new[key]
    ]
    return changes


def _finding_changes(
    old: list[Finding], new: list[Finding], old_root: str | None, new_root: str | None
) -> list[Change]:
    # Matched on what a finding is about, not on its wording: a message reworded by a
    # newer scan, or a symbol more or less in the evidence, is the same finding.
    before = {_identity(f, old_root): f for f in old}
    after = {_identity(f, new_root): f for f in new}
    changes = [
        Change(
            kind="findings",
            op="added",
            key=after[key].kind,
            after=asdict(after[key]),
            component=after[key].component,
        )
        for key in sorted(after.keys() - before.keys())
    ]
    changes += [
        Change(
            kind="findings",
            op="removed",
            key=before[key].kind,
            before=asdict(before[key]),
            component=before[key].component,
        )
        for key in sorted(before.keys() - after.keys())
    ]
    return changes


def _identity(finding: Finding, root: str | None) -> tuple[str, str, str, str]:
    return (
        _relative(finding.component, root),
        finding.kind,
        finding.category or "",
        finding.sdk or "",
    )
