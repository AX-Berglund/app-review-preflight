"""The release diff on the synthetic app against a mutated copy of itself.

The second build is not a second fixture: ``build_new_app`` takes the ``conftest`` app and
changes one thing per change class, so every class the diff knows is produced at least once
and the expected value of each change is visible next to the edit that causes it.
"""

from __future__ import annotations

import copy
import plistlib
import shutil
from pathlib import Path

import pytest

from conftest import (
    ANALYTICS_MANIFEST,
    APP_INFO,
    APP_MANIFEST,
    PLAIN_IMPORTS,
    build_app,
    write_plist,
)
from macho_builder import thin
from preflight.diff import KINDS, Change, ChangeKind, DiffError, diff_inventories
from preflight.ios import open_app_bundle, scan_bundle
from preflight.model import SCHEMA_VERSION, Inventory

MAPS_MANIFEST = {
    "NSPrivacyTracking": False,
    "NSPrivacyCollectedDataTypes": [
        {
            "NSPrivacyCollectedDataType": "NSPrivacyCollectedDataTypePreciseLocation",
            "NSPrivacyCollectedDataTypeLinked": True,
            "NSPrivacyCollectedDataTypeTracking": False,
            "NSPrivacyCollectedDataTypePurposes": [
                "NSPrivacyCollectedDataTypePurposeAppFunctionality"
            ],
        }
    ],
    "NSPrivacyAccessedAPITypes": [],
}


def build_new_app(root: Path) -> Path:
    """The fixture app one release later, with one edit per change class."""
    app = build_app(root)

    info = copy.deepcopy(APP_INFO)
    info["CFBundleDisplayName"] = "Focus Timer Pro"  # identity
    info["CFBundleShortVersionString"] = "1.5.0"
    info["CFBundleVersion"] = "150"
    info["MinimumOSVersion"] = "17.0"  # build environment
    info["DTSDKName"] = "iphoneos26.1"
    info["DTXcode"] = "2610"
    info["NSCameraUsageDescription"] = "Scan paper notes and receipts into tasks."  # reworded
    del info["NSUserTrackingUsageDescription"]  # removed
    info["NSLocationWhenInUseUsageDescription"] = "Show cafes near you."  # added
    info["UIBackgroundModes"] = ["remote-notification", "location"]
    info["CFBundleURLTypes"] = [{"CFBundleURLSchemes": ["focus", "focus-timer", "focuspro"]}]
    info["LSApplicationQueriesSchemes"] = ["todoist"]
    info["SKAdNetworkItems"] = [
        {"SKAdNetworkIdentifier": "cstr6suwn9.skadnetwork"},
        {"SKAdNetworkIdentifier": "4fzdc2evr5.skadnetwork"},
    ]
    info["ITSAppUsesNonExemptEncryption"] = True
    write_plist(app / "Info.plist", info, plistlib.FMT_BINARY)

    # The app now declares its file-timestamp use (so that finding resolves), gives a
    # second reason for user defaults, and declares one more data type.
    manifest = copy.deepcopy(APP_MANIFEST)
    manifest["NSPrivacyAccessedAPITypes"][0]["NSPrivacyAccessedAPITypeReasons"] = [
        "CA92.1",
        "1C8F.1",
    ]
    manifest["NSPrivacyAccessedAPITypes"].append(
        {
            "NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategoryFileTimestamp",
            "NSPrivacyAccessedAPITypeReasons": ["C617.1"],
        }
    )
    manifest["NSPrivacyCollectedDataTypes"].append(
        {
            "NSPrivacyCollectedDataType": "NSPrivacyCollectedDataTypeEmailAddress",
            "NSPrivacyCollectedDataTypeLinked": True,
            "NSPrivacyCollectedDataTypeTracking": False,
            "NSPrivacyCollectedDataTypePurposes": [
                "NSPrivacyCollectedDataTypePurposeAppFunctionality"
            ],
        }
    )
    write_plist(app / "PrivacyInfo.xcprivacy", manifest, plistlib.FMT_XML)

    # Analytics: a new version that stops tracking, moves to another domain, and no longer
    # links the device ID to the user.
    analytics = app / "Frameworks" / "Analytics.framework"
    write_plist(
        analytics / "Info.plist",
        {"CFBundleIdentifier": "com.vendor.analytics", "CFBundleShortVersionString": "7.3.0"},
        plistlib.FMT_BINARY,
    )
    vendor = copy.deepcopy(ANALYTICS_MANIFEST)
    vendor["NSPrivacyTracking"] = False
    vendor["NSPrivacyTrackingDomains"] = ["t2.vendor.example"]
    vendor["NSPrivacyCollectedDataTypes"][0]["NSPrivacyCollectedDataTypeLinked"] = False
    write_plist(analytics / "PrivacyInfo.xcprivacy", vendor, plistlib.FMT_XML)

    # Alamofire leaves (with its listed-SDK finding), a Maps SDK with a manifest arrives.
    shutil.rmtree(app / "Frameworks" / "Alamofire.framework")
    maps = app / "Frameworks" / "Maps.framework"
    write_plist(
        maps / "Info.plist",
        {"CFBundleIdentifier": "com.vendor.maps", "CFBundleShortVersionString": "2.0"},
        plistlib.FMT_BINARY,
    )
    write_plist(maps / "PrivacyInfo.xcprivacy", MAPS_MANIFEST, plistlib.FMT_XML)
    (maps / "Maps").write_bytes(thin(imports=PLAIN_IMPORTS))

    # The crash reporter's resource bundle drops its manifest.
    (app / "Crash_Crash.bundle" / "PrivacyInfo.xcprivacy").unlink()

    # The widget starts reading file timestamps, with no manifest anywhere: a new finding.
    (app / "PlugIns" / "FocusWidget.appex" / "FocusWidget").write_bytes(
        thin(imports=[*PLAIN_IMPORTS, "_stat"])
    )
    return app


