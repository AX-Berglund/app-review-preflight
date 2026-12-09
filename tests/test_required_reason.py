"""Binary API use against the covering manifest, on components assembled by hand."""

from __future__ import annotations

from pathlib import Path

from preflight.ios.macho import MachOImports
from preflight.ios.required_reason import KIND, NESTED_KIND, api_uses, reconcile, table
from preflight.model import AccessedApi, ApiUse, Binary, Component, PrivacyManifest

FILE_TIMESTAMP = "NSPrivacyAccessedAPICategoryFileTimestamp"
DISK_SPACE = "NSPrivacyAccessedAPICategoryDiskSpace"
BOOT_TIME = "NSPrivacyAccessedAPICategorySystemBootTime"
USER_DEFAULTS = "NSPrivacyAccessedAPICategoryUserDefaults"


def imports(*symbols: str, selectors: tuple[str, ...] = ()) -> MachOImports:
    return MachOImports(path=Path("x"), symbols=set(symbols), selectors=set(selectors))


def manifest(path: str, declared: dict[str, list[str]]) -> PrivacyManifest:
    return PrivacyManifest(
        path=path,
        accessed_api_types=[AccessedApi(type=t, reasons=r) for t, r in declared.items()],
    )


def binary(path: str, *uses: ApiUse) -> Binary:
    return Binary(path=path, architectures=["arm64"], required_reason_apis=list(uses))


def use(category: str, *symbols: str, selectors: tuple[str, ...] = ()) -> ApiUse:
    return ApiUse(type=category, symbols=list(symbols), selectors=list(selectors))


def test_api_uses_groups_evidence_by_category_in_apples_order() -> None:
    found = api_uses(
        imports(
            "_stat",
            "_lstat",
            "_objc_msgSend",
            "_mach_absolute_time",
            selectors=("systemUptime", "init"),
        )
    )
    assert [(u.type, u.symbols, u.selectors) for u in found] == [
        (FILE_TIMESTAMP, ["_lstat", "_stat"], []),
        (BOOT_TIME, ["_mach_absolute_time"], ["systemUptime"]),
    ]


def test_api_uses_is_empty_when_nothing_listed_is_imported() -> None:
    assert api_uses(imports("_objc_msgSend", "_malloc", selectors=("init",))) == []


def test_a_symbol_apple_lists_twice_lands_in_both_categories() -> None:
    assert [u.type for u in api_uses(imports("_getattrlist"))] == [FILE_TIMESTAMP, DISK_SPACE]


def test_declared_category_with_a_reason_covers_the_app_binary() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        privacy_manifest=manifest("A.app/PrivacyInfo.xcprivacy", {USER_DEFAULTS: ["CA92.1"]}),
        binary=binary("A.app/A", use(USER_DEFAULTS, "_OBJC_CLASS_$_NSUserDefaults")),
    )
    assert reconcile([app]) == []


def test_undeclared_category_is_a_finding_carrying_the_evidence_and_the_manifest() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        privacy_manifest=manifest("A.app/PrivacyInfo.xcprivacy", {USER_DEFAULTS: ["CA92.1"]}),
        binary=binary("A.app/A", use(FILE_TIMESTAMP, "_stat", selectors=("fileModificationDate",))),
    )
    (finding,) = reconcile([app])
    assert finding.kind == KIND
    assert (finding.component, finding.binary) == ("A.app", "A.app/A")
    assert finding.category == FILE_TIMESTAMP
    assert (finding.symbols, finding.selectors) == (["_stat"], ["fileModificationDate"])
    assert finding.manifest == "A.app/PrivacyInfo.xcprivacy"
    assert finding.source == table().source
    assert finding.message == (
        "A.app/A uses NSPrivacyAccessedAPICategoryFileTimestamp (_stat, selector "
        "fileModificationDate); A.app/PrivacyInfo.xcprivacy does not declare it"
    )


def test_category_declared_without_a_reason_code_is_a_finding() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        privacy_manifest=manifest("A.app/PrivacyInfo.xcprivacy", {BOOT_TIME: []}),
        binary=binary("A.app/A", use(BOOT_TIME, "_mach_absolute_time")),
    )
    (finding,) = reconcile([app])
    assert finding.message.endswith("A.app/PrivacyInfo.xcprivacy declares it without a reason code")


def test_bundle_without_any_manifest_says_where_one_was_expected() -> None:
    framework = Component(
        kind="framework",
        name="F.framework",
        path="A.app/Frameworks/F.framework",
        binary=binary("A.app/Frameworks/F.framework/F", use(BOOT_TIME, "_mach_absolute_time")),
    )
    (finding,) = reconcile([framework])
    assert finding.manifest is None
    assert finding.message.endswith("no privacy manifest in A.app/Frameworks/F.framework covers it")


