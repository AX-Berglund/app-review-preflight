"""The intake pack on the synthetic app: structure, order and wording, not a snapshot.

Every test reads the rendered Markdown the way a reviewer would: which sections exist and in
what order, that a verdict appears with its citation, that the diff section exists only when
a previous build was given, that the appendix lists everything. The exact text of a sentence
is checked only where the sentence is the point (a change in a reviewer's words, a key the
vocabulary does not know shown as it is).
"""

from __future__ import annotations

import copy
import plistlib
import re
from datetime import date
from pathlib import Path

import pytest

from conftest import APP_INFO, write_plist
from preflight import __version__
from preflight.diff import KINDS, Diff, diff_inventories
from preflight.intake import (
    APPENDIX,
    CHANGES,
    DECISIONS,
    DECLARES,
    SECTION_TITLES,
    render_intake,
)
from preflight.ios import open_app_bundle, scan_bundle
from preflight.model import Inventory
from preflight.rules import Report, builtin_rules, check
from test_diff import build_new_app

SDK_LIST = "https://developer.apple.com/support/third-party-SDK-requirements/"


def inventory_of(source: Path) -> Inventory:
    with open_app_bundle(source) as app:
        return scan_bundle(app, source)


def report_of(inventory: Inventory) -> Report:
    return check(inventory, builtin_rules())


def pack_of(inventory: Inventory, diff: Diff | None = None) -> str:
    return render_intake(inventory, report_of(inventory), diff, today=date(2026, 12, 10))


def sections(text: str) -> list[str]:
    """The level-two headings without their numbers."""
    return [
        re.sub(r"^\d+\. ", "", line.removeprefix("## "))
        for line in text.splitlines()
        if line.startswith("## ")
    ]


def section(text: str, title: str) -> str:
    """The body of the level-two section ``title``, up to the next one."""
    lines = text.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("## ")]
    for index, start in enumerate(starts):
        if lines[start].endswith(title):
            end = starts[index + 1] if index + 1 < len(starts) else len(lines)
            return "\n".join(lines[start:end])
    raise AssertionError(f"no section {title!r} in {sections(text)}")


def tables(text: str) -> list[list[str]]:
    """Every Markdown table in ``text`` as its lines."""
    found: list[list[str]] = []
    current: list[str] = []
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            current.append(line)
        elif current:
            found.append(current)
            current = []
    return found


def cells(row: str) -> list[str]:
    return [cell.strip() for cell in re.split(r"(?<!\\)\|", row)[1:-1]]


@pytest.fixture
def inventory(app_bundle: Path) -> Inventory:
    return inventory_of(app_bundle)


@pytest.fixture
def pack(inventory: Inventory) -> str:
    return pack_of(inventory)


@pytest.fixture
def pack_with_previous(inventory: Inventory, tmp_path: Path) -> str:
    new = inventory_of(build_new_app(tmp_path / "next"))
    return render_intake(
        new, report_of(new), diff_inventories(inventory, new), today=date(2026, 12, 10)
    )


# --- shape -------------------------------------------------------------------------------------


def test_sections_are_present_in_order_and_numbered(pack: str, pack_with_previous: str) -> None:
    assert sections(pack) == [DECISIONS, DECLARES, APPENDIX]
    assert sections(pack_with_previous) == list(SECTION_TITLES)
    numbered = [line for line in pack_with_previous.splitlines() if line.startswith("## ")]
    assert [line.split(".")[0] for line in numbered] == ["## 1", "## 2", "## 3", "## 4"]
    # The numbers follow the sections present: without a previous build the appendix is 3.
    assert f"## 3. {APPENDIX}" in pack


def test_header_names_the_build_and_the_generation(pack: str, app_bundle: Path) -> None:
    lines = pack.splitlines()
    assert lines[0] == "# Intake pack: Focus Timer 1.4.0 (build 140)"
    assert "- **App:** Focus Timer (`com.example.focus`)" in lines
    assert "- **Version:** 1.4.0 (build 140)" in lines
    assert "- **Platform:** iOS, minimum OS 16.0" in lines
    assert "- **Built with:** SDK iphoneos26.0, Xcode 2600" in lines
    assert f"- **Build:** `{app_bundle}`" in lines
    assert f"- **Generated:** 2026-12-10 by preflight {__version__}" in lines
    assert not any(line.startswith("- **Previous build:**") for line in lines)


