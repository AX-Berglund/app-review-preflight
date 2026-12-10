"""Write the synthetic app the test suite builds as two archives on disk.

The test suite assembles an iOS app from plists and hand-made Mach-O bytes
(``tests/conftest.py``) and a second release of it with one edit per change class
(``tests/test_diff.py``); nothing binary is committed. This script writes both as
``.xcarchive`` directories so that something outside pytest, the GitHub Action's own CI
job, can run on a build whose verdicts are known::

    uv run python scripts/build_fixture_app.py OUT_DIR

writes ``OUT_DIR/Focus-1.4.0.xcarchive``, the build that shipped, and
``OUT_DIR/Focus-1.5.0.xcarchive``, the candidate. On the shipped rules the candidate has
two blockers, one warning and four questions, and the diff between the two builds has
33 changes; ``tests/test_scripts.py`` pins both.
"""

from __future__ import annotations

import plistlib
import shutil
import sys
from pathlib import Path

TESTS = Path(__file__).resolve().parent.parent / "tests"
sys.path.insert(0, str(TESTS))

from conftest import build_app, write_plist  # type: ignore[import-not-found]  # noqa: E402
from test_diff import build_new_app  # type: ignore[import-not-found]  # noqa: E402

SHIPPED = "Focus-1.4.0.xcarchive"
CANDIDATE = "Focus-1.5.0.xcarchive"


def archive(app: Path, target: Path) -> Path:
    """Lay a built ``.app`` out the way Xcode's archive does."""
    shutil.copytree(app, target / "Products" / "Applications" / app.name)
    write_plist(target / "Info.plist", {"Name": app.stem}, plistlib.FMT_XML)
    return target


def build(out: Path) -> tuple[Path, Path]:
    """The shipped and the candidate archive under ``out``; neither may exist yet."""
    for name in (SHIPPED, CANDIDATE):
        if (out / name).exists():
            raise FileExistsError(f"{out / name} already exists; choose an empty directory")
    stage = out / "stage"
    try:
        shipped = archive(build_app(stage / "shipped"), out / SHIPPED)
        candidate = archive(build_new_app(stage / "candidate"), out / CANDIDATE)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return shipped, candidate


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(f"usage: {Path(argv[0]).name} OUT_DIR", file=sys.stderr)
        return 2
    try:
        for path in build(Path(argv[1])):
            print(path)
    except FileExistsError as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
