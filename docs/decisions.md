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

## 15. A rule matches facts declaratively; no code in a rule

*Added 10 December 2026, with the rule pack.*

**Decision.** A rule's `match` names one subject (a finding, a privacy manifest, a purpose
string, a background mode, or the app itself) and conditions on it from a closed set: for a
finding its kind, the kind and name of the bundle it is about, the API category, the SDK;
for a manifest its tracking flag and whether it lists tracking domains; for a purpose string
its key and patterns in its text; for a mode its name; for the app which purpose-string keys
are present or absent, the encryption declaration, whether background modes are declared.
Every subject that meets the conditions is one verdict. The set is fixed by the JSON schema
in `src/preflight/data/rules/schema.json`; a rule cannot run code, and the engine assembles
a verdict's message from the matched facts rather than from a template in the rule.

**Alternatives.** Python predicates, a rule naming a function or carrying a snippet:
anything is expressible and nothing is checkable; the rule stops being data a reviewer can
read and a schema can validate, and the pack stops being a directory of text files.
A mini-language, a Rego, CEL or JSONPath expression over the inventory JSON: expressive
enough for everything in sight, at the cost of a second language to document, a parser or a
dependency to own, and errors that name an expression instead of a field; decision 5 weighed
Rego once. A message template in the rule (`"{binary} uses {category}"`): a small language
of its own, and a way for a rule to say more than its facts support.

**Why.** The ten rules of the first set fit in four subjects and a dozen conditions, and
every condition names an inventory field in the inventory's own words, so a rule reads as a
sentence about the build and a verdict's `facts` are paths into the inventory JSON that a
reviewer can follow to the value. The matcher is where the inventory's vocabulary and the
rule pack's meet; keeping it small keeps them in step: a fact has to exist in the inventory
before a rule can mention it, which is the discipline decisions 12 and 13 bought. What the
form cannot say is recorded rather than worked around. The first known case is a rule that
compares two facts, such as a collected data type declared in a manifest against the
purpose string that would explain it; if such rules accumulate, the mini-language is the
next step, and `match` is where it plugs in.

**Reopen if** a rule the pack needs cannot be written as a subject with conditions and the
inventory cannot reasonably grow a field for it; or when the release diff becomes a subject
(a change class as a subject is the same shape, and is the planned extension).

## 16. Three severities: blocker, warning, question

*Added 10 December 2026, with the rule pack.*

**Decision.** `blocker`: the store has documented that it rejects or does not accept the
artefact as it is (an upload email with a date after which the upload fails, a guideline
whose breach is a stated ground for rejection). `warning`: the artefact is inconsistent with
the store's written text, and no automated rejection is documented. `question`: a reviewer
must answer; the rule has found a fact that needs a human reading, and the tool takes no
position (decision 10). `preflight check` fails on blockers by default (`--fail-on`); a
question never fails a run unless asked to.

**Alternatives.** The SARIF levels `error`, `warning`, `note`: what every code-scanning tab
reads and what the SARIF output will map to, but "error" says the build is wrong where the
pack can only say the store has written that it will refuse it, and "note" undersells a
question. Five levels (critical, high, medium, low, info, as greenlight and the playbook
guard use): a finer grading of things the tool cannot grade, which is the failure the
phase-0 runs measured in both incumbents; a verdict's weight is a claim, and the sources
support three. A numeric score: the same claim with less meaning.

**Why.** Each level is defined by the kind of evidence that licenses it, so a rule's
severity can be checked against its citation: a blocker must quote a documented refusal, a
warning a sentence the build contradicts, a question only needs a reason to ask. The SARIF
mapping is fixed (blocker to `error`, warning to `warning`, question to `note`) and loses
nothing a CI consumer needs.

**Reopen if** a store documents a fourth kind of consequence (a soft warning in App Store
Connect that is neither a refusal nor nothing), or when law-only rules arrive in phase 3 and
need telling apart from store questions.

## 17. Rules ship in the package; `--rules DIR` extends the set and overrides by id

*Added 10 December 2026, with the rule pack.*

**Decision.** The shipped rules are package data, `src/preflight/data/rules/<id>.yaml`
with `schema.json` beside them, read with `importlib.resources`. `preflight check --rules
DIR` reads the `*.yaml` files in `DIR` as well, in file-name order; a rule whose id is
already present replaces the earlier one in place, a new id is appended. There is no mode
that drops the shipped set, and no directory is read without being named on the command
line.