def test_the_generation_date_and_version_can_be_fixed(inventory: Inventory) -> None:
    text = render_intake(
        inventory, report_of(inventory), today=date(2027, 1, 2), tool_version="9.9.9"
    )
    assert "- **Generated:** 2027-01-02 by preflight 9.9.9" in text


def test_tables_are_well_formed(pack_with_previous: str) -> None:
    found = tables(pack_with_previous)
    assert len(found) >= 5
    for table in found:
        header, rule, *rows = table
        width = len(cells(header))
        assert rows, header
        assert cells(rule) == ["---"] * width
        assert all(len(cells(row)) == width for row in rows), table


def test_a_pipe_in_a_purpose_string_does_not_break_the_table(app_bundle: Path) -> None:
    info = copy.deepcopy(APP_INFO)
    info["NSCameraUsageDescription"] = "Scan notes | receipts."
    write_plist(app_bundle / "Info.plist", info, plistlib.FMT_BINARY)
    text = pack_of(inventory_of(app_bundle))
    row = next(line for line in text.splitlines() if "Scan notes" in line and line.startswith("|"))
    assert cells(row) == ["the camera", "Scan notes \\| receipts.", "`NSCameraUsageDescription`"]


# --- 1. what needs a decision ------------------------------------------------------------------


def test_verdicts_are_grouped_worst_first_and_labelled(pack: str) -> None:
    body = section(pack, DECISIONS)
    assert "6 items from 10 rules: 3 blockers, 3 questions." in body
    headings = [line for line in body.splitlines() if line.startswith("### ")]
    assert headings == ["### Blockers (3)", "### Questions for the reviewer (3)"]
    labels = [line.split(".")[0] for line in body.splitlines() if line.startswith("#### ")]
    assert labels == ["#### B1", "#### B2", "#### B3", "#### Q1", "#### Q2", "#### Q3"]


def test_a_blocker_appears_with_its_facts_and_citation(pack: str) -> None:
    body = section(pack, DECISIONS)
    start = body.index("#### B1. Listed SDK shipped without a privacy manifest")
    end = body.index("#### B2.")
    item = body[start:end]
    assert "- **Where:** `Focus.app/Frameworks/Alamofire.framework`" in item
    assert "- **On Apple's SDK list as:** Alamofire" in item
    assert (
        "- **Privacy manifest:** none at the root of `Focus.app/Frameworks/Alamofire.framework`"
        in (item)
    )
    assert "- **In the inventory:** `findings[3]`" in item
    assert "**Requirement.** An app that includes one of the SDKs on Apple's list" in item
    assert f"**Source.** <{SDK_LIST}> (compared with the page on 2026-12-10)." in item
    assert "> You must include the privacy manifest for any SDK listed below" in item
    assert item.rstrip().endswith("Rule `listed-sdk-without-manifest`.")


def test_a_required_reason_blocker_names_the_executable_and_the_evidence(pack: str) -> None:
    body = section(pack, DECISIONS)
    start = body.index("#### B2. Required-reason API used without a declared reason")
    item = body[start : body.index("#### B3.")]
    assert "- **Executable:** `Focus.app/Focus`" in item
    assert (
        "- **API category:** file timestamp APIs (`NSPrivacyAccessedAPICategoryFileTimestamp`)"
        in (item)
    )
    assert "- **Seen in the executable:** `_fstat`, `_stat`" in item
    assert "- **Manifest that should declare it:** `Focus.app/PrivacyInfo.xcprivacy`" in item
    assert "- **In the inventory:** `findings[0]`" in item


def test_a_question_about_the_plist_points_at_the_plist(pack: str) -> None:
    body = section(pack, DECISIONS)
    start = body.index("#### Q1. Background mode declared")
    item = body[start : body.index("#### Q2.")]
    assert "- **Where:** the app's Info.plist" in item
    assert "- **Background mode:** process push notifications that arrive in the background" in (
        item
    )
    assert ", section 2.5.4 (compared with the page on 2026-12-10)." in item


def test_a_warning_sits_between_blockers_and_questions(app_bundle: Path) -> None:
    info = copy.deepcopy(APP_INFO)
    info["NSCameraUsageDescription"] = "TODO"
    write_plist(app_bundle / "Info.plist", info, plistlib.FMT_BINARY)
    body = section(pack_of(inventory_of(app_bundle)), DECISIONS)
    headings = [line for line in body.splitlines() if line.startswith("### ")]
    assert headings == [
        "### Blockers (3)",
        "### Warnings (1)",
        "### Questions for the reviewer (3)",
    ]
    assert "#### W1. Purpose string empty or a placeholder" in body
    assert "- **Purpose string** `NSCameraUsageDescription` (the camera): “TODO”" in body