def test_app_and_framework_manifests_do_not_cover_each_other() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        privacy_manifest=manifest("A.app/PrivacyInfo.xcprivacy", {BOOT_TIME: ["35F9.1"]}),
        binary=binary("A.app/A", use(FILE_TIMESTAMP, "_stat")),
    )
    framework = Component(
        kind="framework",
        name="F.framework",
        path="A.app/Frameworks/F.framework",
        privacy_manifest=manifest(
            "A.app/Frameworks/F.framework/PrivacyInfo.xcprivacy", {FILE_TIMESTAMP: ["C617.1"]}
        ),
        binary=binary("A.app/Frameworks/F.framework/F", use(BOOT_TIME, "_mach_absolute_time")),
    )
    findings = reconcile([app, framework])
    assert [(f.binary, f.category) for f in findings] == [
        ("A.app/A", FILE_TIMESTAMP),
        ("A.app/Frameworks/F.framework/F", BOOT_TIME),
    ]


def test_bare_dylib_is_covered_by_the_nearest_enclosing_bundle() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        privacy_manifest=manifest("A.app/PrivacyInfo.xcprivacy", {BOOT_TIME: ["35F9.1"]}),
    )
    widget = Component(
        kind="extension",
        name="W.appex",
        path="A.app/PlugIns/W.appex",
        privacy_manifest=manifest("A.app/PlugIns/W.appex/PrivacyInfo.xcprivacy", {}),
    )
    in_app = Component(
        kind="dylib",
        name="libx.dylib",
        path="A.app/Frameworks/libx.dylib",
        binary=binary("A.app/Frameworks/libx.dylib", use(BOOT_TIME, "_mach_absolute_time")),
    )
    in_widget = Component(
        kind="dylib",
        name="liby.dylib",
        path="A.app/PlugIns/W.appex/Frameworks/liby.dylib",
        binary=binary(
            "A.app/PlugIns/W.appex/Frameworks/liby.dylib", use(BOOT_TIME, "_mach_absolute_time")
        ),
    )
    (finding,) = reconcile([app, widget, in_app, in_widget])
    assert finding.binary == "A.app/PlugIns/W.appex/Frameworks/liby.dylib"
    assert finding.manifest == "A.app/PlugIns/W.appex/PrivacyInfo.xcprivacy"


def test_an_embedded_app_is_covered_by_its_own_manifest_and_covers_what_sits_in_it() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        privacy_manifest=manifest(
            "A.app/PrivacyInfo.xcprivacy", {USER_DEFAULTS: ["CA92.1"], BOOT_TIME: ["35F9.1"]}
        ),
    )
    watch = Component(
        kind="embedded_app",
        name="W.app",
        path="A.app/Watch/W.app",
        binary=binary("A.app/Watch/W.app/W", use(USER_DEFAULTS, "_OBJC_CLASS_$_NSUserDefaults")),
    )
    in_watch = Component(
        kind="dylib",
        name="libx.dylib",
        path="A.app/Watch/W.app/Frameworks/libx.dylib",
        binary=binary(
            "A.app/Watch/W.app/Frameworks/libx.dylib", use(BOOT_TIME, "_mach_absolute_time")
        ),
    )
    resources = Component(
        kind="resource_bundle",
        name="Sdk_Sdk.bundle",
        path="A.app/Watch/W.app/Sdk_Sdk.bundle",
        privacy_manifest=manifest(
            "A.app/Watch/W.app/Sdk_Sdk.bundle/PrivacyInfo.xcprivacy", {BOOT_TIME: ["35F9.1"]}
        ),
    )
    executable, dylib = reconcile([app, watch, in_watch, resources])
    # The phone app declares both categories; neither declaration is the watch app's.
    assert (executable.kind, executable.component, executable.manifest) == (
        KIND,
        "A.app/Watch/W.app",
        None,
    )
    assert executable.message.endswith("no privacy manifest in A.app/Watch/W.app covers it")
    # The dylib is covered by the watch app, and the bundle nested in the watch app speaks
    # for it, not the one nested in the phone app.
    assert (dylib.kind, dylib.component) == (NESTED_KIND, "A.app/Watch/W.app/Frameworks/libx.dylib")
    assert dylib.declared_in == ["A.app/Watch/W.app/Sdk_Sdk.bundle/PrivacyInfo.xcprivacy"]
    assert dylib.message.endswith("a resource bundle nested in A.app/Watch/W.app")


def test_a_shared_symbol_is_accounted_for_once_either_category_is_declared() -> None:
    def app(*uses: ApiUse) -> Component:
        return Component(
            kind="app",
            name="A.app",
            path="A.app",
            privacy_manifest=manifest("A.app/PrivacyInfo.xcprivacy", {DISK_SPACE: ["E174.1"]}),
            binary=binary("A.app/A", *uses),
        )

    shared = [use(FILE_TIMESTAMP, "_getattrlist"), use(DISK_SPACE, "_getattrlist")]
    assert reconcile([app(*shared)]) == []

    (finding,) = reconcile([app(use(FILE_TIMESTAMP, "_getattrlist", "_stat"), shared[1])])
    assert finding.category == FILE_TIMESTAMP
    assert finding.symbols == ["_stat"]  # getattrlist is explained by the disk-space declaration


