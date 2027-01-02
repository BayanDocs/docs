# ADR-0008: CRDT engine (Loro) and local-first architecture

- **Status:** Accepted — confirmed by the owner on 2026-10-08 on three conditions, after the CORE-004 validation gate (criteria partly met); amended 2026-10-08
- **Date:** 2026-10-03
- **Deciders:** Planner
- **Related:** COL-01…COL-08, ADR-0007, ADR-0016, CORE-004

## Context

Co-authoring must work without locks, offline, and through a server that cannot read the data (so the server cannot transform or merge operations, ruling out server-centric operational transformation). Conflict-free replicated data types (CRDTs) meet these needs. Writing our own rich-text CRDT would be a multi-year research effort. Candidates verified on 2026-10-03:

| Library | Facts |
|---|---|
| **Loro** (`loro` 1.16.2, MIT) | Rust core with WebAssembly bindings (about 1.1 MB gzipped); encoding stable since 1.0 (Oct 2024); Peritext-style rich text with per-key mark expansion (`before`/`after`/`both`/`none`); maps, movable lists, movable trees; undo manager; shallow snapshots for history trimming; ephemeral presence store; checkout of past versions. Small team; recent releases still fix crashes on malformed imports. |
| **Automerge 3** (Rust 0.12, MIT) | Mature; 3.0 (July 2025) cut memory use more than tenfold; rich text with marks and block markers; built-in sync protocol; **no undo in the core library**. |
| **Yjs / yrs** (MIT) | Very widely used, but formatting is stored as inline markers with known concurrent-formatting anomalies, and yrs removed list move support in 0.27. |

## Decision

1. **Use Loro** as the CRDT engine, accessed only through the `bayan-crdt` adapter crate, which exposes BayanDocs-shaped primitives (story sequences with marks, property maps, movable row and cell lists, an undo manager, snapshots, version checkout). No other crate imports Loro directly.
2. **Mapping:** stories map to rich-text sequences in which special atoms are placeholder code points that cannot occur in imported text, with their payload referenced through marks or keyed maps; paragraph and object properties map to maps; table rows and cells map to movable lists. Do **not** adopt nested-tree editor bindings (such as ProseMirror-style trees); the flat story model is the point (ADR-0007).
3. **Local-first by default.** Every document, even a single user's local file, is edited through the CRDT. The `.docx` file is the interchange and save format; CRDT state is kept in the auto-recovery journal, the local version history, and (when collaborating) the encrypted sync log.
4. **Untrusted updates:** CRDT updates from other clients are untrusted input. They are authenticated (signed through MLS, ADR-0016) before import, imported with resource limits, and the import path is fuzzed. On the web, import runs inside the engine worker.
5. **Undo** uses the CRDT's local undo manager so that undo affects only the user's own changes, as users expect in collaborative editors.
6. **History** is trimmed with shallow snapshots according to a retention policy; named versions are kept.
7. **Fallback:** if CORE-004 fails its criteria, Automerge 3 behind the same adapter is the alternative (requiring our own undo implementation).

## Consequences

- Offline editing and merge come from the architecture rather than special cases.
- The core inherits Loro's encoding format; the adapter and the 1.x stability promise contain that risk.
- WebAssembly size grows by roughly 1 MB gzipped; acceptable within PERF-06.

## Alternatives considered

- Automerge 3 (fallback), Yjs/yrs, our own CRDT, server-ordered operational transformation (incompatible with zero-knowledge servers and long offline periods). See context.

## Validation gate

CORE-004 must show, on the BDM mapping: convergence and valid normalization in 100% of 1,000 randomized three-replica runs of 10,000 operations; correct mark-expansion behavior for Word-style formatting, hyperlinks and comments (including many concurrent comment ranges); undo that reverts only local changes; and, for a synthetic 500-page document in WebAssembly, load time, memory and update sizes within the limits recorded in the work package. A comparison run on Automerge 3 is included for reference.

## Validation result (CORE-004, 2026-10-07; revised 2026-10-08 and 2026-10-09 after review)

