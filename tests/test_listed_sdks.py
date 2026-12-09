"""Embedded frameworks against Apple's list of SDKs that must ship a privacy manifest."""

from __future__ import annotations

from preflight.ios.listed_sdks import KIND, check, sdk_list
from preflight.model import Binary, Component, ComponentKind, PrivacyManifest


def component(name: str, *, kind: ComponentKind = "framework", manifest: bool = False) -> Component:
    path = f"A.app/Frameworks/{name}"
    return Component(
        kind=kind,
        name=name,
        path=path,
        privacy_manifest=PrivacyManifest(path=f"{path}/PrivacyInfo.xcprivacy")
        if manifest
        else None,
        binary=Binary(path=f"{path}/{name.split('.')[0]}", architectures=["arm64"]),
    )


def test_listed_framework_without_a_manifest_is_a_finding() -> None:
    (finding,) = check([component("Alamofire.framework")])
    assert finding.kind == KIND
    assert finding.component == "A.app/Frameworks/Alamofire.framework"
    assert finding.binary == "A.app/Frameworks/Alamofire.framework/Alamofire"
    assert (finding.sdk, finding.manifest, finding.category) == ("Alamofire", None, None)
    assert finding.source == sdk_list().source
    assert finding.message == (
        "A.app/Frameworks/Alamofire.framework is 'Alamofire' on Apple's list of SDKs that "
        "must ship a privacy manifest, and has none"
    )


def test_match_ignores_case_and_splits_apples_compound_entry() -> None:
    findings = check(
        [
            component("alamofire.framework"),
            component("openssl_grpc.framework"),
            component("BoringSSL.framework"),
        ]
    )
    assert [f.sdk for f in findings] == [
        "Alamofire",
        "BoringSSL / openssl_grpc",
        "BoringSSL / openssl_grpc",
    ]


def test_listed_framework_with_a_manifest_is_not_a_finding() -> None:
    assert check([component("FirebaseCore.framework", manifest=True)]) == []


def test_unlisted_frameworks_and_other_component_kinds_are_ignored() -> None:
    components = [
        component("Analytics.framework"),
        component("Flutter.app", kind="app"),
        component("Alamofire.app", kind="embedded_app"),
        component("Alamofire_Alamofire.bundle", kind="resource_bundle"),
        component("libAlamofire.dylib", kind="dylib"),
    ]
    assert check(components) == []
