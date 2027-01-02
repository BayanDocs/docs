# CORE-101: Document model v1, part 1 — every entity, the stored form and normalization

| Field | Value |
|---|---|
| Phase | 1 — Faithful Viewer |
| Stream | MODEL |
| Repository | bayan-core, and a docs pull request that promotes the specification to v1 |
| Attach to session | bayan-core, docs |
| Size | L |
| Depends on | CORE-004, CORE-131 |
| Unblocks | CORE-132, and the DOCX import (CORE-102, CORE-103, CORE-104, and CORE-105 to CORE-107 after them) |
| Status | Kept in the [work package index](../README.md) |
| Requirements | FID-03, COL-01, ARC-02, ARC-08, SEC-07, REL-05 |
| Decisions | ADR-0005, ADR-0006, ADR-0007, ADR-0008, ADR-0012, ADR-0025 |
| Specs | [document-model.md](../../specs/document-model.md) |

## Context

The spike [CORE-004](../phase-0/CORE-004-spike-crdt-document-model.md) showed that the document model of [ADR-0007](../../adr/0007-document-model.md) works on Loro, with a prototype that has ten of the specification's kinds of atom and only the entities the spike needed. This work package turns it into the production model. It is the first of two parts, as engine protocol v1 was built in two: [CORE-132](CORE-132-document-model-v1-changes-and-speed.md) adds change sets, derived views and fast updates and undo. The DOCX import needs only this part, and it writes straight into the stored form, so the stored form is settled here, with measurements, and does not change in CORE-132.

