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
        "Focus.app/Frameworks/Alamofire.framework",
        "Focus.app/Frameworks/Analytics.framework",
        "Focus.app/Frameworks/Legacy.framework",
        "Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework",
        "Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework/Lottie_Lottie.bundle",
        "Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework",
        "Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework/Net_Net.bundle",
        "Focus.app/Frameworks/libswiftCore.dylib",
        "Focus.app/PlugIns/FocusWidget.appex",
        "Focus.app/Watch/FocusWatch.app",
        "Focus.app/Crash_Crash.bundle",
    }
    assert by_path["Focus.app"].kind == "app"
    watch = by_path["Focus.app/Watch/FocusWatch.app"]
    assert (watch.kind, watch.identifier, watch.version) == (
        "embedded_app",
        "com.example.focus.watchkitapp",
        "1.4.0",
    )
    assert inventory.components[1] is watch  # right after the app it is embedded in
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
    assert by_path["Focus.app/Watch/FocusWatch.app"].privacy_manifest is None
    assert by_path["Focus.app/Frameworks/libswiftCore.dylib"].privacy_manifest is None


def test_every_executable_is_read_and_bundles_without_code_have_no_binary(
    app_bundle: Path,
) -> None:
    by_path = {c.path: c for c in inventory_of(app_bundle).components}

    main = by_path["Focus.app"].binary
    assert main is not None
    assert main.path == "Focus.app/Focus"
    assert main.architectures == ["arm64", "arm64e"]  # a fat binary, both slices read
    assert (main.imported_symbols, main.selectors) == (5, 3)

    analytics = by_path["Focus.app/Frameworks/Analytics.framework"].binary
    assert analytics is not None
    assert analytics.path == "Focus.app/Frameworks/Analytics.framework/Analytics"
    assert analytics.architectures == ["arm64"]

    widget = by_path["Focus.app/PlugIns/FocusWidget.appex"].binary
    assert widget is not None and widget.path.endswith("FocusWidget.appex/FocusWidget")

    watch = by_path["Focus.app/Watch/FocusWatch.app"].binary
    assert watch is not None and watch.path == "Focus.app/Watch/FocusWatch.app/FocusWatch"

    assert by_path["Focus.app/Crash_Crash.bundle"].binary is None  # resources only
    assert by_path["Focus.app/Frameworks/Legacy.framework"].binary is None  # unreadable
    assert by_path["Focus.app/Frameworks/libswiftCore.dylib"].binary is None  # unreadable


def test_required_reason_api_use_is_attributed_to_the_binary_that_imports_it(
    app_bundle: Path,
) -> None:
    by_path = {c.path: c for c in inventory_of(app_bundle).components}
    main = by_path["Focus.app"].binary
    assert main is not None
    assert [(u.type, u.symbols, u.selectors) for u in main.required_reason_apis] == [
        ("NSPrivacyAccessedAPICategoryFileTimestamp", ["_fstat", "_stat"], []),
        ("NSPrivacyAccessedAPICategoryUserDefaults", ["_OBJC_CLASS_$_NSUserDefaults"], []),
    ]
    analytics = by_path["Focus.app/Frameworks/Analytics.framework"].binary
    assert analytics is not None
    assert [u.type for u in analytics.required_reason_apis] == [
        "NSPrivacyAccessedAPICategorySystemBootTime"
    ]
    alamofire = by_path["Focus.app/Frameworks/Alamofire.framework"].binary
    assert alamofire is not None and alamofire.required_reason_apis == []


