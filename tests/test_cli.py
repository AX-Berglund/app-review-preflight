from __future__ import annotations

import json
from pathlib import Path

import yaml
from click.testing import CliRunner

from preflight import __version__
from preflight.cli import main
from preflight.model import SCHEMA_VERSION
from test_diff import build_new_app


def test_version_flag_reports_package_version() -> None:
    result = CliRunner().invoke(main, ["--version"])
    assert result.exit_code == 0
    assert __version__ in result.output


def test_help_names_the_input_it_runs_on() -> None:
    result = CliRunner().invoke(main, ["--help"])
    assert result.exit_code == 0
    assert "built artefact" in result.output


def test_scan_text_lists_app_components_and_manifests(ipa_file: Path) -> None:
    result = CliRunner().invoke(main, ["scan", str(ipa_file)])
    assert result.exit_code == 0, result.output
    assert "Focus Timer  com.example.focus  version 1.4.0 (140)" in result.output
    assert "background modes remote-notification   ad network IDs 1" in result.output
    assert "  URL schemes focus, focus-timer   queried schemes things" in result.output
    assert "Components (12)" in result.output
    assert (
        "embedded_app     Focus.app/Watch/FocusWatch.app  com.example.focus.watchkitapp  1.4.0  "
        "[no manifest]"
    ) in result.output
    assert "Focus.app/Frameworks/Analytics.framework  com.vendor.analytics  7.2.1  [manifest]" in (
        result.output
    )
    assert "tracks via t.vendor.example" in result.output
    assert "NSCameraUsageDescription: Scan paper notes into tasks." in result.output
    assert "Binaries (7)" in result.output
    assert "Focus.app/Focus: arm64, arm64e; 5 imported symbol(s), 3 selector(s)" in result.output
    assert "uses NSPrivacyAccessedAPICategoryFileTimestamp via _fstat, _stat" in result.output
    assert "Findings (5)" in result.output
    assert "no privacy manifest in Focus.app/Watch/FocusWatch.app covers it" in result.output
    assert "Focus.app/PrivacyInfo.xcprivacy does not declare it" in result.output
    assert "manifest-in-nested-resource-bundle: " in result.output
    assert "a resource bundle nested in Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct" in (
        result.output
    )
    assert "source: https://developer.apple.com/support/third-party-SDK-requirements/" in (
        result.output
    )
    assert "listed-sdk-manifest-in-nested-resource-bundle: " in result.output
    assert (
        "is 'Lottie' on Apple's list of SDKs that must ship a privacy manifest, and has none at "
        "its root; a manifest sits in Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct"
        ".framework/Lottie_Lottie.bundle/PrivacyInfo.xcprivacy"
    ) in result.output
    assert "Warnings (3)" in result.output


def test_scan_json_is_the_inventory(xcarchive_dir: Path) -> None:
    result = CliRunner().invoke(main, ["scan", "--format", "json", str(xcarchive_dir)])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["source"] == str(xcarchive_dir)
    assert data["app"]["build"] == "140"
    assert len(data["components"]) == 12
    assert len(data["findings"]) == 5


def test_scan_writes_to_output_file(app_bundle: Path, tmp_path: Path) -> None:
    target = tmp_path / "inventory.json"
    result = CliRunner().invoke(
        main, ["scan", "--format", "json", "-o", str(target), str(app_bundle)]
    )
    assert result.exit_code == 0, result.output
    assert result.stdout == ""
    assert "wrote" in result.stderr  # the confirmation goes to stderr, not into the file
    assert json.loads(target.read_text())["platform"] == "ios"


def test_scan_rejects_an_unknown_file_with_a_clean_error(tmp_path: Path) -> None:
    stray = tmp_path / "notes.txt"
    stray.write_text("hello")
    result = CliRunner().invoke(main, ["scan", str(stray)])
    assert result.exit_code == 1
    assert "expected an .ipa file, an .xcarchive or a .app directory" in result.output


