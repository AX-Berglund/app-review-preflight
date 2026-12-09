from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from preflight import __version__
from preflight.cli import main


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
