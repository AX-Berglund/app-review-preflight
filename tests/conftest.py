"""Synthetic iOS artefacts: an .app directory, the same app as an .ipa and as an .xcarchive.

Built from plists and hand-assembled Mach-O bytes at test time rather than committed as
binaries, so every byte is readable in the test source and nothing in the repository is a
black box. The app is arranged so that each situation the checks distinguish occurs once:

- ``Focus.app/Focus`` (fat, arm64 + arm64e) uses the user-defaults category, which the
  app's manifest declares, and the file-timestamp category, which it does not.
- ``Analytics.framework`` uses the system-boot-time category and its own manifest declares
  it: covered.
- ``Alamofire.framework`` is on Apple's SDK list and ships no manifest.
- ``Net_-5D3F0A1C_PackageProduct.framework`` is a Swift package Xcode linked dynamically:
  it uses the disk-space category, and the package's manifest, which declares it, sits in
  ``Net_Net.bundle`` inside the framework rather than at the framework root.
- ``Lottie_-7B2E0C4A91D35F68_PackageProduct.framework`` is a listed SDK linked the same way:
  no manifest at the framework root, the package's manifest in ``Lottie_Lottie.bundle``
  inside it, and no required-reason API use of its own.
- ``Legacy.framework`` has no Info.plist and a truncated binary; ``libswiftCore.dylib`` is a
  truncated binary too. Both must become warnings, not failures.
- ``FocusWidget.appex`` has a clean binary with nothing to report.
- ``Watch/FocusWatch.app`` is the embedded watchOS app: no manifest of its own, and a binary
  that uses the user-defaults category. The phone app's declaration does not speak for it.
- ``Crash_Crash.bundle`` is a resource bundle with a manifest and no code.
"""

from __future__ import annotations

import plistlib
import shutil
import zipfile
from pathlib import Path

import pytest

from macho_builder import CPU_SUBTYPE_ARM64E, fat, thin