**Alternatives.** Replace: `--rules DIR` runs only what is in `DIR`, so a team that wants
one rule more copies the shipped set and loses every later update and the freshness check.
Extend without override: a team cannot soften a severity or reword a requirement for its
own review process without forking the package. A user configuration directory read
automatically: convenient and invisible, and a verdict should not depend on which machine
produced it.

**Why.** The pack is the part of preflight that carries meaning, so it has to travel with
the inventory version it was written for (a rule names finding kinds and component kinds
the schema enumerates, and a test keeps the schema's lists equal to the model's), and it
has to be adjustable by the people who answer for a release: a legal team that treats the
nested-manifest question as a warning in its own process should be able to write that down
in one file and keep everything else. Override by id is the smallest mechanism that allows
it; the report records each rule's `origin`, so a verdict from a retuned rule says so.

**Reopen if** users need to switch a shipped rule off (an `enabled: false` field or a
`--disable ID` flag, not a replacing mode), or if a second platform's rules make one
directory large enough to want a sub-directory per platform.

## 18. A quote must still be on its page; the monthly check fails when it is not

*Added 10 December 2026, with the source freshness check.*

**Decision.** Every rule quotes its page verbatim, and every data file and rule records the
day it was last compared with its page. Once a month, `tools/check_sources.py` fetches every
cited page (Apple's documentation through the JSON feed the page is rendered from, since the
HTML answers 200 for any path) and fails, filing an issue, when a page is gone or a quoted
sentence can no longer be found in it, after normalising whitespace and typographic quotes.
A citation older than 180 days makes the test suite warn, never fail.

**Alternatives.** Liveness only (the URL answers): cheap and almost never fires, because
Apple rewrites pages far more often than it removes them, and a reworded requirement is the
change a rule needs to hear about. A hash of the page: fires on every cosmetic edit and says
nothing about the sentence the rule stands on. Warn only: a warning in a monthly job nobody
watches is the same as no check. Fail the main CI on a stale date: a date is a reminder to
compare, and the comparison is the work, not the build.

**Why.** The quote is the rule's evidence, and decision 4 already asks the same of a model's
citations: a cited span must be re-found in the source or the finding is dropped. Holding
the pack's own citations to that rule is the least it can do. The first offline run of the
check found a quote that was not on its page: a link rendered as "App Tracking Transparency"
had been transcribed as the one-word framework name.

**Reopen if** Apple's pages stop exposing their text in a fetchable form, or the check
fires on rewording that does not change the requirement often enough that the issue thread
becomes noise; the answer is then a `section` citation with a shorter quote, not a looser
match.

## 19. The intake pack is rendered in plain Python, not through a template engine

*Added 10 December 2026, with the intake pack.*

**Decision.** `preflight intake` builds its Markdown with string formatting in
`src/preflight/intake.py`: one function per section, small vocabularies that put Apple's
key names into a reviewer's words and keep the key beside the translation, and a table
helper that escapes what Markdown would misread. No template engine, no new dependency.

**Alternatives.** Jinja2: the engine contributors know, with inheritance and filters, and a
template per section would keep the wording out of the code. `string.Template` from the
standard library: no dependency, but no loops or conditions, so the logic stays in Python
and the template holds only the paragraphs. A document model (sections, tables, items)
rendered by a pluggable backend: the right shape once a second output format exists.

**Why.** The work in the pack is not layout but deciding what to say: which facts a verdict
rests on and what to call each, that a tracking flag was removed rather than set to false,
when the labels sentence applies, how to write a value the scan could not read. That is
control flow over three fact bases, and it reads better as Python next to the sentences it
produces than as template logic in a second language, where the tests would drive the
template through the engine anyway. A template engine earns its place when the people who
change the wording are not the people who change the code, which is the organisation's own
intake form of the full vision, not the first version. The cost is that the document's shape
is code: a contributor who wants a different pack edits Python.

