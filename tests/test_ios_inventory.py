from __future__ import annotations

import json
import zipfile
from collections.abc import Callable
from pathlib import Path

import pytest

from preflight.ios import ArchiveError, open_app_bundle, scan_bundle
from preflight.model import Inventory


def inventory_of(source: Path) -> Inventory:
    with open_app_bundle(source) as app:
        return scan_bundle(app, source)


def test_app_fields_come_from_info_plist(app_bundle: Path) -> None:
    app = inventory_of(app_bundle).app
    assert app.identifier == "com.example.focus"
    assert app.name == "Focus Timer"  # display name wins over CFBundleName
    assert (app.version, app.build) == ("1.4.0", "140")
    assert (app.minimum_os, app.sdk, app.toolchain) == ("16.0", "iphoneos26.0", "2600")
    assert app.purpose_strings == {
        "NSCameraUsageDescription": "Scan paper notes into tasks.",
        "NSUserTrackingUsageDescription": "Used to measure ad campaigns.",
    }
    assert app.background_modes == ["remote-notification"]
    assert app.url_schemes == ["focus", "focus-timer"]
    assert app.queried_schemes == ["things"]
    assert app.ad_network_ids == 1
    assert app.uses_non_exempt_encryption is False


def test_every_embedded_bundle_becomes_a_component(app_bundle: Path) -> None:
    inventory = inventory_of(app_bundle)
    by_path = {c.path: c for c in inventory.components}
    assert set(by_path) == {
        "Focus.app",
        "Focus.app/Frameworks/Analytics.framework",
        "Focus.app/Frameworks/Legacy.framework",
        "Focus.app/Frameworks/libswiftCore.dylib",
        "Focus.app/PlugIns/FocusWidget.appex",
        "Focus.app/Crash_Crash.bundle",
    }
    assert by_path["Focus.app"].kind == "app"
    analytics = by_path["Focus.app/Frameworks/Analytics.framework"]
    assert (analytics.kind, analytics.identifier, analytics.version) == (
        "framework",
        "com.vendor.analytics",
        "7.2.1",
    )
    assert by_path["Focus.app/Frameworks/libswiftCore.dylib"].kind == "dylib"
    assert by_path["Focus.app/PlugIns/FocusWidget.appex"].kind == "extension"
    assert by_path["Focus.app/Crash_Crash.bundle"].kind == "resource_bundle"


def test_privacy_manifests_are_parsed_per_component(app_bundle: Path) -> None:
    inventory = inventory_of(app_bundle)
    by_path = {c.path: c for c in inventory.components}

    app_manifest = by_path["Focus.app"].privacy_manifest
    assert app_manifest is not None
    assert app_manifest.path == "Focus.app/PrivacyInfo.xcprivacy"
    assert app_manifest.tracking is False
    assert [d.type for d in app_manifest.collected_data_types] == [
        "NSPrivacyCollectedDataTypeCrashData"
    ]
    assert app_manifest.accessed_api_types[0].reasons == ["CA92.1"]

    sdk_manifest = by_path["Focus.app/Frameworks/Analytics.framework"].privacy_manifest
    assert sdk_manifest is not None
    assert sdk_manifest.tracking is True
    assert sdk_manifest.tracking_domains == ["t.vendor.example"]
    device_id = sdk_manifest.collected_data_types[0]
    assert (device_id.linked, device_id.tracking) == (True, True)
    assert device_id.purposes == ["NSPrivacyCollectedDataTypePurposeThirdPartyAdvertising"]

    assert by_path["Focus.app/Crash_Crash.bundle"].privacy_manifest is not None
    assert by_path["Focus.app/PlugIns/FocusWidget.appex"].privacy_manifest is None
    assert by_path["Focus.app/Frameworks/libswiftCore.dylib"].privacy_manifest is None


def test_missing_info_plist_is_a_warning_not_a_failure(app_bundle: Path) -> None:
    inventory = inventory_of(app_bundle)
    legacy = next(c for c in inventory.components if c.name == "Legacy.framework")
    assert legacy.identifier is None and legacy.version is None
    assert any("Legacy.framework" in w and "Info.plist" in w for w in inventory.warnings)


def test_corrupt_plist_is_reported_and_skipped(app_bundle: Path) -> None:
    (app_bundle / "PlugIns" / "FocusWidget.appex" / "Info.plist").write_bytes(b"\x00not a plist")
    inventory = inventory_of(app_bundle)
    widget = next(c for c in inventory.components if c.name == "FocusWidget.appex")
    assert widget.identifier is None
    assert any("FocusWidget.appex/Info.plist" in w for w in inventory.warnings)


def test_ipa_and_xcarchive_give_the_same_inventory_as_the_app(
    app_bundle: Path, ipa_file: Path, xcarchive_dir: Path
) -> None:
    reference = inventory_of(app_bundle).to_dict()
    for source in (ipa_file, xcarchive_dir):
        other = inventory_of(source).to_dict()
        assert other.pop("source") == str(source)
        reference.pop("source", None)
        assert other == reference


def test_ipa_is_unpacked_to_a_temporary_place_that_is_removed(ipa_file: Path) -> None:
    with open_app_bundle(ipa_file) as app:
        unpacked = app
        assert (unpacked / "Info.plist").is_file()
    assert not unpacked.exists()


def _stray_text_file(root: Path) -> Path:
    path = root / "notes.txt"
    path.write_text("hello")
    return path


def _not_really_a_zip(root: Path) -> Path:
    path = root / "Broken.ipa"
    path.write_bytes(b"PK\x03\x04 nope")
    return path


def _empty_xcarchive(root: Path) -> Path:
    path = root / "Empty.xcarchive"
    path.mkdir()
    return path


@pytest.mark.parametrize("make_bad", [_stray_text_file, _not_really_a_zip, _empty_xcarchive])
def test_unrecognised_inputs_raise_archive_error(
    tmp_path: Path, make_bad: Callable[[Path], Path]
) -> None:
    source = make_bad(tmp_path)
    with pytest.raises(ArchiveError), open_app_bundle(source):
        pass


def test_ipa_with_two_apps_is_rejected(tmp_path: Path) -> None:
    ipa = tmp_path / "Two.ipa"
    with zipfile.ZipFile(ipa, "w") as archive:
        archive.writestr("Payload/A.app/Info.plist", "<plist/>")
        archive.writestr("Payload/B.app/Info.plist", "<plist/>")
    with pytest.raises(ArchiveError, match="exactly one .app"), open_app_bundle(ipa):
        pass


def test_inventory_serialises_to_json(app_bundle: Path) -> None:
    data = json.loads(json.dumps(inventory_of(app_bundle).to_dict()))
    assert data["platform"] == "ios"
    assert data["schema_version"] == 1
    assert data["app"]["identifier"] == "com.example.focus"
    assert {c["kind"] for c in data["components"]} == {
        "app",
        "framework",
        "dylib",
        "extension",
        "resource_bundle",
    }
