"""Data the checks run on, shipped with the package: Apple's lists, with their sources.

Each file records the URL it was taken from and the date it was last compared with that
page, and is edited only against the page, never from memory.
"""

from __future__ import annotations

from functools import cache
from importlib.resources import files
from typing import Any

import yaml


@cache
def load(name: str) -> dict[str, Any]:
    """Parse ``preflight/data/<name>`` once and return its top-level mapping."""
    text = files(__package__).joinpath(name).read_text(encoding="utf-8")
    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError(f"{name}: expected a mapping at the top level")
    return {str(key): value for key, value in data.items()}