def test_static_package_manifest_next_to_the_executable_is_the_nested_kind() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        privacy_manifest=manifest("A.app/PrivacyInfo.xcprivacy", {}),
        binary=binary("A.app/A", use(USER_DEFAULTS, "_OBJC_CLASS_$_NSUserDefaults")),
    )
    sdk_resources = Component(
        kind="resource_bundle",
        name="Sdk_Sdk.bundle",
        path="A.app/Sdk_Sdk.bundle",
        privacy_manifest=manifest(
            "A.app/Sdk_Sdk.bundle/PrivacyInfo.xcprivacy", {USER_DEFAULTS: ["C56D.1"]}
        ),
    )
    (finding,) = reconcile([app, sdk_resources])
    assert finding.kind == NESTED_KIND
    assert finding.manifest == "A.app/PrivacyInfo.xcprivacy"
    assert finding.declared_in == ["A.app/Sdk_Sdk.bundle/PrivacyInfo.xcprivacy"]
    assert finding.message.endswith(
        "A.app/PrivacyInfo.xcprivacy does not declare it; declared in "
        "A.app/Sdk_Sdk.bundle/PrivacyInfo.xcprivacy, a resource bundle nested in A.app"
    )


def test_dynamic_package_product_with_the_manifest_one_level_down_is_the_nested_kind() -> None:
    product = "A.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework"
    framework = Component(
        kind="framework",
        name="Net_-5D3F0A1C_PackageProduct.framework",
        path=product,
        binary=binary(f"{product}/Net_-5D3F0A1C_PackageProduct", use(DISK_SPACE, "_statfs")),
    )
    resources = Component(
        kind="resource_bundle",
        name="Net_Net.bundle",
        path=f"{product}/Net_Net.bundle",
        privacy_manifest=manifest(
            f"{product}/Net_Net.bundle/PrivacyInfo.xcprivacy", {DISK_SPACE: ["E174.1"]}
        ),
    )
    (finding,) = reconcile([framework, resources])
    assert finding.kind == NESTED_KIND
    assert finding.manifest is None
    assert finding.declared_in == [f"{product}/Net_Net.bundle/PrivacyInfo.xcprivacy"]
    assert finding.message == (
        f"{product}/Net_-5D3F0A1C_PackageProduct uses NSPrivacyAccessedAPICategoryDiskSpace "
        f"(_statfs); no privacy manifest in {product} covers it; declared in "
        f"{product}/Net_Net.bundle/PrivacyInfo.xcprivacy, a resource bundle nested in {product}"
    )


def test_nested_declaration_without_a_reason_code_does_not_soften_the_finding() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        binary=binary("A.app/A", use(DISK_SPACE, "_statfs")),
    )
    resources = Component(
        kind="resource_bundle",
        name="Sdk_Sdk.bundle",
        path="A.app/Sdk_Sdk.bundle",
        privacy_manifest=manifest("A.app/Sdk_Sdk.bundle/PrivacyInfo.xcprivacy", {DISK_SPACE: []}),
    )
    (finding,) = reconcile([app, resources])
    assert finding.kind == KIND
    assert finding.declared_in == []


def test_a_resource_bundle_inside_another_framework_says_nothing_about_the_app() -> None:
    app = Component(
        kind="app",
        name="A.app",
        path="A.app",
        privacy_manifest=manifest("A.app/PrivacyInfo.xcprivacy", {}),
        binary=binary("A.app/A", use(BOOT_TIME, "_mach_absolute_time")),
    )
    framework = Component(
        kind="framework", name="Net.framework", path="A.app/Frameworks/Net.framework"
    )
    nested = Component(
        kind="resource_bundle",
        name="Net_Net.bundle",
        path="A.app/Frameworks/Net.framework/Net_Net.bundle",
        privacy_manifest=manifest(
            "A.app/Frameworks/Net.framework/Net_Net.bundle/PrivacyInfo.xcprivacy",
            {BOOT_TIME: ["35F9.1"]},
        ),
    )
    (finding,) = reconcile([app, framework, nested])
    assert (finding.kind, finding.binary) == (KIND, "A.app/A")
    assert finding.declared_in == []
    assert finding.message.endswith("A.app/PrivacyInfo.xcprivacy does not declare it")


def test_components_without_a_binary_or_without_api_use_yield_nothing() -> None:
    components = [
        Component(kind="app", name="A.app", path="A.app"),
        Component(
            kind="framework",
            name="F.framework",
            path="A.app/Frameworks/F.framework",
            binary=binary("A.app/Frameworks/F.framework/F"),
        ),
    ]
    assert reconcile(components) == []