**Reopen if** organisation-specific templates arrive (a legal team's own intake form), or a
second output format needs the same content laid out differently; both are the job a template
engine, or a document model with two renderers, exists for.

## 20. Markdown only; no HTML or PDF

*Added 10 December 2026, with the intake pack.*

**Decision.** The intake pack is one Markdown file, written to standard output or to
`-o FILE`. No `--format` option, no HTML, no PDF.

**Alternatives.** HTML as well: one dependency (`markdown` or `mistune`) and a page that
opens in a browser with its tables laid out. PDF: the format a legal department files, through
a converter such as pandoc or a library such as WeasyPrint, both heavy, with a layout that
would be the tool's rather than the organisation's. Both: a document model with renderers,
as in decision 19.

**Why.** The pack's job is to arrive where the review happens, and that is a ticket: Jira,
GitHub, GitLab, Linear and Confluence render Markdown pasted into a description, and a code
review shows the difference between two packs as a diff. One format means one set of
structural tests and one wording; the layout belongs to the tool that displays it, and the
file is readable in a terminal and in an e-mail as it is. HTML would add a dependency for a
presentation the ticket already provides; PDF would fix a layout nobody has asked for. The
research left open whether a generated attachment counts as intake or gets re-keyed into a
form (`research/solution-ideas.md`, open question 8); the answer decides the format, and
until the interviews give it, Markdown is the cheapest form to be wrong in.

**Reopen if** interviews say a Markdown attachment is not accepted as intake and a PDF would
be, or a reviewer asks for the pack in a form a ticket cannot carry; a stable PDF layout was
named in the full vision from the start.

## 21. One document from three fact bases; verdicts first, the diff as a section, no model of its own

*Added 10 December 2026, with the intake pack.*

**Decision.** `render_intake(inventory, report, diff)` takes the three results preflight
already computes and writes one document in the reviewer's order: decisions, changes,
declarations, appendix. The verdicts are about the new build only. The changes section
lists the diff's classes in a reviewer's words and adds one sentence of its own: that the
App Privacy labels need updating when a tracking or collected-data declaration changed. The
pack has no dataclass, no `to_dict`, no JSON form and no schema version; the three JSON
outputs are its machine form.

**Alternatives.** An `IntakePack` dataclass with a JSON form: a fourth schema to version and
keep in step, for a consumer nobody has, when the three outputs already carry everything the
pack says. Verdicts on both builds with "appeared" and "resolved" between them: the diff
already lists findings that appeared or resolved, and a verdict delta is the planned "diff as
a rule subject" (decision 15), where a change class becomes something a rule matches and its
verdicts land in the decisions section like any other. The tool's order, inventory then diff
then verdicts: it is how the facts are computed, not how they are read; a reviewer with ten
minutes reads the decisions and stops.

**Why.** The test the pack has to pass is the intake test from the research: could review
begin on receipt? That puts the decisions first, each with its facts and its citation, so the
reviewer never opens the inventory to check one. The diff follows because the material-change
test (does this release need review at all?) is what the two-week queue turns on, and the
labels sentence is the one consequence the inventory supports without a rule: the labels are
entered by hand from the declarations, so a changed declaration is a label to re-enter.
Everything else is reference. Keeping the pack a rendering keeps the fact bases the only
things with a schema, and keeps "nothing the pack says is more than the inventory supports"
checkable: every sentence traces to a field, a path or a verdict, and the limits of the scan
are written into the document rather than left to the reader to know.

**Reopen if** a consumer wants the pack as data (ticket fields filled from it, a dashboard),
or when the diff becomes a rule subject: a change then carries a verdict, the changes and the
decisions sections share items, and the document should say which decisions arise from
changes.

## 22. SARIF: blocker is `error`, warning is `warning`, question is `note`; the shape is asserted, not schema-checked

*Added 10 December 2026, with the SARIF output.*

**Decision.** `preflight check --format sarif` writes a SARIF 2.1.0 document: one run of
one tool, `preflight` with the package version and the repository as `informationUri`; a
`reportingDescriptor` for every rule that ran, carrying the title as `shortDescription`, the
requirement as `fullDescription`, the cited page as `helpUri`, the requirement, rationale,
citation and quote as `help` (text and Markdown), the severity in `properties` and its level
as `defaultConfiguration`; and one `result` per verdict with the rule's id and index, a level,
the engine's message and the location of decision 23. The level mapping is the one decision
16 named: blocker to `error`, warning to `warning`, question to `note`. No SARIF JSON schema
is vendored; the test suite asserts the document's shape key by key on the fixture app, and
checks what GitHub's SARIF page requires of a descriptor (the two descriptions present and
under 1024 characters, a help text).

