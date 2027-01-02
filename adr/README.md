# Architecture Decision Records

An Architecture Decision Record (ADR) captures one significant decision: the context, what was decided, the consequences, the alternatives rejected, and what would make us revisit it. Accepted ADRs are binding on all work. The process is defined in [ADR-0001](0001-record-architecture-decisions.md); new ADRs start from [0000-template.md](0000-template.md).

Facts about third-party projects (versions, licenses, feature support) were verified on 2026-10-03 against primary sources (package registries, project documentation, standards bodies). Work packages re-verify them when they pin versions.

## Status legend

| Status | Meaning |
|---|---|
| Accepted | Binding. |
| Accepted — validation gate | Binding, but a named spike or work package must confirm specific criteria; if they fail, the ADR is amended at the next gate review. |
| Proposed | Not yet binding. Awaiting owner confirmation or evidence. |
| Superseded by ADR-NNNN | Kept for history. |

## Index

| ADR | Title | Status |
|---|---|---|
| [0001](0001-record-architecture-decisions.md) | Record architecture decisions | Accepted |
| [0002](0002-repository-topology-and-contracts.md) | Repository topology, versioning and cross-repository contracts | Accepted |
| [0003](0003-licensing-and-contribution-model.md) | Licensing and contribution model | Accepted (owner, 2026-10-04); in force since 2026-10-04; amended 2026-10-06 (MIT-0 for the shared contribution tooling), 2026-10-27 (the orchestrator signs off for the owner) and 2026-11-24 (MIT-0 for the shared supply-chain checker) |
| [0004](0004-fidelity-contract-and-determinism.md) | Fidelity contract and layout determinism | Accepted |
| [0005](0005-layout-units-and-deterministic-math.md) | Integer layout units (BLU) and deterministic math | Accepted; erratum 2026-11-04 (the range of an `i64` of BLU) |
| [0006](0006-rust-core-and-memory-safety.md) | Rust core and memory-safety policy for untrusted input | Accepted; amended 2026-10-04 (AWS-LC for the server's TLS) |
| [0007](0007-document-model.md) | Document model: a Word-shaped stream of stories and atoms | Accepted — validated by CORE-004 (2026-10-09), except preserved atoms (not modelled; CORE-101); performance on the conditions of ADR-0008 |
| [0008](0008-crdt-engine-and-local-first.md) | CRDT engine (Loro) and local-first architecture | Accepted — confirmed after the CORE-004 validation gate; amended 2026-10-08 (Loro on three conditions; the native load target; the advisory exceptions for Loro's dependencies); note 2026-11-11 (the import path fuzzed by hand only while `crdt_import` is parked); note 2026-11-24 (nine advisory exceptions for heapless inside Loro, accepted by the owner); note 2026-12-24 (five of the six exceptions of 2026-10-08 gone with Loro 1.19.1, which uses imbl); note of 2027-01-02 proposed (an update comes in only with its sender's session, with ADR-0016's amendment of that day) |
| [0009](0009-text-stack.md) | Text stack: shaping, Unicode, line breaking and the Word measurement model | Accepted — validated by CORE-003 (2026-10-12) |
| [0010](0010-font-strategy.md) | Font strategy and the bundled font library | Accepted |
| [0011](0011-rendering-pipeline.md) | Rendering pipeline: display lists, reference rasterizer, PDF | Accepted — validated by CORE-003 (2026-10-12); vello_cpu not adopted for interactive rendering |
| [0012](0012-engine-boundary.md) | Engine boundary: JSON message protocol, C ABI and WebAssembly | Accepted; amended 2026-10-08 (a temporary exception for Loro's randomness and clock) |
| [0013](0013-desktop-shell.md) | Desktop shell: Qt 6 Quick with thin C++ | Accepted — validation gate (DESK-002) open: built and tested automatically 2026-10-12; manual tests on Windows, macOS and Linux deferred (owner, 2026-10-14); its screen-reader and input-method tests run after DESK-004 and WEB-004 and before the accessibility work packages start (CORE-128, DESK-103 and WEB-102; owner, 2026-11-24) |
| [0014](0014-web-shell.md) | Web shell: React and TypeScript, engine in a Web Worker | Accepted — validation gate (WEB-002, met in part 2026-10-12; manual passes outstanding, the screen-reader and input-method ones after DESK-004 and WEB-004 and before the accessibility work packages CORE-128, DESK-103 and WEB-102 start, owner 2026-11-24); amended 2026-10-12 (WEB-002 results; one Trusted Types policy; integrity of the engine's files) |
| [0015](0015-server-architecture.md) | Server: single Rust binary, zero-knowledge relay | Accepted |
| [0016](0016-e2ee-and-identity.md) | End-to-end encryption and identity with MLS | Accepted — validation gate (SRV-002, met 2026-10-07; external review before GA); amended 2026-10-04 (post-quantum encryption from the first release), 2026-10-07 (SRV-002 results and design details) and 2026-10-17 (details in ADR-0029 and ADR-0030); amendment of 2027-01-02 proposed (a device sends only its own changes) |
| [0017](0017-supply-chain-and-dependency-policy.md) | Supply-chain and dependency policy | Accepted; amended 2026-10-04 (agent environment; installing Qt for bayan-desktop; what the license allowlist covers; pnpm without Corepack; root certificate data for the server's TLS), 2026-10-08 (the libFuzzer license for fuzzing), 2026-10-10 (CodeQL for code scanning in CI), 2026-10-12 (the bayan-core commit that a shell builds from), 2026-11-05 (Ubuntu packages in CI, X-005; confirmed by the owner on 2026-11-12), 2026-11-15 (Python tools from wheels only, DEP-SHARED-2026-11; accepted by the orchestrator in the owner's place) and 2026-11-24 (licenses of Ubuntu packages in CI, X-005; decided by the owner); note 2026-11-24 (a container image's age is measured at the commit that pins it, review L18; decided by the owner) |
| [0018](0018-file-formats-and-priorities.md) | File formats and conversion priorities | Accepted |
| [0019](0019-shared-ui-manifest.md) | Shared UI manifest; Classic and Focus modes | Accepted |
| [0020](0020-accessibility-release-gate.md) | Accessibility is a release gate | Accepted |
| [0021](0021-internationalization.md) | Internationalization and localization | Accepted |
| [0022](0022-proofing-tools.md) | Proofing tools: spelling, grammar, hyphenation | Accepted |
| [0023](0023-automation-macros-active-content.md) | Automation, macros and active-content security | Accepted |
| [0024](0024-local-ai.md) | Local AI | Accepted |
| [0025](0025-quality-gates.md) | Quality gates: determinism, fidelity, fuzzing, performance | Accepted |
| [0026](0026-release-engineering.md) | Release engineering, signing and updates | Accepted |
| [0027](0027-documentation-tooling.md) | Documentation tooling | Accepted |
| [0028](0028-server-tls.md) | Server TLS: rustls with aws-lc-rs, HTTPS through a reverse proxy | Accepted (owner, 2026-10-04) |
| [0029](0029-identity-devices-and-recovery.md) | Identity keys, device approval and account recovery | Accepted (owner, 2026-10-17) — validation gate (Phase-3 identity and recovery work package) |
| [0030](0030-commit-acceptance-and-group-repair.md) | Commit acceptance, departures and group repair | Accepted (owner, 2026-10-17), with its three departures — validation gate (SRV-103 and Phase 3); amended 2026-10-26 (revoked devices when the server's device list is stale); note of 2027-01-02 proposed (who sends updates again after a restore or a move, with ADR-0016's amendment of that day) |
| [0031](0031-agent-operated-reference-machine.md) | An agent-operated Word reference machine that opens only vetted documents | Accepted (owner, 2026-11-24), with Word's PDFs kept on the reference machine |
