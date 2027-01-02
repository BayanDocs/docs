# Work Packages

A work package (WP) is a self-contained brief that one agent session can execute and deliver as a pull request. Briefs follow [TEMPLATE.md](TEMPLATE.md). How to hand one off, review it and mark it done is described in [plan/06-agent-workflow.md](../plan/06-agent-workflow.md).

**Identifiers** are stable: `CORE-`, `LAB-` (Fidelity Lab, in bayan-core), `DESK-`, `WEB-`, `SRV-`, `DOCS-`, and `X-` (cross-repository). Numbers 001–099 were planned for Phase 0, 101–199 for Phase 1, and so on; a WP keeps its number if it moves.

**Status values:** Draft · Ready · In progress · In review · Done · Blocked. The reviewer session updates this table after each merge.

## Phase 0 — Bedrock

| ID | Title | Repo | Size | Depends on | Wave | Status |
|---|---|---|---|---|---|---|
| [X-001](phase-0/X-001-repository-baseline.md) | Repository baseline: governance files, PR template, DCO, REUSE check | all | M | — | 1 | Done |
| [DOCS-001](phase-0/DOCS-001-knowledge-base-site.md) | Knowledge-base site (mdBook) and docs CI | docs | S | — | 1 | Done |
| [CORE-001](phase-0/CORE-001-workspace-and-gate.md) | Core workspace scaffold and verification gate | core | M | — | 1 | Done |
| [DESK-001](phase-0/DESK-001-desktop-scaffold.md) | Desktop scaffold and CI | desktop | M | — | 1 | Done |
| [WEB-001](phase-0/WEB-001-web-scaffold.md) | Web scaffold and CI | web | M | — | 1 | Done |
| [SRV-001](phase-0/SRV-001-server-scaffold.md) | Server scaffold, container and CI | server | M | — | 1 | Done |
| [X-002](phase-0/X-002-ci-security-baseline.md) | CI security baseline | all | S | scaffolds | 2 | Done |
| [X-003](phase-0/X-003-supply-chain-enforcement.md) | Supply-chain enforcement and update runbook | all code repos | M | CORE-001, SRV-001, WEB-001, DESK-001 | 2 | Done |
| [CORE-002](phase-0/CORE-002-bayan-units.md) | `bayan-units` | core | S | CORE-001 | 2 | Done |
| [CORE-004](phase-0/CORE-004-spike-crdt-document-model.md) | Spike: document model on Loro | core | L | CORE-001 | 2 | Done |
| [CORE-005](phase-0/CORE-005-bayan-opc.md) | `bayan-opc` | core | M | CORE-001 | 2 | Done |
| [CORE-006](phase-0/CORE-006-bayan-xml.md) | `bayan-xml` | core | M | CORE-001 | 2 | Done |
| [CORE-007](phase-0/CORE-007-engine-skeleton.md) | Engine skeleton: protocol v0, C ABI, WebAssembly | core | L | CORE-001 | 2 | Done |
| [LAB-001](phase-0/LAB-001-corpus-infrastructure.md) | Corpus infrastructure and public corpus v1 | core | M | CORE-001 | 2 | Done |
| [LAB-003](phase-0/LAB-003-layout-json-and-pdf-extraction.md) | Layout JSON schema and PDF glyph extraction | core | M | CORE-001 | 2 | Done |
| [SRV-002](phase-0/SRV-002-spike-mls.md) | Spike: MLS for CRDT updates | server | L | SRV-001 | 2 | Done |
| [CORE-009](phase-0/CORE-009-lint-attributes-from-macros.md) | Lint exceptions that nobody wrote: check what the compiler silenced | core | M | CORE-001 | 2 | Done |
| [CORE-003](phase-0/CORE-003-spike-deterministic-text.md) | Spike: deterministic text pipeline | core | L | CORE-002 | 3 | Done |
| [LAB-002](phase-0/LAB-002-word-ground-truth-harness.md) | Word ground-truth harness | core | L | LAB-001; the owner's one-time setup of the reference machine (owner checklist item 9) | 3 | In progress (part 1, the document safety check of AC-5, done in [bayan-core#66](https://github.com/BayanDocs/bayan-core/pull/66); part 2, AC-1 to AC-4 and AC-6 to AC-8, waits for the reference machine) |
| [LAB-004](phase-0/LAB-004-metrics-and-report.md) | Comparison metrics and fidelity report | core | M | LAB-003 | 3 | Done |
| [DESK-002](phase-0/DESK-002-spike-qt-canvas.md) | Spike: Qt Quick canvas, input, accessibility | desktop | L | DESK-001, CORE-007 | 3 | Done |
| [WEB-002](phase-0/WEB-002-spike-worker-canvas.md) | Spike: worker canvas, input bridge, accessibility mirror | web | L | WEB-001, CORE-007 | 3 | Done |
| [CORE-010](phase-0/CORE-010-fuzz-targets-engine-and-crdt.md) | Fuzz targets for the engine boundary and CRDT updates | core | M | CORE-004, CORE-005, CORE-006, CORE-007; the follow-up that keeps fuzzing failures private | 3 | Done |
| [CORE-011](phase-0/CORE-011-retire-interim-parsers.md) | Retire the interim parsers: bayan-opc's metadata on bayan-xml, the lab's scanner on bayan-opc and bayan-xml | core | M | CORE-005, CORE-006, LAB-001 | 3 | Done |
| [CORE-012](phase-0/CORE-012-outside-world-part-2.md) | The outside world, part 2: the rest of std, the build environment, exemptions per item | core | M | CORE-009 | 3 | Done |
| [X-004](phase-0/X-004-codeql-without-write-access.md) | CodeQL without write access: analysis and upload in separate jobs | all | S | X-002 | 3 | Done |
| [X-005](phase-0/X-005-ubuntu-packages-in-ci.md) | Ubuntu packages in CI: exact files on a pinned base, from more than one source | desktop + web + docs | L | X-003, X-004; ADR-0017's amendment of 2026-11-05 (Accepted 2026-11-12) | 4 | Done |
| [CORE-008](phase-0/CORE-008-font-audit.md) | Font audit and bundled-library proposal | core + docs | M | CORE-003, LAB-002 | 4 | Ready |
| [LAB-005](phase-0/LAB-005-probes-and-first-study.md) | Probe generator and first Word study | core + docs | L | LAB-002, LAB-003, CORE-003 | 4 | Ready |
| [SRV-003](phase-0/SRV-003-threat-model.md) | Threat model v1 | docs | M | SRV-002, CORE-007 | 4 | Done |
| [DOCS-002](phase-0/DOCS-002-contributor-onboarding.md) | Contributor onboarding guides | docs | S | Wave-1 scaffolds | 4 | Done |
| [DESK-003](phase-0/DESK-003-real-engine-boundary-tests.md) | The desktop's tests and sanitizers against the real engine boundary | desktop | M | DESK-002, CORE-007 | 4 | Done |
| [WEB-003](phase-0/WEB-003-automated-accessibility-rules.md) | Automated accessibility rules (axe) in the end-to-end tests | web | S | WEB-002 | 4 | Done |
| [CORE-015](phase-0/CORE-015-fuzzing-required-check.md) | Fuzzing as a required check: every pull request and the merge queue, three new targets, a formatted and linted fuzz workspace | core | M | CORE-002, CORE-010, CORE-011, LAB-003, LAB-004 | 4 | Done |
| [CORE-013](phase-0/CORE-013-protocol-v1-session-keys-and-vectors.md) | Engine protocol v1, part 1: the session, keys, revisions, accessibility limits and the conformance vectors | core | L | CORE-007, CORE-010 | 5 | Done |
| [CORE-014](phase-0/CORE-014-protocol-v1-text-input-clipboard-and-a11y.md) | Engine protocol v1, part 2: replacing text, the caret, hit-testing, the clipboard and accessible text | core | L | CORE-013 | 6 | Done |
| [DESK-004](phase-0/DESK-004-desktop-on-protocol-v1.md) | The desktop on engine protocol v1: sessions, restarts through core, keys, revisions and accessibility limits | desktop | L | CORE-013, DESK-003 | 6 | Done |
| [WEB-004](phase-0/WEB-004-web-on-protocol-v1.md) | The web on engine protocol v1: sessions, restarts through core, keys, revisions, accessibility limits and the module's integrity | web | L | CORE-013, WEB-003 | 6 | Done |
| [DESK-005](phase-0/DESK-005-desktop-text-input-clipboard-and-a11y.md) | The desktop on protocol v1, part 2: replacing text, the caret, hit-testing, the clipboard and accessible text | desktop | L | DESK-004, CORE-014 | 7 | Done |
| [WEB-005](phase-0/WEB-005-web-text-input-clipboard-and-a11y.md) | The web on protocol v1, part 2: replacing text, the caret, hit-testing, the clipboard and accessible text | web | L | WEB-004, CORE-014 | 7 | Done |