def test_facts_about_manifests_and_absent_keys_are_spelled_out(app_bundle: Path) -> None:
    info = copy.deepcopy(APP_INFO)
    del info["NSUserTrackingUsageDescription"]
    del info["ITSAppUsesNonExemptEncryption"]
    write_plist(app_bundle / "Info.plist", info, plistlib.FMT_BINARY)
    body = section(pack_of(inventory_of(app_bundle)), DECISIONS)
    assert re.search(r"#### B\d\. Tracking declared, no tracking usage description", body)
    assert "- **Declares:** `NSPrivacyTracking` true" in body
    assert (
        "- **Not in Info.plist:** `NSUserTrackingUsageDescription` "
        "(permission to track (App Tracking Transparency))"
    ) in body
    assert re.search(r"#### Q\d\. Export compliance not declared in Info.plist", body)
    assert "- **Declares:** `ITSAppUsesNonExemptEncryption` not set" in body


def test_no_verdicts_is_said_without_calling_the_build_clean(inventory: Inventory) -> None:
    data = inventory.to_dict()
    data["findings"] = []
    data["app"]["background_modes"] = []
    quiet = Inventory.from_dict(data)
    body = section(pack_of(quiet), DECISIONS)
    assert "None of the 10 rules that ran matched this build." in body
    assert "not a clean bill" in body
    assert "####" not in body


# --- 2. what changed ---------------------------------------------------------------------------


def test_changes_section_appears_only_with_a_previous_build(
    pack: str, pack_with_previous: str, app_bundle: Path
) -> None:
    assert CHANGES not in pack
    body = section(pack_with_previous, CHANGES)
    assert f"Compared with `{app_bundle}`, 1.4.0 (build 140)." in body
    assert "33 changes." in body
    assert f"- **Previous build:** `{app_bundle}`, 1.4.0 (build 140)" in pack_with_previous


def test_changes_are_grouped_by_class_in_the_diff_order(pack_with_previous: str) -> None:
    from preflight.intake import _CHANGE_HEADINGS  # the mapping the section is built from

    body = section(pack_with_previous, CHANGES)
    headings = [line.removeprefix("### ") for line in body.splitlines() if line.startswith("### ")]
    expected = [_CHANGE_HEADINGS[kind] for kind in KINDS if kind != "permissions"]
    assert headings == expected


def test_changes_are_written_in_a_reviewers_words(pack_with_previous: str) -> None:
    body = section(pack_with_previous, CHANGES)
    lines = body.splitlines()
    assert "- The display name changed from “Focus Timer” to “Focus Timer Pro”." in lines
    assert "- The minimum OS changed from “16.0” to “17.0”." in lines
    assert (
        "- The app now asks for location while the app is in use, telling the user: "
        "“Show cafes near you.” (`NSLocationWhenInUseUsageDescription`)."
    ) in lines
    assert (
        "- The app no longer carries a purpose string for permission to track (App Tracking "
        "Transparency); it read “Used to measure ad campaigns.” (`NSUserTrackingUsageDescription`)."
    ) in lines
    assert (
        "- The app may now receive location updates in the background "
        "(`UIBackgroundModes` gained `location`)."
    ) in lines
    assert "- The app now registers the URL scheme `focuspro://`." in lines
    assert (
        "- The app now declares that it uses encryption that is not exempt from export "
        "compliance (`ITSAppUsesNonExemptEncryption` true, was false)."
    ) in lines
    assert (
        "- Added: framework `Focus.app/Frameworks/Maps.framework` (`com.vendor.maps`, version 2.0)."
    ) in lines
    assert (
        "- `Focus.app/Frameworks/Analytics.framework` changed version from “7.2.1” to “7.3.0”."
        in (lines)
    )
    assert "- `Focus.app/Crash_Crash.bundle` no longer ships a privacy manifest" in body
    assert (
        "- `Focus.app/Frameworks/Analytics.framework` now declares `NSPrivacyTracking` false "
        "(was true)."
    ) in lines
    assert (
        "- `Focus.app/Crash_Crash.bundle` no longer declares `NSPrivacyTracking` (was false)."
        in (lines)
    )
    assert (
        "- `Focus.app/Frameworks/Analytics.framework` now lists `t2.vendor.example` as a tracking "
        "domain."
    ) in lines
    assert (
        "- `Focus.app` now declares that it collects email address "
        "(`NSPrivacyCollectedDataTypeEmailAddress`), linked to the user, not used for tracking, "
        "for app functionality."
    ) in lines
    assert (
        "- The declaration of `Focus.app/Frameworks/Analytics.framework` for device ID "
        "(`NSPrivacyCollectedDataTypeDeviceID`) changed: linked to the user: yes, now no."
    ) in lines
    assert (
        "- `Focus.app` now declares that it uses file timestamp APIs "
        "(`NSPrivacyAccessedAPICategoryFileTimestamp`), with reason `C617.1`."
    ) in lines
    assert any(
        line.startswith("- **Appeared:** Focus.app/PlugIns/FocusWidget.appex") for line in lines
    )
    assert any(line.startswith("- **Resolved:** Focus.app/Focus uses") for line in lines)


