"""The shipped data files: shape, provenance, and the facts the checks rely on."""

from __future__ import annotations

import re

from preflight.data import load

ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

EXPECTED_CATEGORIES = {
    "NSPrivacyAccessedAPICategoryFileTimestamp",
    "NSPrivacyAccessedAPICategorySystemBootTime",
    "NSPrivacyAccessedAPICategoryDiskSpace",
    "NSPrivacyAccessedAPICategoryActiveKeyboards",
    "NSPrivacyAccessedAPICategoryUserDefaults",
}


def test_required_reason_file_has_apples_five_categories_with_reasons_and_evidence() -> None:
    data = load("required_reason_apis.yaml")
    assert data["source"]["url"].startswith("https://developer.apple.com/")
    assert ISO_DATE.match(data["source"]["retrieved"])
    categories = data["categories"]
    assert {c["type"] for c in categories} == EXPECTED_CATEGORIES
    for category in categories:
        assert category["reasons"], category["type"]
        assert all(re.fullmatch(r"[0-9A-F]{4}\.\d", r) for r in category["reasons"])
        assert category["apis"], category["type"]
        for api in category["apis"]:
            evidence = api.get("symbols", []) + api.get("selectors", [])
            assert evidence, f"{category['type']}: {api['name']} has no symbol or selector"


def test_required_reason_symbols_are_unique_within_a_category() -> None:
    for category in load("required_reason_apis.yaml")["categories"]:
        for key in ("symbols", "selectors"):
            seen = [name for api in category["apis"] for name in api.get(key, [])]
            assert len(seen) == len(set(seen)), (category["type"], key)


def test_sdk_list_matches_the_count_on_apples_page_and_has_no_duplicates() -> None:
    data = load("privacy_impacting_sdks.yaml")
    assert (
        data["source"]["url"] == "https://developer.apple.com/support/third-party-SDK-requirements/"
    )
    assert ISO_DATE.match(data["source"]["retrieved"])
    sdks = data["sdks"]
    assert len(sdks) == 86
    assert len({s.lower() for s in sdks}) == 86
    assert "Alamofire" in sdks and "BoringSSL / openssl_grpc" in sdks


def test_loading_is_cached_per_file() -> None:
    assert load("privacy_impacting_sdks.yaml") is load("privacy_impacting_sdks.yaml")
