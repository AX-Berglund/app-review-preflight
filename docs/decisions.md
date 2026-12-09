# Design decisions

The first ten were taken before the first line of code, 8 December 2026; later ones carry
the date they were added. Each comes with the alternatives considered and the condition
that would reopen it. The research behind the first ten is in
[`research/solution-ideas.md`](../research/solution-ideas.md), section 5.

## 1. iOS-first code, cross-store data model from the first commit

**Decision.** The first analysers read iOS artefacts (`.ipa`, `.xcarchive`). The
inventory, finding and rule schemas are platform-tagged from day one, so an Android
analyser adds a platform rather than forcing a rewrite.

**Alternatives.** iOS only: faster, but the one unoccupied position in the tooling
landscape is cross-store, and an iOS-only tool looks like the dozen iOS-only agent skills.
Both platforms at once: doubles the surface before the inventory is proven right on either.

**Reopen if** the Android analyser in phase 2 cannot reuse the model without breaking
changes.

## 2. Built artefact first, runtime later

**Decision.** Analyse what the store sees, the archive, rather than project files or a
running app.

**Alternatives.** Project files and lockfiles: easy and wrong, because they miss binary
SDKs and transitive frameworks. Runtime capture: the truth, but the largest surface, the
most exposed to platform changes, and it demands accuracy claims before a corpus exists to
measure them on.

**Reopen** once the artefact inventory has a measured false-positive rate on real apps.
Runtime then arrives as an integration (MobSF first), not a rewrite.

## 3. No LLM in the MVP

**Decision.** Every check in phase 1 is deterministic, and every finding cites a rule
that carries its source text, URL and hash.

**Alternatives.** LLM-written findings: fast to demo, impossible to verify, the one
configuration an enterprise legal department blocks, and the product shape the FTC's
DoNotPay order targeted.

**Reopen** in phase 3, behind an interface, once there is a corpus to measure a model
against.

## 4. Local model by default, when a model arrives

**Decision.** The `llm:` interface defaults to a local open-weight model; hosted APIs are
opt-in.

**Why.** It is the only configuration a legal department will allow near a privacy policy
or source code. The verbatim-span rule (a cited span must be re-found in the source
document, or the finding is dropped) limits the damage either way.

## 5. Rules are YAML validated by a JSON schema

**Decision.** The rule pack is YAML files validated by a JSON schema, with pattern fields
where a check needs them.

**Alternatives.** Rego and OPA: more expressive and reusable by that ecosystem, at a
steeper contribution curve. Semgrep patterns: good for code, poor for plist and manifest
facts.

**Reopen if** more than a handful of rules need logic YAML cannot express.

## 6. Apache-2.0

**Decision.** Relicensed from MIT to Apache-2.0 before any outside contribution.

**Why.** The patent grant enterprise reviewers ask about, and the licence of the tools this
one sits next to in CI (Trivy, Checkov, OPA, Infracost). The rule pack stays permissive
forever, whatever happens to the rest.

## 7. The hand-off is the user

**Decision.** The developer runs the tool; the primary output is the pack a reviewer
reads.

**Alternatives.** Developer-only output competes with free agent skills. Legal-only
tooling faces the most hostile buyer in the market.

## 8. A new repository, not a contribution to greenlight

**Decision.** A fresh, data-first repository.

**Why.** greenlight (RevylAI) was the natural home for a linter contribution. On
8 December 2026 its last push was 5 August 2026, with five outside pull requests
unanswered since 19 September; see
[`research/phase0-validation.md`](../research/phase0-validation.md).

**Reopen if** greenlight becomes active again. The inventory format should stay importable
by it either way.

## 9. Python 3.12 and later

**Decision.** Python, distributed with uv or pipx and as a GitHub Action.

**Alternatives.** Go: a single static binary, and what greenlight uses. Swift: native
plist handling, but every contributor needs Xcode.

**Why.** It matches MobSF, Checkov and the people most likely to contribute rules, and
`plistlib`, `zipfile` and Mach-O parsers already exist. Go would win only if a single
binary for iOS developers mattered more than contributor breadth.

## 10. Store rules first, law later and only as questions

**Decision.** Phase 1 rules are store requirements with a checkable artefact. EU law-only
rules with artefacts (consent before SDK initialisation, the DSA Article 16 entry point,
AI Act Article 50 disclosure, trader fields) arrive in phase 3 and are surfaced to the
reviewer as questions, never as verdicts.

**Why.** That is where active enforcement is, but each such rule adds a jurisdictional
judgment the tool must not pretend to make.

## 11. Mach-O parsing in pure Python, not a library

*Added 8 December 2026, with the first binary analyser.*

**Decision.** The symbol scan reads Mach-O files with `struct` and about two hundred
lines of our own: the header, fat headers, `LC_SYMTAB` for the undefined symbols and the
`__objc_methname` section for selector names. No parsing dependency.

**Alternatives.** `lief`: complete (exports, chained fixups, code signatures) and well
maintained, but a native wheel of several megabytes with its own release cadence, pulled in
for one table read, and a hurdle for the pipx and GitHub Action installs decision 9 counts
on. `macholib`: pure Python and small, but it stops at load commands, so the symbol table
and string table would still be ours to decode, and it adds a dependency for the forty lines
it would save.

**Why.** The tool needs one well-specified slice of the format. Owning it means the error
cases are ours to word (a truncated slice becomes a warning naming the offset), the test
fixtures can be built byte by byte in the test suite instead of committed as opaque
binaries, and the reader is checked against `nm -u` and `otool` output on real binaries
rather than trusted. The cost is that format edge cases are ours too.