def test_labels_line_appears_only_when_declarations_about_data_or_tracking_changed(
    inventory: Inventory, pack_with_previous: str
) -> None:
    labels = "**The App Privacy labels in App Store Connect need updating.**"
    assert labels in section(pack_with_previous, CHANGES)

    bumped = copy.deepcopy(inventory)
    bumped.app.version = "1.4.1"
    body = section(pack_of(bumped, diff_inventories(inventory, bumped)), CHANGES)
    assert "1 change." in body
    assert labels not in body
    assert "- The version changed from “1.4.0” to “1.4.1”." in body


def test_no_changes_between_identical_builds(inventory: Inventory) -> None:
    body = section(pack_of(inventory, diff_inventories(inventory, inventory)), CHANGES)
    assert "No differences between the two builds." in body
    assert "###" not in body


# --- 3. what the build declares ----------------------------------------------------------------


def test_declarations_are_read_from_the_plist_and_the_manifests(pack: str) -> None:
    body = section(pack, DECLARES)
    lines = body.splitlines()
    assert "| the camera | Scan paper notes into tasks. | `NSCameraUsageDescription` |" in lines
    assert (
        "| `Focus.app/Frameworks/Analytics.framework/PrivacyInfo.xcprivacy` | yes | "
        "`t.vendor.example` |"
    ) in lines
    assert "| `Focus.app/PrivacyInfo.xcprivacy` | no | none |" in lines
    assert "7 of 12 bundles ship no privacy manifest" in body
    assert (
        "| device ID (`NSPrivacyCollectedDataTypeDeviceID`) | "
        "`Focus.app/Frameworks/Analytics.framework` | yes | yes | third-party advertising |"
    ) in lines
    assert (
        "| user defaults APIs (`NSPrivacyAccessedAPICategoryUserDefaults`) | `Focus.app` | "
        "`CA92.1` |"
    ) in lines
    assert "Whether a reason code is the right one for the use is a judgment the tool does not" in (
        body
    )
    assert "- process push notifications that arrive in the background (`remote-notification`)" in (
        lines
    )
    assert "- **Registers** (other apps can open this one with): `focus://`, `focus-timer://`" in (
        lines
    )
    assert "- **May check for** (`LSApplicationQueriesSchemes`): `things://`" in lines
    assert "1 advertising network identifier declared under `SKAdNetworkItems`." in lines
    assert (
        "`ITSAppUsesNonExemptEncryption` is false: the app declares that it uses no encryption "
        "that would need export compliance documents."
    ) in lines


def test_absent_declarations_are_said_to_be_absent(inventory: Inventory) -> None:
    data = inventory.to_dict()
    data["app"].update(
        {
            "purpose_strings": {},
            "background_modes": [],
            "url_schemes": [],
            "queried_schemes": [],
            "ad_network_ids": 0,
            "uses_non_exempt_encryption": None,
            "minimum_os": None,
            "sdk": None,
            "toolchain": None,
        }
    )
    for component in data["components"]:
        component["privacy_manifest"] = None
    body = pack_of(Inventory.from_dict(data))
    assert "- **Platform:** iOS, minimum OS not declared" in body
    assert "- **Built with:** SDK not declared, Xcode not declared" in body
    assert "The app's Info.plist carries no purpose strings." in body
    assert "No bundle in the build ships a privacy manifest." in body
    assert "No privacy manifest in the build declares a collected data type." in body
    assert "No privacy manifest in the build declares a required-reason API category." in body
    assert "The app declares no background modes." in body
    assert "- **Registers** (other apps can open this one with): none" in body
    assert "0 advertising network identifiers declared" in body
    assert (
        "`ITSAppUsesNonExemptEncryption` is not set: the app makes no declaration about export "
        "compliance."
    ) in body


