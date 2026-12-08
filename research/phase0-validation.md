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

## Open

- Interviews with five people on the legal or privacy side of an app release: what they
  check, what they wait on, and whether a build-derived diff would change how a release is
  routed. Not started.
- Run greenlight v0.2.0 and the app-store-compliance playbook guard on three real
  open-source iOS apps; record findings, false positives and time taken. Not started.
- Measure the archive inventory's false-positive rate on the same three apps once
  `preflight scan` exists.
