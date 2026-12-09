"""Embedded frameworks against Apple's list of SDKs that must ship a privacy manifest."""

from __future__ import annotations

from preflight.ios.listed_sdks import KIND, NESTED_KIND, check, sdk_list, sdk_name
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


def test_package_product_names_resolve_to_the_sdk_in_front_of_the_hash() -> None:
    assert sdk_name("Alamofire.framework") == "Alamofire"
    assert sdk_name("Alamofire_-213FC01918BCE467_PackageProduct.framework") == "Alamofire"
    assert sdk_name("Net_-5D3F0A1C_PackageProduct.framework") == "Net"
    assert sdk_name("swift_log_7F3A9C1B2D4E5F60_PackageProduct.framework") == "swift_log"
    # No hash, no package product: the name stands as it is.
    assert sdk_name("Alamofire_PackageProduct.framework") == "Alamofire_PackageProduct"


def test_listed_package_product_without_any_manifest_is_the_plain_finding() -> None:
    (finding,) = check([component("Alamofire_-213FC01918BCE467_PackageProduct.framework")])
    assert (finding.kind, finding.sdk, finding.declared_in) == (KIND, "Alamofire", [])
    assert finding.message.endswith("must ship a privacy manifest, and has none")


def test_listed_package_product_with_the_manifest_one_level_down_is_the_nested_kind() -> None:
    product = component("Alamofire_-213FC01918BCE467_PackageProduct.framework")
    resources = Component(
        kind="resource_bundle",
        name="Alamofire_Alamofire.bundle",
        path=f"{product.path}/Alamofire_Alamofire.bundle",
        privacy_manifest=PrivacyManifest(
            path=f"{product.path}/Alamofire_Alamofire.bundle/PrivacyInfo.xcprivacy"
        ),
    )
    (finding,) = check([product, resources])
    assert (finding.kind, finding.sdk, finding.manifest) == (NESTED_KIND, "Alamofire", None)
    assert finding.declared_in == [resources.privacy_manifest.path]
    assert finding.message == (
        f"{product.path} is 'Alamofire' on Apple's list of SDKs that must ship a privacy "
        f"manifest, and has none at its root; a manifest sits in "
        f"{product.path}/Alamofire_Alamofire.bundle/PrivacyInfo.xcprivacy, a resource bundle "
        f"nested in {product.path}"
    )


def test_a_manifest_in_a_bundle_outside_the_framework_does_not_soften_the_finding() -> None:
    app = Component(kind="app", name="A.app", path="A.app")
    alamofire = component("Alamofire.framework")
    other = component("Other.framework")
    elsewhere = [
        # The static-product layout, next to the app executable: the app's business.
        Component(
            kind="resource_bundle",
            name="Alamofire_Alamofire.bundle",
            path="A.app/Alamofire_Alamofire.bundle",
            privacy_manifest=PrivacyManifest(path="A.app/Alamofire_Alamofire.bundle/P.xcprivacy"),
        ),
        # Inside another framework: that framework's business.
        Component(
            kind="resource_bundle",
            name="Other_Other.bundle",
            path=f"{other.path}/Other_Other.bundle",
            privacy_manifest=PrivacyManifest(path=f"{other.path}/Other_Other.bundle/P.xcprivacy"),
        ),
    ]
    (finding,) = check([app, alamofire, other, *elsewhere])
    assert (finding.kind, finding.component, finding.declared_in) == (KIND, alamofire.path, [])