def test_keys_the_vocabulary_does_not_know_are_shown_as_they_are(inventory: Inventory) -> None:
    data = inventory.to_dict()
    data["app"]["purpose_strings"]["NSFooUsageDescription"] = "Do foo."
    data["app"]["background_modes"].append("teleport")
    manifest = data["components"][0]["privacy_manifest"]
    manifest["collected_data_types"].append(
        {
            "type": "NSPrivacyCollectedDataTypeSomethingNew",
            "linked": None,
            "tracking": None,
            "purposes": ["NSPrivacyCollectedDataTypePurposeSomethingElse"],
        }
    )
    manifest["accessed_api_types"].append(
        {"type": "NSPrivacyAccessedAPICategoryNew", "reasons": []}
    )
    body = section(pack_of(Inventory.from_dict(data)), DECLARES)
    lines = body.splitlines()
    assert "| `NSFooUsageDescription` | Do foo. | `NSFooUsageDescription` |" in lines
    assert "- run in the background for `teleport` (`teleport`)" in lines
    assert (
        "| something new (`NSPrivacyCollectedDataTypeSomethingNew`) | `Focus.app` | not stated | "
        "not stated | `NSPrivacyCollectedDataTypePurposeSomethingElse` |"
    ) in lines
    assert "| `NSPrivacyAccessedAPICategoryNew` | `Focus.app` | no reason given |" in lines


def test_an_android_inventory_renders_its_permissions(inventory: Inventory) -> None:
    data = inventory.to_dict()
    data["platform"] = "android"
    data["app"]["permissions"] = ["android.permission.CAMERA"]
    body = pack_of(Inventory.from_dict(data))
    assert "- **Platform:** Android, minimum OS 16.0" in body
    assert "- **Built with:** SDK iphoneos26.0, toolchain 2600" in body
    assert "### Permissions" in body and "- `android.permission.CAMERA`" in body
    assert "None of the 0 rules that ran matched this build." in body  # the rules are iOS-only


# --- 4. appendix -------------------------------------------------------------------------------


def test_appendix_lists_every_component_with_its_manifest_status(
    pack: str, inventory: Inventory
) -> None:
    body = section(pack, APPENDIX)
    assert "### Components (12)" in body
    table = next(t for t in tables(body) if cells(t[0])[0] == "Kind")
    rows = [cells(row) for row in table[2:]]
    assert [row[1] for row in rows] == [f"`{c.path}`" for c in inventory.components]
    by_path = {row[1].strip("`"): row for row in rows}
    assert by_path["Focus.app"] == ["app", "`Focus.app`", "`com.example.focus`", "1.4.0", "yes"]
    assert by_path["Focus.app/Watch/FocusWatch.app"][0] == "embedded app"
    assert by_path["Focus.app/Watch/FocusWatch.app"][4] == "no"
    assert by_path["Focus.app/Frameworks/Legacy.framework"][2:] == ["unknown", "unknown", "no"]
    assert by_path["Focus.app/Frameworks/libswiftCore.dylib"][0] == "dynamic library"


def test_appendix_lists_api_use_per_executable_and_every_warning(
    pack: str, inventory: Inventory
) -> None:
    body = section(pack, APPENDIX)
    assert (
        "| `Focus.app/Frameworks/Analytics.framework/Analytics` | system boot time APIs "
        "(`NSPrivacyAccessedAPICategorySystemBootTime`) | `_mach_absolute_time` |"
    ) in body.splitlines()
    assert f"### Scan warnings ({len(inventory.warnings)})" in body
    for warning in inventory.warnings:
        assert f"- {warning}" in body.splitlines()


def test_appendix_says_what_the_scan_cannot_see(pack: str) -> None:
    body = section(pack, APPENDIX)
    start = body.index("### What the scan cannot see")
    limits = [line for line in body[start:].splitlines() if line.startswith("- ")]
    assert len(limits) == 7
    assert any("static library" in line for line in limits)
    assert any("assembled at run time" in line for line in limits)
    assert any("reason code" in line for line in limits)
    assert any("SDK signatures" in line for line in limits)
    assert any("nested one level below" in line for line in limits)
    assert any("embedded app or an extension are not read" in line for line in limits)
    assert any("privacy policy" in line for line in limits)