The [CORE-004 report](https://github.com/BayanDocs/bayan-core/pull/13) (`spikes/crdt-model/REPORT.md` in bayan-core) has the evidence; measurements are on a 500-page synthetic document (1.5 million characters, 15,000 paragraphs, 200 tables, 2,000 comments).

- **Met:** convergence and valid normalization in 100% of 1,000 three-replica runs of 10,000 operations (the first run, and the re-run on the code after the review), and of 100 more on the final code; mark expansion for run properties, hyperlinks and comments, including many overlapping comments (Loro configures expansion by the part of a key before its first colon, so `cmt:<id>` keys need one configured family); undo that reverts only local changes; WebAssembly memory (142 MB after loading and reading; limit 300 MB); update sizes (about 105 bytes per edit).
- **Not met:** load time. Loro 1.16.2 decodes rich text from snapshots in quadratic time, so loading and reading the document takes 2.6 s natively and 7.0 s in WebAssembly (limits 0.3 s and 1 s). With a three-line fix to Loro, measured on a patched copy, it takes 0.51 s and 0.76 s. Applying a 1,000-operation update takes 58 ms natively and 95 ms in WebAssembly (limit 50 ms) the first time after opening, and 8 ms and 13 ms afterwards. The owner has since relaxed the native load target to 0.6 s for now (amendment 2026-10-08), which the fixed figure meets.
- **History trimming (decision 6):** in Loro 1.16.2 a document opened from a shallow snapshot is slower than one opened from a full snapshot (with the decoding fix: the first update after opening 271 ms instead of 61 ms, an undo step 408 ms instead of 203 ms, and every keystroke that crosses one of the receiver's own 207 ms instead of 0.14 ms), so the storage and sync work packages must measure the trade-off before choosing the at-rest format.
- **Untrusted updates:** fuzzing found that Loro panics on crafted updates whose checksum is valid and aborts the process on crafted change headers that request absurd allocations; deeply nested values, built on purpose by a test's generator, overflow the stack when Loro frees them (a 44 KB update overflows a 2 MiB stack in a release build); and, as review found, an update with many overlapping marks costs time and memory cubic in their number in a replica with a subscriber, as every live replica has (500 nested comment highlights in 25 KB: 13 to 38 s and 5 GiB; 1,000 exhaust the memory). All of it happens while Loro decodes or applies an update, which it also does to count the changes and operations that the adapter's limits check; only the size limit is checked before any decoding. The adapter imports with limits, contains panics (the replica is poisoned, refuses everything afterwards and is discarded) and refuses values nested too deeply among those that survive decoding; allocation failures, stack overflows and exhausted memory cannot be contained inside the process, so imports from untrusted peers need isolation with a time and memory budget.
- **Platform calls:** Loro draws a random peer identifier for every new document (in the browser build through `crypto.getRandomValues`) and its undo manager reads the wall clock, which ADR-0012 does not allow the core to do. Neither changes content; the owner accepted both as a temporary exception until Loro lets the host supply them ([ADR-0012](0012-engine-boundary.md), amendment 2026-10-08).
- **Dependencies:** `deny.toml` accepts six RustSec advisories for crates that Loro depends on: four unmaintained crates, and two memory-safety defects (in im's `OrdSet` and in sized-chunks' `Chunk`) in code that Loro does not reach (report §10). The owner accepted them (amendment 2026-10-08).
- **Automerge 3** (the fallback of decision 7), on the same text, marks and block markers: loading and reading 1.5 s natively and 2.6 s in WebAssembly, 330 to 400 MB of memory, 0.8 s natively and 1.2 s in WebAssembly to apply a 1,000-change update, and about 0.4 s natively for every update however small. Its snapshots are five times smaller (0.93 MB against Loro's 5.0 MB) and its update for a whole session 14% smaller (15,024 against 17,559 bytes). It is not a better choice.
- **Recommendation of the report, which the owner accepted (amendment 2026-10-08):** confirm Loro on three conditions: the quadratic decoding is fixed upstream before the model work packages measure loading again; the engine's hosts isolate the import of untrusted updates and restart an engine that aborts; CORE-101 addresses the cost of per-paragraph maps, the latency of applying updates and the latency of undo (about 0.2 s per step in a 500-page document). The report also drafts upstream issues for every Loro finding; the crash reports should go to Loro's maintainers privately and soon, because the committed fuzzer regenerates the reproductions.

## Amendment 2026-10-08: Loro confirmed on three conditions

Decided by the owner on 2026-10-08 during CORE-004 ([BayanDocs/bayan-core pull request 13](https://github.com/BayanDocs/bayan-core/pull/13)), answering questions 1, 2, 4 and 5 of its report.

**Context.** The validation gate was partly met (see "Validation result" above). Convergence, mark expansion, undo, memory and update sizes met it. Loading did not, because Loro 1.16.2 decodes rich text from snapshots in quadratic time; with a three-line fix it takes 0.51 s natively and 0.76 s in WebAssembly, against limits of 0.3 s and 1 s. Crafted updates can crash, abort or stall a replica, and six RustSec advisories concern crates inside Loro. Automerge 3, the fallback, was worse on almost every measure.

**Decision.**

1. **Loro stays the CRDT engine, on three conditions:** the quadratic rich-text decoding (report F1) is fixed upstream before the model work packages measure loading again; the engine's hosts isolate the import of untrusted updates and restart an engine that aborts; and CORE-101 addresses the cost of per-paragraph maps, the latency of applying updates and the latency of undo.
2. **The native load target is relaxed for now:** loading and reading the synthetic 500-page document natively may take up to 600 ms (it was 300 ms), to be revisited later; the WebAssembly target stays at 1 s. With the F1 fix, the measured 514 ms meets it. This target is not PERF-02 of [the requirements](../plan/02-requirements.md) (the first page of a typical document visible within 300 ms on desktop), which is unchanged and which lazy reading in CORE-101 still serves.
3. **The six advisory exceptions are accepted.** The crates are dependencies inside Loro, so BayanDocs cannot replace them itself: Loro is asked to move to the maintained replacements, imbl and imbl-sized-chunks, the dependency session adopts the Loro release that does, and every monthly session re-checks the exceptions and removes each one as soon as Loro no longer needs it ([the runbook](../developer/dependency-update-runbook.md)).
4. **Loro's maintainers are told about the findings**, the crash findings privately with minimal reproductions. The owner sends the reports and requests ([BayanDocs/bayan-core issue 14](https://github.com/BayanDocs/bayan-core/issues/14)); agents file nothing with Loro.

**Consequences.** The model work packages re-measure loading only on a Loro release with the F1 fix; the engine and sync work packages isolate untrusted imports with a time and memory budget; and CORE-101 carries the three performance items. Loro's two calls to the platform's randomness and clock are a temporary exception in [ADR-0012](0012-engine-boundary.md) (amendment 2026-10-08).

## Revisit when

The validation gate fails; Loro's maintenance falters (no release for 12 months, or the encoding stability promise is broken); or Automerge gains capabilities that change the comparison.

## Note 2026-11-11: the import path is fuzzed by hand only while `crdt_import` is parked

A note on the validation result above; it changes no decision. Decision 4 says that the import path of untrusted CRDT updates is fuzzed. CORE-010 ([BayanDocs/bayan-core pull request 47](https://github.com/BayanDocs/bayan-core/pull/47)) added the fuzz target `crdt_import`, which imports crafted updates and snapshots through bayan-crdt, and parked it because of a problem reported privately in another project's code: CI builds the target and runs the tests of its harness, but the automatic fuzzing runs, on pull requests and at night, leave it out. The monthly dependency session runs it by hand on each new version of Loro and un-parks it once it passes ([the runbook](../developer/dependency-update-runbook.md#bayan-core)). Until then, this part of decision 4 holds by hand only: the import path is fuzzed when a session runs the target by hand, not by CI. This note goes when the parking ends.

## Note 2026-11-24: nine advisory exceptions for heapless inside Loro

A note on decision 3 of the amendment of 2026-10-08, which accepted six advisory exceptions for crates inside Loro; it changes no decision of this ADR. On 2026-11-18 RustSec published nine advisories that heapless, a crate of fixed-capacity collections, is unsound (safe code could cause undefined behaviour through it), RUSTSEC-2026-0574 to RUSTSEC-2026-0582, each fixed only in heapless 0.9.4; from 2026-11-19 on they failed bayan-core's gate. Loro brings three copies of heapless. The security-alert session SEC-HEAPLESS ([BayanDocs/bayan-core pull request 58](https://github.com/BayanDocs/bayan-core/pull/58)) moved the newest, heapless 0.9.3 under generic-btree, to 0.9.4. The two older copies have no fixed release: heapless 0.7.17 comes only through postcard 1.1.3, postcard's newest release, whose default features serde_columnar 0.3.14 keeps, and heapless 0.8.0 only through loro-delta 1.13.0; Loro 1.18.0 still brings both.

- **The exceptions.** bayan-core's `deny.toml` and `fuzz/deny.toml` ignore the nine advisories with identical entries, each with a reason that gives its facts. Nothing in the build calls a function that the advisories name: a compiler-backed probe found that nothing in bayan-core's crates, their tests or Loro's non-generic public functions instantiates one, on native x86-64. No shipped artifact contains Loro yet, so the reasons start to matter for users once bayan-crdt is linked into the engine.
- **Two bans** in `[bans]` of both files keep the exceptions no broader than their reasons: heapless 0.7.17 is allowed only through postcard, and heapless 0.8.0 only through loro-delta, each named by its exact version, so that a crate that newly brings either copy fails the gate.
- **Accepted by the owner** on 2026-11-24, as a new exception to ADR-0017's audit rule requires.
- **Removal.** The nine exceptions and the two bans go together, as soon as no crate in bayan-core depends on heapless before 0.9.4. Every monthly dependency session re-checks them, as [the runbook](../developer/dependency-update-runbook.md#bayan-server) describes: each reason must still hold, the probe is repeated on each new Loro, and the advisories are read again, because three of them (RUSTSEC-2026-0578, RUSTSEC-2026-0579 and RUSTSEC-2026-0582) still carried TODO markers in RustSec's metadata when the owner accepted them. The likely way to remove them is two requests to Loro's maintainers, which only the owner may send (decision 4 of the amendment of 2026-10-08): to move loro-delta to heapless 0.9.4 or later, and to let serde_columnar depend on postcard without its default features, which removes heapless 0.7.17 from the build, and with it atomic-polyfill and the older exception RUSTSEC-2023-0089.

## Note 2026-12-24: five of the six advisory exceptions of 2026-10-08 are gone

A note on decision 3 of the amendment of 2026-10-08, which accepted six advisory exceptions for crates inside Loro, and on the note of 2026-11-24; it changes no decision of this ADR, and the text above stays as it was written. Loro 1.18.0 (published 2026-11-16) replaced the unmaintained im with its maintained fork imbl, and with it sized-chunks with imbl-sized-chunks, as decision 3 asked of Loro. The dependency session of December 2026 (DEP-2026-12, [BayanDocs/bayan-core pull request 65](https://github.com/BayanDocs/bayan-core/pull/65), merged on 2026-12-24 as `1c59fe98`) moved bayan-core from Loro 1.17.1 to 1.19.1, so im 15.1.0, sized-chunks 0.6.5 and bitmaps 2.1.0 left the build, and the session removed their five exceptions from bayan-core's `deny.toml` and `fuzz/deny.toml`, as decision 3 says to do as soon as Loro no longer needs one:

- RUSTSEC-2026-0248: im is unmaintained;
- RUSTSEC-2023-0126: im is unsound when inserting into an `OrdSet`;
- RUSTSEC-2026-0251: sized-chunks is unmaintained;
- RUSTSEC-2026-0255: sized-chunks' `Chunk`, `RingBuffer` and `InlineArray` free an element twice when its drop panics;
- RUSTSEC-2026-0247: bitmaps is unmaintained.

One of the six remains: RUSTSEC-2023-0089, for atomic-polyfill (unmaintained since 2023 and without a fixed version), which heapless 0.7.17 brings through postcard; it is compiled only for a few microcontroller targets, never for a platform that BayanDocs builds, and it goes together with heapless 0.7, as the note of 2026-11-24 says. The nine heapless exceptions of that note and their two bans stay, re-checked on Loro 1.19.1: heapless 0.7.17 still comes only through postcard (now 1.2.0, its newest release) and heapless 0.8.0 only through loro-delta (now 1.19.0), and the compiler-backed probe, repeated on Loro 1.19.1 and postcard 1.2.0, again found nothing that instantiates a function the advisories name. Loro 1.20 and 1.21 wait for January, because they change undo in a way that a bayan-model test catches; loro-delta 1.21.0 moves to heapless 0.9, which would remove heapless 0.8.0 but not 0.7.17, so even 1.21 would remove none of the nine. In both files the ten remaining exceptions and the two bans are identical, and the fuzz target `crdt_import` stays parked, so the note of 2026-11-11 stays too.

## Note 2027-01-02: an update comes in only with its sender's session

**Status: Proposed**, together with [ADR-0016's amendment of the same day](0016-e2ee-and-identity.md#amendment-2027-01-02-a-device-sends-only-its-own-changes), which holds the decision and its reasons. "Authenticated" in decision 4 then also covers whose changes an update holds: `bayan-crdt` imports an update only together with the identifier of the one session that may come in, and refuses an update with changes of any other. Decision 6 gets one more rule: while a document is shared, a copy that has history trims it at most up to the trim point that the amendment describes.
