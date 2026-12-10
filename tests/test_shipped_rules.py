"""The shipped rules: their provenance, and a positive and a negative case for each.

Every rule runs on the synthetic app and on a copy of it changed so that the rule's subject
appears or disappears. No second fixture is committed; each change sits next to the verdict
it is expected to produce or remove.
"""

from __future__ import annotations

import copy
import plistlib
import shutil
from datetime import date
from pathlib import Path

from conftest import APP_INFO, APP_MANIFEST, write_plist
from preflight.ios import open_app_bundle, scan_bundle
from preflight.model import Inventory
from preflight.rules import SEVERITIES, Verdict, builtin_rules, check

EXPECTED = {
    "required-reason-api-undeclared": "blocker",
    "listed-sdk-without-manifest": "blocker",
    "tracking-without-usage-description": "blocker",
    "nested-manifest-next-to-executable": "warning",
    "tracking-domains-without-tracking": "warning",
    "purpose-string-placeholder": "warning",
    "nested-manifest-in-framework": "question",
    "listed-sdk-manifest-nested": "question",
    "encryption-export-undeclared": "question",
    "background-mode-declared": "question",
}

ALAMOFIRE = "Focus.app/Frameworks/Alamofire.framework"
ANALYTICS = "Focus.app/Frameworks/Analytics.framework"
LOTTIE = "Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework"
NET = "Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework"
WATCH = "Focus.app/Watch/FocusWatch.app"

FILE_TIMESTAMP = {
    "NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategoryFileTimestamp",
    "NSPrivacyAccessedAPITypeReasons": ["C617.1"],
}
USER_DEFAULTS = {
    "NSPrivacyAccessedAPIType": "NSPrivacyAccessedAPICategoryUserDefaults",
    "NSPrivacyAccessedAPITypeReasons": ["CA92.1"],
}


def inventory_of(source: Path) -> Inventory:
    with open_app_bundle(source) as app:
        return scan_bundle(app, source)


def verdicts(app: Path, rule_id: str) -> list[Verdict]:
    report = check(inventory_of(app), builtin_rules())
    return [verdict for verdict in report.verdicts if verdict.rule == rule_id]


def set_info(app: Path, **changes: object) -> None:
    """The app's Info.plist with ``changes`` applied; a value of None drops the key."""
    info = copy.deepcopy(APP_INFO)
    for key, value in changes.items():
        if value is None:
            del info[key]
        else:
            info[key] = value
    write_plist(app / "Info.plist", info, plistlib.FMT_BINARY)


# --- the set as a whole --------------------------------------------------------------------


def test_every_shipped_rule_loads_with_its_provenance() -> None:
    rules = builtin_rules()
    assert {rule.id: rule.severity for rule in rules} == EXPECTED
    for rule in rules:
        assert rule.origin == f"{rule.id}.yaml"
        assert rule.platforms == ("ios",)
        assert rule.severity in SEVERITIES
        assert rule.source.url.startswith("https://developer.apple.com/"), rule.id
        assert rule.source.quote is not None and len(rule.source.quote) > 40, rule.id
        date.fromisoformat(rule.source.last_checked)
        assert rule.requirement.strip() and rule.rationale.strip(), rule.id
        assert rule.see_also, rule.id  # every rule names at least one further Apple page
        assert all(url.startswith("https://developer.apple.com/") for url in rule.see_also)


def test_the_fixture_app_gets_three_blockers_and_three_questions(app_bundle: Path) -> None:
    report = check(inventory_of(app_bundle), builtin_rules())
    assert len(report.rules) == len(EXPECTED)
    assert [(v.severity, v.rule, v.component) for v in report.verdicts] == [
        ("blocker", "listed-sdk-without-manifest", ALAMOFIRE),
        ("blocker", "required-reason-api-undeclared", "Focus.app"),
        ("blocker", "required-reason-api-undeclared", WATCH),
        ("question", "background-mode-declared", None),
        ("question", "listed-sdk-manifest-nested", LOTTIE),
        ("question", "nested-manifest-in-framework", NET),
    ]
    assert report.worst() == "blocker"


# --- one rule at a time ----------------------------------------------------------------------


