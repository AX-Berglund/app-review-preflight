"""The rule pack's loader and engine, on rules written in the tests.

No shipped rule is used here. Each test writes the rule it runs, so the rule sits next to
the inventory fact it is expected to match; the fixture app is mutated in place where a fact
the rule needs is not in it.
"""

from __future__ import annotations

import copy
import json
import plistlib
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

import pytest
import yaml

from conftest import APP_INFO, APP_MANIFEST, build_app, write_plist
from preflight.ios import open_app_bundle, scan_bundle
from preflight.model import Inventory
from preflight.rules import RuleError, builtin_rules, check, load_rules, parse_rule
from preflight.rules.load import MODEL_ENUMS, load_rule_file, schema_enums
from preflight.rules.model import Rule

RULE: dict[str, Any] = {
    "id": "demo",
    "title": "A demo rule",
    "platform": "ios",
    "severity": "warning",
    "requirement": "Something the store requires.",
    "source": {
        "url": "https://developer.apple.com/documentation/demo",
        "quote": "A sentence from the page.",
        "last_checked": "2026-12-10",
    },
    "rationale": "Why it has this severity.",
    "match": {"finding": {"kind": "required-reason-api-undeclared"}},
}


def rule_text(**overrides: Any) -> str:
    """The demo rule as YAML with ``overrides`` applied; a value of ``...`` drops the key."""
    data = {k: v for k, v in {**RULE, **overrides}.items() if v is not ...}
    return yaml.safe_dump(data, sort_keys=False)


def rule(**overrides: Any) -> Rule:
    name = overrides.get("id", RULE["id"])
    return parse_rule(rule_text(**overrides), f"{name}.yaml")


def inventory_of(source: Path) -> Inventory:
    with open_app_bundle(source) as app:
        return scan_bundle(app, source)


@pytest.fixture
def inventory(app_bundle: Path) -> Inventory:
    return inventory_of(app_bundle)


def resolve(data: Any, path: str) -> Any:
    """Follow a fact path (``findings[0]``, ``app.purpose_strings.X``) through a JSON tree."""
    for token in re.findall(r"\[\d+\]|[^.\[\]]+", path):
        data = data[int(token[1:-1])] if token.startswith("[") else data[token]
    return data


# --- the schema and the loader ---------------------------------------------------------


def test_schema_enumerations_match_the_model() -> None:
    assert schema_enums() == MODEL_ENUMS


def test_a_rule_loads_with_the_fields_it_declares() -> None:
    loaded = rule()
    assert (loaded.id, loaded.title, loaded.severity) == ("demo", "A demo rule", "warning")
    assert loaded.platforms == ("ios",)
    assert loaded.source.url == "https://developer.apple.com/documentation/demo"
    assert loaded.source.quote == "A sentence from the page."
    assert loaded.source.section is None
    assert loaded.source.last_checked == "2026-12-10"
    assert loaded.match.finding is not None
    assert loaded.match.finding.kind == ("required-reason-api-undeclared",)
    assert loaded.match.app is None
    assert loaded.see_also == ()
    assert loaded.origin == "demo.yaml"


def test_one_value_or_a_list_both_read_as_a_tuple() -> None:
    loaded = rule(
        platform=["ios", "android"],
        match={
            "finding": {
                "kind": ["listed-sdk-without-manifest", "required-reason-api-undeclared"],
                "component_kind": "framework",
                "component_name": "_PackageProduct",
                "sdk": ["Alamofire", "Lottie"],
            }
        },
        see_also=["https://developer.apple.com/documentation/other"],
    )
    assert loaded.platforms == ("ios", "android")
    finding = loaded.match.finding
    assert finding is not None
    assert finding.kind == ("listed-sdk-without-manifest", "required-reason-api-undeclared")
    assert finding.component_kind == ("framework",)
    assert (
        finding.component_name is not None and finding.component_name.pattern == "_PackageProduct"
    )
    assert finding.sdk == ("Alamofire", "Lottie")
    assert loaded.see_also == ("https://developer.apple.com/documentation/other",)


def test_the_file_must_be_named_after_the_id() -> None:
    with pytest.raises(RuleError, match="id 'demo' does not match the file name"):
        parse_rule(rule_text(), "other.yaml")