def test_diff_text_groups_changes_by_kind(app_bundle: Path, tmp_path: Path) -> None:
    new_app = build_new_app(tmp_path / "next")
    result = CliRunner().invoke(main, ["diff", str(app_bundle), str(new_app)])
    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    assert lines[0] == "Focus Timer Pro  com.example.focus  1.4.0 (140) -> 1.5.0 (150)"
    assert lines[1:3] == [f"  old  {app_bundle}", f"  new  {new_app}"]
    assert lines[3].endswith(" change(s)")
    headings = [line for line in lines if line and not line.startswith(" ")]
    assert headings[1:] == [
        "Identity",
        "Build environment",
        "Purpose strings",
        "Background modes",
        "URL schemes",
        "Queried URL schemes",
        "Ad networks",
        "Encryption",
        "Components",
        "Privacy manifests",
        "Tracking",
        "Collected data types",
        "Accessed API categories",
        "Findings",
    ]  # no Permissions section: iOS has none, and an empty kind prints nothing
    assert "  version: 1.4.0 -> 1.5.0" in lines
    assert "  removed  NSUserTrackingUsageDescription: Used to measure ad campaigns." in lines
    assert "  added    location" in lines
    assert "  uses_non_exempt_encryption: no -> yes" in lines
    assert (
        "  added    framework  Focus.app/Frameworks/Maps.framework  com.vendor.maps  2.0" in lines
    )
    assert "  changed  Focus.app/Frameworks/Analytics.framework: version 7.2.1 -> 7.3.0" in lines
    assert "  Focus.app/Frameworks/Analytics.framework  tracking: yes -> no" in lines
    assert "  Focus.app/Frameworks/Analytics.framework  removed domain t.vendor.example" in lines
    assert (
        "  Focus.app/Frameworks/Analytics.framework  changed NSPrivacyCollectedDataTypeDeviceID: "
        "linked yes -> no"
    ) in lines
    assert (
        "  Focus.app  changed NSPrivacyAccessedAPICategoryUserDefaults: CA92.1 -> CA92.1, 1C8F.1"
    ) in lines
    assert any(
        line.startswith("  appeared  required-reason-api-undeclared: Focus.app/PlugIns/FocusWidget")
        for line in lines
    )
    assert any(line.startswith("  resolved  listed-sdk-without-manifest: ") for line in lines)


def test_diff_json_is_the_diff(app_bundle: Path, tmp_path: Path) -> None:
    new_app = build_new_app(tmp_path / "next")
    result = CliRunner().invoke(main, ["diff", "--format", "json", str(app_bundle), str(new_app)])
    assert result.exit_code == 0, result.output
    data = json.loads(result.output)
    assert data["platform"] == "ios"
    assert data["schema_version"] == SCHEMA_VERSION
    assert (data["old"]["source"], data["new"]["source"]) == (str(app_bundle), str(new_app))
    assert data["changes"][0] == {
        "kind": "identity",
        "op": "changed",
        "key": "name",
        "before": "Focus Timer",
        "after": "Focus Timer Pro",
        "component": None,
    }
    assert {c["kind"] for c in data["changes"]} >= {"components", "tracking", "findings"}


def test_diff_accepts_a_saved_inventory_on_either_side(ipa_file: Path, tmp_path: Path) -> None:
    saved = tmp_path / "shipped.json"
    scan = CliRunner().invoke(main, ["scan", "--format", "json", "-o", str(saved), str(ipa_file)])
    assert scan.exit_code == 0, scan.output

    # A side read from JSON names the artefact it was scanned from, not the JSON file.
    text = CliRunner().invoke(main, ["diff", str(saved), str(ipa_file)])
    assert text.exit_code == 0, text.output
    assert text.output.splitlines()[1:] == [
        f"  old  {ipa_file}",
        f"  new  {ipa_file}",
        "  no changes",
    ]

    as_json = CliRunner().invoke(main, ["diff", "--format", "json", str(ipa_file), str(saved)])
    assert as_json.exit_code == 0, as_json.output
    data = json.loads(as_json.output)
    assert data["changes"] == []
    assert data["new"]["source"] == str(ipa_file)

    both_saved = CliRunner().invoke(main, ["diff", str(saved), str(saved)])
    assert both_saved.exit_code == 0 and "no changes" in both_saved.output


def test_diff_writes_to_output_file(app_bundle: Path, tmp_path: Path) -> None:
    target = tmp_path / "diff.json"
    result = CliRunner().invoke(
        main, ["diff", "--format", "json", "-o", str(target), str(app_bundle), str(app_bundle)]
    )
    assert result.exit_code == 0, result.output
    assert result.stdout == ""
    assert "wrote" in result.stderr
    assert json.loads(target.read_text())["changes"] == []


