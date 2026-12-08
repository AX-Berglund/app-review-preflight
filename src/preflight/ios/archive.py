"""Open an iOS build artefact and locate the application bundle inside it."""

from __future__ import annotations

import tempfile
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class ArchiveError(ValueError):
    """The input is not an artefact this tool knows how to open."""


@contextmanager
def open_app_bundle(source: Path) -> Iterator[Path]:
    """Yield the ``.app`` bundle inside ``source``.

    Accepts an ``.ipa`` (unpacked into a temporary directory for the duration of the
    context), an ``.xcarchive`` directory, or a bare ``.app`` directory.
    """
    if source.is_dir() and source.suffix == ".app":
        yield source
    elif source.is_dir() and source.suffix == ".xcarchive":
        yield _single_app(source / "Products" / "Applications", source)
    elif source.is_file() and source.suffix == ".ipa":
        with tempfile.TemporaryDirectory(prefix="preflight-") as tmp:
            try:
                with zipfile.ZipFile(source) as archive:
                    archive.extractall(tmp)
            except zipfile.BadZipFile as exc:
                raise ArchiveError(f"{source}: not a valid .ipa (zip) file") from exc
            yield _single_app(Path(tmp) / "Payload", source)
    else:
        raise ArchiveError(f"{source}: expected an .ipa file, an .xcarchive or a .app directory")


def _single_app(parent: Path, source: Path) -> Path:
    apps = sorted(p for p in parent.glob("*.app") if p.is_dir()) if parent.is_dir() else []
    if len(apps) != 1:
        raise ArchiveError(
            f"{source}: expected exactly one .app under {parent.name}/, found {len(apps)}"
        )
    return apps[0]