def inventory_of(source: Path) -> Inventory:
    with open_app_bundle(source) as app:
        return scan_bundle(app, source)


@pytest.fixture
def new_app(tmp_path: Path) -> Path:
    return build_new_app(tmp_path / "next")


@pytest.fixture
def changes(app_bundle: Path, new_app: Path) -> list[Change]:
    return diff_inventories(inventory_of(app_bundle), inventory_of(new_app)).changes


def of_kind(changes: list[Change], kind: ChangeKind) -> list[tuple[str, str, str | None]]:
    return [(c.op, c.key, c.component) for c in changes if c.kind == kind]


def test_every_change_kind_the_fixture_can_produce_is_produced(changes: list[Change]) -> None:
    # iOS has no permission list; that kind is exercised from JSON below.
    assert {c.kind for c in changes} == set(KINDS) - {"permissions"}


def test_changes_are_grouped_by_kind_in_the_documented_order(changes: list[Change]) -> None:
    positions = [KINDS.index(c.kind) for c in changes]
    assert positions == sorted(positions)


def test_identity_and_build_environment_are_field_level_changes(changes: list[Change]) -> None:
    identity = {c.key: (c.before, c.after) for c in changes if c.kind == "identity"}
    assert identity == {
        "name": ("Focus Timer", "Focus Timer Pro"),
        "version": ("1.4.0", "1.5.0"),
        "build": ("140", "150"),
    }
    assert all(c.op == "changed" and c.component is None for c in changes if c.kind == "identity")
    environment = {c.key: c.after for c in changes if c.kind == "build-environment"}
    assert environment == {"minimum_os": "17.0", "sdk": "iphoneos26.1", "toolchain": "2610"}


def test_purpose_strings_are_added_removed_or_reworded(changes: list[Change]) -> None:
    by_key = {c.key: c for c in changes if c.kind == "purpose-strings"}
    assert [(c.op, c.key) for c in changes if c.kind == "purpose-strings"] == [
        ("added", "NSLocationWhenInUseUsageDescription"),
        ("removed", "NSUserTrackingUsageDescription"),
        ("changed", "NSCameraUsageDescription"),
    ]
    assert by_key["NSLocationWhenInUseUsageDescription"].after == "Show cafes near you."
    assert by_key["NSUserTrackingUsageDescription"].before == "Used to measure ad campaigns."
    camera = by_key["NSCameraUsageDescription"]
    assert (camera.before, camera.after) == (
        "Scan paper notes into tasks.",
        "Scan paper notes and receipts into tasks.",
    )