# --- the remaining sentences -------------------------------------------------------------------


def test_the_reverse_diff_writes_the_removals(inventory: Inventory, tmp_path: Path) -> None:
    new = inventory_of(build_new_app(tmp_path / "next"))
    body = section(pack_of(inventory, diff_inventories(new, inventory)), CHANGES)
    lines = body.splitlines()
    assert (
        "- The app no longer declares that it may receive location updates in the background "
        "(`UIBackgroundModes` lost `location`)."
    ) in lines
    assert "- The app no longer registers the URL scheme `focuspro://`." in lines
    assert (
        "- Removed: framework `Focus.app/Frameworks/Maps.framework` (`com.vendor.maps`, "
        "version 2.0)."
    ) in lines
    assert (
        "- `Focus.app` no longer declares that it collects email address "
        "(`NSPrivacyCollectedDataTypeEmailAddress`), linked to the user, not used for tracking, "
        "for app functionality."
    ) in lines
    assert (
        "- `Focus.app` no longer declares that it uses file timestamp APIs "
        "(`NSPrivacyAccessedAPICategoryFileTimestamp`) (reason was `C617.1`)."
    ) in lines
    assert (
        "- `Focus.app/Frameworks/Maps.framework` no longer declares `NSPrivacyTracking` "
        "(was false)."
    ) in lines


def test_permissions_purposes_and_unstated_flags_have_sentences(inventory: Inventory) -> None:
    data = inventory.to_dict()
    data["app"]["permissions"] = ["android.permission.CAMERA"]
    manifest = data["components"][0]["privacy_manifest"]
    manifest["collected_data_types"][0]["purposes"].append(
        "NSPrivacyCollectedDataTypePurposeAnalytics"
    )
    manifest["collected_data_types"].append(
        {"type": "NSPrivacyCollectedDataTypeName", "linked": None, "tracking": None, "purposes": []}
    )
    changed = Inventory.from_dict(data)
    body = section(pack_of(changed, diff_inventories(inventory, changed)), CHANGES)
    lines = body.splitlines()
    assert "- The app now requests the permission `android.permission.CAMERA`." in lines
    assert (
        "- The declaration of `Focus.app` for crash data (`NSPrivacyCollectedDataTypeCrashData`) "
        "changed: purposes: app functionality, now app functionality, analytics."
    ) in lines
    assert (
        "- `Focus.app` now declares that it collects name (`NSPrivacyCollectedDataTypeName`), "
        "linked to the user: not stated, used for tracking: not stated, for no purpose given."
    ) in lines


def test_a_build_with_nothing_scanned_and_nothing_to_warn_about(inventory: Inventory) -> None:
    data = inventory.to_dict()
    data["warnings"] = []
    data["app"]["version"] = None
    data["app"]["build"] = None
    for component in data["components"]:
        component["binary"] = None
    text = pack_of(Inventory.from_dict(data))
    assert text.splitlines()[0] == "# Intake pack: Focus Timer version not declared"
    body = section(text, APPENDIX)
    assert "No executable the scan could read uses a required-reason API." in body
    assert "### Scan warnings (0)" in body
    assert "The scanner read every file it looked for." in body


def test_a_rule_about_a_whole_manifest_names_the_manifest(inventory: Inventory) -> None:
    from preflight.rules import parse_rule

    rule = parse_rule(
        "\n".join(
            [
                "id: any-manifest",
                "title: A privacy manifest is present",
                "platform: ios",
                "severity: question",
                "requirement: Read it.",
                "source:",
                "  url: https://example.com/page",
                "  quote: A quote.",
                "  last_checked: '2026-12-10'",
                "rationale: Because.",
                "match: {manifest: {component_kind: app}}",
            ]
        ),
        "any-manifest.yaml",
    )
    text = render_intake(inventory, check(inventory, [rule]), today=date(2026, 12, 10))
    body = section(text, DECISIONS)
    assert "#### Q1. A privacy manifest is present" in body
    assert "- **Privacy manifest:** `Focus.app/PrivacyInfo.xcprivacy`" in body
    assert "- **In the inventory:** `components[0].privacy_manifest`" in body
