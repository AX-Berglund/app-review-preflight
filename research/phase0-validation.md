# Phase 0 validation log

Checks that decide whether the plan in [`solution-ideas.md`](solution-ideas.md),
section 5, holds. Dated entries, results stated plainly, open items at the end.

## 8 December 2026: greenlight liveness (design decision 8)

Question: is `RevylAI/greenlight` active enough that contributing the inventory and the
rule pack there beats starting a new repository? The criterion was set in advance: no
push since 5 August 2026 means dormant.

Measured through the GitHub API on 8 December 2026:

| Signal | Value |
|---|---|
| Last push to `main` | 2026-08-05, "fix(playscan): detect per-library 64-bit gaps" (#28) |
| Latest release | v0.2.0, 2026-07-28 |
| Stars / forks | 2,507 / 147 |
| Open issues and pull requests | 13 |
| Outside pull requests awaiting a response | #29 (2026-09-07); #32, #33, #34, #35 (2026-09-19). None answered. |
| Licence / language | MIT / Go |

Result: dormant by the criterion. Decision 8 resolves to a new repository. The inventory
format should stay importable by greenlight in case it wakes up.

## 8 December 2026: Checks by Google

`checks.google.com` and `checks.area120.google.com` both redirect to `www.google.com`;
`developers.google.com/checks` returns 404. Consistent with the landscape research. No
shutdown announcement was found, so the status is still recorded as unconfirmed.

## 8 December 2026: three real apps

Question: does the `preflight scan` inventory hold up on real archives, and what do the two
incumbents (greenlight v0.2.0 and the app-store-compliance playbook guard) find on the same
apps that it does not, and the reverse? Everything below was run on one Apple Silicon Mac
(8 cores, 24 GB) with macOS 27.0.1 and Xcode 27.0 (27A266a, iOS SDK 27.0), with no Apple
developer team: each app was archived with signing off,

```bash
xcodebuild archive -project <App>.xcodeproj -scheme <scheme> -configuration Release \
  -destination 'generic/platform=iOS' -archivePath <out>.xcarchive -derivedDataPath <scratch> \
  CODE_SIGN_IDENTITY="" CODE_SIGNING_REQUIRED=NO CODE_SIGNING_ALLOWED=NO \
  CODE_SIGN_STYLE=Manual PROVISIONING_PROFILE_SPECIFIER=""
```

and the `.app` inside each archive was zipped into `Payload/` to give greenlight the unsigned
`.ipa` it asks for. Tool versions: `preflight` 0.1.0 at b2c129c; greenlight 0.2.0 from
`brew install revylai/tap/greenlight`; playbook v2.5.7 at commit ad37ccff (4 December 2026),
whose guard is `agent-os/hooks/app-store-compliance-guard.sh` (9,090 lines of bash). The
playbook's licence (OpenRoots Agent License 2.3) grants free use to any individual, so running
it locally for evaluation is permitted. Times are wall-clock from `time`; two archives ran
concurrently, so build times are upper bounds. Every incumbent finding was labelled by opening
the file and line it cites, or the built `Info.plist`, by hand.

The inventory was checked against an independent walk of each `.app` (`os.walk` plus
`plistlib`, no code shared with `preflight`): the set of bundle paths, each bundle's kind,
`CFBundleIdentifier`, `CFBundleShortVersionString` and whether a `PrivacyInfo.xcprivacy` sits
at its root; plus the twelve app-level fields against the built `Info.plist`.

### App selection

Candidates were the open-source iOS apps that build with `xcodebuild archive` without a paid
team: NetNewsWire, Wikipedia, Home Assistant, DuckDuckGo and Firefox. The first three were
chosen for SDK variety (none / a few SPM packages / a large Firebase-class dependency tree)
and build simplicity; DuckDuckGo and Firefox were not attempted. Two of the three heads did
not compile on this Mac: Wikipedia's `main` and Home Assistant's `main` both use
`UITraitCollection.systemTraitsAffectingVerticalBarEdge`, which exists only in the iOS 27.1
SDK; both projects' CI pins Xcode 27.1. Both were swapped for their most recent App Store
release tag that predates that API.

### NetNewsWire

Ranchero-Software/NetNewsWire, `main` at 2026-12-08, scheme `NetNewsWire-iOS`, with the
repository's own `.github/ios-ci-no-signing.xcconfig`. The first archive failed after 30 s
(`cannot find 'SecretKey' in scope`): `SecretKey.swift` is generated from a `.gyb` template
by `buildscripts/updateSecrets.sh`, which CI runs before `xcodebuild` and the archive does
not. After running it (empty secrets) the archive succeeded in 1 min 19 s. App 7.4 (7247),
minimum iOS 18.0, 64 MB archive.

| Tool | Findings | Confirmed false positives | Time |
|---|---|---|---|
| `preflight scan` | 21 components (1 app, 16 frameworks, 2 extensions, 2 resource bundles), 1 privacy manifest (the app's), 0 warnings. Identical to the independent walk on every path, kind, identifier, version and manifest flag; all 12 app fields match the built `Info.plist`. | 0. Misses one thing it cannot see: the marmelroy `Zip` package (with a C `Minizip` target) is linked statically into the main executable (`_TtC3Zip3Zip`, `ZipUtilities` in `strings`), so the app ships one third-party dependency and the inventory lists none. | 0.27 s text, 0.11 s JSON |
| greenlight `preflight <src> --ipa` | 22 findings (21 WARN, 1 INFO), "GREENLIT". `ipa`: 18 WARN. `privacy`: clean, detected User Defaults and File Timestamp in source and found both declared. | 20 of 22. All 16 "third-party framework missing privacy manifest" findings name NetNewsWire's own local SPM modules. The metadata scanner read `Mac/SafariExtension/Info.plist` (app name "Subscribe to Feed", bundle `$(PRODUCT_BUNDLE_IDENTIFIER)`) and `Mac/Resources/Info.plist`. The "insecure HTTP URL" is inside a sample-JSON comment; the "placeholder" is a `TODO` in a unit test; the missing encryption declaration points at the Safari extension while the iOS app declares `ITSAppUsesNonExemptEncryption = false`. Correct facts: `NSAllowsArbitraryLoads = true` and no `NSPrivacyTracking` key. | 8.1 s; `ipa` 0.014 s; `privacy` 6.3 s |
| playbook guard | 1 critical, 3 high, 4 medium, "BLOCKED", plus 26 regulatory-deadline lines that do not depend on the project. | 5 of 8 project findings. The critical "release build points at localhost" is `return host == "localhost"` inside a helper that *detects* localhost URLs. "Placeholder content" is the text-field hint `https://miniflux.example.com`. "Account deletion may be deactivate only" is the Deactivate action on a feed-sync account, not an account the app creates. "Social features detected" is the SF Symbol `bubble.left.and.bubble.right` on a Settings icon. The remaining three (no Universal Links for custom URL schemes, Reduce Motion, haptics) are correct observations that are not store rules; the age-rating reminder applies to every app. | 34.6 s |

### Wikipedia

wikimedia/wikipedia-ios. `main` at 2026-12-08 failed after 1 min 05 s on the iOS 27.1 API
above. Tag `releases/2026.10.13` (commit 1da89343, 21 October 2026) was archived instead:
scheme `Wikipedia`, Release, `-onlyUsePackageVersionsFromResolvedFile`, 6 min 30 s, 384 MB.
Its version reads 0.0.0 (0) because Wikipedia's version numbers are set by Xcode Cloud, not
the project; the inventory reports the plist as built, which is right.

| Tool | Findings | Confirmed false positives | Time |
|---|---|---|---|
| `preflight scan` | 38 components (1 app, 2 frameworks, 4 extensions, 31 resource bundles), 16 privacy manifests, 2 warnings. Identical to the independent walk; all app fields match. The design assumption held: the static SPM SDKs (CocoaLumberjack, Lottie, SDWebImage, HCaptcha) carry their manifests in `*_*.bundle` resource bundles and are found that way. Each of the three extensions embeds its own copy of those bundles, so 11 of the 16 manifests are duplicates by SDK. The two warnings (`NYTPhotoViewer.bundle`, `TUSafariActivity.bundle` have no `Info.plist`) are accurate: both are plain image and `.lproj` folders from vendored code. | 0 wrong entries. Not seen: `swift-log` is linked statically with no bundle (one `Logging` marker in the main executable). Noted in passing: `WMFData_WMFDataMocks.bundle` ships in the Release app and in all three extensions. | 0.32 s text, 0.18 s JSON |
| greenlight `preflight <src> --ipa` | 12 findings (2 CRITICAL, 7 WARN, 3 INFO), not greenlit. `ipa`: 4 findings. `privacy`: 2 CRITICAL. | 8 of 12. "Tracking SDK Unity Ads without ATT": no `UnityAds` string exists in the checkout (the token `unity` occurs only inside words such as "community"). "No launch storyboard": the built plist has `UILaunchStoryboardName = Launch Screen` and the compiled storyboard is present. "CFBundleDisplayName missing" cites `WMF Framework/Info.plist`; the app plist has it. The header read the widget's plist ("Wikipedia continue reading", `$(PRODUCT_BUNDLE_IDENTIFIER)`). The four codescan warnings cite an `@available(deprecated, message: "TODO…")` attribute, an analytics event name containing "android", a mock URL in `WMFDataMocks`, and an IPv4 literal in a unit test; the encryption INFO cites the widget's plist. **One true positive:** `WMF Framework/SharedContainerCache.swift` reads `URLResourceKey.contentModificationDateKey` (on Apple's file-timestamp list) and neither the app's nor `WMF.framework`'s built manifest declares `NSPrivacyAccessedAPICategoryFileTimestamp`. Correct facts: no `NSPrivacyTracking` key, no collected data types declared. | 8.8 s; `ipa` 0.007 s; `privacy` 7.4 s |
| playbook guard | 2 critical, 3 high, 4 medium, "BLOCKED", plus the deadline list. | 6 of 9 project findings. "No in-app account deletion": the app ships a Vanish-account flow (`VanishAccountWarningView*.swift`). "Subscription cancellation requires a phone call" cites the word "cancel" in a doc comment in `MWKDataStore.h`. "Placeholder content" is the email field's hint `example@example.org`. "Missing nutrition-label data types" cites `UIControl.beginTracking` in a slider (the word "tracking"); the fact behind it, zero `NSPrivacyCollectedDataTypes`, is correct. "Future functionality" cites a settings footer string. The critical "release build points at localhost" is a developer-environment switch (`case .local`) that is compiled into Release and unreachable in the production configuration: the fact is correct, the severity is not. Dynamic Type and colour contrast are not store rules. | 25.5 s |

### Home Assistant

home-assistant/iOS. `main` at 2026-12-08 failed after 8 min 19 s on the same iOS 27.1 API
(`Sources/App/Utilities/VerticalBarObserverViewController.swift`; CI uses Xcode 27.1). Tag
`release/2026.10.3/2026.3322` (commit 2524b83e) was archived instead: scheme `App-Release`,
Release. Its first attempt failed after 24 s with "Traits [Firestore] have been enabled on
package 'firebase-ios-sdk' that declares no traits": the package checkout left by the `main`
build (Firebase 13.2.0) did not match the tag's `Package.resolved` (12.15.0). Resolving into a
fresh `-clonedSourcePackagesDirPath` (1 min 08 s) and archiving with a fresh derived-data path
fixed it. The build also needed `CI=true` and `DISABLE_SWIFTLINT=1` (two SwiftLint phases) and
`ENABLE_CRITICAL_ALERTS=0 ENABLE_PUSH_PROVIDER=0 ENABLE_DEVICE_NAME=0
ENABLE_THREAD_NETWORK_CREDENTIALS=0 ENABLE_MATTER_SHARE=0 ENABLE_CARPLAY=0`, because the
entitlements script otherwise runs PlistBuddy on a `.xcent` file that an unsigned build never
produces. Archive 6 min 06 s, 642 MB. App 2026.10.3 (2026), minimum iOS 16.4, 20 purpose
strings, an embedded watchOS app, eight extensions.

| Tool | Findings | Confirmed false positives | Time |
|---|---|---|---|
| `preflight scan` | 108 components (1 app, 17 frameworks, 8 extensions, 82 resource bundles), 73 privacy manifests (72 in resource bundles, 1 in `WebRTC.framework`), 0 warnings. Identical to the independent walk; all app fields match (the executable name contains a space). Facts it states without judging: the app, `Shared.framework` and all eight extensions have no manifest, and the source tree contains no `PrivacyInfo.xcprivacy` at all. Alamofire and Starscream, both on Apple's SDK list, ship as Xcode-built `*_PackageProduct.framework` bundles with their manifests in `Alamofire_Alamofire.bundle` and `Starscream_Starscream.bundle`, and are found there. | 0 wrong rows, one omission: the embedded watch app `Watch/HomeAssistant-WatchApp.app` (`io.robbie.HomeAssistant.watchkitapp`, 2026.10.3, minimum watchOS 9.0, 3 purpose strings, no manifest) is not a component; its 20 nested bundles are, under `Watch/…` paths. The independent walk had the same blind spot; the gap was found by reading the listing (#5). Not seen: CallbackURLKit and Improv are linked statically with no bundle. Noted in passing: `Extensions-WatchWidgets.appex` reports version 2026.8.0 while every other first-party bundle reports 2026.10.3 (#9); the `DebugSwift` debugging overlay ships in the Release build (its bundle plus 235 class names in the main executable). | 0.27 s text, 0.14 s JSON |
| greenlight `preflight <src> --ipa` | 25 findings (7 CRITICAL, 3 HIGH, 14 WARN, 1 INFO), not greenlit. `ipa`: 1 CRITICAL, 17 WARN. `privacy`: 6 CRITICAL. | 17 of 25. **True positives:** the missing app manifest, and four "API used without declaration" findings (User Defaults, Disk Space, System Boot Time, File Timestamp) with correct file pointers: six findings, one defect. The two "tracking SDKs" (Google Ads/AdMob, Google Analytics) come from the Material Design icon names `google_analytics` and `google_my_business` in `HAIconic/MaterialDesignIcons.swift`; the binary contains neither SDK (the Firebase code present is Core, Messaging and Installations). "IAP without restore" is `import StoreKit` with no purchases; "Sign in with Apple" is an icon name; "placeholder" is the icon key `"todo"`; "competing platform" is the NFC record type `android.com:pkg`; the IPv4 literal is inside a `#Preview` block; the display-name finding reads `Sources/Launcher/Info.plist` (a macOS helper); the encryption INFO reads the Intents extension's plist. Of the 8 "framework missing manifest" WARNs (one per framework name; the watch copies are not counted separately), Alamofire and Starscream have their manifests one level down in the package resource bundle, HAKit, Shared and SharedPush are first-party, and PromiseKit, KeychainAccess and SFSafeSymbols are not on Apple's list (checked against the 86-entry page on 8 December). Correct facts: `NSAllowsArbitraryLoads = true`; the default URL `http://homeassistant.local:8123` (by design for a local-server app). | 11.0 s; `ipa` 0.007 s; `privacy` 9.6 s |
| playbook guard | 3 critical, 5 high, 4 medium, "BLOCKED", plus the deadline list. | 8 of 12 project findings. The critical "localhost" is `host == "localhost"` inside a WebKit security classifier. The critical "no account deletion" cites a file list in `project.pbxproj`; the app creates no accounts (it logs in to the user's own server). The critical "privacy manifest missing" is right as a fact; its pointer, `Configuration/Podspecs/Firebase.podspec.json`, is not. "Placeholder" is `https://forms.example.com/beta-feedback` in a `///` doc comment; "restore purchases" is `import StoreKit`; "nutrition labels" points at an entitlements file; "future functionality" is a widget-preview footer string. Correct observations that are not store rules: no privacy-policy URL in the native sources (the app's UI is largely the server's web frontend, which no source scan sees); custom URL scheme without Universal Links; Dynamic Type and colour contrast; the age-rating reminder. A first run with the project's `BuildTools/.build` directory present took 50.9 s and added two criticals and one high from SwiftGen's own dependencies (Kanna, Yams): a source scanner scans whatever is in the tree. | 29.0 s |

### Second pass with the binary scan (c42f512)

The Mach-O scan (#4) merged while the runs above were in progress, so the same three archives
were scanned again with `preflight` at c42f512. Components, manifests and warnings were
unchanged; the new sections are **Binaries** and **Findings**. The check implements Apple's
sentence from "Describing use of required reason API" (fetched 8 December): "For each
executable or dynamic library in an app that uses a required reason API, the bundle that
includes the executable or dynamic library needs to include a privacy manifest file that
reports the API."

| App | Binaries read | Findings | Hand verification | Time |
|---|---|---|---|---|
| NetNewsWire | 19 (all arm64) | 4 `required-reason-api-undeclared`: `Account.framework` and `RSWeb.framework` (User Defaults), `Images.framework` (File Timestamp), the share extension (User Defaults); none has a manifest. | Every symbol named is on Apple's list; `Images.framework`'s `_NSURLContentModificationDateKey` is `DownloadedImageCache.swift:502`. The app's own manifest declares both categories (3B52.1, 1C8F.1), so the app binary gets no finding, correctly. By Apple's sentence each of the four is a gap; 7.4 is on the App Store, so App Store Connect either accepts the app-level declaration for embedded first-party bundles or does not check them. Recorded as correct by the written rule, not enforced in practice. | 0.12 s |
| Wikipedia | 7 | 3: `WMF.framework` File Timestamp (`_NSFileCreationDate`, `_NSFileModificationDate`, `_NSURLContentModificationDateKey`, `_NSURLCreationDateKey`, `_lstat`; its manifest declares User Defaults and Disk Space only); `RiveRuntime.framework` File Timestamp (`_fstat`; its manifest declares System Boot Time only); `WidgetsExtension.appex` User Defaults (no manifest in the extension). | The WMF finding is the defect greenlight found from source, now with the five symbols behind it. The Rive finding is a third-party binary SDK with an incomplete manifest, which no source scanner can see. The widget finding is the same class as NetNewsWire's four. The app binary uses Disk Space and User Defaults and declares both: no finding. | 0.25 s |
| Home Assistant | 26 (iOS arm64; watch arm64 + arm64_32) | 13: the app ×4 (File Timestamp, System Boot Time via the `systemUptime` selector, Disk Space, User Defaults), `Shared.framework` ×3, the watch copy of `Shared.framework` ×2, the two widget extensions ×1 each; and the two Alamofire `*_PackageProduct.framework` copies (System Boot Time). | 11 are the absent first-party manifests, now broken down by bundle and category; the four app-level categories match greenlight's four. `Shared.framework`'s `_fstat`/`_lstat` most likely come from the statically linked ZIPFoundation, whose manifest declares File Timestamp but sits in `ZIPFoundation_ZIPFoundation.bundle` at the app root, which by Apple's sentence does not cover the framework binary. The two Alamofire findings are debatable: Alamofire's manifest declares System Boot Time (35F9.1) and sits inside the framework in `Alamofire_Alamofire.bundle`, which is where Xcode puts a dynamically linked package's resources (#10). `WebRTC.framework` uses `_stat` and `_mach_absolute_time`, declares both, and gets no finding. | 0.18 s |

Across the three apps: 52 binaries read without error, 20 findings, 0 symbol-level false
positives (every "uses" line names an API on Apple's list and the spot-checked ones are real
call sites), 13 defects nobody disputes, 5 correct by Apple's written rule but evidently
unenforced on a shipping app, 2 that hinge on an open layout question (#10).

### Conclusion

**The inventory holds up.** 167 bundles across three archives, zero wrong rows, zero wrong
app-level fields, three out of three builds with a 0.3 s scan. One omission class: a nested
`.app` (the watch app) is not a component (#5). The static-library blind spot is as expected:
Zip, swift-log, CallbackURLKit and Improv leave no bundle; the binary scan now sees their API
use as the host binary's but still cannot name them.

**What the incumbents catch that `preflight` does not.** Before the binary scan, the
required-reason check itself: greenlight's source grep found the WMF and Home Assistant
gaps that the inventory only recorded as "no manifest". After it, the gap is a judgement, not
a fact: greenlight says "will be rejected" where `preflight` lists the manifest that should
have declared the category and stops; the rule pack is where that verdict belongs. Both
incumbents report `NSAllowsArbitraryLoads`, which the inventory does not read yet (#7). Their
source-only observations (no privacy-policy URL, no account-deletion flow, placeholder text)
are outside the archive by design, and on these three apps were wrong more often than right.

**What `preflight` catches that they do not.** What is first-party, what is on Apple's list,
and where a Swift package's manifest ends up: greenlight's 24 "framework missing manifest"
findings (16 on NetNewsWire, 8 on Home Assistant) are all first-party modules, SDKs not on
Apple's list, or the two SDKs whose manifest sits in the package resource bundle. Per-bundle attribution of API use (Apple's rule), including a third-party
binary SDK's incomplete manifest (Rive), the watch app's slices, and version drift between
an extension and its app. The counts: greenlight 45 confirmed false positives in 59 findings
(20 of 22, 8 of 12, 17 of 25); the guard 19 in 29 project findings (5 of 8, 6 of 9, 8 of 12),
with the rest of its output a fixed list of regulatory deadlines; `preflight` 0 in 167
inventory rows and 0 symbol-level in 20 findings. greenlight needs 8 to 11 s and the source
tree; the guard 25 to 35 s and the source tree, and its results change with what else is in
it; `preflight` needs the archive and under 0.3 s.

**Limits of this pass.** Three apps, all open source, all archived unsigned (no entitlements,
no provisioning profile, no `Signatures/` directory in the archive), none using CocoaPods,
none with an App Clip or a Catalyst build. Nothing here says what App Store Connect actually
enforces: NetNewsWire ships with four gaps by Apple's written rule, which is a question for
the interviews or for an upload under a developer team.

## 9 December 2026: re-run after the fixes for #5, #6 and #13

Question: do the three fixes merged on 9 December (#14 queried schemes in the text header,
#15 the `embedded_app` component kind, #16 the listed-SDK check on package products and
nested manifests) do on the real archives what they do on the fixture? Neither they nor #12
(decision 12) had been run on a real archive before. The three apps were rebuilt from the
same sources as on 8 December, on the same Mac with the same Xcode 27.0 (27A266a), with the
same `xcodebuild archive` invocations, into fresh derived-data and package directories;
`preflight` at f0fe6fc (schema version 5). Nothing from the archives is committed.

| App | Source | Archive | Components / manifests / warnings | Binaries / findings |
|---|---|---|---|---|
| NetNewsWire | `main` at 9a566ed (8 December, "Write iOS release notes") | 3 min 40 s with submodules and secrets, 64 MB; app 7.4 (7248) | 21 / 1 / 0, as on 8 December | 19 / 4, the same four |
| Wikipedia | `releases/2026.10.13` at 1da89343 | 8 min 19 s, 384 MB | 38 / 16 / 2, as on 8 December | 7 / 3, the same three |
| Home Assistant | `release/2026.10.3/2026.3322` at 2524b83e | 10 min 59 s, 642 MB; app 2026.10.3 (2026) | 109 / 73 / 0: the 108 of 8 December plus the watch app | 27 / 19: the 26 and 13 of 8 December plus the watch executable and its 2 findings, plus 4 listed-SDK findings |

The three archives were built concurrently, so the times are upper bounds. Scans took 0.2 to
1.0 s per run through `uv run`, interpreter start-up included; the inventory itself has not
changed in cost.

### The checks

**Embedded app (#5).** Confirmed. Row 2 of Home Assistant's 109 is

```text
  embedded_app     Home Assistant.app/Watch/HomeAssistant-WatchApp.app  io.robbie.HomeAssistant.watchkitapp  2026.10.3  [no manifest]
```

right after the app; the other 107 rows are the 8 December rows (17 frameworks, 8 extensions,
82 resource bundles, by kind and count). The watch executable is read (arm64 and arm64_32;
`nm -u` and `otool -v -s __TEXT __objc_methname` on the archive agree on both symbols below) and
gets two findings of its own: user defaults, `no privacy manifest in
Home Assistant.app/Watch/HomeAssistant-WatchApp.app covers it`, and system boot time via the
`systemUptime` selector, the nested kind, citing
`Watch/HomeAssistant-WatchApp.app/Alamofire_Alamofire.bundle/PrivacyInfo.xcprivacy`: the bundle
inside the watch app, not the identical one at the phone app's root, which is the scoping the
fix was for. The call site is first-party, `Sources/WatchApp/Assist/WatchAudioRecorder.swift:159`
(`ProcessInfo.processInfo.systemUptime`). The watch app's plist facts that #5 listed (minimum
watchOS 9.0, SDK `watchos27.0`, `WKApplication`, three purpose strings) are in the archive but
not in the component row, which carries identifier, version, manifest and binary for every
kind; lifting per-bundle plist facts into the component is a model question, not this fix.

**Package products (#13).** Confirmed. Four `listed-sdk-manifest-in-nested-resource-bundle`
findings and no `listed-sdk-without-manifest`: Alamofire (`Alamofire_-213FC01918BCE467_PackageProduct.framework`)
and Starscream (`Starscream_-28B45D6D6158F1E1_PackageProduct.framework`), each in the phone
app's `Frameworks/` and again in the watch app's. Each cites the
`<Package>_<Target>.bundle/PrivacyInfo.xcprivacy` inside the framework; opened, Alamofire's
declares system boot time with `35F9.1` and Starscream's declares nothing (every key empty,
tracking `false`). Neither framework root has a manifest. On 8 December the check reported
nothing for either, because the names never matched.

**Queried schemes (#6).** Confirmed. The second header line reads `URL schemes feed, feeds,
netnewswire   queried schemes mailto, org-appextension-feature-password-management`
(NetNewsWire), `URL schemes wikipedia, wikipedia-official   queried schemes mailto` (Wikipedia)
and `URL schemes homeassistant   queried schemes googlechrome, googlechromes,
googlechrome-x-callback, fb, tweetbot, twitter, shortcuts, firefox, firefox-focus, firefox-klar`
(Home Assistant): the same lists, in the same order, as `app.queried_schemes` in the JSON
output. Two, one and ten.

**New findings since 8 December.** Six, all on Home Assistant and all labelled above: the two
for the watch executable and the four listed-SDK ones. The 13 of 8 December are all still
there. Five of them are now `manifest-in-nested-resource-bundle` (decision 12, merged as #12 on
9 December and run on a real archive for the first time here): the phone app's file-timestamp
use, cited to the GoogleUtilities, XCGLogger and ZIPFoundation bundles at the app root; its
boot-time use, cited to `Alamofire_Alamofire.bundle` at the app root; its user-defaults use,
cited to the four Firebase and GoogleUtilities bundles; and the two Alamofire package-product
copies. The phone app's disk-space use stays `required-reason-api-undeclared`: no bundle at
the app root declares that category. NetNewsWire and Wikipedia have no package resource
bundle that declares a category their binaries use, so nothing there changed kind.

### Two things the real archive shows that the fixture does not

**Xcode copies a dynamic package's resource bundle to the host as well.** `Alamofire_Alamofire.bundle`
exists ten times in the Home Assistant archive: at the phone app's root, at the watch app's
root, in each of the seven extensions, and inside the `*_PackageProduct.framework`. `otool -L`
on the watch executable links `@rpath/Alamofire_-213FC01918BCE467_PackageProduct.framework`,
so the root copies are not evidence of a static link. Decision 12 describes the host copy as
the static case; it is also there for a dynamic one. Nothing in the checks depends on the
difference (each bundle speaks for the bundle that holds it, decision 12), but #8 (grouping
duplicate SDK bundles) has one more reason to exist.

**A nested declaration can belong to a different party than the binary that uses the API.**
The phone and watch executables call `ProcessInfo.processInfo.systemUptime` in first-party code
(`Sources/App/Assist/Local/SpeechTranscriber.swift:271`, `Sources/App/Assist/Audio/AudioRecorder.swift:185`,
`Sources/WatchApp/Assist/WatchAudioRecorder.swift:159`), and the only declaration of that
category at either root is Alamofire's, written for Alamofire's own use. The inventory states
exactly that (the manifest it cites is in Alamofire's bundle), and the finding is the nested
kind because the layout is the one decision 12 describes. Whether a package's declaration
speaks for the host's own code is a question the rule pack has to answer; the inventory cannot
tell a package's use from the host's from the symbol table alone. Filed as #18.

### Conclusion

The three fixes do on the real archives what they do on the fixture, and nothing else:
NetNewsWire and Wikipedia are row-for-row and finding-for-finding what they were on
8 December; Home Assistant gains the one row, the one binary and the six findings the fixes
were meant to produce, each confirmed against the archive with `plutil`, `nm` and `otool`.
Decision 12's kind appears on the real app where expected. The open question it leaves, a
nested declaration that is not the user's own, is for the rule pack.

## Open

- Interviews with five people on the legal or privacy side of an app release: what they
  check, what they wait on, and whether a build-derived diff would change how a release is
  routed. Not started.
- Run greenlight v0.2.0 and the app-store-compliance playbook guard on three real
  open-source iOS apps; record findings, false positives and time taken. Done 8 December,
  above.
- Measure the archive inventory's false-positive rate on the same three apps once
  `preflight scan` exists. Done 8 December, above: 0 in 167 rows; one omission (#5).
- Decide whether a package manifest nested inside a `*_PackageProduct.framework` covers
  that framework's binary (#10) before the rule pack encodes the required-reason check.
  Decided 9 December: a finding kind of its own, for the rule pack to weigh (decisions 12
  and 13); confirmed on the real archive the same day, above.
- Decide, in the rule pack, whether a package's nested declaration speaks for the host
  binary's own use of the same category (#18). The inventory cannot tell the two apart.
- Find out what App Store Connect enforces for embedded first-party frameworks and
  extensions without their own manifest: NetNewsWire 7.4 ships with four such gaps by
  Apple's written rule. Ask in the interviews, or upload a test build once a team exists.
- Repeat on apps outside this sample: one that uses CocoaPods, one with an App Clip, one
  archived with signing so that entitlements and the provisioning profile are present.
