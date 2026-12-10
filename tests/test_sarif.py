"""The SARIF document for a rule report: its shape, its levels and where it puts a verdict.

The repository vendors no SARIF schema (decision 22), so the shape a code-scanning consumer
needs is asserted key by key on the fixture app: the document and run keys, a descriptor per
rule that ran, a result per verdict naming a declared rule, and one location each, with no
source region. The level mapping and the location strategy are each pinned to the verdicts
the fixture produces.
"""

from __future__ import annotations

import json
import plistlib
import re
from pathlib import Path
from typing import Any

import pytest

from conftest import APP_INFO, build_app, write_plist
from preflight import __version__
from preflight.model import AppInfo, Component, Inventory
from preflight.rules import Report, Rule, builtin_rules, check, parse_rule
from preflight.rules.model import SEVERITIES
from preflight.sarif import FINGERPRINT, INFORMATION_URI, LEVELS, SCHEMA, VERSION, to_sarif
from test_rules import inventory_of, rule_text

ALAMOFIRE = "Focus.app/Frameworks/Alamofire.framework"
ANALYTICS = "Focus.app/Frameworks/Analytics.framework"
LOTTIE = "Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework"
NET = "Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework"
WATCH = "Focus.app/Watch/FocusWatch.app"

# A warning that applies to the fixture: the shipped warnings are all quiet on it, so the
# middle level needs a rule of its own, on the Analytics manifest's tracking flag.
TRACKING_WARNING: dict[str, Any] = {
    "id": "tracking-declared",
    "severity": "warning",
    "match": {"manifest": {"tracking": True}},
}


def rules_with(*extra: Rule) -> list[Rule]:
    return [*builtin_rules(), *extra]


def document(inventory: Inventory, *extra: Rule) -> tuple[Report, dict[str, Any]]:
    report = check(inventory, rules_with(*extra))
    return report, to_sarif(report, inventory)


