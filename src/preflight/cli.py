"""Command-line entry point."""

from __future__ import annotations

import json
from pathlib import Path

import click

from preflight import __version__
from preflight.ios import ArchiveError, open_app_bundle, scan_bundle
from preflight.render import render_text


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "-V", "--version", prog_name="preflight")
def main() -> None:
    """Pre-submission legal and store-policy checks for iOS and Android apps.

    Runs on the built artefact (an .ipa or .xcarchive today) and reports what a
    reviewer would ask about, before you press Submit.
    """


@main.command()
@click.argument("artefact", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["text", "json"]),
    default="text",
    show_default=True,
    help="Text for people, JSON for diffing and for other tools.",
)
@click.option(
    "-o",
    "--output",
    type=click.Path(dir_okay=False, writable=True, path_type=Path),
    help="Write to this file instead of standard output.",
)
def scan(artefact: Path, fmt: str, output: Path | None) -> None:
    """Inventory what ARTEFACT ships and report what its declarations leave out.

    Lists every bundle with its version and privacy manifest, reads the imported symbols
    of every executable, and reports required-reason API use that no covering manifest
    declares, and listed SDKs shipped without a manifest.

    ARTEFACT is an .ipa file, an .xcarchive directory or a .app directory.
    """
    try:
        with open_app_bundle(artefact) as app:
            inventory = scan_bundle(app, artefact)
    except ArchiveError as exc:
        raise click.ClickException(str(exc)) from exc

    text = (
        json.dumps(inventory.to_dict(), indent=2) + "\n"
        if fmt == "json"
        else render_text(inventory)
    )
    if output is None:
        click.echo(text, nl=False)
    else:
        output.write_text(text)
        click.echo(f"wrote {output}", err=True)