def test_diff_rejects_inputs_it_cannot_compare(app_bundle: Path, tmp_path: Path) -> None:
    def run(*args: Path) -> str:
        result = CliRunner().invoke(main, ["diff", *map(str, args)])
        assert result.exit_code == 1, result.output
        return result.output

    stray = tmp_path / "notes.txt"
    stray.write_text("hello")
    assert "expected an .ipa file, an .xcarchive or a .app directory" in run(stray, app_bundle)

    broken = tmp_path / "broken.json"
    broken.write_text("{not json")
    assert "broken.json: not readable as JSON" in run(app_bundle, broken)

    other = tmp_path / "other.json"
    other.write_text(json.dumps({"hello": "world"}))
    assert "other.json: not a preflight inventory" in run(app_bundle, other)

    scanned = CliRunner().invoke(main, ["scan", "--format", "json", str(app_bundle)])
    data = json.loads(scanned.output)

    older = tmp_path / "older.json"
    older.write_text(json.dumps({**data, "schema_version": 2}))
    assert (
        "older.json: written with schema version 2; this version of preflight reads version "
        f"{SCHEMA_VERSION} only" in run(older, app_bundle)
    )

    android = tmp_path / "android.json"
    android.write_text(json.dumps({**data, "platform": "android"}))
    assert "cannot compare an ios build with an android build" in run(app_bundle, android)


def write_rule(directory: Path, **fields: object) -> Path:
    """A rule file in ``directory`` named after its id, with every required field set."""
    data: dict[str, object] = {
        "id": "demo",
        "title": "A demo rule",
        "platform": "ios",
        "severity": "blocker",
        "requirement": "Something the store requires.",
        "source": {
            "url": "https://developer.apple.com/documentation/demo",
            "quote": "A sentence from the page.",
            "last_checked": "2026-12-10",
        },
        "rationale": "Why.",
        "match": {"finding": {"kind": "required-reason-api-undeclared"}},
        **fields,
    }
    directory.mkdir(exist_ok=True)
    path = directory / f"{data['id']}.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False))
    return path


def test_check_text_reports_verdicts_with_their_citation(app_bundle: Path, tmp_path: Path) -> None:
    rules = tmp_path / "rules"
    write_rule(rules)
    write_rule(rules, id="modes", severity="question", match={"background_mode": {}})
    result = CliRunner().invoke(main, ["check", "--rules", str(rules), str(app_bundle)])
    assert result.exit_code == 1, result.output  # blockers, with the default --fail-on
    lines = result.output.splitlines()
    assert lines[0] == "Focus Timer  com.example.focus  version 1.4.0 (140)"
    assert lines[1] == f"  platform ios   {app_bundle}"
    # The ten shipped rules and the two from the directory; the demo blocker doubles the two
    # required-reason verdicts, the demo question doubles the background-mode one.
    assert lines[2] == "  12 rule(s)   9 verdict(s): 5 blocker, 4 question"
    assert lines[3] == ""
    assert lines[4].startswith("blocker   listed-sdk-without-manifest  ")  # shipped rules first
    start = lines.index("blocker   demo  A demo rule")
    assert lines[start + 1].startswith(
        "  Focus.app/Focus uses NSPrivacyAccessedAPICategoryFileTimestamp"
    )
    assert lines[start + 2] == "  facts: findings[0]"
    assert lines[start + 3] == "  requirement: Something the store requires."
    assert lines[start + 4] == (
        "  source: https://developer.apple.com/documentation/demo  (checked 2026-12-10)"
    )
    assert lines[start + 5] == ""
    assert "question  modes  A demo rule" in lines
    assert "  UIBackgroundModes declares remote-notification" in lines


def test_check_exit_status_follows_fail_on(ipa_file: Path, tmp_path: Path) -> None:
    # A build with nothing to block on: the fixture's inventory with its findings removed,
    # so the shipped rules leave one question (the background mode) and a demo rule adds one.
    scan = CliRunner().invoke(main, ["scan", "--format", "json", str(ipa_file)])
    clean = tmp_path / "clean.json"
    clean.write_text(json.dumps({**json.loads(scan.output), "findings": []}))
    rules = tmp_path / "rules"
    write_rule(rules, severity="question", match={"background_mode": {}})

    def status(*args: str) -> int:
        result = CliRunner().invoke(main, ["check", "--rules", str(rules), *args, str(clean)])
        assert "2 verdict(s): 2 question" in result.output, result.output
        return result.exit_code

    assert status() == 0  # the default, --fail-on blocker, lets questions through
    assert status("--fail-on", "warning") == 0
    assert status("--fail-on", "question") == 1
    assert status("--fail-on", "none") == 0


