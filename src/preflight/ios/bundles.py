"""Which bundle encloses what, on the flat component list the inventory produces.

Apple's manifest rules address bundles: an app, an app embedded in it, a framework, an
extension. A bare dynamic library is covered by the bundle it sits in, and a resource bundle
speaks for the bundle directly around it, which is where Xcode puts a Swift package's
resources, privacy manifest included. Both checks need the same two lookups.
"""

from __future__ import annotations

from preflight.model import Component, ComponentKind

BUNDLE_KINDS: frozenset[ComponentKind] = frozenset(
    {"app", "embedded_app", "framework", "extension"}
)
"""The kinds whose manifest can cover code."""


def enclosing_bundle(path: str, components: list[Component]) -> Component | None:
    """The innermost app, embedded app, framework or extension that ``path`` sits in."""
    enclosing = [c for c in components if c.kind in BUNDLE_KINDS and path.startswith(c.path + "/")]
    return max(enclosing, key=lambda c: len(c.path), default=None)


def nested_resource_bundles(bundle: Component, components: list[Component]) -> list[Component]:
    """The resource bundles directly inside ``bundle``.

    A resource bundle inside some other framework within ``bundle`` belongs to that
    framework and says nothing about ``bundle``.
    """
    return [
        c
        for c in components
        if c.kind == "resource_bundle" and enclosing_bundle(c.path, components) is bundle
    ]