def test_schema_violations_name_the_field() -> None:
    def error(**overrides: Any) -> str:
        with pytest.raises(RuleError) as info:
            rule(**overrides)
        return str(info.value)

    assert "$.rationale: None is not of type 'string'" in error(rationale=None)
    assert "$: 'rationale' is a required property" in error(rationale=...)  # key dropped below
    assert "$.severity: 'fatal' is not one of" in error(severity="fatal")
    assert "$.source: " in error(source={"url": "https://x.example", "last_checked": "2026-12-10"})
    assert "$.source.url" in error(
        source={"url": "http://x.example", "quote": "q", "last_checked": "2026-12-10"}
    )
    # Exactly one subject: two is refused, as is a subject-less match that is not `app` alone.
    assert "$.match" in error(match={"finding": {}, "manifest": {}})
    assert "$.match" in error(match={})
    assert "$.match.finding.kind" in error(match={"finding": {"kind": "made-up"}})
    assert "$.match.app" in error(match={"app": {}})
    assert "$.match.app.uses_non_exempt_encryption" in error(
        match={"app": {"uses_non_exempt_encryption": "maybe"}}
    )
    assert "$: Additional properties are not allowed ('severity_score' was unexpected)" in error(
        severity_score=3
    )


def test_a_rule_file_that_is_not_a_mapping_or_not_yaml_is_refused() -> None:
    with pytest.raises(RuleError, match="not valid YAML"):
        parse_rule("a: [", "demo.yaml")
    with pytest.raises(RuleError, match="does not match the rule schema"):
        parse_rule("- just\n- a list\n", "demo.yaml")


def test_an_invalid_regex_or_date_is_refused_by_name() -> None:
    with pytest.raises(RuleError, match=r"'\(' is not a valid regular expression"):
        rule(match={"finding": {"component_name": "("}})
    with pytest.raises(RuleError, match="source.last_checked '2026-13-40'"):
        rule(source={**RULE["source"], "last_checked": "2026-13-40"})


def test_a_user_directory_extends_the_set_and_a_repeated_id_overrides_in_place(
    tmp_path: Path,
) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "demo.yaml").write_text(rule_text(severity="warning"))
    (first / "other.yaml").write_text(rule_text(id="other", match={"background_mode": {}}))
    (first / "README.md").write_text("not a rule")
    (second / "demo.yaml").write_text(rule_text(severity="blocker", title="Retuned"))

    rules = load_rules([first, second])
    shipped = builtin_rules()
    assert [r.id for r in rules[: len(shipped)]] == [r.id for r in shipped]
    assert [(r.id, r.severity, r.title) for r in rules[len(shipped) :]] == [
        ("demo", "blocker", "Retuned"),
        ("other", "warning", "A demo rule"),
    ]
    assert rules[len(shipped)].origin == str(second / "demo.yaml")


def test_an_unreadable_rule_file_is_a_rule_error(tmp_path: Path) -> None:
    bad = tmp_path / "demo.yaml"
    bad.write_bytes(b"\xff\xfe\x00 not utf-8")
    with pytest.raises(RuleError, match="not readable"):
        load_rule_file(bad)


# --- the engine: subjects -----------------------------------------------------------------


def test_a_finding_rule_yields_one_verdict_per_matching_finding(inventory: Inventory) -> None:
    report = check(inventory, [rule(severity="blocker")])
    undeclared = [f for f in inventory.findings if f.kind == "required-reason-api-undeclared"]
    assert len(report.verdicts) == len(undeclared) == 2
    for verdict, finding in zip(report.verdicts, undeclared, strict=True):
        assert (verdict.rule, verdict.severity, verdict.title) == ("demo", "blocker", "A demo rule")
        assert verdict.message == finding.message
        assert verdict.component == finding.component
        assert verdict.requirement == "Something the store requires."
        assert verdict.source.url == "https://developer.apple.com/documentation/demo"
        (fact,) = verdict.facts
        assert fact.path == f"findings[{inventory.findings.index(finding)}]"
        assert fact.value == asdict(finding)
    assert report.rules == [rule(severity="blocker")]