def test_check_json_is_the_report(ipa_file: Path, tmp_path: Path) -> None:
    rules = tmp_path / "rules"
    write_rule(rules)
    result = CliRunner().invoke(
        main, ["check", "--rules", str(rules), "--format", "json", str(ipa_file)]
    )
    assert result.exit_code == 1, result.output
    data = json.loads(result.output)
    assert data["platform"] == "ios" and data["source"] == str(ipa_file)
    assert data["schema_version"] == SCHEMA_VERSION
    ids = [r["id"] for r in data["rules"]]
    assert len(ids) == 11 and ids[-1] == "demo"  # the shipped ten, then the directory's
    assert data["rules"][-1]["origin"] == str(rules / "demo.yaml")
    assert data["rules"][0]["origin"] == f"{ids[0]}.yaml"
    demo = [v for v in data["verdicts"] if v["rule"] == "demo"]
    assert [v["facts"][0]["path"] for v in demo] == ["findings[0]", "findings[1]"]
    assert demo[0]["source"]["last_checked"] == "2026-12-10"


def test_check_sarif_is_the_report_for_a_code_scanning_tab(ipa_file: Path) -> None:
    result = CliRunner().invoke(main, ["check", "--format", "sarif", str(ipa_file)])
    assert result.exit_code == 1, result.output  # the format changes nothing about the gate
    doc = json.loads(result.output)
    assert doc["$schema"] == "https://json.schemastore.org/sarif-2.1.0.json"
    assert doc["version"] == "2.1.0"
    (run,) = doc["runs"]
    driver = run["tool"]["driver"]
    assert (driver["name"], driver["version"]) == ("preflight", __version__)
    assert driver["informationUri"] == "https://github.com/AX-Berglund/app-review-preflight"
    assert [r["id"] for r in driver["rules"]] == [
        "background-mode-declared",
        "encryption-export-undeclared",
        "listed-sdk-manifest-nested",
        "listed-sdk-without-manifest",
        "nested-manifest-in-framework",
        "nested-manifest-next-to-executable",
        "purpose-string-placeholder",
        "required-reason-api-undeclared",
        "tracking-domains-without-tracking",
        "tracking-without-usage-description",
    ]
    assert [(r["level"], r["ruleId"]) for r in run["results"]] == [
        ("error", "listed-sdk-without-manifest"),
        ("error", "required-reason-api-undeclared"),
        ("error", "required-reason-api-undeclared"),
        ("note", "background-mode-declared"),
        ("note", "listed-sdk-manifest-nested"),
        ("note", "nested-manifest-in-framework"),
    ]
    first = run["results"][0]
    assert first["locations"] == [
        {
            "physicalLocation": {
                "artifactLocation": {"uri": "Focus.app/Frameworks/Alamofire.framework"}
            }
        }
    ]
    assert first["message"]["text"].startswith(
        "Focus.app/Frameworks/Alamofire.framework is 'Alamofire' on Apple's list"
    )
    assert run["properties"]["source"] == str(ipa_file)


def test_check_accepts_a_saved_inventory(ipa_file: Path, tmp_path: Path) -> None:
    saved = tmp_path / "shipped.json"
    scan = CliRunner().invoke(main, ["scan", "--format", "json", "-o", str(saved), str(ipa_file)])
    assert scan.exit_code == 0, scan.output
    rules = tmp_path / "rules"
    write_rule(rules)
    result = CliRunner().invoke(main, ["check", "--rules", str(rules), str(saved)])
    assert result.exit_code == 1, result.output
    assert result.output.splitlines()[1] == f"  platform ios   {ipa_file}"


def test_check_writes_to_output_file_and_still_sets_the_status(
    app_bundle: Path, tmp_path: Path
) -> None:
    rules = tmp_path / "rules"
    write_rule(rules)
    target = tmp_path / "report.json"
    result = CliRunner().invoke(
        main,
        ["check", "--rules", str(rules), "--format", "json", "-o", str(target), str(app_bundle)],
    )
    assert result.exit_code == 1, result.output
    assert result.stdout == ""
    assert "wrote" in result.stderr
    verdicts = json.loads(target.read_text())["verdicts"]
    assert sum(1 for v in verdicts if v["rule"] == "demo") == 2