def test_required_reason_api_undeclared(app_bundle: Path) -> None:
    found = verdicts(app_bundle, "required-reason-api-undeclared")
    assert [v.component for v in found] == ["Focus.app", WATCH]
    assert found[0].message.endswith("Focus.app/PrivacyInfo.xcprivacy does not declare it")
    assert found[1].message.endswith(f"no privacy manifest in {WATCH} covers it")
    assert found[0].facts[0].path == "findings[0]"

    # The app declares its file-timestamp use and the watch app gets a manifest of its own.
    manifest = copy.deepcopy(APP_MANIFEST)
    manifest["NSPrivacyAccessedAPITypes"].append(FILE_TIMESTAMP)
    write_plist(app_bundle / "PrivacyInfo.xcprivacy", manifest, plistlib.FMT_XML)
    write_plist(
        app_bundle / "Watch" / "FocusWatch.app" / "PrivacyInfo.xcprivacy",
        {"NSPrivacyTracking": False, "NSPrivacyAccessedAPITypes": [USER_DEFAULTS]},
        plistlib.FMT_XML,
    )
    assert verdicts(app_bundle, "required-reason-api-undeclared") == []


def test_listed_sdk_without_manifest(app_bundle: Path) -> None:
    (found,) = verdicts(app_bundle, "listed-sdk-without-manifest")
    assert (found.severity, found.component) == ("blocker", ALAMOFIRE)
    assert found.facts[0].value["sdk"] == "Alamofire"

    write_plist(
        app_bundle / "Frameworks" / "Alamofire.framework" / "PrivacyInfo.xcprivacy",
        {"NSPrivacyTracking": False, "NSPrivacyAccessedAPITypes": []},
        plistlib.FMT_XML,
    )
    assert verdicts(app_bundle, "listed-sdk-without-manifest") == []


def test_nested_manifest_in_framework(app_bundle: Path) -> None:
    (found,) = verdicts(app_bundle, "nested-manifest-in-framework")
    assert (found.severity, found.component) == ("question", NET)
    assert found.facts[0].value["declared_in"] == [f"{NET}/Net_Net.bundle/PrivacyInfo.xcprivacy"]
    # The same finding is not the executable case: that rule stays quiet.
    assert verdicts(app_bundle, "nested-manifest-next-to-executable") == []

    # With the package's manifest at the framework root, the finding resolves.
    net = app_bundle / "Frameworks" / "Net_-5D3F0A1C_PackageProduct.framework"
    shutil.move(net / "Net_Net.bundle" / "PrivacyInfo.xcprivacy", net / "PrivacyInfo.xcprivacy")
    assert verdicts(app_bundle, "nested-manifest-in-framework") == []
    assert verdicts(app_bundle, "required-reason-api-undeclared")[0].component == "Focus.app"


def test_nested_manifest_next_to_executable(app_bundle: Path) -> None:
    assert verdicts(app_bundle, "nested-manifest-next-to-executable") == []

    # A static package's resource bundle at the app root declares the file-timestamp
    # category the app executable uses: the app's finding becomes the nested kind.
    write_plist(
        app_bundle / "Crash_Crash.bundle" / "PrivacyInfo.xcprivacy",
        {"NSPrivacyTracking": False, "NSPrivacyAccessedAPITypes": [FILE_TIMESTAMP]},
        plistlib.FMT_XML,
    )
    (found,) = verdicts(app_bundle, "nested-manifest-next-to-executable")
    assert (found.severity, found.component) == ("warning", "Focus.app")
    assert "declared in Focus.app/Crash_Crash.bundle/PrivacyInfo.xcprivacy" in found.message
    assert [v.component for v in verdicts(app_bundle, "required-reason-api-undeclared")] == [WATCH]
    # The framework question is about frameworks only; the app's nested finding is not its.
    assert [v.component for v in verdicts(app_bundle, "nested-manifest-in-framework")] == [NET]


def test_listed_sdk_manifest_nested(app_bundle: Path) -> None:
    (found,) = verdicts(app_bundle, "listed-sdk-manifest-nested")
    assert (found.severity, found.component) == ("question", LOTTIE)
    assert found.facts[0].value["sdk"] == "Lottie"

    # Without the package bundle the framework has no manifest at all: the blocker's case.
    shutil.rmtree(app_bundle / "Frameworks" / Path(LOTTIE).name / "Lottie_Lottie.bundle")
    assert verdicts(app_bundle, "listed-sdk-manifest-nested") == []
    assert [v.component for v in verdicts(app_bundle, "listed-sdk-without-manifest")] == [
        ALAMOFIRE,
        LOTTIE,
    ]