def test_list_fields_change_one_element_at_a_time(changes: list[Change]) -> None:
    assert of_kind(changes, "background-modes") == [("added", "location", None)]
    assert of_kind(changes, "url-schemes") == [("added", "focuspro", None)]
    assert of_kind(changes, "queried-schemes") == [
        ("added", "todoist", None),
        ("removed", "things", None),
    ]
    location = next(c for c in changes if c.kind == "background-modes")
    assert (location.before, location.after) == (None, "location")


def test_ad_networks_and_encryption_are_scalar_changes(changes: list[Change]) -> None:
    (ads,) = [c for c in changes if c.kind == "ad-networks"]
    assert (ads.key, ads.before, ads.after) == ("ad_network_ids", 1, 2)
    (encryption,) = [c for c in changes if c.kind == "encryption"]
    assert (encryption.key, encryption.before, encryption.after) == (
        "uses_non_exempt_encryption",
        False,
        True,
    )


def test_components_are_added_removed_or_changed_by_path(changes: list[Change]) -> None:
    assert of_kind(changes, "components") == [
        ("added", "Focus.app/Frameworks/Maps.framework", "Focus.app/Frameworks/Maps.framework"),
        (
            "removed",
            "Focus.app/Frameworks/Alamofire.framework",
            "Focus.app/Frameworks/Alamofire.framework",
        ),
        (
            "changed",
            "Focus.app/Frameworks/Analytics.framework",
            "Focus.app/Frameworks/Analytics.framework",
        ),
    ]
    added, removed, changed = [c for c in changes if c.kind == "components"]
    assert added.after == {"kind": "framework", "identifier": "com.vendor.maps", "version": "2.0"}
    assert removed.before == {
        "kind": "framework",
        "identifier": "org.alamofire.Alamofire",
        "version": "5.10.2",
    }
    assert changed.before == {
        "kind": "framework",
        "identifier": "com.vendor.analytics",
        "version": "7.2.1",
    }
    assert changed.after == {
        "kind": "framework",
        "identifier": "com.vendor.analytics",
        "version": "7.3.0",
    }


def test_manifests_added_and_removed_bring_their_declarations_with_them(
    changes: list[Change],
) -> None:
    assert of_kind(changes, "privacy-manifests") == [
        (
            "removed",
            "Focus.app/Crash_Crash.bundle/PrivacyInfo.xcprivacy",
            "Focus.app/Crash_Crash.bundle",
        ),
        (
            "added",
            "Focus.app/Frameworks/Maps.framework/PrivacyInfo.xcprivacy",
            "Focus.app/Frameworks/Maps.framework",
        ),
    ]
    maps_data = [
        c
        for c in changes
        if c.kind == "collected-data" and c.component == "Focus.app/Frameworks/Maps.framework"
    ]
    assert [(c.op, c.key) for c in maps_data] == [
        ("added", "NSPrivacyCollectedDataTypePreciseLocation")
    ]
    assert maps_data[0].after == {
        "linked": True,
        "tracking": False,
        "purposes": ["NSPrivacyCollectedDataTypePurposeAppFunctionality"],
    }
    # The removed manifest declared tracking false; now nothing declares it at all.
    crash = [c for c in changes if c.component == "Focus.app/Crash_Crash.bundle"]
    assert [(c.kind, c.op, c.key, c.before, c.after) for c in crash] == [
        (
            "privacy-manifests",
            "removed",
            "Focus.app/Crash_Crash.bundle/PrivacyInfo.xcprivacy",
            "Focus.app/Crash_Crash.bundle/PrivacyInfo.xcprivacy",
            None,
        ),
        ("tracking", "changed", "tracking", False, None),
    ]