**Reopen if** a real-app corpus shows binaries whose imports are not in `LC_SYMTAB` (for
example a toolchain that strips undefined entries and leaves only chained-fixup imports), or
if a later feature needs exports, code signatures or the dyld fixup chains themselves.

## 12. A manifest in a nested resource bundle is a finding of its own kind

*Added 9 December 2026, after the first runs on real apps.*

**Decision.** When a binary uses a required-reason API category that the manifest at the
root of its bundle does not declare, but a resource bundle directly inside that bundle
declares it with a reason, the finding is `manifest-in-nested-resource-bundle`, not
`required-reason-api-undeclared`. It carries the same evidence plus `declared_in`, the
nested manifests. Rules decide its weight; the inventory does not.

**Alternatives.** Keep it an undeclared use with a note that the manifest exists one level
down: nothing is hidden, and every project that links a Swift package dynamically gets a
finding against an SDK that followed Apple's instructions. Treat the nested manifest as
covering the binary: quiet, and it writes down a reading of Apple's rule that Apple has not.

**Why.** Xcode builds a dynamically linked Swift package as
`<Name>_<hash>_PackageProduct.framework` and copies the package's resources, privacy
manifest included, into a `<Package>_<Target>.bundle` inside it. Apple's text asks for the
manifest at the framework root; Apple's instructions to SDK authors say to ship it as a
package resource; Xcode puts it one level down. Home Assistant 2026.10.3, on the App Store,
embeds Alamofire this way with `NSPrivacyAccessedAPICategorySystemBootTime` declared only in
the nested bundle (see [`research/phase0-validation.md`](../research/phase0-validation.md)),
so App Store Connect either accepts the location or does not check it. The inventory cannot
know which. A separate kind states exactly what was found and lets a rule pack say "fine for
a dynamic package product, copy the declaration into the app manifest for a static one"
without the symbol scan taking a position.

**Reopen if** Apple's documentation names the nested location, or App Store Connect starts
rejecting it: either collapses the kind into one of the alternatives.

## 13. The listed-SDK check reads a package product's name and grades its nested manifest

*Added 9 December 2026, with the fix for the first listed SDK that the check missed.*

**Decision.** `listed_sdks.check` looks a framework up by the SDK name its file name stands
for: `Alamofire.framework` and `Alamofire_-213FC01918BCE467_PackageProduct.framework`, the
name Xcode gives a dynamically linked Swift package product, both mean `Alamofire`. A listed
framework with no manifest at its root but one in a resource bundle directly inside it is the
finding `listed-sdk-manifest-in-nested-resource-bundle`, with the nested manifests in
`declared_in`; `listed-sdk-without-manifest` is reserved for a listed framework with no
manifest anywhere in it. Rules decide the weight of the nested kind; the inventory does not.

**Alternatives.** Accept the nested manifest as the framework's: one kind fewer and quiet for
every dynamically linked package, but it writes down the reading of Apple's rule that decision
12 declined to write down, and it hides a fact (the manifest is not where Apple's text puts
it) that a rule may want. Reuse `manifest-in-nested-resource-bundle` for both checks: one kind
for one layout, but that kind is defined as a required-reason finding (a category used,
declared only one level down), it cites Apple's required-reason page, and what satisfies the
two checks differs (a category declared with a reason, against a manifest that exists at
all), so a rule keyed on the kind could no longer tell which expectation went unmet without
reading other fields.

**Why.** The same reasoning as decision 12, applied to the other check on the same layout.
Home Assistant 2026.10.3 embeds Alamofire as
`Alamofire_-213FC01918BCE467_PackageProduct.framework` with the package's manifest in
`Alamofire_Alamofire.bundle` inside it. Before this change the check never matched the name;
had it matched, it would have reported the SDK as shipped without a manifest, the false alarm
decision 12 removed from the required-reason check. A finding kind per check and per grade
keeps each kind's meaning readable from its name: what was expected, what was found, which
page says so.

**Reopen if** decision 12 reopens: the two nested kinds stand or fall together. Also if Xcode
changes the product naming (the `_PackageProduct` suffix, the signed hexadecimal hash), which
the matcher reads literally.

## 14. A saved inventory is read at its own schema version only

*Added 9 December 2026, with the release diff.*

**Decision.** `preflight diff` accepts a JSON inventory written by `scan --format json` in
place of an artefact, and reads it only when its `schema_version` is the one this version
of preflight writes. Any other version is refused with a message naming both versions and
the remedy: scan the artefact again, or diff with the preflight that wrote the file.
Nothing is upgraded in place.

**Alternatives.** Upgrade an older inventory on load, filling the fields a later schema
added with their defaults: every bump so far has been additive, so the structure converts
cleanly. Or accept any two inventories of the same version, so two old files stay
comparable under a newer tool.

**Why.** A diff is a statement about two builds. An inventory written by an older
preflight records what that scanner could see, and a later schema exists because the
scanner learned to see more: version 2 added the binary scan and the findings, version 3 a
finding kind, version 4 the embedded app as a component kind, version 5 another finding
kind. Filling the gap with defaults would make the diff report the tool's growth as
the app's change: every finding the old scanner could not produce would appear in the new
build, and nothing in the output would let a reviewer tell that from a regression.
Refusing is the one answer that is never wrong, and its cost is small while the schema
moves often: the artefacts a team ships are kept anyway, and the preflight that wrote a
file still runs. Comparing two equal older versions is sound in principle but needs the
newer code to carry a reader for each past schema, which no one has asked for.

**Reopen if** users hold inventories of builds whose artefacts are gone and need them
diffed. The answer is then an explicit conversion that also drops the change kinds the
older schema could not carry and says so in the output, not a silent fill.