def test_tracking_without_usage_description(app_bundle: Path) -> None:
    # The fixture app has the usage description, so the Analytics manifest's tracking is fine.
    assert verdicts(app_bundle, "tracking-without-usage-description") == []

    set_info(app_bundle, NSUserTrackingUsageDescription=None)
    (found,) = verdicts(app_bundle, "tracking-without-usage-description")
    assert (found.severity, found.component) == ("blocker", ANALYTICS)
    assert found.message == (
        f"{ANALYTICS}/PrivacyInfo.xcprivacy declares NSPrivacyTracking true; "
        "Info.plist has no NSUserTrackingUsageDescription"
    )
    assert [fact.path for fact in found.facts] == [
        "components[3].privacy_manifest.tracking",
        "app.purpose_strings.NSUserTrackingUsageDescription",
    ]


def test_tracking_domains_without_tracking(app_bundle: Path) -> None:
    assert verdicts(app_bundle, "tracking-domains-without-tracking") == []

    manifest = copy.deepcopy(APP_MANIFEST)
    manifest["NSPrivacyTrackingDomains"] = ["t.example"]
    write_plist(app_bundle / "PrivacyInfo.xcprivacy", manifest, plistlib.FMT_XML)
    (found,) = verdicts(app_bundle, "tracking-domains-without-tracking")
    assert (found.severity, found.component) == ("warning", "Focus.app")
    assert found.message == (
        "Focus.app/PrivacyInfo.xcprivacy declares NSPrivacyTracking false and lists 1 tracking "
        "domain(s): t.example"
    )

    # Declaring the tracking makes the manifest consistent; the usage description is present,
    # so the other tracking rule stays quiet too.
    manifest["NSPrivacyTracking"] = True
    write_plist(app_bundle / "PrivacyInfo.xcprivacy", manifest, plistlib.FMT_XML)
    assert verdicts(app_bundle, "tracking-domains-without-tracking") == []
    assert verdicts(app_bundle, "tracking-without-usage-description") == []


def test_encryption_export_undeclared(app_bundle: Path) -> None:
    assert verdicts(app_bundle, "encryption-export-undeclared") == []

    set_info(app_bundle, ITSAppUsesNonExemptEncryption=None)
    (found,) = verdicts(app_bundle, "encryption-export-undeclared")
    assert (found.severity, found.component) == ("question", None)
    assert found.message == "ITSAppUsesNonExemptEncryption is not set in Info.plist"
    assert [(f.path, f.value) for f in found.facts] == [("app.uses_non_exempt_encryption", None)]


def test_purpose_string_placeholder(app_bundle: Path) -> None:
    assert verdicts(app_bundle, "purpose-string-placeholder") == []

    set_info(
        app_bundle,
        NSCameraUsageDescription="TODO: write this before release",
        NSMicrophoneUsageDescription="   ",
        NSContactsUsageDescription="N/A",
        NSPhotoLibraryUsageDescription="Lorem ipsum dolor sit amet.",
        NSCalendarsUsageDescription="Photograph the latest contest entries.",  # not a placeholder
    )
    found = verdicts(app_bundle, "purpose-string-placeholder")
    assert {v.severity for v in found} == {"warning"}
    assert sorted(v.message for v in found) == [
        "NSCameraUsageDescription reads 'TODO: write this before release'",
        "NSContactsUsageDescription reads 'N/A'",
        "NSMicrophoneUsageDescription is empty",
        "NSPhotoLibraryUsageDescription reads 'Lorem ipsum dolor sit amet.'",
    ]


def test_background_mode_declared(app_bundle: Path) -> None:
    (found,) = verdicts(app_bundle, "background-mode-declared")
    assert (found.severity, found.message) == (
        "question",
        "UIBackgroundModes declares remote-notification",
    )

    set_info(app_bundle, UIBackgroundModes=None)
    assert verdicts(app_bundle, "background-mode-declared") == []

    set_info(app_bundle, UIBackgroundModes=["audio", "location"])
    assert [v.message for v in verdicts(app_bundle, "background-mode-declared")] == [
        "UIBackgroundModes declares audio",
        "UIBackgroundModes declares location",
    ]