def test_a_finding_rule_narrows_by_component_kind_name_category_and_sdk(
    inventory: Inventory,
) -> None:
    def components(match: dict[str, Any]) -> list[str | None]:
        return [v.component for v in check(inventory, [rule(match={"finding": match})]).verdicts]

    nested = {"kind": "manifest-in-nested-resource-bundle"}
    net = "Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework"
    assert components({**nested, "component_kind": "framework"}) == [net]
    assert components({**nested, "component_kind": ["app", "embedded_app", "extension"]}) == []
    assert components({**nested, "component_name": r"_PackageProduct\.framework$"}) == [net]
    assert components({**nested, "component_name": r"^Alamofire"}) == []
    assert components({**nested, "category": "NSPrivacyAccessedAPICategoryDiskSpace"}) == [net]
    assert components({**nested, "category": "NSPrivacyAccessedAPICategoryUserDefaults"}) == []
    listed = {"kind": "listed-sdk-without-manifest"}
    assert components({**listed, "sdk": "Alamofire"}) == [
        "Focus.app/Frameworks/Alamofire.framework"
    ]
    assert components({**listed, "sdk": "Lottie"}) == []  # Lottie is the nested kind


def test_a_finding_rule_with_no_conditions_matches_every_finding(inventory: Inventory) -> None:
    report = check(inventory, [rule(match={"finding": {}})])
    assert [v.facts[0].path for v in report.verdicts] == [
        f"findings[{i}]" for i in range(len(inventory.findings))
    ]


def test_a_manifest_rule_with_an_app_guard(app_bundle: Path) -> None:
    tracking_without_prompt = rule(
        severity="blocker",
        match={
            "manifest": {"tracking": True},
            "app": {"purpose_string_absent": "NSUserTrackingUsageDescription"},
        },
    )
    # The fixture app has the usage description, so the guard fails: no verdict, although
    # the Analytics manifest declares tracking.
    assert check(inventory_of(app_bundle), [tracking_without_prompt]).verdicts == []

    info = copy.deepcopy(APP_INFO)
    del info["NSUserTrackingUsageDescription"]
    write_plist(app_bundle / "Info.plist", info, plistlib.FMT_BINARY)
    inventory = inventory_of(app_bundle)
    (verdict,) = check(inventory, [tracking_without_prompt]).verdicts
    analytics = "Focus.app/Frameworks/Analytics.framework"
    assert verdict.component == analytics
    assert verdict.message == (
        f"{analytics}/PrivacyInfo.xcprivacy declares NSPrivacyTracking true; "
        "Info.plist has no NSUserTrackingUsageDescription"
    )
    index = [c.path for c in inventory.components].index(analytics)
    assert [(f.path, f.value) for f in verdict.facts] == [
        (f"components[{index}].privacy_manifest.tracking", True),
        ("app.purpose_strings.NSUserTrackingUsageDescription", None),
    ]


def test_a_manifest_rule_on_tracking_domains_declared_without_tracking(app_bundle: Path) -> None:
    domains_without_tracking = rule(
        match={"manifest": {"tracking": False, "has_tracking_domains": True}}
    )
    assert check(inventory_of(app_bundle), [domains_without_tracking]).verdicts == []

    manifest = copy.deepcopy(APP_MANIFEST)
    manifest["NSPrivacyTrackingDomains"] = ["t.example", "u.example"]
    write_plist(app_bundle / "PrivacyInfo.xcprivacy", manifest, plistlib.FMT_XML)
    (verdict,) = check(inventory_of(app_bundle), [domains_without_tracking]).verdicts
    assert verdict.component == "Focus.app"
    assert verdict.message == (
        "Focus.app/PrivacyInfo.xcprivacy declares NSPrivacyTracking false and lists 2 tracking "
        "domain(s): t.example, u.example"
    )
    assert [f.path for f in verdict.facts] == [
        "components[0].privacy_manifest.tracking",
        "components[0].privacy_manifest.tracking_domains",
    ]
    assert verdict.facts[1].value == ["t.example", "u.example"]


def test_a_manifest_without_the_tracking_key_matches_neither_value(app_bundle: Path) -> None:
    write_plist(
        app_bundle / "Crash_Crash.bundle" / "PrivacyInfo.xcprivacy",
        {"NSPrivacyAccessedAPITypes": []},
        plistlib.FMT_XML,
    )
    inventory = inventory_of(app_bundle)
    crash = "Focus.app/Crash_Crash.bundle"
    for value in (True, False):
        report = check(inventory, [rule(match={"manifest": {"tracking": value}})])
        assert crash not in [v.component for v in report.verdicts]
    everything = check(inventory, [rule(match={"manifest": {}})])
    assert crash in [v.component for v in everything.verdicts]
    assert len(everything.verdicts) == sum(1 for c in inventory.components if c.privacy_manifest)
    assert everything.verdicts[0].message == "Focus.app/PrivacyInfo.xcprivacy is a privacy manifest"
    assert everything.verdicts[0].facts[0].path == "components[0].privacy_manifest"


