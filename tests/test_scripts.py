"""The two scripts the GitHub Action and its CI job run, imported from ``scripts/``.

``build_fixture_app`` writes the synthetic app as two archives; the counts the CI job
asserts on the Action's outputs are pinned here, against the same archives. ``action_summary``
turns the JSON report and diff into the step summary and the outputs.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType

import pytest
from click.testing import CliRunner

from preflight.cli import main as preflight
from preflight.diff import diff_inventories
from preflight.ios import open_app_bundle, scan_bundle
from preflight.model import Inventory
from preflight.rules import builtin_rules, check

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


build_fixture_app = load("build_fixture_app")
action_summary = load("action_summary")


def inventory_of(source: Path) -> Inventory:
    with open_app_bundle(source) as app:
        return scan_bundle(app, source)


# --- build_fixture_app ------------------------------------------------------------------------


def test_the_two_archives_carry_the_verdicts_and_the_changes_the_ci_job_asserts(
    tmp_path: Path,
) -> None:
    shipped, candidate = build_fixture_app.build(tmp_path / "fixture")
    assert (shipped.name, candidate.name) == ("Focus-1.4.0.xcarchive", "Focus-1.5.0.xcarchive")
    assert not (tmp_path / "fixture" / "stage").exists()  # the staging directory is gone
    assert (shipped / "Products" / "Applications" / "Focus.app" / "Focus").is_file()

    old, new = inventory_of(shipped), inventory_of(candidate)
    assert (old.app.version, new.app.version) == ("1.4.0", "1.5.0")
    report = check(new, builtin_rules())
    assert [report.count(s) for s in ("blocker", "warning", "question")] == [2, 1, 4]
    assert len(diff_inventories(old, new).changes) == 33


def test_the_script_prints_the_two_paths_and_refuses_to_overwrite(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "fixture"
    assert build_fixture_app.main(["build_fixture_app.py", str(out)]) == 0
    assert capsys.readouterr().out.splitlines() == [
        str(out / "Focus-1.4.0.xcarchive"),
        str(out / "Focus-1.5.0.xcarchive"),
    ]
    assert build_fixture_app.main(["build_fixture_app.py", str(out)]) == 1
    assert "already exists; choose an empty directory" in capsys.readouterr().err
    assert build_fixture_app.main(["build_fixture_app.py"]) == 2
    assert capsys.readouterr().err == "usage: build_fixture_app.py OUT_DIR\n"


# --- action_summary ---------------------------------------------------------------------------


@pytest.fixture
def run(tmp_path: Path) -> tuple[Path, Path, Path]:
    """The JSON report and diff of the candidate against the shipped build, plus a work dir."""
    shipped, candidate = build_fixture_app.build(tmp_path / "fixture")
    work = tmp_path / "work"
    work.mkdir()
    for args, name in (
        (["check", "--fail-on", "none", "--format", "json"], "report.json"),
        (["diff", "--format", "json", str(shipped)], "diff.json"),
    ):
        result = CliRunner().invoke(preflight, [*args, "-o", str(work / name), str(candidate)])
        assert result.exit_code == 0, result.output
    return work / "report.json", work / "diff.json", work


def test_the_summary_counts_verdicts_lists_them_and_counts_changes_by_class(
    run: tuple[Path, Path, Path],
) -> None:
    report_path, diff_path, _ = run
    report = json.loads(report_path.read_text())
    diff = json.loads(diff_path.read_text())
    lines = action_summary.summary(report, diff, "preflight.sarif").splitlines()
    assert lines[0] == "## preflight: Focus Timer Pro 1.5.0 (150)"
    assert lines[2] == (
        f"7 verdict(s) from 10 rule(s) on `{report['source']}`; SARIF written to `preflight.sarif`."
    )
    assert lines[4:9] == [
        "| Severity | Count |",
        "|---|---|",
        "| blocker | 2 |",
        "| warning | 1 |",
        "| question | 4 |",
    ]
    verdicts = [line for line in lines if line.startswith("- **")]
    assert len(verdicts) == 7
    assert verdicts[0].startswith("- **blocker** `required-reason-api-undeclared`: ")
    # Underscores in a symbol name are escaped, so the line does not turn italic.
    assert "(\\_OBJC\\_CLASS\\_$\\_NSUserDefaults)" in verdicts[0]
    start = lines.index("### Changes since the previous build (33)")
    assert lines[start + 2 : start + 6] == [
        "| Class | Changes |",
        "|---|---|",
        "| Identity | 3 |",
        "| Build environment | 3 |",
    ]
    assert "| Findings | 3 |" in lines
    assert "| Permissions |" not in "\n".join(lines)  # a class without changes has no row


def test_the_summary_without_a_diff_or_verdicts_says_so(run: tuple[Path, Path, Path]) -> None:
    report_path, _, _ = run
    report = json.loads(report_path.read_text())
    assert "### Changes" not in action_summary.summary(report, None, "x.sarif")
    quiet = {**report, "verdicts": []}
    lines = action_summary.summary(quiet, {"changes": []}, "x.sarif").splitlines()
    assert lines[2].startswith("0 verdict(s) from 10 rule(s)")
    assert lines[6:9] == ["| blocker | 0 |", "| warning | 0 |", "| question | 0 |"]
    assert not any(line.startswith("- **") for line in lines)
    assert lines[-3:] == ["### Changes since the previous build (0)", "", "No changes."]


def test_the_outputs_are_one_count_per_severity(run: tuple[Path, Path, Path]) -> None:
    report_path, _, _ = run
    report = json.loads(report_path.read_text())
    assert action_summary.outputs(report) == {"blockers": "2", "warnings": "1", "questions": "4"}


def test_main_appends_to_the_summary_and_outputs_files(run: tuple[Path, Path, Path]) -> None:
    report_path, diff_path, work = run
    summary_file, outputs_file = work / "summary.md", work / "outputs.txt"
    summary_file.write_text("earlier step\n")
    outputs_file.write_text("inventory=inv.json\n")
    status = action_summary.main(
        [
            "--report",
            str(report_path),
            "--diff",
            str(diff_path),
            "--sarif",
            "out/preflight.sarif",
            "--summary",
            str(summary_file),
            "--outputs",
            str(outputs_file),
        ]
    )
    assert status == 0
    text = summary_file.read_text()
    assert text.startswith("earlier step\n## preflight: Focus Timer Pro 1.5.0 (150)\n")
    assert "SARIF written to `out/preflight.sarif`." in text
    assert "### Changes since the previous build (33)" in text
    assert outputs_file.read_text() == "inventory=inv.json\nblockers=2\nwarnings=1\nquestions=4\n"


def test_main_prints_to_stdout_without_the_files(
    run: tuple[Path, Path, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    report_path, _, _ = run
    assert action_summary.main(["--report", str(report_path), "--sarif", "p.sarif"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("## preflight: Focus Timer Pro 1.5.0 (150)\n")
    assert out.endswith("blockers=2\nwarnings=1\nquestions=4\n")
    assert "### Changes" not in out