def test_tracking_flag_and_domains_are_separate_changes(changes: list[Change]) -> None:
    analytics = "Focus.app/Frameworks/Analytics.framework"
    tracking = [c for c in changes if c.kind == "tracking" and c.component == analytics]
    assert [(c.op, c.key, c.before, c.after) for c in tracking] == [
        ("changed", "tracking", True, False),
        ("added", "t2.vendor.example", None, "t2.vendor.example"),
        ("removed", "t.vendor.example", "t.vendor.example", None),
    ]


def test_collected_data_types_change_per_type(changes: list[Change]) -> None:
    device_id = next(
        c
        for c in changes
        if c.kind == "collected-data" and c.key == "NSPrivacyCollectedDataTypeDeviceID"
    )
    assert device_id.op == "changed"
    assert device_id.component == "Focus.app/Frameworks/Analytics.framework"
    assert device_id.before == {
        "linked": True,
        "tracking": True,
        "purposes": ["NSPrivacyCollectedDataTypePurposeThirdPartyAdvertising"],
    }
    assert device_id.after == {
        "linked": False,
        "tracking": True,
        "purposes": ["NSPrivacyCollectedDataTypePurposeThirdPartyAdvertising"],
    }
    email = next(
        c
        for c in changes
        if c.kind == "collected-data" and c.key == "NSPrivacyCollectedDataTypeEmailAddress"
    )
    assert (email.op, email.component) == ("added", "Focus.app")


def test_accessed_api_categories_change_per_category_with_their_reasons(
    changes: list[Change],
) -> None:
    apis = [c for c in changes if c.kind == "accessed-apis"]
    assert [(c.op, c.key, c.component, c.before, c.after) for c in apis] == [
        (
            "added",
            "NSPrivacyAccessedAPICategoryFileTimestamp",
            "Focus.app",
            None,
            ["C617.1"],
        ),
        (
            "changed",
            "NSPrivacyAccessedAPICategoryUserDefaults",
            "Focus.app",
            ["CA92.1"],
            ["CA92.1", "1C8F.1"],
        ),
    ]


def test_findings_appear_and_resolve_by_what_they_are_about(changes: list[Change]) -> None:
    findings = [c for c in changes if c.kind == "findings"]
    assert [(c.op, c.key, c.component) for c in findings] == [
        ("added", "required-reason-api-undeclared", "Focus.app/PlugIns/FocusWidget.appex"),
        ("removed", "required-reason-api-undeclared", "Focus.app"),
        ("removed", "listed-sdk-without-manifest", "Focus.app/Frameworks/Alamofire.framework"),
    ]
    appeared, resolved, alamofire = findings
    assert isinstance(appeared.after, dict)
    assert appeared.after["category"] == "NSPrivacyAccessedAPICategoryFileTimestamp"
    assert appeared.after["symbols"] == ["_stat"]
    assert appeared.before is None
    assert isinstance(resolved.before, dict)
    assert resolved.before["manifest"] == "Focus.app/PrivacyInfo.xcprivacy"
    assert isinstance(alamofire.before, dict) and alamofire.before["sdk"] == "Alamofire"
    # The nested-manifest finding on the package product is on both sides: not a change.
    assert all(c.key != "manifest-in-nested-resource-bundle" for c in findings)


def test_a_finding_whose_wording_changes_is_the_same_finding(app_bundle: Path) -> None:
    old = inventory_of(app_bundle)
    new = copy.deepcopy(old)
    new.findings[0].message = "reworded by a newer scan"
    new.findings[0].symbols.append("_lstat")
    assert diff_inventories(old, new).changes == []


def test_warnings_are_not_diffed(app_bundle: Path) -> None:
    old = inventory_of(app_bundle)
    new = copy.deepcopy(old)
    new.warnings.append("something the scanner could not read")
    assert diff_inventories(old, new).changes == []


