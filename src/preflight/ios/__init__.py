"""iOS analysers: open an artefact, inventory what it ships."""

from preflight.ios.archive import ArchiveError, open_app_bundle
from preflight.ios.inventory import scan_bundle

__all__ = ["ArchiveError", "open_app_bundle", "scan_bundle"]
