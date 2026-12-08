"""Synthetic iOS artefacts: an .app directory, the same app as an .ipa and as an .xcarchive.

Built from plists at test time rather than committed as binaries, so every byte is
readable in the test source and nothing in the repository is a black box.
"""

from __future__ import annotations

import plistlib
import shutil
import zipfile
from pathlib import Path

import pytest

APP_INFO = {
    "CFBundleIdentifier": "com.example.focus",
    "CFBundleName": "Focus",
    "CFBundleDisplayName": "Focus Timer",
    "CFBundleShortVersionString": "1.4.0",
    "CFBundleVersion": "140",
    "MinimumOSVersion": "16.0",
    "DTSDKName": "iphoneos26.0",
    "DTXcode": "2600",
    "NSCameraUsageDescription": "Scan paper notes into tasks.",
    "NSUserTrackingUsageDescription": "Used to measure ad campaigns.",
    "ITSAppUsesNonExemptEncryption": False,
    "UIBackgroundModes": ["remote-notification"],
    "CFBundleURLTypes": [{"CFBundleURLSchemes": ["focus", "focus-timer"]}],
    "LSApplicationQueriesSchemes": ["things"],
    "SKAdNetworkItems": [{"SKAdNetworkIdentifier": "cstr6suwn9.skadnetwork"}],
}

APP_MANIFEST = {
    "NSPrivacyTracking": False,
    "NSPrivacyTrackingDomains": [],
    "NSPrivacyCollectedDataTypes": [
        {
            "NSPrivacyCollectedDataType": "NSPrivacyCollectedDataTypeCrashData",
            "NSPrivacyCollectedDataTypeLinked": False,
            "NSPrivacyCollectedDataTypeTracking": False,
            "NSPrivacyCollectedDataTypePurposes": [
                "NSPrivacyCollectedDataTypePurposeAppFunctionality"
            ],
        }
    ],
    "NSPrivacyAccessedAPITypes": [
        {
            "NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategoryUserDefaults",
            "NSPrivacyAccessedAPITypeReasons": ["CA92.1"],
        }
    ],
}

ANALYTICS_MANIFEST = {
    "NSPrivacyTracking": True,
    "NSPrivacyTrackingDomains": ["t.vendor.example"],
    "NSPrivacyCollectedDataTypes": [
        {
            "NSPrivacyCollectedDataType": "NSPrivacyCollectedDataTypeDeviceID",
            "NSPrivacyCollectedDataTypeLinked": True,
            "NSPrivacyCollectedDataTypeTracking": True,
            "NSPrivacyCollectedDataTypePurposes": [
                "NSPrivacyCollectedDataTypePurposeThirdPartyAdvertising"
            ],
        }
    ],
    "NSPrivacyAccessedAPITypes": [
        {
            "NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategorySystemBootTime",
            "NSPrivacyAccessedAPITypeReasons": ["35F9.1"],
        }
    ],
}


def write_plist(path: Path, data: dict[str, object], fmt: plistlib.PlistFormat) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(plistlib.dumps(data, fmt=fmt))


def build_app(root: Path) -> Path:
    app = root / "Focus.app"
    write_plist(app / "Info.plist", APP_INFO, plistlib.FMT_BINARY)
    write_plist(app / "PrivacyInfo.xcprivacy", APP_MANIFEST, plistlib.FMT_XML)

    analytics = app / "Frameworks" / "Analytics.framework"
    write_plist(
        analytics / "Info.plist",
        {"CFBundleIdentifier": "com.vendor.analytics", "CFBundleShortVersionString": "7.2.1"},
        plistlib.FMT_BINARY,
    )
    write_plist(analytics / "PrivacyInfo.xcprivacy", ANALYTICS_MANIFEST, plistlib.FMT_XML)

    (app / "Frameworks" / "libswiftCore.dylib").write_bytes(b"\xcf\xfa\xed\xfe")

    # A framework without an Info.plist: must produce a warning, not a crash.
    (app / "Frameworks" / "Legacy.framework").mkdir(parents=True)
    (app / "Frameworks" / "Legacy.framework" / "Legacy").write_bytes(b"\xcf\xfa\xed\xfe")

    widget = app / "PlugIns" / "FocusWidget.appex"
    write_plist(
        widget / "Info.plist",
        {"CFBundleIdentifier": "com.example.focus.widget", "CFBundleShortVersionString": "1.4.0"},
        plistlib.FMT_XML,
    )

    # Static SDKs distributed via SwiftPM ship their manifest in a resource bundle.
    crash = app / "Crash_Crash.bundle"
    write_plist(
        crash / "Info.plist",
        {"CFBundleIdentifier": "com.vendor.crash.resources"},
        plistlib.FMT_XML,
    )
    write_plist(
        crash / "PrivacyInfo.xcprivacy",
        {"NSPrivacyTracking": False, "NSPrivacyAccessedAPITypes": []},
        plistlib.FMT_XML,
    )
    return app


@pytest.fixture
def app_bundle(tmp_path: Path) -> Path:
    return build_app(tmp_path / "build")


@pytest.fixture
def ipa_file(tmp_path: Path, app_bundle: Path) -> Path:
    ipa = tmp_path / "Focus.ipa"
    with zipfile.ZipFile(ipa, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(app_bundle.rglob("*")):
            arcname = Path("Payload") / path.relative_to(app_bundle.parent)
            if path.is_dir():
                archive.writestr(f"{arcname}/", "")
            else:
                archive.write(path, arcname)
    return ipa


@pytest.fixture
def xcarchive_dir(tmp_path: Path, app_bundle: Path) -> Path:
    archive = tmp_path / "Focus.xcarchive"
    shutil.copytree(app_bundle, archive / "Products" / "Applications" / app_bundle.name)
    write_plist(archive / "Info.plist", {"Name": "Focus"}, plistlib.FMT_XML)
    return archive