def test_a_manifest_rule_narrows_by_component_kind(inventory: Inventory) -> None:
    report = check(inventory, [rule(match={"manifest": {"component_kind": "resource_bundle"}})])
    assert [v.component for v in report.verdicts] == [
        c.path for c in inventory.components if c.kind == "resource_bundle" and c.privacy_manifest
    ]


def test_a_purpose_string_rule_with_text_patterns(app_bundle: Path) -> None:
    placeholder = rule(
        match={"purpose_string": {"text_matches": [r"^\s*$", r"(?i)\b(todo|tbd|placeholder)\b"]}}
    )
    assert check(inventory_of(app_bundle), [placeholder]).verdicts == []

    info = copy.deepcopy(APP_INFO)
    info["NSCameraUsageDescription"] = "   "
    info["NSMicrophoneUsageDescription"] = "TODO"
    write_plist(app_bundle / "Info.plist", info, plistlib.FMT_BINARY)
    inventory = inventory_of(app_bundle)
    report = check(inventory, [placeholder])
    assert [(v.message, v.facts[0].path, v.facts[0].value) for v in report.verdicts] == [
        (
            "NSCameraUsageDescription is empty",
            "app.purpose_strings.NSCameraUsageDescription",
            "   ",
        ),
        (
            "NSMicrophoneUsageDescription reads 'TODO'",
            "app.purpose_strings.NSMicrophoneUsageDescription",
            "TODO",
        ),
    ]
    assert all(v.component is None for v in report.verdicts)

    narrowed = rule(
        match={"purpose_string": {"key": "NSMicrophoneUsageDescription", "text_matches": ["TODO"]}}
    )
    assert [v.message for v in check(inventory, [narrowed]).verdicts] == [
        "NSMicrophoneUsageDescription reads 'TODO'"
    ]
    every = rule(match={"purpose_string": {}})
    assert len(check(inventory, [every]).verdicts) == len(inventory.app.purpose_strings) == 3


def test_a_background_mode_rule(inventory: Inventory) -> None:
    (verdict,) = check(inventory, [rule(match={"background_mode": {}})]).verdicts
    assert verdict.message == "UIBackgroundModes declares remote-notification"
    assert [(f.path, f.value) for f in verdict.facts] == [
        ("app.background_modes[0]", "remote-notification")
    ]
    assert check(inventory, [rule(match={"background_mode": {"name": "location"}})]).verdicts == []
    assert (
        len(
            check(
                inventory,
                [rule(match={"background_mode": {"name": ["location", "remote-notification"]}})],
            ).verdicts
        )
        == 1
    )


def test_an_app_only_rule_yields_one_verdict_from_its_conditions(app_bundle: Path) -> None:
    undeclared = rule(match={"app": {"uses_non_exempt_encryption": "undeclared"}})
    declared_false = rule(match={"app": {"uses_non_exempt_encryption": False}})
    inventory = inventory_of(app_bundle)
    assert check(inventory, [undeclared]).verdicts == []
    (verdict,) = check(inventory, [declared_false]).verdicts
    assert verdict.message == "ITSAppUsesNonExemptEncryption is false"
    assert [(f.path, f.value) for f in verdict.facts] == [("app.uses_non_exempt_encryption", False)]
    assert verdict.component is None

    info = copy.deepcopy(APP_INFO)
    del info["ITSAppUsesNonExemptEncryption"]
    write_plist(app_bundle / "Info.plist", info, plistlib.FMT_BINARY)
    inventory = inventory_of(app_bundle)
    assert check(inventory, [declared_false]).verdicts == []
    (verdict,) = check(inventory, [undeclared]).verdicts
    assert verdict.message == "ITSAppUsesNonExemptEncryption is not set in Info.plist"
    assert verdict.facts[0].value is None


