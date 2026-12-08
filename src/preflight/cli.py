"""Command-line entry point."""

import click

from preflight import __version__


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(__version__, "-V", "--version", prog_name="preflight")
def main() -> None:
    """Pre-submission legal and store-policy checks for iOS and Android apps.

    Runs on the built artefact (an .ipa or .xcarchive today) and reports what a
    reviewer would ask about, before you press Submit.
    """