def results_by_rule(doc: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for result in doc["runs"][0]["results"]:
        grouped.setdefault(result["ruleId"], []).append(result)
    return grouped


def uri(result: dict[str, Any]) -> str:
    (location,) = result["locations"]
    physical = location["physicalLocation"]
    assert "region" not in physical  # a built archive has no source lines to point at
    return str(physical["artifactLocation"]["uri"])


@pytest.fixture
def inventory(app_bundle: Path) -> Inventory:
    return inventory_of(app_bundle)


# --- the document ---------------------------------------------------------------------------


def test_the_document_is_one_run_of_one_tool_with_the_keys_a_consumer_reads(
    inventory: Inventory,
) -> None:
    report, doc = document(inventory)
    assert doc["$schema"] == SCHEMA == "https://json.schemastore.org/sarif-2.1.0.json"
    assert doc["version"] == VERSION == "2.1.0"
    assert set(doc) == {"$schema", "version", "runs"}
    (run,) = doc["runs"]
    assert set(run) == {"tool", "results", "properties"}
    driver = run["tool"]["driver"]
    assert driver["name"] == "preflight"
    assert driver["version"] == __version__
    assert driver["informationUri"] == INFORMATION_URI
    assert driver["informationUri"].startswith("https://github.com/")
    assert len(driver["rules"]) == len(report.rules) == 10
    assert len(run["results"]) == len(report.verdicts) == 6
    assert run["properties"] == {
        "platform": "ios",
        "source": inventory.source,
        "app": {
            "identifier": "com.example.focus",
            "name": "Focus Timer",
            "version": "1.4.0",
            "build": "140",
        },
        "schema_version": inventory.schema_version,
    }
    json.loads(json.dumps(doc))  # nothing in it that JSON cannot carry


def test_every_rule_that_ran_is_a_descriptor_carrying_its_citation(inventory: Inventory) -> None:
    report, doc = document(inventory)
    descriptors = doc["runs"][0]["tool"]["driver"]["rules"]
    assert [d["id"] for d in descriptors] == [rule.id for rule in report.rules]
    for rule, descriptor in zip(report.rules, descriptors, strict=True):
        assert set(descriptor) == {
            "id",
            "shortDescription",
            "fullDescription",
            "help",
            "helpUri",
            "defaultConfiguration",
            "properties",
        }
        assert descriptor["shortDescription"] == {"text": rule.title}
        assert descriptor["fullDescription"] == {"text": rule.requirement}
        assert descriptor["helpUri"] == rule.source.url
        assert descriptor["helpUri"].startswith("https://developer.apple.com/")
        assert descriptor["defaultConfiguration"] == {"level": LEVELS[rule.severity]}
        assert descriptor["properties"] == {"severity": rule.severity}
        help_text, help_md = descriptor["help"]["text"], descriptor["help"]["markdown"]
        assert help_text.startswith(f"{rule.requirement}\n\n{rule.rationale}\n\nSource: ")
        assert rule.source.quote is not None
        assert help_text.endswith(f'"{rule.source.quote}"')
        assert f"<{rule.source.url}>" in help_md
        assert help_md.endswith(f"> {rule.source.quote}")
        assert f"compared with the page on {rule.source.last_checked}" in help_text


def test_descriptions_fit_what_a_code_scanning_tab_displays(inventory: Inventory) -> None:
    # GitHub shows shortDescription.text and fullDescription.text next to a result and caps
    # each at 1024 characters; help.markdown is shown in place of help.text when present.
    _, doc = document(inventory)
    for descriptor in doc["runs"][0]["tool"]["driver"]["rules"]:
        assert 0 < len(descriptor["shortDescription"]["text"]) <= 100, descriptor["id"]
        assert 0 < len(descriptor["fullDescription"]["text"]) <= 1024, descriptor["id"]
        assert descriptor["help"]["text"] and descriptor["help"]["markdown"], descriptor["id"]


def test_a_section_citation_is_named_in_the_help(inventory: Inventory) -> None:
    _, doc = document(inventory)
    (modes,) = [
        d
        for d in doc["runs"][0]["tool"]["driver"]["rules"]
        if d["id"] == "background-mode-declared"
    ]
    assert (
        "Source: https://developer.apple.com/app-store/review/guidelines/, section 2.5.4 "
        "(compared with the page on "
    ) in modes["help"]["text"]
    assert ">, section 2.5.4 (compared with the page on" in modes["help"]["markdown"]


# --- the results ------------------------------------------------------------------------------


def test_every_result_names_a_declared_rule_by_id_and_index(inventory: Inventory) -> None:
    _, doc = document(
        inventory, parse_rule(rule_text(**TRACKING_WARNING), "tracking-declared.yaml")
    )
    run = doc["runs"][0]
    declared = [d["id"] for d in run["tool"]["driver"]["rules"]]
    assert run["results"]  # the assertion below is vacuous on an empty run
    for result in run["results"]:
        assert result["ruleId"] in declared
        assert declared[result["ruleIndex"]] == result["ruleId"]
        assert set(result) == {
            "ruleId",
            "ruleIndex",
            "level",
            "message",
            "locations",
            "partialFingerprints",
            "properties",
        }
        assert set(result["message"]) == {"text"} and result["message"]["text"]
        assert result["properties"]["severity"] in SEVERITIES
        assert result["properties"]["facts"]  # the paths into the inventory, as text prints them


def test_levels_follow_decision_22(inventory: Inventory) -> None:
    assert LEVELS == {"blocker": "error", "warning": "warning", "question": "note"}
    report, doc = document(
        inventory, parse_rule(rule_text(**TRACKING_WARNING), "tracking-declared.yaml")
    )
    results = doc["runs"][0]["results"]
    assert [r["level"] for r in results] == [LEVELS[v.severity] for v in report.verdicts]
    assert [r["level"] for r in results] == ["error"] * 3 + ["warning"] + ["note"] * 3
    (warning,) = results_by_rule(doc)["tracking-declared"]
    assert warning["message"]["text"] == (
        f"{ANALYTICS}/PrivacyInfo.xcprivacy declares NSPrivacyTracking true"
    )
    assert warning["properties"] == {
        "severity": "warning",
        "facts": ["components[3].privacy_manifest.tracking"],
    }


def test_results_carry_the_engine_message_and_the_fact_paths(inventory: Inventory) -> None:
    report, doc = document(inventory)
    for verdict, result in zip(report.verdicts, doc["runs"][0]["results"], strict=True):
        assert result["message"]["text"] == verdict.message
        assert result["properties"]["facts"] == [fact.path for fact in verdict.facts]


# --- where a verdict is located (decision 23) -------------------------------------------------


def test_a_finding_about_api_use_is_located_at_the_binary(inventory: Inventory) -> None:
    _, doc = document(inventory)
    by_rule = results_by_rule(doc)
    assert [uri(r) for r in by_rule["required-reason-api-undeclared"]] == [
        "Focus.app/Focus",
        f"{WATCH}/FocusWatch",
    ]
    assert [uri(r) for r in by_rule["nested-manifest-in-framework"]] == [
        f"{NET}/Net_-5D3F0A1C_PackageProduct"
    ]


def test_a_finding_about_a_bundle_is_located_at_the_bundle(inventory: Inventory) -> None:
    _, doc = document(inventory)
    by_rule = results_by_rule(doc)
    # The listed-SDK findings record the framework's executable too, but the verdict is about
    # the bundle that has no manifest, so the bundle is where a reader is sent.
    assert [uri(r) for r in by_rule["listed-sdk-without-manifest"]] == [ALAMOFIRE]
    assert [uri(r) for r in by_rule["listed-sdk-manifest-nested"]] == [LOTTIE]


def test_a_manifest_verdict_is_located_at_the_manifest(inventory: Inventory) -> None:
    _, doc = document(
        inventory, parse_rule(rule_text(**TRACKING_WARNING), "tracking-declared.yaml")
    )
    (warning,) = results_by_rule(doc)["tracking-declared"]
    assert uri(warning) == f"{ANALYTICS}/PrivacyInfo.xcprivacy"


def test_app_declarations_are_located_at_the_apps_info_plist(app_bundle: Path) -> None:
    # The background mode is in the fixture; the encryption question needs the key removed,
    # and a purpose-string warning needs a placeholder.
    info = {**APP_INFO, "NSCameraUsageDescription": "TODO"}
    del info["ITSAppUsesNonExemptEncryption"]
    write_plist(app_bundle / "Info.plist", info, plistlib.FMT_BINARY)
    _, doc = document(inventory_of(app_bundle))
    by_rule = results_by_rule(doc)
    for rule_id in (
        "background-mode-declared",
        "encryption-export-undeclared",
        "purpose-string-placeholder",
    ):
        (result,) = by_rule[rule_id]
        assert uri(result) == "Focus.app/Info.plist", rule_id


def test_a_manifest_verdict_falls_back_to_the_bundle_when_the_inventory_lacks_the_manifest(
    inventory: Inventory,
) -> None:
    # A report located in a different inventory than it was computed on: the manifest the
    # fact names is not there, so the bundle path stands in rather than nothing.
    report = check(
        inventory, rules_with(parse_rule(rule_text(**TRACKING_WARNING), "tracking-declared.yaml"))
    )
    stripped = Inventory(platform="ios", source=inventory.source, app=inventory.app)
    (warning,) = results_by_rule(to_sarif(report, stripped))["tracking-declared"]
    assert uri(warning) == ANALYTICS


def test_a_location_is_a_uri_so_a_space_in_a_bundle_name_is_escaped() -> None:
    inventory = Inventory(
        platform="ios",
        source="Focus Pro.xcarchive",
        app=AppInfo(identifier="com.example.focus", background_modes=["audio"]),
        components=[Component(kind="app", name="Focus Pro", path="Focus Pro.app")],
    )
    _, doc = document(inventory)
    (result,) = results_by_rule(doc)["background-mode-declared"]
    assert uri(result) == "Focus%20Pro.app/Info.plist"


def test_an_inventory_without_its_app_bundle_still_names_the_plist() -> None:
    inventory = Inventory(platform="ios", source="x.json", app=AppInfo(background_modes=["audio"]))
    _, doc = document(inventory)
    (result,) = results_by_rule(doc)["background-mode-declared"]
    assert uri(result) == "Info.plist"


# --- fingerprints -----------------------------------------------------------------------------


def test_fingerprints_are_distinct_within_a_run_and_equal_across_scans_of_the_same_build(
    app_bundle: Path, tmp_path: Path
) -> None:
    _, first = document(inventory_of(app_bundle))
    _, second = document(inventory_of(build_app(tmp_path / "elsewhere")))
    prints = [r["partialFingerprints"][FINGERPRINT] for r in first["runs"][0]["results"]]
    assert len(set(prints)) == len(prints) == 6
    assert all(re.fullmatch(r"[0-9a-f]{64}", p) for p in prints)
    # The second scan sits at another path, so the artefact's location is not in the hash.
    assert prints == [r["partialFingerprints"][FINGERPRINT] for r in second["runs"][0]["results"]]


def test_a_fingerprint_changes_with_the_rule_the_location_or_the_message(
    inventory: Inventory,
) -> None:
    base = parse_rule(rule_text(**TRACKING_WARNING), "tracking-declared.yaml")
    renamed = parse_rule(rule_text(**{**TRACKING_WARNING, "id": "tracking-on"}), "tracking-on.yaml")
    _, doc = document(inventory, base, renamed)
    by_rule = results_by_rule(doc)
    (one,), (other,) = by_rule["tracking-declared"], by_rule["tracking-on"]
    assert one["message"] == other["message"] and uri(one) == uri(other)
    assert one["partialFingerprints"] != other["partialFingerprints"]