**Alternatives.** Every verdict as `warning`, so that "error" never overstates what the pack
can claim: it would also make a code-scanning check unable to fail on a blocker without a
consumer reading `properties`. A question as `none`, the level for results to which severity
does not apply: a question does have a weight, the reviewer's time, and `note` is the level a
tab displays without failing anything. A `security-severity` score: GitHub's numeric scale
for security tools, read only for rules tagged `security`, and a store-policy finding is not a
vulnerability. Vendoring the OASIS schema and validating each document in the tests: the
repository vendors no external schema (the one `schema.json` is the rule pack's own), the
SARIF schema is a large file under its own notice to carry, and schema validity is not what
the consumer checks; GitHub's ingestion adds requirements the schema does not state (at least
one location, the description limits), so the tests state those directly.

**Why.** The mapping was fixed with the severities, because each level is licensed by the
kind of evidence behind it: an `error` in the tab says exactly what a blocker says, that the
store has written it refuses the upload, and the run fails the same way; a `note` is read,
not fixed. The descriptor carries the whole rule so that the alert is self-contained: the
reader of a code-scanning tab sees the requirement, why it has that weight, and the Apple
sentence it stands on, without opening the rule file, which is the same principle the
intake pack follows for its readers. Asserting the shape by hand costs a test per field and
buys a failure message that names the field; it is the right trade while the document is
small.

