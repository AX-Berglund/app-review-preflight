# app-review-preflight

Pre-submission legal and store-policy checks for iOS and Android apps, so the
compliance review happens before you press Submit instead of two weeks after.

**Status: phase 1, the iOS MVP, in progress. Nothing released yet.** The starting question: the legal review before
an iOS app can ship takes about two weeks. Where does that time go, and could a tool
take some of it back? The two documents below answer that, with sources.

## Research

| Document | What it is |
|---|---|
| [`research/landscape.md`](research/landscape.md) | How pre-publication review works today: Apple's and Google's gates, the company-internal legal/privacy sign-off, the laws neither store checks, and the tools that exist. ~10k words, state as of 8 December 2026. |
| [`research/solution-ideas.md`](research/solution-ideas.md) | Six solution candidates, a bottom-up business case, an open-source assessment, and a recommendation with the design decisions still open. |
| [`research/notes/`](research/notes/) | The six underlying research notes (Apple, Google Play, internal review, regulation 2025–27, tooling, market), ~58k words with ~850 cited sources. |
| [`docs/decisions.md`](docs/decisions.md) | The ten design decisions taken before the first line of code, each with the alternatives and what would reopen it. |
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

`preflight scan` opens an `.ipa`, an `.xcarchive` or a `.app` and inventories what it
ships: the app's declared identity and purpose strings, every embedded framework,
extension, dylib and resource bundle, and every `PrivacyInfo.xcprivacy` it finds, as
declared. Nothing is judged yet. This is the fact base the rules, the release diff and the
intake pack will run on.

```bash
uv run preflight scan path/to/App.ipa
uv run preflight scan --format json path/to/App.ipa -o inventory.json
```

Output on the synthetic app the test suite builds (no real app is committed), trimmed:

```text
Focus Timer  com.example.focus  version 1.4.0 (140)
  platform ios   min OS 16.0   SDK iphoneos26.0   Xcode 2600
  purpose strings 2   background modes remote-notification   URL schemes focus, focus-timer   ad network IDs 1
  non-exempt encryption no

Components (6)
  app              Focus.app  com.example.focus  1.4.0  [manifest]
  framework        Focus.app/Frameworks/Analytics.framework  com.vendor.analytics  7.2.1  [manifest]
  framework        Focus.app/Frameworks/Legacy.framework  ?  ?  [no manifest]
  dylib            Focus.app/Frameworks/libswiftCore.dylib  ?  ?  [no manifest]
  extension        Focus.app/PlugIns/FocusWidget.appex  com.example.focus.widget  1.4.0  [no manifest]
  resource_bundle  Focus.app/Crash_Crash.bundle  com.vendor.crash.resources  ?  [manifest]

Privacy manifests (3)
  Focus.app/Frameworks/Analytics.framework: tracking yes, 1 tracking domain(s), 1 data type(s), 1 required-reason API(s)
      tracks via t.vendor.example
      collects NSPrivacyCollectedDataTypeDeviceID (linked, tracking): NSPrivacyCollectedDataTypePurposeThirdPartyAdvertising
      accesses NSPrivacyAccessedAPICategorySystemBootTime: 35F9.1

Warnings (1)
  Focus.app/Frameworks/Legacy.framework: no readable Info.plist; identifier and version unknown
```

Known blind spot: static libraries linked into the main executable leave no bundle
behind, so they do not appear here. The Mach-O symbol scan, next on the list, covers them.

## Development

```bash
uv sync
uv run preflight --version
uv run pytest
```

`ruff`, `mypy --strict` and the tests run in CI on Python 3.12 and 3.13.

## Notes

I expected to write up the App Store review process and find it slow. Instead the
numbers say Apple decides most updates in half a day, and the time I had been blaming on
the store was being spent waiting for a person to confirm properties of the build that a
script could have listed. That reframing is the whole project.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
