"""Command-line entry point."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import click

from preflight import __version__
from preflight.diff import DiffError, diff_inventories
from preflight.ios import ArchiveError, open_app_bundle, scan_bundle
from preflight.model import Inventory, InventoryFormatError
from preflight.render import render_diff_text, render_report_text, render_text
from preflight.rules import SEVERITIES, Report, RuleError, Severity, load_rules
from preflight.rules import check as run_rules

_INPUT = click.Path(exists=True, path_type=Path)


def _output_options(command: Callable[..., None]) -> Callable[..., None]:
    for option in (
        click.option(
            "-o",
            "--output",
            type=click.Path(dir_okay=False, writable=True, path_type=Path),
            help="Write to this file instead of standard output.",
        ),
        click.option(
            "--format",
            "fmt",
            type=click.Choice(["text", "json"]),
            default="text",
            show_default=True,
            help="Text for people, JSON for diffing and for other tools.",
        ),
    ):
        command = option(command)
    return command


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "-V", "--version", prog_name="preflight")
def main() -> None:
    """Pre-submission legal and store-policy checks for iOS and Android apps.

    Runs on the built artefact (an .ipa or .xcarchive today) and reports what a
    reviewer would ask about, before you press Submit.
    """


@main.command()
@click.argument("artefact", type=_INPUT)
@_output_options
def scan(artefact: Path, fmt: str, output: Path | None) -> None:
    """Inventory what ARTEFACT ships and report what its declarations leave out.

    Lists every bundle with its version and privacy manifest, reads the imported symbols
    of every executable, and reports required-reason API use that no covering manifest
    declares, and listed SDKs shipped without a manifest.

    ARTEFACT is an .ipa file, an .xcarchive directory or a .app directory.
    """
    inventory = _scan(artefact)
    _emit(inventory.to_dict() if fmt == "json" else render_text(inventory), output)


@main.command()
@click.argument("old", type=_INPUT)
@click.argument("new", type=_INPUT)
@_output_options
def diff(old: Path, new: Path, fmt: str, output: Path | None) -> None:
    """Report what changed between the OLD build and the NEW one.

    Every change is listed under its kind: app identity, build environment, purpose
    strings, background modes and URL schemes, ad networks and encryption, components,
    privacy manifest declarations, and findings that appeared or resolved. The diff states
    what differs, not whether it matters.

    OLD and NEW are each an .ipa, .xcarchive or .app, or a JSON inventory written earlier
    by `preflight scan --format json`, in any combination.
    """
    try:
        result = diff_inventories(_load(old), _load(new))
    except DiffError as exc:
        raise click.ClickException(str(exc)) from exc
    _emit(result.to_dict() if fmt == "json" else render_diff_text(result), output)


@main.command()
@click.argument("artefact", type=_INPUT)
@click.option(
    "--rules",
    "rule_dirs",
    multiple=True,
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="A directory of rule files to load in addition to the shipped rules; a rule with "
    "the id of a shipped rule replaces it. May be given more than once.",
)
@click.option(
    "--fail-on",
    type=click.Choice([*SEVERITIES, "none"]),
    default="blocker",
    show_default=True,
    help="Exit with status 1 when a verdict of this severity or worse exists.",
)
@_output_options
def check(
    artefact: Path, rule_dirs: tuple[Path, ...], fail_on: str, fmt: str, output: Path | None
) -> None:
    """Run the rule pack over ARTEFACT and report every verdict with its citation.

    Each verdict names the rule, its severity (blocker, warning or question), the facts of
    the build that matched with their paths into the inventory, the requirement the rule
    stands on, and the page it is written on with the date it was last checked. A question
    is something a reviewer must answer, not a verdict on the build.

    ARTEFACT is an .ipa, .xcarchive or .app, or a JSON inventory written earlier by
    `preflight scan --format json`.
    """
    try:
        rules = load_rules(rule_dirs)
    except RuleError as exc:
        raise click.ClickException(str(exc)) from exc
    report = run_rules(_load(artefact), rules)
    _emit(report.to_dict() if fmt == "json" else render_report_text(report), output)
    if _fails(report, fail_on):
        sys.exit(1)


def _fails(report: Report, fail_on: str) -> bool:
    """Whether the worst verdict is at least as severe as ``fail_on``."""
    worst = report.worst()
    if worst is None or fail_on == "none":
        return False
    return SEVERITIES.index(worst) <= SEVERITIES.index(cast(Severity, fail_on))


def _load(path: Path) -> Inventory:
    """An inventory from a saved JSON scan, or from scanning the artefact at ``path``."""
    if path.suffix != ".json":
        return _scan(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise click.ClickException(f"{path}: not readable as JSON ({exc})") from exc
    try:
        return Inventory.from_dict(data)
    except InventoryFormatError as exc:
        raise click.ClickException(f"{path}: {exc}") from exc


def _scan(artefact: Path) -> Inventory:
    try:
        with open_app_bundle(artefact) as app:
            return scan_bundle(app, artefact)
    except ArchiveError as exc:
        raise click.ClickException(str(exc)) from exc


def _emit(content: dict[str, Any] | str, output: Path | None) -> None:
    text = content if isinstance(content, str) else json.dumps(content, indent=2) + "\n"
    if output is None:
        click.echo(text, nl=False)
    else:
        output.write_text(text)
        click.echo(f"wrote {output}", err=True)