**Reopen if** a consumer rejects a document the tests pass (the answer is then the vendored
schema, or that consumer's validator in CI), or when the document grows regions, code flows
or a taxonomy, where a schema earns its size.

## 23. A result is located at the path inside the artefact it is about; fingerprints from rule, path and message

*Added 10 December 2026, with the SARIF output.*

**Decision.** Every result has one location, `physicalLocation.artifactLocation.uri`, the
path inside the artefact as the inventory writes paths (`Focus.app/Frameworks/X.framework`),
percent-encoded where a URI needs it: the binary for a finding that reports an API category,
the bundle for a finding about a bundle (a listed SDK shipped without a manifest), the
manifest for a verdict on a privacy manifest, and the app's `Info.plist` for purpose
strings, background modes and the app's own declarations, which is where they are written.
No `region`, since a built archive has no source lines; no `uriBaseId`. Each result carries
`partialFingerprints["preflight/v1"]`, a hash of the rule id, the path and the message.

**Alternatives.** Locate every result at the artefact itself: one location for the whole
run, and the tab cannot tell one binary's gap from another's. Locate results in the source
tree, the project's `Info.plist` or the `Package.swift` that pulls the SDK, which is where a
fix is made and what code scanning is built around: the tool reads the archive and does not
know the project's layout, so the path would be a guess, wrong for every layout but the
default, and a wrong path that exists is worse than a right path that does not. A
`uriBaseId` naming the artefact with `originalUriBaseIds`: formally the SARIF way to say "not
the repository", and nothing a consumer does with it. No fingerprints: GitHub documents
that it then tries to compute them from the source files at the locations, which are not in
the repository, and that alerts may be duplicated when it cannot. Fingerprinting on rule and
path alone: two verdicts of one rule on one binary (two categories used without a reason)
would share a fingerprint.

**Why.** The path inside the archive is the one location the tool can state truthfully, and
it is how the text report and the intake pack name things, so a reader moves between the
three outputs without translating. GitHub matches a relative path against the files in the
repository and documents nothing for a path that has no file; the result's message and rule
carry everything a reader needs either way. The message in the fingerprint is what tells two
verdicts of one rule at one path apart; the cost is that a changed evidence list (a new
symbol in the same category) closes one alert and opens another, which is the honest reading
of a changed finding.

**Reopen if** a code-scanning consumer drops or hides results whose path is not a file in
the repository (the first upload to a repository with code scanning enabled will show), or
when a mapping from archive paths to project files becomes available, from a build log or an
`.xcodeproj` reader; the location then moves to the source and the archive path to
`properties`.

## 24. The GitHub Action is composite and installs preflight from its own checkout

*Added 10 December 2026, with the GitHub Action.*

**Decision.** `action.yml` at the repository root, `runs.using: composite`. The steps set up
uv at the version this repository's CI pins, run `uv sync --locked --no-dev` on the
action's own checkout (`github.action_path`), and call `preflight` through
`uv run --project` there: `scan` to a JSON inventory, `diff` against `previous` when given,
`check` as SARIF and as JSON, a short script for the step summary and the outputs, and
`check --fail-on` as the gate. The ref in `uses:` pins the tool; the lock file pins its
dependencies.

**Alternatives.** A Docker container action: one image, reproducible to the byte, and
runnable only on Linux runners, while an `.xcarchive` is produced by `xcodebuild` on a macOS
runner; the Action would live in a second job fed by an uploaded artefact, which is the
layout a team adopts last. A JavaScript action: the start-up GitHub optimises for, with a
Python tool to bundle or rewrite behind it. `pipx run app-review-preflight` from PyPI: a
release step before the first CI use, and a version pinned apart from the action's ref,
so that `uses: ...@v1` and the tool it runs could drift.

**Why.** The Action has to run where the archive is, and that is any runner, macOS first.
Composite steps run everywhere a shell does, and installing from the checkout means one ref
names both the Action and the code it runs, with `uv.lock` holding the dependencies still;
decision 9 chose Python with uv for this reason. The cost is the set-up time of uv and a
Python at every run, a few seconds, and Action logic written in shell and YAML, kept to
argument passing with the decisions themselves in the CLI.

**Reopen if** a published release exists and callers want the Action to track it rather
than its own checkout, or if the archive-as-artefact layout becomes common enough that a
container image is the simpler install.

## 25. `fail-on` is blocker by default, warning or none on request, never question; the gate runs last

*Added 10 December 2026, with the GitHub Action.*

**Decision.** The `fail-on` input accepts `blocker` (the default), `warning` and `none`,
checked before anything is installed. The SARIF file, the JSON report, the step summary and
the outputs are written first; the last step runs `preflight check --fail-on` on the saved
inventory, prints the text report to the log, and fails the step when a verdict at or above
the threshold exists. The CLI keeps `--fail-on question` for a terminal; the Action does not
offer it.

**Alternatives.** Offer `question`, as the CLI does: a question is answered by a person who
knows the app, not by a change to the build, so a check red on questions stays red until the
build is edited to silence a question it could not answer, which is a check nobody keeps. Fail
as early as a blocker is known: cheaper by a few seconds, and the step then ends without the
SARIF, the summary and the counts, which is exactly the run a reviewer wants to read. Decide
the exit in the summary script from the counts: a second copy of the rule the CLI already
has, to drift from it.

**Why.** Decision 16 defined the levels by the evidence behind them and said a question never
fails a run unless asked to; the Action is the one place where "asked to" would be a workflow
file rather than a person at a terminal, so it does not ask. Writing everything before the gate
makes a failed step as informative as a passed one, which the CI job asserts: the outputs of a
failed run carry the counts and the SARIF file exists. One implementation of the threshold, in
the CLI, keeps the Action's semantics equal to the terminal's.

**Reopen if** a caller needs to fail on one named rule's questions (a `--fail-on-rule` option
in the CLI first, then an input), or if GitHub's required-check semantics change what a failed
step means.

## 26. The Action writes the SARIF file and does not upload it

*Added 10 December 2026, with the GitHub Action.*

**Decision.** The Action writes SARIF to the `sarif` input's path and stops. The caller adds
`github/codeql-action/upload-sarif` after the step, with `if: always()` so the file reaches
the code-scanning tab when the step failed on a blocker. The Action takes no token, needs no
`security-events: write`, and works in a repository where code scanning is not enabled, where
the failing step and the step summary are the whole value.

**Alternatives.** Upload inside the Action: one step fewer for the caller, and a `permissions`
block and a token on every caller, a failure in repositories without code scanning for a
reason that has nothing to do with the build, and the upload's `category` and
`wait-for-processing` chosen by the Action instead of the workflow. An `upload` input that
switches it on: two paths to test and document, for one line saved.

**Why.** Least privilege, and one job each: the Action knows the build, the upload step knows
the repository. The SARIF file is also what other consumers read (an editor's SARIF viewer, a
job artefact kept with the release, another reviewer tool), and none of them wants the Action
to have talked to GitHub first.

**Reopen if** GitHub offers a way to publish code-scanning results without the permission, or
callers ask for the upload in numbers; the answer is then the `upload` input, off by default.