## Phase 1 — Faithful Viewer (drafts)

Four work packages are Ready before the Phase-0 gate, because the work that could change them is Done and they need nothing from the Word reference machine. The gate may still change them.

| ID | Title | Repo | Size | Depends on | Status |
|---|---|---|---|---|---|
| [CORE-131](phase-1/CORE-131-safe-import-of-other-peoples-changes.md) | Safe import of other people's changes: one guard for every way into the CRDT adapter | core | M | CORE-004, CORE-010, CORE-015 | Ready |
| [CORE-101](phase-1/CORE-101-document-model-v1-stored-form.md) | Document model v1, part 1: every entity, the stored form and normalization | core + docs | L | CORE-004, CORE-131 | Ready |
| [CORE-132](phase-1/CORE-132-document-model-v1-changes-and-speed.md) | Document model v1, part 2: change sets, derived views, and fast updates and undo | core + docs | L | CORE-101 | Ready |
| [SRV-106](phase-1/SRV-106-postgresql-tls-and-request-limits.md) | TLS to PostgreSQL, and request limits, before the first accounts | server + docs | M | SRV-001, SRV-003 | Ready |

The others are draft briefs, grouped by stream, to be split into individual Ready briefs at the Phase-0 gate:

| File | Work packages |
|---|---|
| [phase-1/core.md](phase-1/core.md) | CORE-102 … CORE-130 |
| [phase-1/lab.md](phase-1/lab.md) | LAB-101 … LAB-109 |
| [phase-1/desktop.md](phase-1/desktop.md) | DESK-101 … DESK-104 |
| [phase-1/web.md](phase-1/web.md) | WEB-101 … WEB-103 |
| [phase-1/server.md](phase-1/server.md) | SRV-101 … SRV-105 |
| [phase-1/docs.md](phase-1/docs.md) | DOCS-101 … DOCS-103 |
| [phase-1/cross-cutting.md](phase-1/cross-cutting.md) | X-101, X-102 |

## Later phases

Epics for Phases 2–6 are listed in [plan/05-work-breakdown.md](../plan/05-work-breakdown.md#phases-26-epics) and are broken into work packages at each gate review.
