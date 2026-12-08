"""Pre-submission legal and store-policy checks for iOS and Android apps."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("app-review-preflight")
except PackageNotFoundError:  # pragma: no cover - source checkout without an install
    __version__ = "0+unknown"

__all__ = ["__version__"]
