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
from preflight.intake import render_intake
from preflight.ios import ArchiveError, open_app_bundle, scan_bundle
from preflight.model import Inventory, InventoryFormatError
from preflight.render import render_diff_text, render_report_text, render_text
from preflight.rules import SEVERITIES, Report, Rule, RuleError, Severity, load_rules
from preflight.rules import check as run_rules
from preflight.sarif import to_sarif

_INPUT = click.Path(exists=True, path_type=Path)

_output_option = click.option(
    "-o",
    "--output",
    type=click.Path(dir_okay=False, writable=True, path_type=Path),
    help="Write to this file instead of standard output.",
)

_rules_option = click.option(
    "--rules",
    "rule_dirs",
    multiple=True,
    type=click.Path(exists=True, file_okay=False, path_type=Path),
    help="A directory of rule files to load in addition to the shipped rules; a rule with "
    "the id of a shipped rule replaces it. May be given more than once.",
)


def _output_options(
    *formats: str, help: str
) -> Callable[[Callable[..., None]], Callable[..., None]]:
    """``-o`` and ``--format`` with the given choices, the first of them the default."""

    def decorate(command: Callable[..., None]) -> Callable[..., None]:
        for option in (
            _output_option,
            click.option(
                "--format",
                "fmt",
                type=click.Choice(list(formats)),
                default=formats[0],
                show_default=True,
                help=help,
            ),
        ):
            command = option(command)
        return command

    return decorate


_TEXT_OR_JSON = _output_options(
    "text", "json", help="Text for people, JSON for diffing and for other tools."
)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "-V", "--version", prog_name="preflight")
def main() -> None:
    """Pre-submission legal and store-policy checks for iOS and Android apps.

    Runs on the built artefact (an .ipa or .xcarchive today) and reports what a
    reviewer would ask about, before you press Submit.
    """


@main.command()
@click.argument("artefact", type=_INPUT)
@_TEXT_OR_JSON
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
@_TEXT_OR_JSON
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
@_rules_option
@click.option(
    "--fail-on",
    type=click.Choice([*SEVERITIES, "none"]),
    default="blocker",
    show_default=True,
    help="Exit with status 1 when a verdict of this severity or worse exists.",
)
@_output_options(
    "text",
    "json",
    "sarif",
    help="Text for people, JSON for other tools, SARIF 2.1.0 for a code-scanning tab.",
)
def check(
    artefact: Path, rule_dirs: tuple[Path, ...], fail_on: str, fmt: str, output: Path | None
) -> None:
    """Run the rule pack over ARTEFACT and report every verdict with its citation.

    Each verdict names the rule, its severity (blocker, warning or question), the facts of
    the build that matched with their paths into the inventory, the requirement the rule
    stands on, and the page it is written on with the date it was last checked. A question
    is something a reviewer must answer, not a verdict on the build.

    With `--format sarif` the report is a SARIF 2.1.0 document for a code-scanning tab:
    one result per verdict (blocker as error, warning as warning, question as note), located
    at the path inside the artefact it is about.

    ARTEFACT is an .ipa, .xcarchive or .app, or a JSON inventory written earlier by
    `preflight scan --format json`.
    """
    inventory = _load(artefact)
    report = run_rules(inventory, _rules(rule_dirs))
    if fmt == "sarif":
        _emit(to_sarif(report, inventory), output)
    else:
        _emit(report.to_dict() if fmt == "json" else render_report_text(report), output)
    if _fails(report, fail_on):
        sys.exit(1)


@main.command()
@click.argument("build", type=_INPUT)
@click.option(
    "--previous",
    type=_INPUT,
    help="The build that shipped before this one, to list what changed since: an .ipa, "
    ".xcarchive or .app, or a JSON inventory written by `preflight scan --format json`.",
)
@_rules_option
@_output_option
def intake(
    build: Path, previous: Path | None, rule_dirs: tuple[Path, ...], output: Path | None
) -> None:
    """Write the intake pack for BUILD: the document a reviewer reads instead of the app.

    One Markdown file, meant to be pasted into a ticket or sent as it is, in the order a
    legal or privacy reviewer reads: what needs a decision (every rule verdict, blockers
    first, with the facts of the build behind it and the Apple page it stands on), what
    changed since the previous build when --previous is given, what the build declares
    (purpose strings as the user reads them, tracking, collected data, required-reason API
    declarations, background modes, URL schemes, encryption), and an appendix listing every
    bundle and what the scan could not read. The exit status is 0 whatever the verdicts;
    `preflight check` is the gate.

    BUILD is an .ipa, .xcarchive or .app, or a JSON inventory written earlier by
    `preflight scan --format json`.
    """
    rules = _rules(rule_dirs)
    inventory = _load(build)
    diff = None
    if previous is not None:
        try:
            diff = diff_inventories(_load(previous), inventory)
        except DiffError as exc:
            raise click.ClickException(str(exc)) from exc
    _emit(render_intake(inventory, run_rules(inventory, rules), diff), output)


def _rules(rule_dirs: tuple[Path, ...]) -> list[Rule]:
    try:
        return load_rules(rule_dirs)
    except RuleError as exc:
        raise click.ClickException(str(exc)) from exc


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
