# CORE-131: Safe import of other people's changes — one guard for every way into the CRDT adapter

| Field | Value |
|---|---|
| Phase | 1 — Faithful Viewer |
| Stream | SECURITY / MODEL |
| Repository | bayan-core |
| Attach to session | bayan-core, docs |
| Size | M |
| Depends on | CORE-004, CORE-010, CORE-015 |
| Unblocks | CORE-101, and through it the first work package that imports other people's changes (E3-SYNC in [plan/05](../../plan/05-work-breakdown.md)) |
| Status | Kept in the [work package index](../README.md) |
| Requirements | COL-01, SEC-01, SEC-07, SEC-13, REL-05 |
| Decisions | ADR-0006, ADR-0008, ADR-0017, ADR-0025 |
| Specs | [threat-model.md §6.6](../../specs/threat-model.md#66-f6-synchronizing-while-online), [§6.8](../../specs/threat-model.md#68-f8-snapshots-and-new-members) and [§11](../../specs/threat-model.md#11-principal-threats) (T7, T8), [document-model.md §16](../../specs/document-model.md#16-crdt-mapping-validated-by-core-004) |

## Context

`bayan-crdt` is the only crate that talks to Loro, the CRDT library ([ADR-0008](../../adr/0008-crdt-engine-and-local-first.md), decision 1), so it is also the place where other people's bytes first meet that library. Everything another member sends is untrusted input: updates, snapshots, and the versions with which two replicas find out what the other one lacks. (Loro counts the operations of every editing session separately. A *version vector* says how many operations of each session a replica has, and a *version* names the latest ones.)

Six functions of the adapter take such input, and the crate's documentation lists them. Only `Doc::import`, which `Doc::load` uses too, has a guard today: it checks the input against limits, contains a panic of the library where panics unwind, and looks at how deeply the imported values are nested. `Version::decode`, `VersionVector::decode`, `Doc::export_shallow_snapshot`, `Doc::export_updates` and `Doc::checkout` have none of this yet, and the checks of `import` have gaps of their own. Two architecture reviews ask to close both: [M2 of 2026-10-27](../../plan/reviews/2026-10-27.md#m2-the-crdt-adapter-does-not-guard-every-path-that-untrusted-bytes-take) and [M14 of 2026-11-20](../../plan/reviews/2026-11-20.md#m14-the-crdt-import-path-will-meet-other-peoples-bytes-without-automatic-fuzzing-or-full-guards). [L1 of 2026-10-27](../../plan/reviews/2026-10-27.md#l1-loro-is-imported-outside-bayan-crdt-in-tests) belongs to the same work: `bayan-model`'s tests use Loro directly to play a replica that stores what the adapter refuses, and the document model's fuzz target (CORE-101) will need the same ability.

Nothing is exposed today, because nothing that ships links `bayan-crdt`. This work package comes before the document model because the model builds on the adapter's interface, and because guards are easier to review on their own than inside a large change.

## Objective

Every function of `bayan-crdt` that takes bytes or versions from outside checks them itself before Loro sees them, contains a panic in the same way, and is fuzzed; and no other crate, tests included, uses Loro.

## Scope

### In scope

- **One guard for every way in.** One private function of the adapter surrounds every call that hands the library something from outside: it refuses a poisoned document, contains a panic where panics unwind, and poisons the document after one. It covers `import` and `load`, `export_shallow_snapshot`, `export_updates` and `checkout`, and also `checkout_latest`, which applies what was imported while the document showed an older version. The inspection of values runs inside it too. `Version::decode` and `VersionVector::decode` have no document to poison, so they turn a contained panic into an error.
- **Versions checked by the adapter itself.** Both `decode` functions have a limit for the size of their input, checked before the library reads it. A version vector takes at most 15 bytes per editing session, so 1 MiB is enough for about 69,900 sessions. The same limit is enough for a version, which names only the latest operations. The crate documentation states both with these reasons. Counters that no replica can have written, such as negative ones, are refused. `checkout` and `export_shallow_snapshot` refuse a version that names changes this replica does not have, with an error of its own that a caller can tell from a failure of the library. A version vector may be ahead of this replica, because the other replica can have changes that this one lacks, so `export_updates` accepts that.
- **Nothing from before the start of a shortened history.** A replica that was opened from a snapshot without edit history, the normal case for a newcomer (threat model, F8), does not have the changes from before that snapshot. When a version or a version vector reaches back behind that start, `checkout`, `export_shallow_snapshot` and `export_updates` refuse it, all three with the same further error. It differs from the one for a version that this replica does not have, so that the caller knows to send a snapshot instead.
- **A preset for another member's snapshot**, beside `ImportLimits::UPDATE` and `ImportLimits::LOCAL_SNAPSHOT`, with the inspection of values switched on. The inspection covers every value that the snapshot carries, in its history or only in its current state, because the snapshot that a newcomer receives holds the current state without edit history unless the sharer chooses otherwise (threat model, F8). The preset's limits are chosen from measurements, within the 256 MiB that the threat model allows a snapshot ([§10.2](../../specs/threat-model.md#102-endpoints)).
- **A value check that fails closed.** The check names every kind of operation that Loro's JSON form has. It refuses a kind that the adapter never writes, like an unknown one: nothing legitimate gets lost, and less of the library is open to other people's bytes. A work package that needs another kind adds it to the check with a test. The check has no catch-all arm, so a kind that a later version of Loro adds stops the build instead of passing unseen.
- **Inconsistent spans refused.** A header in which a session's operations end before they begin is malformed, and no longer counts as zero operations.
- **Loro only behind the adapter (L1).** `bayan-crdt` gets a helper for tests and fuzz targets that plays a foreign replica: it writes what the adapter itself refuses to write (a float in a mark or a property, a reference to a container, a value nested too deep, an operation of a kind that is unknown or that the adapter never writes, spans that contradict each other, history that no state can take) and returns it as an update. Code that ships never uses it: its documentation says so, and a check in the gate makes sure of it. `bayan-model`'s tests use the helper, its development dependency on Loro goes, and the gate's layer check (`xtask/src/layers.rs`) then judges development dependencies on Loro like all others.
- **A fuzz target of its own for the ways that take versions** (working name `crdt_versions`). On documents that the harness makes by editing, and on a replica that it opens from a snapshot without edit history, it decodes the input as a version and as a version vector, and hands what it gets to `checkout`, `checkout_latest`, `export_shallow_snapshot` and `export_updates`. M14 suggests extending `crdt_import` instead; but that target is parked ([fuzz/README.md](https://github.com/BayanDocs/bayan-core/blob/main/fuzz/README.md)), so whatever is added to it runs by hand only, while a new target runs automatically from its first day, every night and on each pull request that changes what it tests. It also needs other settings, because its inputs are short and are not blobs.
- **Seed inputs for the import path.** The harness of `crdt_import` learns the new preset, and gets seed inputs for every check of the import path that this work package adds or changes, so that the harness's tests, which CI runs although the target is parked, reach each of them (M14, item 3).
- The documentation: the section on untrusted input in `bayan-crdt`'s crate documentation, `fuzz/README.md`, and bayan-core's `AGENTS.md` (the paragraph on layering, the check on the helper, and the row on fuzz targets).

### Out of scope

- Tying editing sessions to the member who sends them, the second part of M2. That needs a change to an ADR (ADR-0008 or ADR-0016), which must be accepted first, and it has to be settled before SRV-104 fixes the sync protocol.
- Isolating imports with a budget of time and memory, and restarting an engine that aborts (ADR-0008, amendment of 2026-10-08, second condition). Both belong to the engine's hosts and to the first work package that imports other people's changes (E3-SYNC).
- Changes that arrive before the ones they depend on. They are inspected when a later import applies them, as the crate documentation explains; delivering changes in order is a matter for the sync protocol.
- Another version of Loro, which is up to the monthly dependency session.
- Un-parking `crdt_import`; `fuzz/README.md` ("Parked targets") says when that happens.
- A fuzz target for the document model (CORE-101), and linking `bayan-crdt` into the engine (CORE-125).

## Deliverables

- The guard, the checks, the preset and the test helper in `bayan-crdt`, with their tests.
- The new fuzz target with its harness and its entries in `fuzz/ci.py`, and the new seed inputs of `crdt_import`'s harness.
- `bayan-model`'s tests without Loro; the stricter layer check and the check on the helper, each with its broken example.
- The documentation named above.

## Acceptance criteria

- [ ] AC-1 Every way in that the Context names, `load` and `checkout_latest` included, goes through the guard. For each of them a test calls the function itself, while a switch that exists only in test builds (`#[cfg(test)]`) makes the guard panic in place of the library's call, and shows the error that the caller gets; for the functions of a document it also shows that the document is poisoned and refuses everything afterwards.
- [ ] AC-2 `Version::decode` and `VersionVector::decode` refuse an input above their limit and accept one exactly at it, refuse negative counters, and return an error for bytes that are no version; a test covers each case for each function.
- [ ] AC-3 `checkout` and `export_shallow_snapshot` refuse a version that this replica does not have with the new error for it, and the document works as before afterwards; `export_updates` accepts a version vector that is ahead of this replica and exports exactly what the other replica lacks. Tests use a second replica that really has the changes. On a replica that was opened from a snapshot without edit history, tests show that all three functions refuse what reaches back behind its start, with the further error, and that the document works as before afterwards.
- [ ] AC-4 With the preset for another member's snapshot, a snapshot with its whole history and one without edit history are both accepted, and both are refused when one value is nested one level too deep. Tests show this for every place where the adapter can store a value, for example a property and the value of a mark, also when the value stands only in the current state. The pull request gives a table for the 500-page document of the CORE-004 spike, in both forms, natively and in WebAssembly: time and peak memory of the import with and without the inspection; and it derives the preset's limits from that table.
- [ ] AC-5 The value check has no catch-all arm. Each kind of operation has a test: a kind that the adapter writes is accepted, but refused when it carries a value that is nested too deep, and a kind that it never writes is refused, like an unknown one.
- [ ] AC-6 A header whose spans contradict each other is refused as malformed, with a test.
- [ ] AC-7 `bayan-crdt` is the only member whose manifest names Loro. The preflight refuses a development dependency on it, which a broken example in the tests of `layers.rs` shows, and every case that `bayan-model`'s `foreign.rs` tests today is still tested, through the helper. The gate fails when code that ships uses the helper, which a broken example in the check's tests shows.
- [ ] AC-8 The new fuzz target, on ordinary documents and on a replica opened from a snapshot without edit history, checks that BayanDocs' own code never panics, that a document is poisoned exactly when the library panicked, that otherwise `checkout_latest` shows the same content as before, and that what the document exports can be imported into a fresh replica. It is not parked, and it runs on the pull request and every night within the limits that `fuzz/README.md` sets for both.
- [ ] AC-9 The new target ran for at least 30 minutes in the session without a failure, or each failure in BayanDocs code is fixed with a regression test in the crate's own tests. A failure in another project's code is reported to the orchestrator privately (never in the pull request or a public issue), and the pull request says only that a report was made.
- [ ] AC-10 For every check of the import path that is added or changed, a test of `crdt_import`'s harness shows a seed input that reaches it and is refused there.
- [ ] AC-11 `cargo xtask verify` passes, neither `Cargo.lock` gains a package, and the three documents describe the adapter and its targets as they are afterwards.

## Verification

`cargo xtask verify`; the tests of the fuzz targets' harness and of `fuzz/ci.py`, as bayan-core's `AGENTS.md` describes them; the new target for 30 minutes, once the targets are built and the seeds written as `fuzz/README.md` shows, with `python3 -I fuzz/ci.py run crdt_versions --seconds 1800 --seeds fuzz/seeds`; the measurements with the spike's `crdt-model` (`generate --mode full` writes the document) or a small program beside it.

## Notes and pitfalls

- In WebAssembly a panic ends the engine, so there the guard contains nothing and only the checks before the library help. That is why they come first, and why they are the adapter's own.
- The guard does not replace the panic hook that the crate documentation asks every host for: Rust's hook runs before the panic is contained, and its message can quote document text.
- While `crdt_import` is parked, the harness's tests are what guards a change to the import path automatically. No criterion here asks for a run of `crdt_import`.
- Refusing kinds of operation that are unknown or that the adapter never writes means that an older replica refuses what a newer one may add. Say so in the crate documentation, because the sync protocol has to deal with it.
- Starting point for AC-4, measured on 2 January 2027 on bayan-core 68768a4 (release build, native, four virtual processors at 2.3 GHz): the 500-page document has 9.2 MB with its whole history and 5.4 MB without. Importing the first takes about 25 ms and 30 MiB of memory at the peak; when the imported changes are inspected, about 140 ms and 97 MiB.
- The time budget of the fuzzing job has room for exactly one more target without a longer job, as `fuzz/README.md` explains under "The time budget". This target takes it; the one after it (CORE-101) needs a further round.
- The fuzz targets reach Loro only through `bayan-crdt`, so the helper must be usable from the fuzz workspace, which is a workspace of its own. Cargo features are not an approved condition in bayan-core, so the helper is an ordinary, documented module.

## Escalate if

- A check cannot be made in the adapter without changing Loro or copying its code.
- The inspection of a snapshot brings loading above the limits of ADR-0008's amendment of 2026-10-08 (600 ms natively and 1 s in WebAssembly for loading and reading the 500-page document).
- The new target keeps failing because of another project's code. Report it privately, as AC-9 says; the orchestrator decides what happens to the target.
- A new dependency or a change to an ADR seems necessary.