def test_check_rejects_a_bad_rule_file_with_a_clean_error(app_bundle: Path, tmp_path: Path) -> None:
    rules = tmp_path / "rules"
    path = write_rule(rules, severity="fatal")
    result = CliRunner().invoke(main, ["check", "--rules", str(rules), str(app_bundle)])
    assert result.exit_code == 1
    assert f"Error: {path}: does not match the rule schema: $.severity: 'fatal' is not one of" in (
        result.output
    )
    assert "Focus Timer" not in result.output  # nothing ran


def test_intake_writes_the_pack_with_every_section(ipa_file: Path) -> None:
    result = CliRunner().invoke(main, ["intake", str(ipa_file)])
    assert result.exit_code == 0, result.output  # the pack is a document, not a gate
    lines = result.output.splitlines()
    assert lines[0] == "# Intake pack: Focus Timer 1.4.0 (build 140)"
    assert f"- **Build:** `{ipa_file}`" in lines
    headings = [line for line in lines if line.startswith("## ")]
    assert headings == [
        "## 1. What needs a decision",
        "## 2. What the build declares",
        "## 3. Appendix: everything in the build",
    ]
    assert "#### B1. Listed SDK shipped without a privacy manifest" in lines
    assert "Rule `listed-sdk-without-manifest`." in lines
    assert "### Components (12)" in lines


def test_intake_with_previous_adds_the_changes_and_accepts_a_saved_inventory(
    ipa_file: Path, tmp_path: Path
) -> None:
    saved = tmp_path / "shipped.json"
    scan = CliRunner().invoke(main, ["scan", "--format", "json", "-o", str(saved), str(ipa_file)])
    assert scan.exit_code == 0, scan.output
    new_app = build_new_app(tmp_path / "next")
    result = CliRunner().invoke(main, ["intake", "--previous", str(saved), str(new_app)])
    assert result.exit_code == 0, result.output
    lines = result.output.splitlines()
    assert lines[0] == "# Intake pack: Focus Timer Pro 1.5.0 (build 150)"
    # The previous side read from JSON names the artefact it was scanned from.
    assert f"- **Previous build:** `{ipa_file}`, 1.4.0 (build 140)" in lines
    headings = [line for line in lines if line.startswith("## ")]
    assert headings[1] == "## 2. What changed since the previous build"
    assert len(headings) == 4
    assert "33 changes." in lines
    assert "**The App Privacy labels in App Store Connect need updating.**" in result.output


def test_intake_uses_extra_rules(app_bundle: Path, tmp_path: Path) -> None:
    rules = tmp_path / "rules"
    write_rule(rules, severity="question", match={"background_mode": {}})
    result = CliRunner().invoke(main, ["intake", "--rules", str(rules), str(app_bundle)])
    assert result.exit_code == 0, result.output
    assert "7 items from 11 rules: 3 blockers, 4 questions." in result.output
    assert "Rule `demo`." in result.output


def test_intake_writes_to_output_file(xcarchive_dir: Path, tmp_path: Path) -> None:
    target = tmp_path / "intake.md"
    result = CliRunner().invoke(main, ["intake", "-o", str(target), str(xcarchive_dir)])
    assert result.exit_code == 0, result.output
    assert result.stdout == ""
    assert "wrote" in result.stderr
    assert target.read_text().startswith("# Intake pack: Focus Timer 1.4.0 (build 140)\n")


def test_intake_rejects_bad_inputs_with_a_clean_error(app_bundle: Path, tmp_path: Path) -> None:
    def run(*args: str) -> str:
        result = CliRunner().invoke(main, ["intake", *args])
        assert result.exit_code == 1, result.output
        assert "# Intake pack" not in result.output
        return result.output

    stray = tmp_path / "notes.txt"
    stray.write_text("hello")
    assert "expected an .ipa file, an .xcarchive or a .app directory" in run(str(stray))

    broken = tmp_path / "broken.json"
    broken.write_text("{not json")
    assert "broken.json: not readable as JSON" in run("--previous", str(broken), str(app_bundle))

    scanned = CliRunner().invoke(main, ["scan", "--format", "json", str(app_bundle)])
    android = tmp_path / "android.json"
    android.write_text(json.dumps({**json.loads(scanned.output), "platform": "android"}))
    assert "cannot compare an android build with an ios build" in (
        run("--previous", str(android), str(app_bundle))
    )

    rules = tmp_path / "rules"
    path = write_rule(rules, severity="fatal")
    assert f"Error: {path}: does not match the rule schema" in (
        run("--rules", str(rules), str(app_bundle))
    )