APP_INFO = {
    "CFBundleIdentifier": "com.example.focus",
    "CFBundleExecutable": "Focus",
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

WATCH_INFO = {
    "CFBundleIdentifier": "com.example.focus.watchkitapp",
    "CFBundleExecutable": "FocusWatch",
    "CFBundleName": "FocusWatch",
    "CFBundleShortVersionString": "1.4.0",
    "CFBundleVersion": "140",
    "MinimumOSVersion": "9.0",
    "DTSDKName": "watchos26.0",
    "WKApplication": True,
    "NSMotionUsageDescription": "Count focus sessions by wrist movement.",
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


NET_MANIFEST = {
    "NSPrivacyTracking": False,
    "NSPrivacyAccessedAPITypes": [
        {
            "NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategoryDiskSpace",
            "NSPrivacyAccessedAPITypeReasons": ["E174.1"],
        }
    ],
}


def write_plist(path: Path, data: dict[str, object], fmt: plistlib.PlistFormat) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(plistlib.dumps(data, fmt=fmt))


# What each executable imports. Only the required-reason symbols matter to the checks; the
# rest is there so the binaries look like code and not like a list of test inputs.
APP_IMPORTS = ["_objc_msgSend", "_OBJC_CLASS_$_NSUserDefaults", "_stat", "_fstat", "_malloc"]
APP_SELECTORS = ["init", "viewDidLoad", "standardUserDefaults"]
ANALYTICS_IMPORTS = ["_objc_msgSend", "_mach_absolute_time", "_dispatch_async"]
NET_IMPORTS = ["_objc_msgSend", "_statfs", "_dispatch_async"]
WATCH_IMPORTS = ["_objc_msgSend", "_OBJC_CLASS_$_NSUserDefaults", "_malloc"]
PLAIN_IMPORTS = ["_objc_msgSend", "_malloc", "_free"]

TRUNCATED_MACHO = b"\xcf\xfa\xed\xfe"  # the right magic and nothing after it


def build_app(root: Path) -> Path:
    app = root / "Focus.app"
    write_plist(app / "Info.plist", APP_INFO, plistlib.FMT_BINARY)
    write_plist(app / "PrivacyInfo.xcprivacy", APP_MANIFEST, plistlib.FMT_XML)
    (app / "Focus").write_bytes(
        fat(
            [
                thin(imports=APP_IMPORTS, selectors=APP_SELECTORS),
                thin(imports=APP_IMPORTS, selectors=APP_SELECTORS, cpusubtype=CPU_SUBTYPE_ARM64E),
            ]
        )
    )

    analytics = app / "Frameworks" / "Analytics.framework"
    write_plist(
        analytics / "Info.plist",
        {"CFBundleIdentifier": "com.vendor.analytics", "CFBundleShortVersionString": "7.2.1"},
        plistlib.FMT_BINARY,
    )
    write_plist(analytics / "PrivacyInfo.xcprivacy", ANALYTICS_MANIFEST, plistlib.FMT_XML)
    (analytics / "Analytics").write_bytes(thin(imports=ANALYTICS_IMPORTS))

    # On Apple's list of SDKs that must ship a privacy manifest, shipped without one.
    alamofire = app / "Frameworks" / "Alamofire.framework"
    write_plist(
        alamofire / "Info.plist",
        {"CFBundleIdentifier": "org.alamofire.Alamofire", "CFBundleShortVersionString": "5.10.2"},
        plistlib.FMT_BINARY,
    )
    (alamofire / "Alamofire").write_bytes(thin(imports=PLAIN_IMPORTS))

    # A Swift package linked dynamically. Xcode names the framework after the product and a
    # hash, and copies the package's resources, privacy manifest included, into a bundle
    # inside it: the framework root has no manifest of its own.
    net = app / "Frameworks" / "Net_-5D3F0A1C_PackageProduct.framework"
    write_plist(
        net / "Info.plist",
        {"CFBundleIdentifier": "Net--5D3F0A1C-PackageProduct", "CFBundleShortVersionString": "1.0"},
        plistlib.FMT_BINARY,
    )
    (net / "Net_-5D3F0A1C_PackageProduct").write_bytes(thin(imports=NET_IMPORTS))
    write_plist(
        net / "Net_Net.bundle" / "Info.plist",
        {"CFBundleIdentifier": "Net-Net-resources"},
        plistlib.FMT_XML,
    )
    write_plist(net / "Net_Net.bundle" / "PrivacyInfo.xcprivacy", NET_MANIFEST, plistlib.FMT_XML)

    # A listed SDK linked as a dynamic package product: the name the list knows is in front
    # of the hash, and the only manifest is the package's, one level down.
    lottie = app / "Frameworks" / "Lottie_-7B2E0C4A91D35F68_PackageProduct.framework"
    write_plist(
        lottie / "Info.plist",
        {
            "CFBundleIdentifier": "Lottie--7B2E0C4A91D35F68-PackageProduct",
            "CFBundleShortVersionString": "4.5.2",
        },
        plistlib.FMT_BINARY,
    )
    (lottie / "Lottie_-7B2E0C4A91D35F68_PackageProduct").write_bytes(thin(imports=PLAIN_IMPORTS))
    write_plist(
        lottie / "Lottie_Lottie.bundle" / "Info.plist",
        {"CFBundleIdentifier": "Lottie-Lottie-resources"},
        plistlib.FMT_XML,
    )
    write_plist(
        lottie / "Lottie_Lottie.bundle" / "PrivacyInfo.xcprivacy",
        {"NSPrivacyTracking": False, "NSPrivacyAccessedAPITypes": []},
        plistlib.FMT_XML,
    )

    (app / "Frameworks" / "libswiftCore.dylib").write_bytes(TRUNCATED_MACHO)

    # A framework without an Info.plist and with a truncated binary: warnings, not a crash.
    (app / "Frameworks" / "Legacy.framework").mkdir(parents=True)
    (app / "Frameworks" / "Legacy.framework" / "Legacy").write_bytes(TRUNCATED_MACHO)

    widget = app / "PlugIns" / "FocusWidget.appex"
    write_plist(
        widget / "Info.plist",
        {"CFBundleIdentifier": "com.example.focus.widget", "CFBundleShortVersionString": "1.4.0"},
        plistlib.FMT_XML,
    )
    (widget / "FocusWidget").write_bytes(thin(imports=PLAIN_IMPORTS))

    # The watchOS app Xcode embeds under Watch/: an app of its own, with its own (here
    # absent) privacy manifest, whose executable the phone app's manifest does not cover.
    watch = app / "Watch" / "FocusWatch.app"
    write_plist(watch / "Info.plist", WATCH_INFO, plistlib.FMT_BINARY)
    (watch / "FocusWatch").write_bytes(thin(imports=WATCH_IMPORTS))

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