[ADR-0008](../../adr/0008-crdt-engine-and-local-first.md#amendment-2026-10-08-loro-confirmed-on-three-conditions) confirmed Loro on three conditions. The first is met: Loro 1.19.1, which bayan-core pins, decodes rich text from snapshots in linear time, so loading can be measured again on the unmodified library, and the figures below were. The second, isolating untrusted imports, belongs to the engine's hosts and to the first work package that imports other people's changes. The third names three costs: one map per paragraph, the latency of applying updates, and the latency of undo. The ADR gives all three to CORE-101, because it was written before the package was split. This part settles the first and shows that the stored form leaves room for the other two; CORE-132 delivers those.

The architecture reviews add two findings. [M1 of 2026-10-27](../../plan/reviews/2026-10-27.md#m1-conditions-from-adr-amendments-and-the-core-004-report-are-missing-from-the-phase-1-drafts) asks that the open points of ADR-0007, ADR-0008 and the CORE-004 report reach this brief, and [M14 of 2026-11-20](../../plan/reviews/2026-11-20.md#m14-the-crdt-import-path-will-meet-other-peoples-bytes-without-automatic-fuzzing-or-full-guards) asks for a fuzz target for the model.

## Objective

`bayan-model` can store, read, merge and normalize every entity of the document model specification, in a stored form chosen by measurement, through a documented interface on which the DOCX import can build.

## Scope

### In scope

- **The stored form, first and in a pull request of its own.** [§16](../../specs/document-model.md#16-crdt-mapping-validated-by-core-004) leaves open whether entity properties stay in one map per entity, read only when they are needed, or move into a few flat maps with keys such as `<id>/<property>`. Measure at least today's form and the flat one, each with properties read all at once and read on demand, and take the one that loads fastest while it leaves room for CORE-132's targets. Two people who change different properties of one paragraph must both keep their change in any form.
- **Every entity, atom and mark of §3 to §11:** all kinds of story, all atoms (Math, Ruby, Symbol, PositionalTab, notes, breaks, block ranges and the others that the prototype lacks), the marks of every family, paragraph and section properties, tables with row-level and cell-level properties and content-control wrappers, objects with their text boxes, notes, comments, fields, ranges and the global parts. The model keeps a property as a named value, as §5 and §6 write it, and does not interpret it: that is the task of `bayan-styles` and of the import packages.
- **Preserved content (§13, ADR-0007's open point).** PreservedInline atoms, preserved children of every entity and preserved package parts hold their XML fragment unchanged, under the same rules for binding, N5, N7 and I5 as object anchors, and take part in the randomized tests.
- **Source spans (§13).** The stored form says where the importer records the original bytes' range and hash, and how the exporter tells later whether anyone has changed an element, by a stored mark or by comparison. This must hold after edits of several people have been merged.
- **Normalization and invariants for all entities (§14),** with new rules where the new atoms need them. Every kind of nesting has a limit, as N9 gives one to tables: text boxes, ruby, equations, notes and content controls can nest too, and a hostile document must not exhaust the stack or the time. Rule N5 stays: creating an entity is not an undo step, and undoing it removes only the reference to it.
- **Operations the importers and the edit layer need:** creating, changing and removing each entity as one transaction that either happens or leaves nothing behind, and building a whole new document in one go, without undo steps. Word's editing commands themselves belong to `bayan-edit`.
- **Identifiers (§12)** of 128 random bits from a source that the caller provides, because the engine takes randomness from its host ([ADR-0012](../../adr/0012-engine-boundary.md), decision 5). An identifier that already has an entry is skipped, and only the lowercase spelling is accepted. The seeded generator remains for tests.
- **The open points of the CORE-004 report** ([§11](https://github.com/BayanDocs/bayan-core/blob/main/spikes/crdt-model/REPORT.md#11-follow-ups), "CORE-101"), except those on speed, which are CORE-132's: each is done, or decided against with a reason in the pull request.
- **Test support in a crate of its own.** `simulation` and its random numbers, which are not made for security, leave `bayan-model`'s public interface. `spikes/crdt-model`, which uses them too, follows.
- **A fuzz target for the model** (working name `model_normalize`; M14, item 2). Its input describes what a foreign replica writes. CORE-131's helper turns that into a well-formed update, so the target tests the model and not the decoder: it imports the update into a document made by editing, normalizes, and checks the invariants.
- **The documentation:** the complete interface of `bayan-crdt` and `bayan-model`, which stop calling themselves prototypes, and the specification as v1.

### Out of scope

- Change sets, derived views, normalization of only what changed, and the speed of updates and undo (CORE-132).
- Reading and writing OOXML (CORE-102 to CORE-107), the meaning of properties (`bayan-styles`), and editing commands (Phase 2).
- Linking the model into the engine (CORE-125), and the format in which documents are stored at rest (the storage and sync work packages).
- Anything that needs the Word reference machine: defaults that wait for a Word Behavior Note, such as N8's, stay marked as provisional.
- Another version of Loro, and new performance targets.

## Deliverables

- A pull request with the measurements and the stored form; then the model, its tests and its interface, in as many pull requests as make it reviewable.
- The test-support crate, in its layer and in the crate map of [plan/03](../../plan/03-architecture.md#4-inside-bayan-core).
- The fuzz target with its harness and its entries in `fuzz/ci.py`.
- A docs pull request with the specification as v1; §15's change sets and §17 stay marked as open until CORE-132. It also corrects the sentence in §5 that expects a Word Behavior Note from CORE-101, because that note needs the Word reference machine.

## Acceptance criteria

- [ ] AC-1 The first pull request compares the candidates on the 500-page document of `crdt-model generate --mode full`, from a full and from a shallow snapshot, natively and in WebAssembly, as medians of at least three runs on one machine, together with today's form measured there: loading and the first read, reading only the first ten pages, memory, the first and later updates of 1,000 operations, updates that cross local edits, one undo step, and the size of the snapshot.
- [ ] AC-2 The chosen form loads and reads that document within ADR-0008's limits (600 ms natively, 1 s and 300 MB in WebAssembly). For updates and undo the pull request separates the library's own time from the model's. In the document opened from its full snapshot, the library's part stays within 50 ms for a 1,000-operation update, except for costs that arise once per opened document, which are named and can be paid before the first update arrives. For the shallow snapshot, for which ADR-0008 sets no limit of its own, the figures are reported. Undo is not slower than today.
- [ ] AC-3 One table in `bayan-model`'s documentation lists every kind of story, atom, mark and entity of §3 to §11 with its place in the stored form and its rules. A test goes through the same list: it creates, changes and removes each, and reads it back after saving and loading. For each entity with more than one property, two replicas also change different ones at the same time, and both changes are there after the merge.
- [ ] AC-4 Preserved fragments come back byte for byte after saving, loading, merging and undo.
- [ ] AC-5 After edits of two replicas have been merged, every paragraph, table and part that someone changed counts as changed, and none that no one touched does; tests cover both for local and for imported edits.
- [ ] AC-6 Each invariant and each normalization rule has a test of its own. Normalization is deterministic and idempotent and always gives a model that satisfies the invariants: shown on 100,000 randomly broken documents and in 1,000 runs of three replicas with 10,000 operations each that include every new entity, in the session, and in a shorter run in the gate. Crafted documents that nest or repeat entities do not make its time grow faster than their size.
- [ ] AC-7 An operation either happens or leaves no pending change, also when another replica has already stored something under the identifier it would take next; tests use CORE-131's helper.
- [ ] AC-8 Identifiers come from the caller's source of random bytes, and no code that ships can create a document with the seeded generator. `bayan-model`'s public interface holds no test support, and no crate that ships depends on the test-support crate.
- [ ] AC-9 The fuzz target ran for at least 30 minutes in the session without a failure, or each failure in BayanDocs code is fixed with a regression test in the crate's own tests. A failure in another project's code is reported to the orchestrator privately (never in the pull request or a public issue), and the pull request says only that a report was made. In CI the target runs with the others within the limits that `fuzz/README.md` sets.
- [ ] AC-10 The fixed simulation run of `crates/bayan-model/tests/determinism.rs` is part of the gate's determinism step, natively and in WebAssembly.
- [ ] AC-11 `cargo xtask verify` passes, every public item is documented, no dependency is added (or each is justified), and the docs pull request is open, linked and passes `scripts/verify.sh`.

## Verification

`cargo xtask verify`; `crdt-model bench` as the CORE-004 report describes it (§12); the long randomized runs in a release build (with today's model about five hours on four processors; they can be split by seed); the fuzz target for 30 minutes, once the targets are built and the seeds written as `fuzz/README.md` shows, with `python3 -I fuzz/ci.py run model_normalize --seconds 1800 --seeds fuzz/seeds`; `scripts/verify.sh` in docs.

## Notes and pitfalls

Today's figures, measured on 2 January 2027 with `crdt-model bench` on bayan-core 68768a4 (Loro 1.19.1 unmodified, Rust 1.100.1, release build, four virtual processors at 2.3 GHz, WebAssembly in Node.js 24.24.0; medians of three runs). The document has 500 pages, 1.5 million characters, 200 tables and 2,000 comments; its snapshot takes 9.2 MB with the whole history and 5.4 MB without (*shallow*).

| Measurement | Limit in ADR-0008 | Native, full | Native, shallow | WebAssembly, full | WebAssembly, shallow |
|---|---|---|---|---|---|
| Load and first read | 600 ms native, 1 s WebAssembly | 423 ms | 436 ms | 667 ms | 579 ms |
| of which loading alone | | 22 ms | 10 ms | 49 ms | 22 ms |
| Memory after loading and reading | 300 MB in WebAssembly | 178 MB | 175 MB | 139 MB | 132 MB |
| First update of 1,000 operations after opening | 50 ms | 52 ms | 43 ms | 57 ms | 60 ms |
| Later updates of 1,000 operations | 50 ms | 7 ms | 7 ms | 11 ms | 10 ms |
| 1,000 operations that cross 50 edits of the receiver's own (CORE-132's AC-4 asks for 1,000) | 50 ms | 91 ms | 506 ms | 177 ms | 771 ms |
| One remote keystroke that crosses a local one | | 0.1 ms | 179 ms | 0.2 ms | 234 ms |
| One undo step | | 13 ms | 69 ms | 18 ms | 87 ms |

- Almost all of the first read is the model's own work, which is why the stored form and reading on demand matter: in the spike, 38 % of it went into the properties of about 27,000 entities, 37 % into turning stories into runs and 15 % into normalization (CORE-004 report, §5.2).
- Compare only figures from one machine. The spike's own, from October 2026, come from a slower machine and an older Loro.
- Whatever another replica stores has to normalize: keys that are no identifier, values of the wrong kind, entities that nothing references. A flat form adds malformed keys to that list.
- Load a snapshot before anything subscribes to the document (§16), and never hash or compare snapshots: their bytes differ between platforms.
- The glossary document is a nested document (§3). If it cannot use the model's own stored form as it is, keep it as a preserved package part for now and say so in the specification.
- The fuzz target needs another round of the fuzzing job's time budget, which `fuzz/README.md` explains; the job stays within its limits of 30 minutes on a pull request and 150 at night.

## Escalate if

- No candidate meets AC-2, or the one that loads fastest leaves no room for CORE-132's targets.
- An entity of the specification cannot be stored so that concurrent edits merge sensibly, or the specification contradicts itself or an ADR.
- The DOCX import would have to know the CRDT library to write into the model.
- A new dependency or a change to an ADR seems necessary.