def test_permissions_change_one_element_at_a_time(app_bundle: Path) -> None:
    old = inventory_of(app_bundle)
    data = old.to_dict()
    data["app"]["permissions"] = ["android.permission.CAMERA"]
    changes = diff_inventories(old, Inventory.from_dict(data)).changes
    assert [(c.kind, c.op, c.key, c.after) for c in changes] == [
        ("permissions", "added", "android.permission.CAMERA", "android.permission.CAMERA")
    ]


def test_an_inventory_against_itself_has_no_changes(app_bundle: Path, ipa_file: Path) -> None:
    diff = diff_inventories(inventory_of(app_bundle), inventory_of(ipa_file))
    assert diff.changes == []
    assert diff.platform == "ios"
    assert (diff.old.source, diff.new.source) == (str(app_bundle), str(ipa_file))


def test_a_renamed_app_bundle_compares_its_contents(app_bundle: Path, tmp_path: Path) -> None:
    renamed = tmp_path / "white-label" / "FocusPro.app"
    shutil.copytree(app_bundle, renamed)
    old, new = inventory_of(app_bundle), inventory_of(renamed)
    assert {c.path for c in new.components} != {c.path for c in old.components}
    assert diff_inventories(old, new).changes == []

    # With one bundle gone from the renamed copy, the change names the path as it is there.
    shutil.rmtree(renamed / "Frameworks" / "Alamofire.framework")
    changes = diff_inventories(old, inventory_of(renamed)).changes
    assert [(c.kind, c.op, c.key) for c in changes] == [
        ("components", "removed", "Focus.app/Frameworks/Alamofire.framework"),
        ("findings", "removed", "listed-sdk-without-manifest"),
    ]


def test_the_sides_name_the_builds(app_bundle: Path, new_app: Path) -> None:
    diff = diff_inventories(inventory_of(app_bundle), inventory_of(new_app))
    assert (diff.old.name, diff.old.version, diff.old.build) == ("Focus Timer", "1.4.0", "140")
    assert (diff.new.name, diff.new.version, diff.new.build) == ("Focus Timer Pro", "1.5.0", "150")
    assert diff.old.identifier == diff.new.identifier == "com.example.focus"
    assert diff.schema_version == SCHEMA_VERSION


def test_platforms_and_schema_versions_must_match(app_bundle: Path) -> None:
    old = inventory_of(app_bundle)
    android = copy.deepcopy(old)
    android.platform = "android"
    with pytest.raises(DiffError, match="cannot compare an ios build with an android build"):
        diff_inventories(old, android)
    older = copy.deepcopy(old)
    older.schema_version = 2
    with pytest.raises(DiffError, match=f"schema versions {SCHEMA_VERSION} and 2"):
        diff_inventories(old, older)


def test_diff_serialises_to_json(app_bundle: Path, new_app: Path) -> None:
    import json

    data = json.loads(
        json.dumps(diff_inventories(inventory_of(app_bundle), inventory_of(new_app)).to_dict())
    )
    assert set(data) == {"platform", "old", "new", "changes", "schema_version"}
    assert data["old"]["version"] == "1.4.0"
    assert set(data["changes"][0]) == {"kind", "op", "key", "before", "after", "component"}
    assert data["changes"][0] == {
        "kind": "identity",
        "op": "changed",
        "key": "name",
        "before": "Focus Timer",
        "after": "Focus Timer Pro",
        "component": None,
    }


def test_text_output_spells_out_a_data_type_whose_purposes_changed(app_bundle: Path) -> None:
    from preflight.render import render_diff_text

    old = inventory_of(app_bundle)
    new = copy.deepcopy(old)
    manifest = new.components[0].privacy_manifest
    assert manifest is not None
    manifest.collected_data_types[0].purposes.append("NSPrivacyCollectedDataTypePurposeAnalytics")
    text = render_diff_text(diff_inventories(old, new))
    assert (
        "  Focus.app  changed NSPrivacyCollectedDataTypeCrashData: purposes "
        "NSPrivacyCollectedDataTypePurposeAppFunctionality -> "
        "NSPrivacyCollectedDataTypePurposeAppFunctionality, "
        "NSPrivacyCollectedDataTypePurposeAnalytics"
    ) in text.splitlines()
