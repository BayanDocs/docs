# CORE-132: Document model v1, part 2 — change sets, derived views, and fast updates and undo

| Field | Value |
|---|---|
| Phase | 1 — Faithful Viewer |
| Stream | MODEL |
| Repository | bayan-core, and a small docs pull request for the specification |
| Attach to session | bayan-core, docs |
| Size | L |
| Depends on | CORE-101 |
| Unblocks | CORE-108, CORE-113, CORE-125, CORE-128 |
| Status | Kept in the [work package index](../README.md) |
| Requirements | COL-01, ARC-02, PERF-04, PERF-07, SEC-07, REL-05 |
| Decisions | ADR-0005, ADR-0007, ADR-0008, ADR-0025 |
| Specs | [document-model.md §14](../../specs/document-model.md#14-invariants-and-normalization), [§15](../../specs/document-model.md#15-operations-and-transactions) and [§17](../../specs/document-model.md#17-derived-views) |

## Context

[CORE-101](CORE-101-document-model-v1-stored-form.md) settles how every entity of a document is stored, and how the stored state is normalized into the view that layout, export and accessibility use. Like the prototype of CORE-004, it may still read and normalize the whole document to do so. That is fine for opening a document, but not for living in it: on the synthetic 500-page document, reading the whole view again after an update takes about 0.4 s, natively and in WebAssembly, however small the update is (measured on 2 January 2027; CORE-101's notes have the other figures and how they were measured).

This second part makes the model live. Each transaction says what it changed, and the view follows the change instead of starting over. The style cascade (CORE-108), pagination (CORE-113), the viewing interface (CORE-125) and the accessibility tree (CORE-128) build on that. It also delivers what remains of the third condition of [ADR-0008's amendment](../../adr/0008-crdt-engine-and-local-first.md#amendment-2026-10-08-loro-confirmed-on-three-conditions): the latency of applying updates and of undo.

## Objective

After any change, local or from someone else, the model names what changed and brings the view up to date in time that depends on the size of the change and not of the document; and an update of 1,000 operations is applied within ADR-0008's limit in every situation that editing brings about.

## Scope

### In scope

- **Change sets (§15)** from every transaction: local operations, imported updates, undo, redo, and showing another version. A change set names the stories and ranges that changed and the entities and global parts that were created, changed or removed, and carries the transaction's origin. It may name more than changed, but never less.
- **Reading and normalizing only what changed.** The view that is kept up to date always equals the one built from scratch. That includes effects at a distance: when two atoms refer to one table, the first in document order wins (N7), so an edit in one place can show or hide something in another.
- **Derived views (§17):** the tree of sections, blocks and runs for layout and accessibility; iterators over runs with their direct properties; positions that stay in place while other people edit; the mapping between atoms, such positions and the source spans; and subscriptions to change sets.
- **Updates without a slow first time.** The first update after opening, and the first that crosses the receiver's own edits, pay costs that arise once per opened document. The model offers one call that pays them in advance, which the engine makes when it is idle after the first page is visible.
- **Undo and redo.** One step makes exactly one visible change: a step that other people's edits have emptied is skipped, and the caller learns when nothing is left to undo. The latency of a step is measured with the update of the view.
- **Documents opened from a shallow snapshot** (without old history) measured in the same way, because updates and undo are slow there today. The pull request reports the figures for the storage and sync work packages, which choose the format at rest (ADR-0008).
- The documentation of the new interfaces, and §15 and §17 of the specification.

### Out of scope

- Any change to the stored form that CORE-101 settled.
- The caches of the consumers: effective properties (CORE-108), lines and pages (CORE-113).
- Linking the model into the engine (CORE-125), isolating imports, and the format at rest.
- Another version of Loro, and performance targets beyond those of ADR-0008.

## Deliverables

- Change sets, incremental reading and normalization, derived views and the preparing call in `bayan-model`, and what they need in `bayan-crdt`, with tests.
- The comparison of both views added to CORE-101's fuzz target.
- The table of measurements in the pull request, and the docs pull request for §15 and §17.

## Acceptance criteria

- [ ] AC-1 In randomized runs of three replicas, with undo, redo, showing old versions, and writes of a foreign replica through CORE-131's helper, a view that is kept up to date from change sets alone equals the view built from scratch. In the session, 1,000 runs with 500 operations and 100 with 2,000 compare the two after every single transaction, and so does a shorter run in the gate. CORE-101's 1,000 runs with 10,000 operations compare them after every 100th operation and at the end.
- [ ] AC-2 For typing, formatting a paragraph, adding a table row, changing a style, and resolving a comment, tests state what the change set names, and that it names nothing outside the edit. Each edit is tested in three ways: made here, imported from another replica, and undone.
- [ ] AC-3 A test counts what is read again after each edit of AC-2, in each of its three ways: the stories and entities, and within a story the characters or paragraphs. The numbers are the same in a document of ten pages and in one of a hundred. It counts work instead of measuring time, so that it cannot fail on a slow machine.
- [ ] AC-4 On the 500-page document of `crdt-model generate --mode full`, opened from its full snapshot, an update of 1,000 operations is applied within 50 ms, natively and in WebAssembly, in each of three situations: as the first update after the preparing call, later, and when it crosses 1,000 edits of the receiver's own. The pull request gives the medians of at least three runs, beside them the time to bring the view up to date and the time of the preparing call, and the same for a shallow snapshot, for which ADR-0008 sets no limit of its own.
- [ ] AC-5 One undo or redo makes one visible change or reports that nothing is left, also after other replicas have deleted what the step would have changed; tests with two replicas show both. The latency of a step, the view included, is reported for both kinds of snapshot.
- [ ] AC-6 Positions stay in place under concurrent insertions, deletions and moves of rows, and a position whose place was deleted has a defined answer; the mapping to source spans holds for text that no one changed. Tests cover the start and end of stories, table cells, and atoms without text.
- [ ] AC-7 The derived views give no way to change the document, and the tree of blocks contains exactly what the normalized view contains, shown on the random documents of AC-1.
- [ ] AC-8 A document stored with CORE-101's last commit, kept as a test fixture, opens with the same view. The seeded edits that made it, made again, store the same content, so that a new key would be noticed too. Both show that the stored form is unchanged.
- [ ] AC-9 CORE-101's fuzz target also keeps a second view up to date from change sets and compares it with the one built from scratch. It ran for at least 30 minutes in the session without a failure, or each failure in BayanDocs code is fixed with a regression test. A failure in another project's code is reported to the orchestrator privately (never in the pull request or a public issue), and the pull request says only that a report was made.
- [ ] AC-10 `cargo xtask verify` passes, every public item is documented, no dependency is added (or each is justified), and the docs pull request is open, linked and passes `scripts/verify.sh`.

## Verification

`cargo xtask verify`; `crdt-model bench` and the long randomized runs in a release build; the fuzz target by hand as in CORE-101; `scripts/verify.sh` in docs.

## Notes and pitfalls

- Write AC-1's comparison first. It finds nearly every mistake that an incremental view can make, and it is what allows the code behind it to be changed without fear. Building the view from scratch takes most of the time: with today's model, the short runs need about an hour of processor time in all, while the long ones would need more than a hundred hours if they compared every time.
- There are two ways to learn what an import changed: a subscription to the library's events, or the difference between two versions after the import. §16 of the specification describes what a subscription costs during an import; measure both before you choose.
- A position that stays in place has a form that can be stored and sent. If the adapter offers a function that reads it, that is one more way in for other people's bytes: it goes through CORE-131's guard and into its fuzz target.
- Virtual paragraph ends (N1, N4) have derived identifiers that avoid the ones already in use, so a change elsewhere in the document can change them. The change set has to name those too.
- Whether the library itself skips an emptied undo step depends on its version: the one that bayan-core pins performs the step, which then changes nothing, while Loro 1.20 skips it ([bayan-core#65](https://github.com/BayanDocs/bayan-core/pull/65), follow-ups). AC-5 says what BayanDocs wants, so its tests have to hold for both.
- Change sets hold no document text beyond what the view holds, and never appear in logs.

## Escalate if

- AC-4 cannot be met without changing the stored form or Loro.
- A consumer needs something from a change set that the specification does not foresee.
- The skipping of emptied undo steps turns out to hide a change that the person would expect to see undone.
- A new dependency or a change to an ADR seems necessary.
