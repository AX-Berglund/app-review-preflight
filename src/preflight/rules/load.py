"""Read rule files: YAML, validated against the schema shipped next to the rules.

The shipped rules live in ``preflight/data/rules/``, one per file named after its id, with
``schema.json`` beside them. A user's directory of rule files is read the same way and
merged over the shipped set by id (decision 17 in ``docs/decisions.md``).
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from datetime import date
from functools import cache
from importlib.resources import files
from pathlib import Path
from typing import Any, cast, get_args

import yaml
from jsonschema import Draft202012Validator

from preflight.model import ComponentKind, FindingKind, Platform
from preflight.rules.model import (
    AppMatch,
    BackgroundModeMatch,
    FindingMatch,
    ManifestMatch,
    Match,
    PurposeStringMatch,
    Rule,
    Severity,
    Source,
)

DATA_PACKAGE = "preflight.data"
RULES_DIR = "rules"
SCHEMA_FILE = "schema.json"
RULE_SUFFIX = ".yaml"


class RuleError(ValueError):
    """A rule file that cannot be used, and why."""


@cache
def schema() -> dict[str, Any]:
    """The JSON schema every rule file is validated against."""
    text = files(DATA_PACKAGE).joinpath(RULES_DIR, SCHEMA_FILE).read_text(encoding="utf-8")
    return cast(dict[str, Any], json.loads(text))


@cache
def _validator() -> Draft202012Validator:
    Draft202012Validator.check_schema(schema())
    return Draft202012Validator(schema())


def builtin_rules() -> list[Rule]:
    """The rules shipped with the package, in file-name order."""
    folder = files(DATA_PACKAGE).joinpath(RULES_DIR)
    return [
        parse_rule(entry.read_text(encoding="utf-8"), entry.name)
        for entry in sorted(folder.iterdir(), key=lambda entry: entry.name)
        if entry.name.endswith(RULE_SUFFIX)
    ]


def load_rule_file(path: Path) -> Rule:
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise RuleError(f"{path}: not readable ({exc})") from exc
    return parse_rule(text, str(path))


def load_rules_dir(directory: Path) -> list[Rule]:
    """Every ``*.yaml`` directly in ``directory``, in file-name order."""
    return [load_rule_file(path) for path in sorted(directory.glob(f"*{RULE_SUFFIX}"))]


def load_rules(extra: Sequence[Path] = ()) -> list[Rule]:
    """The shipped rules, then those in each ``extra`` directory in turn.

    A rule whose id is already present replaces the earlier one in place, so a user's
    directory can retune a shipped rule (its severity, its wording) without copying the
    rest; a rule with a new id is appended.
    """
    by_id: dict[str, Rule] = {}
    for rule in builtin_rules():
        by_id[rule.id] = rule
    for directory in extra:
        for rule in load_rules_dir(directory):
            by_id[rule.id] = rule
    return list(by_id.values())


def parse_rule(text: str, origin: str) -> Rule:
    """Build a rule from the YAML ``text`` of the file ``origin``, or raise :class:`RuleError`."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise RuleError(f"{origin}: not valid YAML ({exc})") from exc
    errors = sorted(_validator().iter_errors(data), key=lambda error: error.json_path)
    if errors:
        detail = "; ".join(f"{error.json_path}: {error.message}" for error in errors[:3])
        more = f" (and {len(errors) - 3} more)" if len(errors) > 3 else ""
        raise RuleError(f"{origin}: does not match the rule schema: {detail}{more}")
    rule = cast(dict[str, Any], data)

    stem = Path(origin).name.removesuffix(RULE_SUFFIX)
    if rule["id"] != stem:
        raise RuleError(
            f"{origin}: id {rule['id']!r} does not match the file name; one rule per file, "
            f"named {rule['id']}{RULE_SUFFIX}"
        )
    source = rule["source"]
    try:
        date.fromisoformat(source["last_checked"])
    except ValueError as exc:
        raise RuleError(f"{origin}: source.last_checked {source['last_checked']!r}: {exc}") from exc

    return Rule(
        id=rule["id"],
        title=rule["title"],
        platforms=cast(tuple[Platform, ...], _tuple(rule["platform"])),
        severity=cast(Severity, rule["severity"]),
        requirement=rule["requirement"],
        source=Source(
            url=source["url"],
            last_checked=source["last_checked"],
            quote=source.get("quote"),
            section=source.get("section"),
        ),
        rationale=rule["rationale"],
        match=_match(rule["match"], origin),
        see_also=tuple(rule.get("see_also", [])),
        origin=origin,
    )


def _match(data: dict[str, Any], origin: str) -> Match:
    finding = data.get("finding")
    manifest = data.get("manifest")
    purpose = data.get("purpose_string")
    mode = data.get("background_mode")
    app = data.get("app")
    return Match(
        finding=None
        if finding is None
        else FindingMatch(
            kind=cast(tuple[FindingKind, ...], _tuple(finding.get("kind"))),
            component_kind=cast(tuple[ComponentKind, ...], _tuple(finding.get("component_kind"))),
            component_name=_regex(finding.get("component_name"), origin),
            category=_tuple(finding.get("category")),
            sdk=_tuple(finding.get("sdk")),
        ),
        manifest=None
        if manifest is None
        else ManifestMatch(
            tracking=manifest.get("tracking"),
            has_tracking_domains=manifest.get("has_tracking_domains"),
            component_kind=cast(tuple[ComponentKind, ...], _tuple(manifest.get("component_kind"))),
        ),
        purpose_string=None
        if purpose is None
        else PurposeStringMatch(
            key=_tuple(purpose.get("key")),
            text_matches=tuple(
                pattern
                for pattern in (_regex(p, origin) for p in purpose.get("text_matches", []))
                if pattern is not None
            ),
        ),
        background_mode=None
        if mode is None
        else BackgroundModeMatch(name=_tuple(mode.get("name"))),
        app=None
        if app is None
        else AppMatch(
            purpose_string_present=_tuple(app.get("purpose_string_present")),
            purpose_string_absent=_tuple(app.get("purpose_string_absent")),
            uses_non_exempt_encryption=app.get("uses_non_exempt_encryption"),
            has_background_modes=app.get("has_background_modes"),
        ),
    )


def _tuple(value: object) -> tuple[str, ...]:
    """A schema ``strings`` value (one string or a list) as a tuple; None as empty."""
    if value is None:
        return ()
    if isinstance(value, str):
        return (value,)
    return tuple(str(item) for item in cast(list[object], value))


def _regex(value: object, origin: str) -> re.Pattern[str] | None:
    if value is None:
        return None
    try:
        return re.compile(str(value))
    except re.error as exc:
        raise RuleError(f"{origin}: {value!r} is not a valid regular expression ({exc})") from exc


def schema_enums() -> dict[str, tuple[str, ...]]:
    """The enumerations the schema fixes, for the test that keeps them equal to the model's."""
    defs = schema()["$defs"]
    return {
        "platform": tuple(defs["platform"]["enum"]),
        "severity": tuple(defs["severity"]["enum"]),
        "finding_kind": tuple(defs["finding_kind"]["enum"]),
        "component_kind": tuple(defs["component_kind"]["enum"]),
    }


MODEL_ENUMS: dict[str, tuple[str, ...]] = {
    "platform": get_args(Platform),
    "severity": get_args(Severity),
    "finding_kind": get_args(FindingKind),
    "component_kind": get_args(ComponentKind),
}
"""The same enumerations as the model spells them."""