def test_app_conditions_on_present_keys_and_background_modes(inventory: Inventory) -> None:
    both = rule(
        match={
            "app": {
                "purpose_string_present": "NSCameraUsageDescription",
                "has_background_modes": True,
            }
        }
    )
    (verdict,) = check(inventory, [both]).verdicts
    assert verdict.message == (
        "Info.plist sets NSCameraUsageDescription; UIBackgroundModes declares remote-notification"
    )
    assert [f.path for f in verdict.facts] == [
        "app.purpose_strings.NSCameraUsageDescription",
        "app.background_modes",
    ]
    assert verdict.facts[1].value == ["remote-notification"]
    none = rule(match={"app": {"has_background_modes": False}})
    assert check(inventory, [none]).verdicts == []
    missing = rule(match={"app": {"purpose_string_present": "NSMotionUsageDescription"}})
    assert check(inventory, [missing]).verdicts == []


# --- the engine: the report -------------------------------------------------------------


def test_rules_for_another_platform_do_not_run(inventory: Inventory) -> None:
    report = check(inventory, [rule(platform="android")])
    assert report.rules == [] and report.verdicts == []
    report = check(inventory, [rule(platform=["android", "ios"])])
    assert len(report.rules) == 1 and len(report.verdicts) == 2


def test_verdicts_are_ordered_worst_first_and_stable_within_a_severity(
    inventory: Inventory,
) -> None:
    rules = [
        rule(id="a-question", severity="question", match={"background_mode": {}}),
        rule(id="b-blocker", severity="blocker"),
        rule(id="c-warning", severity="warning", match={"manifest": {"tracking": True}}),
        rule(
            id="d-blocker",
            severity="blocker",
            match={"finding": {"kind": "listed-sdk-without-manifest"}},
        ),
    ]
    report = check(inventory, rules)
    assert [(v.severity, v.rule) for v in report.verdicts] == [
        ("blocker", "b-blocker"),
        ("blocker", "b-blocker"),
        ("blocker", "d-blocker"),
        ("warning", "c-warning"),
        ("question", "a-question"),
    ]
    assert report.worst() == "blocker"
    assert (report.count("blocker"), report.count("warning"), report.count("question")) == (3, 1, 1)
    assert check(inventory, []).worst() is None


def test_the_report_is_json_and_names_the_build_and_the_rules(inventory: Inventory) -> None:
    report = check(inventory, [rule()])
    data = json.loads(json.dumps(report.to_dict()))
    assert data["platform"] == "ios" and data["source"] == inventory.source
    assert data["app"] == {
        "identifier": "com.example.focus",
        "name": "Focus Timer",
        "version": "1.4.0",
        "build": "140",
    }
    assert data["schema_version"] == inventory.schema_version
    (described,) = data["rules"]
    assert described == {
        "id": "demo",
        "title": "A demo rule",
        "platform": ["ios"],
        "severity": "warning",
        "requirement": "Something the store requires.",
        "source": {
            "url": "https://developer.apple.com/documentation/demo",
            "last_checked": "2026-12-10",
            "quote": "A sentence from the page.",
            "section": None,
        },
        "see_also": [],
        "rationale": "Why it has this severity.",
        "origin": "demo.yaml",
    }
    verdict = data["verdicts"][0]
    assert set(verdict) == {
        "rule",
        "severity",
        "title",
        "message",
        "facts",
        "requirement",
        "source",
        "component",
    }
    assert verdict["facts"][0]["path"] == "findings[0]"


def test_every_fact_path_resolves_in_the_inventory_json(inventory: Inventory) -> None:
    rules = [
        rule(id="a", match={"finding": {}}),
        rule(id="b", match={"manifest": {"tracking": True, "has_tracking_domains": True}}),
        rule(id="c", match={"purpose_string": {}}),
        rule(id="d", match={"background_mode": {}}),
        rule(
            id="e",
            match={
                "app": {
                    "uses_non_exempt_encryption": False,
                    "has_background_modes": True,
                    "purpose_string_present": "NSCameraUsageDescription",
                }
            },
        ),
    ]
    data = inventory.to_dict()
    facts = [fact for verdict in check(inventory, rules).verdicts for fact in verdict.facts]
    assert len(facts) >= 12
    for fact in facts:
        assert resolve(data, fact.path) == fact.value, fact.path


def test_the_fixture_app_is_untouched_by_the_mutating_tests(tmp_path: Path) -> None:
    # The tests above rewrite plists in their own copy; a fresh build has the baseline facts.
    inventory = inventory_of(build_app(tmp_path / "fresh"))
    assert "NSUserTrackingUsageDescription" in inventory.app.purpose_strings
    assert inventory.app.uses_non_exempt_encryption is False
