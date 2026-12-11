# app-review-preflight

[![CI](https://github.com/AX-Berglund/app-review-preflight/actions/workflows/ci.yml/badge.svg)](https://github.com/AX-Berglund/app-review-preflight/actions/workflows/ci.yml)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)

Pre-submission legal and store-policy checks for iOS and Android apps, so the
compliance review happens before you press Submit instead of two weeks after.

**Status: phase 1, the iOS MVP, is tagged as `v0.1.0`: the four commands (`scan`, `diff`,
`check`, `intake`), SARIF output and a GitHub Action, all iOS. Android is on the roadmap.**
The starting question: the legal review before an iOS app can ship takes about two weeks.
Where does that time go, and could a tool take some of it back? The research documents
below answer that, with sources.

## Results

Three open-source App Store apps, archived unsigned with Xcode 27.0 from their sources as of
8 December 2026 and run through `preflight scan` and `preflight check` with the shipped rules
and no options:

| App | Components | Binaries read | Findings | Verdicts: blocker / warning / question | `scan` |
|---|---|---|---|---|---|
| NetNewsWire 7.4 (7247), `main` | 21 | 19 | 4 | 4 / 0 / 3 | 0.17 s |
| Wikipedia `releases/2026.10.13` | 38 | 7 | 3 | 3 / 0 / 2 | 0.28 s |
| Home Assistant 2026.10.3 (2026), `release/2026.10.3/2026.3322` | 109 | 27 | 19 | 9 / 4 / 10 | 0.25 s |

Every inventory row was checked against an independent walk of the archive (0 wrong rows in
167 on the first pass, before the watch app became a row of its own), and every symbol behind
a finding is on Apple's list; greenlight 0.2.0 reported 45 confirmed false positives in 59
findings on the same three apps. A blocker is Apple's written rule applied to the archive, not
a prediction: NetNewsWire 7.4 ships with its four. The runs, the hand verification of each
finding and the comparison with two other tools are in
[`research/phase0-validation.md`](research/phase0-validation.md); the scan times are
wall-clock on an Apple Silicon Mac.

## Quickstart

```bash
uv tool install git+https://github.com/AX-Berglund/app-review-preflight@v0.1.0
preflight scan Candidate.xcarchive                 # what the build ships, and what its declarations leave out
preflight check Candidate.xcarchive                # the rule pack's verdicts, each citing its Apple page; exit 1 on a blocker
preflight scan --format json Shipped.xcarchive -o shipped.json
preflight diff shipped.json Candidate.xcarchive    # what changed since the build that shipped
preflight intake --previous shipped.json Candidate.xcarchive -o intake.md   # the document the reviewer reads
```

Python 3.12 or later. In CI, `uses: AX-Berglund/app-review-preflight@v0.1.0` scans the
archive a workflow has built, lists what changed since the build that shipped, runs the rules
and writes SARIF ([GitHub Action](#github-action)).

## Research

| Document | What it is |
|---|---|
| [`research/landscape.md`](research/landscape.md) | How pre-publication review works today: Apple's and Google's gates, the company-internal legal/privacy sign-off, the laws neither store checks, and the tools that exist. ~10k words, state as of 8 December 2026. |
| [`research/solution-ideas.md`](research/solution-ideas.md) | Six solution candidates, a bottom-up business case, an open-source assessment, and a recommendation with the design decisions still open. |
| [`research/notes/`](research/notes/) | The six underlying research notes (Apple, Google Play, internal review, regulation 2025–27, tooling, market), ~58k words with ~850 cited sources. |
| [`docs/decisions.md`](docs/decisions.md) | The design decisions, each with the alternatives and what would reopen it: ten taken before the first line of code, and the ones added as the code arrived. |
| [`research/phase0-validation.md`](research/phase0-validation.md) | Dated log of the checks that test the plan against reality: tool liveness, interviews, runs on real apps. |

**The short version.** "Legal review" names two gates. The store gate takes hours to a
couple of days for a well-prepared update; the two weeks sit inside the company, and
over 90% of that elapsed time is queueing and intake rework rather than legal analysis,
much of it for releases that didn't need a lawyer at all. The failure both gates share is
the same one: declared data flows (privacy labels, Data Safety forms, privacy manifests,
the policy text) that don't match what the binary actually does, and nobody verifies
that before the reviewer sees it. Existing tools cover the mechanical layer unevenly and
the judgment layer not at all.

**Direction** (decided 8 December 2026; the reasoning is in `docs/decisions.md`): an
open-source, local-first CLI centred
on a *release diff* (did this build change anything a reviewer needs to see?) and an
*intake pack* (the evidence a reviewer asks for, generated from the build), on top of a
rule pack where every rule carries its source text, URL and hash. No LLM in the first
version; an optional, local-model-first interface later. The business case comes out as
"open source, not a company"; the reasoning is in the second document.

## What it does today

`preflight scan` opens an `.ipa`, an `.xcarchive` or a `.app` and reports two things.

**What the build ships.** The app's declared identity and purpose strings; every app embedded
in it (a watchOS app, an App Clip), framework, extension, dylib and resource bundle with its
identity; every `PrivacyInfo.xcprivacy`, as declared; and for every executable among them, the symbols it
imports and the Objective-C selectors it names, read from the Mach-O file directly (thin or
fat, every slice).

**What the declarations leave out.** Two checks, each against an Apple list shipped as
data with its source URL and the date it was last compared with the page:

- *Required-reason APIs.* For each binary, the API categories it uses (file timestamps,
  system boot time, disk space, active keyboards, user defaults), identified by the symbols
  and selectors the APIs Apple lists leave in a linked binary, against the privacy manifest
  of the bundle that includes the binary. An app's manifest does not cover a framework's
  binary and a framework's does not cover the app's; a bare dylib is covered by the bundle
  it sits in; an embedded watchOS app is a bundle of its own, covered by its manifest and
  not the phone app's. Each gap is one finding: the binary, the category, the symbols seen, the
  manifest that should have declared it, and the page that says so.
- *Listed SDKs.* An embedded framework named after one of the 86 SDKs that Apple requires
  to ship a privacy manifest, shipped without one. A Swift package product's framework,
  `<Name>_<hash>_PackageProduct.framework`, is matched by the name in front of the hash.

One grading inside each check. A Swift package ships its privacy manifest as a package
resource, and Xcode copies it into a `<Package>_<Target>.bundle`: next to the app executable
for a static product, inside the generated `*_PackageProduct.framework` for a dynamic one.
When that nested manifest is the only place a used category is declared, the finding is
`manifest-in-nested-resource-bundle` rather than an undeclared use. The declaration exists,
one level below where Apple's text places it; what App Store Connect makes of that is for a
rule to weigh ([decision 12](docs/decisions.md)). The listed-SDK check grades the same layout
the same way: a listed framework whose only manifest is in such a nested bundle is
`listed-sdk-manifest-in-nested-resource-bundle`, not a framework shipped without one
([decision 13](docs/decisions.md)).

A finding is a fact with a citation, not a verdict. The release diff and the rule pack
below run on this fact base, and the rule pack is the one layer that says what a fact
means: every verdict it gives names the rule, the facts it matched, and the page the rule
stands on. The intake pack puts all three into one document for the person who signs off.

```bash
uv run preflight scan path/to/App.ipa
uv run preflight scan --format json path/to/App.ipa -o inventory.json
```

Output on the synthetic app the test suite builds (no real app is committed; the binaries
are assembled byte by byte in the tests), trimmed to the new sections:

```text
Focus Timer  com.example.focus  version 1.4.0 (140)
  platform ios   min OS 16.0   SDK iphoneos26.0   Xcode 2600
  ...

Components (12)
  app              Focus.app  com.example.focus  1.4.0  [manifest]
  embedded_app     Focus.app/Watch/FocusWatch.app  com.example.focus.watchkitapp  1.4.0  [no manifest]
  framework        Focus.app/Frameworks/Alamofire.framework  org.alamofire.Alamofire  5.10.2  [no manifest]
  framework        Focus.app/Frameworks/Analytics.framework  com.vendor.analytics  7.2.1  [manifest]
  framework        Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework  Lottie--7B2E0C4A91D35F68-PackageProduct  4.5.2  [no manifest]
  framework        Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework  Net--5D3F0A1C-PackageProduct  1.0  [no manifest]
  ...
  resource_bundle  Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework/Lottie_Lottie.bundle  Lottie-Lottie-resources  ?  [manifest]
  resource_bundle  Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework/Net_Net.bundle  Net-Net-resources  ?  [manifest]

Binaries (7)
  Focus.app/Focus: arm64, arm64e; 5 imported symbol(s), 3 selector(s)
      uses NSPrivacyAccessedAPICategoryFileTimestamp via _fstat, _stat
      uses NSPrivacyAccessedAPICategoryUserDefaults via _OBJC_CLASS_$_NSUserDefaults
  Focus.app/Watch/FocusWatch.app/FocusWatch: arm64; 3 imported symbol(s), 0 selector(s)
      uses NSPrivacyAccessedAPICategoryUserDefaults via _OBJC_CLASS_$_NSUserDefaults
  Focus.app/Frameworks/Analytics.framework/Analytics: arm64; 3 imported symbol(s), 0 selector(s)
      uses NSPrivacyAccessedAPICategorySystemBootTime via _mach_absolute_time
  Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework/Net_-5D3F0A1C_PackageProduct: arm64; 3 imported symbol(s), 0 selector(s)
      uses NSPrivacyAccessedAPICategoryDiskSpace via _statfs
  ...

Findings (5)
  required-reason-api-undeclared: Focus.app/Focus uses NSPrivacyAccessedAPICategoryFileTimestamp (_fstat, _stat); Focus.app/PrivacyInfo.xcprivacy does not declare it
      source: https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype
  required-reason-api-undeclared: Focus.app/Watch/FocusWatch.app/FocusWatch uses NSPrivacyAccessedAPICategoryUserDefaults (_OBJC_CLASS_$_NSUserDefaults); no privacy manifest in Focus.app/Watch/FocusWatch.app covers it
      source: https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype
  manifest-in-nested-resource-bundle: Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework/Net_-5D3F0A1C_PackageProduct uses NSPrivacyAccessedAPICategoryDiskSpace (_statfs); no privacy manifest in Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework covers it; declared in Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework/Net_Net.bundle/PrivacyInfo.xcprivacy, a resource bundle nested in Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework
      source: https://developer.apple.com/documentation/bundleresources/app-privacy-configuration/nsprivacyaccessedapitypes/nsprivacyaccessedapitype
  listed-sdk-without-manifest: Focus.app/Frameworks/Alamofire.framework is 'Alamofire' on Apple's list of SDKs that must ship a privacy manifest, and has none
      source: https://developer.apple.com/support/third-party-SDK-requirements/
  listed-sdk-manifest-in-nested-resource-bundle: Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework is 'Lottie' on Apple's list of SDKs that must ship a privacy manifest, and has none at its root; a manifest sits in Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework/Lottie_Lottie.bundle/PrivacyInfo.xcprivacy, a resource bundle nested in Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework
      source: https://developer.apple.com/support/third-party-SDK-requirements/

Warnings (3)
  Focus.app/Frameworks/Legacy.framework: no readable Info.plist; identifier and version unknown
  Focus.app/Frameworks/Legacy.framework/Legacy: unreadable binary (4 bytes is too short for a Mach-O header)
  ...
```

The app's user-defaults use is declared with `CA92.1`, so it produces no finding; the
Analytics framework declares its own boot-time use, so neither does that. The watch app uses
user defaults too, and the phone app's declaration is not its own: an embedded app is a
bundle of its own, with its own manifest or, as here, none. Lottie is linked the way Net is,
as a package product; the list knows it by the name in front of the hash, and its manifest
one level down is the lower-grade listed-SDK finding. The dynamically
linked package declares its disk-space use in the bundle Xcode nested inside its framework,
which is the lower-grade finding. The JSON output carries the same findings as a `findings`
list and the per-component `binary` block (schema version 5).

**What the scan cannot see.** A symbol table shows that a binary imports `stat`, not which
code calls it: a static library linked into the app surfaces here as the app executable's
own use, which is also where Apple expects the declaration, but the SDK is not named. An
API reached without an import or a selector string, such as a name assembled at runtime for
`dlsym` or `NSSelectorFromString`, leaves no trace. Whether a declared reason code is the
right one is a judgment the tool does not make. SDK signatures, the second half of Apple's
listed-SDK requirement, are not checked. And whether a privacy manifest in a nested
resource bundle satisfies App Store Connect is not something the scan can know; it reports
the layout as its own kind of finding and leaves the weighing to the rules.

### Release diff

`preflight diff OLD NEW` compares two builds and lists what changed in the classes a
reviewer reads: app identity, build environment (minimum OS, SDK, toolchain), purpose
strings, background modes and URL schemes, ad networks and the encryption declaration,
components added, removed or at a new version, privacy manifest declarations (tracking,
tracking domains, collected data types, accessed API categories and their reasons), and
findings that appeared or resolved. Each side is an `.ipa`, `.xcarchive` or `.app`, or a
JSON inventory saved earlier with `scan --format json`, so the build that shipped can be
kept as one file and compared with the next candidate (a side read from JSON names the
artefact it was scanned from).

```bash
uv run preflight scan --format json Focus-1.4.0.ipa -o shipped.json
uv run preflight diff shipped.json Focus-1.5.0.xcarchive
uv run preflight diff --format json shipped.json Focus-1.5.0.xcarchive -o changes.json
```

The synthetic app against the next release the test suite builds from it, trimmed:

```text
Focus Timer Pro  com.example.focus  1.4.0 (140) -> 1.5.0 (150)
  old  Focus-1.4.0.ipa
  new  Focus-1.5.0.xcarchive
  33 change(s)

Identity
  name: Focus Timer -> Focus Timer Pro
  version: 1.4.0 -> 1.5.0
  build: 140 -> 150

Purpose strings
  added    NSLocationWhenInUseUsageDescription: Show cafes near you.
  removed  NSUserTrackingUsageDescription: Used to measure ad campaigns.
  changed  NSCameraUsageDescription: Scan paper notes into tasks. -> Scan paper notes and receipts into tasks.

Background modes
  added    location

Encryption
  uses_non_exempt_encryption: no -> yes

Components
  added    framework  Focus.app/Frameworks/Maps.framework  com.vendor.maps  2.0
  removed  framework  Focus.app/Frameworks/Alamofire.framework  org.alamofire.Alamofire  5.10.2
  changed  Focus.app/Frameworks/Analytics.framework: version 7.2.1 -> 7.3.0

Tracking
  Focus.app/Frameworks/Analytics.framework  tracking: yes -> no
  Focus.app/Frameworks/Analytics.framework  added domain t2.vendor.example
  Focus.app/Frameworks/Analytics.framework  removed domain t.vendor.example

Collected data types
  Focus.app  added NSPrivacyCollectedDataTypeEmailAddress (linked): NSPrivacyCollectedDataTypePurposeAppFunctionality
  Focus.app/Frameworks/Analytics.framework  changed NSPrivacyCollectedDataTypeDeviceID: linked yes -> no

Accessed API categories
  Focus.app  added NSPrivacyAccessedAPICategoryFileTimestamp: C617.1

Findings
  appeared  required-reason-api-undeclared: Focus.app/PlugIns/FocusWidget.appex/FocusWidget uses NSPrivacyAccessedAPICategoryFileTimestamp (_stat); no privacy manifest in Focus.app/PlugIns/FocusWidget.appex covers it
  resolved  required-reason-api-undeclared: Focus.app/Focus uses NSPrivacyAccessedAPICategoryFileTimestamp (_fstat, _stat); Focus.app/PrivacyInfo.xcprivacy does not declare it
  resolved  listed-sdk-without-manifest: Focus.app/Frameworks/Alamofire.framework is 'Alamofire' on Apple's list of SDKs that must ship a privacy manifest, and has none
```

A class with no changes prints nothing, and two scans of the same build print `no
changes`. The JSON output is a list of changes, each with its kind, whether it was added,
removed or changed, the key, the value on each side and the bundle it belongs to. The diff
states what differs, not whether it matters: no severity, no verdict. Bundles are matched by
their path inside the app bundle, so a renamed `.app` compares its contents; findings are
matched by what they are about (kind, bundle, category, SDK), not by their wording; the
scanner's warnings are not diffed. A saved inventory is read at this version's schema only,
never upgraded in place ([decision 14](docs/decisions.md)).


### Rules

`preflight check` runs the rule pack over a build, or over a saved inventory, and prints a
verdict for every rule that applies. A rule is one YAML file: the store's requirement
paraphrased in a sentence or two, the page it is written on with a verbatim quote and the
day the quote was last compared with the page, a severity, a rationale, and a declarative
`match` on inventory facts, validated against the JSON schema shipped beside the rules.
Ten rules ship today, all iOS: a required-reason API used without a declared reason and a
listed SDK shipped without a manifest are blockers (Apple documents the upload refusal for
both); the two nested-manifest kinds are a question for a framework and a warning for a
package bundle next to the app executable, the split [decisions 12 and
13](docs/decisions.md) were made for; tracking declared without
`NSUserTrackingUsageDescription` is a blocker; tracking domains listed with
`NSPrivacyTracking` false, and an empty or placeholder purpose string, are warnings; a
missing `ITSAppUsesNonExemptEncryption` and each declared background mode are questions.

Three severities, each defined by the evidence that licenses it ([decision
16](docs/decisions.md)): a `blocker` cites a documented refusal, a `warning` a sentence of
Apple's that the build contradicts, and a `question` is something a reviewer must answer,
never a verdict on the build. The run fails on blockers by default (`--fail-on`). Rules
cannot run code ([decision 15](docs/decisions.md)); a directory of your own extends the
shipped set and may replace a shipped rule by id (`--rules DIR`, [decision
17](docs/decisions.md)).

```bash
uv run preflight check path/to/App.ipa
uv run preflight check --format json shipped.json -o report.json
uv run preflight check --rules ./review-rules --fail-on warning path/to/App.xcarchive
```

On the synthetic app, trimmed:

```text
Focus Timer  com.example.focus  version 1.4.0 (140)
  platform ios   Focus.app
  10 rule(s)   6 verdict(s): 3 blocker, 3 question

blocker   listed-sdk-without-manifest  Listed SDK shipped without a privacy manifest
  Focus.app/Frameworks/Alamofire.framework is 'Alamofire' on Apple's list of SDKs that must ship a privacy manifest, and has none
  facts: findings[3]
  requirement: An app that includes one of the SDKs on Apple's list must ship that SDK's privacy manifest. App Store Connect refuses a new app, or an update that adds a listed SDK, when the SDK has none (the ITMS-91061 "Missing privacy manifest" email).
  source: https://developer.apple.com/support/third-party-SDK-requirements/  (checked 2026-12-10)

blocker   required-reason-api-undeclared  Required-reason API used without a declared reason
  Focus.app/Focus uses NSPrivacyAccessedAPICategoryFileTimestamp (_fstat, _stat); Focus.app/PrivacyInfo.xcprivacy does not declare it
  facts: findings[0]
  requirement: For each executable or dynamic library in an app that uses a required-reason API, the bundle that includes it must contain a privacy manifest that reports the API category with at least one approved reason. Since 1 May 2024, App Store Connect does not accept an upload that leaves one out.
  source: https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api  (checked 2026-12-10)

blocker   required-reason-api-undeclared  Required-reason API used without a declared reason
  Focus.app/Watch/FocusWatch.app/FocusWatch uses NSPrivacyAccessedAPICategoryUserDefaults (_OBJC_CLASS_$_NSUserDefaults); no privacy manifest in Focus.app/Watch/FocusWatch.app covers it
  ...

question  background-mode-declared  Background mode declared
  UIBackgroundModes declares remote-notification
  facts: app.background_modes[0]
  requirement: Apps may use background services only for their intended purposes. Each mode in UIBackgroundModes is a claim App Review checks against what the app does.
  source: https://developer.apple.com/app-store/review/guidelines/  section: 2.5.4  (checked 2026-12-10)

question  listed-sdk-manifest-nested  Listed SDK's manifest nested inside its package product
  Focus.app/Frameworks/Lottie_-7B2E0C4A91D35F68_PackageProduct.framework is 'Lottie' on Apple's list of SDKs that must ship a privacy manifest, and has none at its root; a manifest sits in .../Lottie_Lottie.bundle/PrivacyInfo.xcprivacy, a resource bundle nested in ...
  ...

question  nested-manifest-in-framework  Package manifest nested inside a framework
  Focus.app/Frameworks/Net_-5D3F0A1C_PackageProduct.framework/Net_-5D3F0A1C_PackageProduct uses NSPrivacyAccessedAPICategoryDiskSpace (_statfs); no privacy manifest in .../Net_-5D3F0A1C_PackageProduct.framework covers it; declared in .../Net_Net.bundle/PrivacyInfo.xcprivacy, a resource bundle nested in ...
  facts: findings[2]
  requirement: Apple places a framework's privacy manifest at the root of the framework bundle. Xcode places a Swift package's manifest, a package resource, in a bundle one level below that root when the product is linked dynamically.
  source: https://developer.apple.com/documentation/bundleresources/adding-a-privacy-manifest-to-your-app-or-third-party-sdk  section: Add a privacy manifest to your framework  (checked 2026-12-10)
```

The four rules that are quiet here are quiet for a reason the build shows: the Analytics
manifest declares tracking and the app has the usage description; no manifest lists tracking
domains while declaring no tracking; the app declares `ITSAppUsesNonExemptEncryption`; the
two purpose strings are sentences. Each `facts:` entry is a path into the JSON inventory,
so a verdict can be followed to the value it rests on. The JSON report lists the rules that
ran, each with its requirement, source, rationale and origin file, and the verdicts with
their facts and values. The exit status is 1 when a verdict at or above `--fail-on` exists.

What a verdict does not say: a blocker means Apple has written that it refuses the upload,
not that this upload was refused; where a shipping app has passed with the same gap (the
first-party frameworks without manifests in
[`research/phase0-validation.md`](research/phase0-validation.md)), the rule keeps Apple's
written sentence and the reviewer reads which bundle it is about. A question is the tool
declining to decide: the nested-manifest layouts are exactly that, a declaration that
exists one level below where Apple's text puts it, and the one that may belong to a
different party than the binary that uses the API
([#18](https://github.com/AX-Berglund/app-review-preflight/issues/18)) is the warning.

### Intake pack

`preflight intake` writes the document a legal or privacy reviewer reads instead of the
app: one Markdown file, meant to be pasted into a ticket or sent as it is, assembled from
the inventory, the rule verdicts and, with `--previous`, the release diff. It is written in
the order a reviewer reads, which is not the order the tool computes: what needs a decision
first (every verdict, blockers before warnings before questions, each with the facts of the
build it rests on and the Apple page it stands on, quoted), then what changed since the
build that shipped, then what the build declares (purpose strings as the user reads them,
tracking, collected data, required-reason API declarations, background modes, URL schemes,
the encryption declaration), then an appendix with every bundle, the API use seen in each
executable, the scan warnings, and what the scan cannot see. Apple's key names are put into
a reviewer's words, with the key kept beside the translation so it can be checked; a key the
tool does not know is shown as it is.

```bash
uv run preflight intake path/to/App.xcarchive -o intake.md
uv run preflight intake --previous shipped.json path/to/App.xcarchive -o intake.md
uv run preflight intake --rules ./review-rules path/to/App.ipa
```

The pack for the next release of the synthetic app against the one before it, trimmed to
one item per section:

```markdown
# Intake pack: Focus Timer Pro 1.5.0 (build 150)

- **App:** Focus Timer Pro (`com.example.focus`)
- **Version:** 1.5.0 (build 150)
- **Platform:** iOS, minimum OS 17.0
- **Built with:** SDK iphoneos26.1, Xcode 2610
- **Build:** `candidate/Focus.app`
- **Previous build:** `shipped/Focus.app`, 1.4.0 (build 140)
- **Generated:** 2026-12-10 by preflight 0.1.0

## 1. What needs a decision

A **blocker** is a gap for which Apple has written that it refuses the upload. A **warning** is a
declaration in the build that contradicts a sentence of Apple's, with no documented refusal. A
**question** is something only a person who knows the app can answer; the tool takes no position on it.

7 items from 10 rules: 2 blockers, 1 warning, 4 questions.

### Blockers (2)

#### B1. Required-reason API used without a declared reason

Focus.app/Watch/FocusWatch.app/FocusWatch uses NSPrivacyAccessedAPICategoryUserDefaults
(_OBJC_CLASS_$_NSUserDefaults); no privacy manifest in Focus.app/Watch/FocusWatch.app covers it.

- **Where:** `Focus.app/Watch/FocusWatch.app`
- **Executable:** `Focus.app/Watch/FocusWatch.app/FocusWatch`
- **API category:** user defaults APIs (`NSPrivacyAccessedAPICategoryUserDefaults`)
- **Seen in the executable:** `_OBJC_CLASS_$_NSUserDefaults`
- **Manifest that should declare it:** none in `Focus.app/Watch/FocusWatch.app`
- **In the inventory:** `findings[0]`

**Requirement.** For each executable or dynamic library in an app that uses a required-reason API,
the bundle that includes it must contain a privacy manifest that reports the API category with at
least one approved reason. Since 1 May 2024, App Store Connect does not accept an upload that leaves one out.

**Source.** <https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api>
(compared with the page on 2026-12-10).

> For each executable or dynamic library in an app that uses a required reason API, the bundle that
> includes the executable or dynamic library needs to include a privacy manifest file that reports the API.

Rule `required-reason-api-undeclared`.

## 2. What changed since the previous build

33 changes.

**The App Privacy labels in App Store Connect need updating.** This build changes what the privacy
manifests declare about collected data or tracking (the Tracking and Collected data items below),
and the labels are entered by hand from those declarations.

### What the user is told when asked for access

- The app now asks for location while the app is in use, telling the user: “Show cafes near you.”
  (`NSLocationWhenInUseUsageDescription`).
- The app no longer carries a purpose string for permission to track (App Tracking Transparency);
  it read “Used to measure ad campaigns.” (`NSUserTrackingUsageDescription`).

### Tracking

- `Focus.app/Frameworks/Analytics.framework` now declares `NSPrivacyTracking` false (was true).
- `Focus.app/Frameworks/Analytics.framework` now lists `t2.vendor.example` as a tracking domain.

### Collected data

- `Focus.app` now declares that it collects email address (`NSPrivacyCollectedDataTypeEmailAddress`),
  linked to the user, not used for tracking, for app functionality.

## 3. What the build declares

### Collected data

| Data type | Declared by | Linked to the user | Used for tracking | Purposes |
|---|---|---|---|---|
| crash data (`NSPrivacyCollectedDataTypeCrashData`) | `Focus.app` | no | no | app functionality |
| email address (`NSPrivacyCollectedDataTypeEmailAddress`) | `Focus.app` | yes | no | app functionality |
| device ID (`NSPrivacyCollectedDataTypeDeviceID`) | `Focus.app/Frameworks/Analytics.framework` | no | yes | third-party advertising |

## 4. Appendix: everything in the build

### Components (12)

| Kind | Path | Identifier | Version | Privacy manifest |
|---|---|---|---|---|
| app | `Focus.app` | `com.example.focus` | 1.5.0 | yes |
| embedded app | `Focus.app/Watch/FocusWatch.app` | `com.example.focus.watchkitapp` | 1.4.0 | no |
| framework | `Focus.app/Frameworks/Analytics.framework` | `com.vendor.analytics` | 7.3.0 | yes |

### What the scan cannot see

- A symbol table shows that an executable imports an API, not which code calls it: a static
  library linked into the app appears as the app's own use, and the SDK is not named.
- Whether a declared reason code is the right one for the use is a judgment the tool does not make.
```

The sentence about the labels is the one thing the pack says that no rule says: the labels
in App Store Connect are entered by hand from the manifests' declarations, so a changed
declaration is a label to re-enter, and the pack says so whenever a tracking or
collected-data declaration changed. Everything else in the document traces to a field of
the inventory, a change in the diff or a verdict, and where the scan cannot know (a static
library's use shows up as the app's, a name assembled at run time leaves no trace, a reason
code may be the wrong one, a nested manifest may or may not satisfy App Store Connect) the
last section says so. The exit status is 0 whatever the verdicts: the pack is a document,
and `check` is the gate. It is Markdown only, rendered in plain Python, and a rendering of
the three fact bases rather than a fourth with a schema of its own ([decisions 19 to
21](docs/decisions.md)).

### SARIF output

`preflight check --format sarif` writes the same report as SARIF 2.1.0, the format a
code-scanning tab reads (GitHub's, and the SARIF viewers in editors). Every rule that ran is
a `reportingDescriptor` carrying its title, requirement, rationale and the Apple page it
stands on, with the quote, so an alert is self-contained; every verdict is a `result` with a
level (blocker as `error`, warning as `warning`, question as `note`, [decision
22](docs/decisions.md)), the engine's message, and one location: the path inside the
archive the verdict is about, the binary for an API use, the bundle for a listed SDK, the
manifest for a manifest verdict, the app's `Info.plist` for its own declarations ([decision
23](docs/decisions.md)). A built archive has no source lines, so there is no `region`; each
result carries a fingerprint of the rule, the path and the message so that the same verdict
on the next build matches the same alert. The exit status follows `--fail-on` as for the
other formats.

```bash
uv run preflight check --format sarif path/to/App.xcarchive -o preflight.sarif
```

On the synthetic app, trimmed to one rule and one result:

```json
{
  "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "preflight",
          "version": "0.1.0",
          "informationUri": "https://github.com/AX-Berglund/app-review-preflight",
          "rules": [
            {
              "id": "listed-sdk-without-manifest",
              "shortDescription": {
                "text": "Listed SDK shipped without a privacy manifest"
              },
              "fullDescription": {
                "text": "An app that includes one of the SDKs on Apple's list must ship that SDK's privacy manifest. App Store Connect refuses a new app, or an update that adds a listed SDK, when the SDK has none (the ITMS-91061 \"Missing privacy manifest\" email)."
              },
              "help": {
                "text": "An app that includes one of the SDKs on Apple's list must ship that SDK's privacy manifest. ...",
                "markdown": "... **Source.** <https://developer.apple.com/support/third-party-SDK-requirements/> (compared with the page on 2026-12-10).\n\n> You must include the privacy manifest for any SDK listed below when you submit new apps in App Store Connect that include those SDKs, or when you submit an app update that adds one of the listed SDKs as part of the update."
              },
              "helpUri": "https://developer.apple.com/support/third-party-SDK-requirements/",
              "defaultConfiguration": {
                "level": "error"
              },
              "properties": {
                "severity": "blocker"
              }
            }
          ]
        }
      },
      "results": [
        {
          "ruleId": "listed-sdk-without-manifest",
          "ruleIndex": 3,
          "level": "error",
          "message": {
            "text": "Focus.app/Frameworks/Alamofire.framework is 'Alamofire' on Apple's list of SDKs that must ship a privacy manifest, and has none"
          },
          "locations": [
            {
              "physicalLocation": {
                "artifactLocation": {
                  "uri": "Focus.app/Frameworks/Alamofire.framework"
                }
              }
            }
          ],
          "partialFingerprints": {
            "preflight/v1": "e35e9833417278adf6d89987ff83ef723aac8a9bb15600c00cf7118b039af46f"
          },
          "properties": {
            "severity": "blocker",
            "facts": [
              "findings[3]"
            ]
          }
        }
      ],
      "properties": {
        "platform": "ios",
        "source": "Focus.xcarchive",
        "app": {
          "identifier": "com.example.focus",
          "name": "Focus Timer",
          "version": "1.4.0",
          "build": "140"
        },
        "schema_version": 5
      }
    }
  ]
}
```

The run's `properties` name the build the results are about. The location is the path
inside the archive, not a file in a repository: the tool reads what the store receives and
does not know the project layout that produced it, so it reports the path it can state
rather than guess at one.

### GitHub Action

The repository is also a composite GitHub Action. In a workflow that has built an archive,
`uses: AX-Berglund/app-review-preflight@<ref>` scans it, lists what changed since the build
that shipped when `previous` is given, runs the rule pack, writes the SARIF file, posts a
step summary and fails the step on blockers. It installs preflight from its own checkout with
uv, so the ref pins the tool and the lock file pins its dependencies, and it runs wherever
the archive is, a macOS runner included ([decision 24](docs/decisions.md)).

| Input | Default | What it is |
|---|---|---|
| `archive` | required | The build to check: an `.xcarchive`, `.ipa` or `.app`. |
| `previous` | none | The build that shipped before: the JSON inventory an earlier run saved (the `inventory` output) or an archive. |
| `rules` | none | A directory of extra rule files; a rule with a shipped rule's id replaces it. |
| `fail-on` | `blocker` | Fail the step when a verdict of this severity or worse exists: `blocker`, `warning` or `none`. |
| `sarif` | `preflight.sarif` | Where to write the SARIF file. |

Outputs: `sarif` (the file written), `inventory` (the archive's JSON inventory, to keep as the
next release's `previous`), `blockers`, `warnings` and `questions` (counts).

```yaml
name: App review preflight

on:
  pull_request:

permissions:
  contents: read
  security-events: write  # for upload-sarif only; the preflight step needs no permission

jobs:
  preflight:
    runs-on: macos-15
    steps:
      - uses: actions/checkout@v7.0.1
      - name: Archive
        run: >-
          xcodebuild archive -scheme Focus -destination 'generic/platform=iOS'
          -archivePath build/Focus.xcarchive CODE_SIGNING_ALLOWED=NO
      - name: Preflight
        id: preflight
        uses: AX-Berglund/app-review-preflight@v0.1.0
        with:
          archive: build/Focus.xcarchive
          previous: review/shipped.json  # the inventory of the release that shipped
      - uses: github/codeql-action/upload-sarif@v4
        if: always()  # the SARIF file is written before the step fails on a blocker
        with:
          sarif_file: ${{ steps.preflight.outputs.sarif }}
          category: preflight
```

The Action does not upload the SARIF file itself: the `upload-sarif` step after it does,
which keeps the token and the `security-events` permission out of the Action and lets it run
in a repository without code scanning, where the failing step and the summary are the whole
value ([decision 26](docs/decisions.md)). The gate runs last, after the SARIF, the JSON
report, the summary and the outputs are written, so a failed step is as informative as a
passed one; `fail-on` takes `blocker`, `warning` or `none` and not `question`, because a
question is answered by a person and not by a change to the build ([decision
25](docs/decisions.md)). The job log carries the text report and the diff in full.

The step summary on the synthetic app, the candidate release against the one that shipped,
trimmed to three verdicts:

```markdown
## preflight: Focus Timer Pro 1.5.0 (150)

7 verdict(s) from 10 rule(s) on `Focus-1.5.0.xcarchive`; SARIF written to `preflight.sarif`.

| Severity | Count |
|---|---|
| blocker | 2 |
| warning | 1 |
| question | 4 |

- **blocker** `required-reason-api-undeclared`: Focus.app/Watch/FocusWatch.app/FocusWatch uses NSPrivacyAccessedAPICategoryUserDefaults (\_OBJC\_CLASS\_$\_NSUserDefaults); no privacy manifest in Focus.app/Watch/FocusWatch.app covers it
- **warning** `tracking-domains-without-tracking`: Focus.app/Frameworks/Analytics.framework/PrivacyInfo.xcprivacy declares NSPrivacyTracking false and lists 1 tracking domain(s): t2.vendor.example
- **question** `background-mode-declared`: UIBackgroundModes declares location

### Changes since the previous build (33)

| Class | Changes |
|---|---|
| Identity | 3 |
| Build environment | 3 |
| Purpose strings | 3 |
| Background modes | 1 |
| URL schemes | 1 |
| Queried URL schemes | 2 |
| Ad networks | 1 |
| Encryption | 1 |
| Components | 3 |
| Privacy manifests | 2 |
| Tracking | 5 |
| Collected data types | 3 |
| Accessed API categories | 2 |
| Findings | 3 |
```

This repository's own CI runs the Action on that synthetic app (the `action` job in
[`.github/workflows/ci.yml`](.github/workflows/ci.yml)): `scripts/build_fixture_app.py`
writes the two releases the test suite builds as archives, the Action runs on the candidate
with `fail-on: none`, and the job checks the SARIF file and the counts above, then runs the
Action twice more to see the default gate fail on the blockers and a `fail-on` it does not
accept fail at once.

## Roadmap

- **The diff as a rule subject:** a change class (tracking turned on, a new tracking domain,
  an SDK added) as something a rule can match, on the same declarative form.
- **Android:** the second platform in the cross-store model, starting with the inventory.

## Development

```bash
uv sync
uv run preflight --version
uv run pytest
```

`ruff`, `mypy --strict` and the tests run in CI on Python 3.12 and 3.13; a second job runs the
GitHub Action on the synthetic app.

The Apple lists the checks use live in `src/preflight/data/`, each file with its source URL
and retrieval date, edited only against the page; the rules live in `src/preflight/data/rules/`,
one file per rule with the quote it stands on and the day the quote was last compared with
the page, validated against `schema.json` beside them. Once a month the `Sources` workflow
fetches every cited page and files an issue when one is gone or a quote is no longer on it
(`tools/check_sources.py`); the test suite warns when a citation is older than 180 days.
Neither touches the main CI, which runs offline. The symbol and selector names for the
required-reason APIs were not written from memory: `tools/required-reason-probe/run.sh`
compiles a Swift and an Objective-C probe that call every listed API against the iOS SDK and
prints what the linked binaries import, which is where the YAML entries come from.

## Notes

I expected to write up the App Store review process and find it slow. Instead the
numbers say Apple decides most updates in half a day, and the time I had been blaming on
the store was being spent waiting for a person to confirm properties of the build that a
script could have listed. That reframing is the whole project.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
