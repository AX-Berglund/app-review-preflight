from __future__ import annotations

import json
from pathlib import Path

import pytest

from preflight.ios import open_app_bundle, scan_bundle
from preflight.model import SCHEMA_VERSION, Inventory, InventoryFormatError


def inventory_of(source: Path) -> Inventory:
    with open_app_bundle(source) as app:
        return scan_bundle(app, source)


def test_inventory_survives_a_round_trip_through_json(app_bundle: Path) -> None:
    inventory = inventory_of(app_bundle)
    loaded = Inventory.from_dict(json.loads(json.dumps(inventory.to_dict())))
    assert loaded == inventory


def test_a_json_that_is_not_an_inventory_is_refused() -> None:
    with pytest.raises(InventoryFormatError, match="not a preflight inventory"):
        Inventory.from_dict({"hello": "world"})
    with pytest.raises(InventoryFormatError, match="expected an object"):
        Inventory.from_dict(["not", "an", "object"])
    with pytest.raises(InventoryFormatError, match="components: expected a list, got str"):
        Inventory.from_dict(
            {"platform": "ios", "schema_version": SCHEMA_VERSION, "components": "x"}
        )


def test_another_schema_version_is_refused_not_upgraded(app_bundle: Path) -> None:
    data = inventory_of(app_bundle).to_dict()
    data["schema_version"] = SCHEMA_VERSION - 1
    with pytest.raises(InventoryFormatError, match=f"reads version {SCHEMA_VERSION} only"):
        Inventory.from_dict(data)
    data["schema_version"] = SCHEMA_VERSION + 1
    with pytest.raises(InventoryFormatError, match="Scan the artefact again"):
        Inventory.from_dict(data)


def test_unknown_literal_values_are_refused(app_bundle: Path) -> None:
    data = inventory_of(app_bundle).to_dict()
    data["platform"] = "windows"
    with pytest.raises(
        InventoryFormatError, match="platform: 'windows' is not one of ios, android"
    ):
        Inventory.from_dict(data)
    data["platform"] = "ios"
    data["findings"][0]["kind"] = "made-up"
    with pytest.raises(InventoryFormatError, match="finding kind"):
        Inventory.from_dict(data)


def test_wrongly_typed_fields_fall_back_to_their_defaults(app_bundle: Path) -> None:
    data = inventory_of(app_bundle).to_dict()
    data["app"]["ad_network_ids"] = "two"
    data["app"]["uses_non_exempt_encryption"] = "no"
    data["app"]["background_modes"] = ["location", 7]
    loaded = Inventory.from_dict(data)
    assert loaded.app.ad_network_ids == 0
    assert loaded.app.uses_non_exempt_encryption is None
    assert loaded.app.background_modes == ["location"]