def test_findings_name_the_undeclared_category_and_the_bare_listed_sdk(app_bundle: Path) -> None:
    findings = inventory_of(app_bundle).findings
    assert [f.kind for f in findings] == [
        "required-reason-api-undeclared",
        "required-reason-api-undeclared",
        "manifest-in-nested-resource-bundle",
        "listed-sdk-without-manifest",
        "listed-sdk-manifest-in-nested-resource-bundle",
    ]

    timestamp, watch, nested, alamofire, lottie = findings
    assert timestamp.binary == "Focus.app/Focus"
    assert timestamp.category == "NSPrivacyAccessedAPICategoryFileTimestamp"
    assert timestamp.symbols == ["_fstat", "_stat"]
    assert timestamp.manifest == "Focus.app/PrivacyInfo.xcprivacy"
    assert timestamp.source.startswith("https://developer.apple.com/documentation/")
    # The app uses UserDefaults too, declared with CA92.1: no finding for its binary.
    assert all(f.binary != "Focus.app/Focus" or f.category != watch.category for f in findings)

    # The watch app uses UserDefaults as well, and the phone app's declaration is not its own.
    assert watch.component == "Focus.app/Watch/FocusWatch.app"
    assert watch.binary == "Focus.app/Watch/FocusWatch.app/FocusWatch"
    assert watch.category == "NSPrivacyAccessedAPICategoryUserDefaults"
    assert watch.manifest is None
    assert watch.message.endswith("no privacy manifest in Focus.app/Watch/FocusWatch.app covers it")
    # Analytics uses SystemBootTime and its own manifest declares it: covered.
    assert all("Analytics" not in f.component for f in findings)

    # The dynamically linked package declares its disk-space use one level down.
    assert nested.component == "Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework"
    assert nested.category == "NSPrivacyAccessedAPICategoryDiskSpace"
    assert nested.manifest is None
    assert nested.declared_in == [
        "Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework/Net_Net.bundle/PrivacyInfo.xcprivacy"
    ]

    assert alamofire.component == "Focus.app/Frameworks/Alamofire.framework"
    assert alamofire.sdk == "Alamofire"
    assert alamofire.manifest is None
    assert alamofire.source == "https://developer.apple.com/support/third-party-SDK-requirements/"

    # The listed SDK linked as a package product is matched by the name in front of the hash,
    # and its manifest one level down is the lower grade, not a missing manifest.
    assert (
        lottie.component == "Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework"
    )
    assert (lottie.sdk, lottie.manifest) == ("Lottie", None)
    assert lottie.declared_in == [f"{lottie.component}/Lottie_Lottie.bundle/PrivacyInfo.xcprivacy"]


def test_unreadable_binaries_are_warnings_not_failures(app_bundle: Path) -> None:
    warnings = inventory_of(app_bundle).warnings
    unreadable = [w for w in warnings if "unreadable binary" in w]
    assert len(unreadable) == 2
    assert any("Legacy.framework/Legacy" in w for w in unreadable)
    assert any("libswiftCore.dylib" in w and "too short" in w for w in unreadable)


def test_bundle_without_its_executable_is_a_warning(app_bundle: Path) -> None:
    (app_bundle / "Frameworks" / "Analytics.framework" / "Analytics").unlink()
    inventory = inventory_of(app_bundle)
    analytics = next(c for c in inventory.components if c.name == "Analytics.framework")
    assert analytics.binary is None
    assert any("Analytics.framework: no executable Analytics" in w for w in inventory.warnings)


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
    assert data["schema_version"] == 5
    assert data["app"]["identifier"] == "com.example.focus"
    assert {c["kind"] for c in data["components"]} == {
        "app",
        "embedded_app",
        "framework",
        "dylib",
        "extension",
        "resource_bundle",
    }
    assert data["components"][0]["binary"]["architectures"] == ["arm64", "arm64e"]
    assert data["components"][0]["binary"]["required_reason_apis"][0]["symbols"] == [
        "_fstat",
        "_stat",
    ]
    assert [f["kind"] for f in data["findings"]] == [
        "required-reason-api-undeclared",
        "required-reason-api-undeclared",
        "manifest-in-nested-resource-bundle",
        "listed-sdk-without-manifest",
        "listed-sdk-manifest-in-nested-resource-bundle",
    ]
    assert data["findings"][0]["declared_in"] == []
    assert len(data["findings"][2]["declared_in"]) == 1
    assert data["findings"][3]["manifest"] is None
    assert len(data["findings"][4]["declared_in"]) == 1
