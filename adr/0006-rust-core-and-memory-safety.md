# ADR-0006: Rust core and memory-safety policy for untrusted input

- **Status:** Accepted
- **Date:** 2026-10-03
- **Deciders:** Planner
- **Related:** ARC-01, ARC-02, SEC-01, ADR-0017, CORE-001

## Context

The engine parses hostile input all day: ZIP packages, XML, fonts, images, metafiles, field codes, network messages. Historically, most critical vulnerabilities in office suites came from memory-unsafe parsers. The engine must also compile to native code on three operating systems and to WebAssembly. The owner chose Rust for the core.

## Decision

1. **The core is Rust** (edition 2024), with the toolchain pinned in `rust-toolchain.toml` to an exact stable release and updated only in batched dependency sessions. Rust 1.100 (2026-11-12) is the first stable release with Cargo's native minimum-publish-age setting (ADR-0017); the workspace adopts it in the first update session after it is at least 24 hours old.
2. **`#![forbid(unsafe_code)]`** in every crate except the binding crates (`bayan-ffi`, `bayan-wasm`). Any other crate needing `unsafe` (for example a SIMD fast path) requires an ADR amendment naming the crate and the justification, and every `unsafe` block carries a `// SAFETY:` comment and Miri coverage.
3. **No C or C++ libraries parse untrusted input** in the core, shells or server when a maintained memory-safe alternative exists. Where no alternative exists, the native code runs out of process or inside a WebAssembly sandbox, and the exception is recorded in an ADR (the only planned exception is local AI inference, ADR-0024). Native libraries that only process data the program itself generates are outside this rule but must be justified in the work package that introduces them; the planned case is SQLite in the server, which stores server-generated metadata through bound parameters and never parses documents or client-supplied SQL. Likewise, the desktop shell must not use Qt to decode document content, embedded images, fonts from documents or clipboard payloads; it passes raw bytes to the engine.
4. **Panics never cross a language boundary.** Every FFI and WebAssembly entry point catches panics and turns them into error events; the engine then discards the affected session state and offers recovery from the auto-recovery journal. Library crates use `panic = "unwind"`; the WebAssembly build reports panics to the worker host, which restarts the engine.
5. **Resource limits everywhere:** every parser and layout pass enforces limits on size, depth, count and time, and is cancellable.
6. **Lints:** `clippy` with warnings as errors, a curated pedantic subset, and `disallowed-methods`/`disallowed-types` for nondeterministic APIs (ADR-0005).
7. **The toolchain is the minimum supported Rust version.** BayanDocs is an application, not a library ecosystem, so there is no separate MSRV policy.

## Consequences

- Entire classes of vulnerabilities (buffer overflows, use-after-free) are eliminated from parsing.
- Some mature C libraries (HarfBuzz, FreeType, LittleCMS, libxml2) are not used directly; their Rust ports or equivalents are (ADR-0009, ADR-0011).
- Contributors need Rust skills; the owner follows the learning path.

## Alternatives considered

- **C++ core shared with the Qt shell:** one less language, but memory-unsafe parsing of hostile input. Rejected.
- **Go or another garbage-collected language:** poor WebAssembly size and performance for this workload.
- **Allowing well-known C libraries behind safe wrappers:** wrappers do not remove the bugs inside. Rejected for parsing.

## Revisit when

A required capability has no viable memory-safe implementation and cannot be isolated.

## Amendment 2026-10-04: AWS-LC for the server's TLS

Decided by the owner on 2026-10-04 during SRV-001 ([BayanDocs/bayan-server pull request 1](https://github.com/BayanDocs/bayan-server/pull/1)). The full decision, with the facts and the alternatives, is [ADR-0028](0028-server-tls.md).

Decision 3 gains a second exception besides the planned one for local AI inference: **bayan-server may link AWS-LC, a C and assembly library, into its own process as the cryptographic provider of rustls, for TLS only.** AWS-LC processes data from the network (key shares, signatures and encrypted records) and decodes public keys, so this is an exception to Decision 3 rather than a case outside it. No maintained memory-safe provider currently offers post-quantum key exchange and works with the server's libraries, and running TLS in a separate process would split the single-binary server (ADR-0015), so Decision 3's requirement to run such code out of process or in a WebAssembly sandbox does not apply to this exception. It is narrow: rustls and its certificate verifier parse all TLS messages and certificates in Rust, and server code never calls AWS-LC's own parsing interfaces (X.509, PKCS#7, certificate revocation lists and the like). It does not extend to bayan-core, the desktop app or the web app. It is revisited under the triggers in ADR-0028, for example when a memory-safe provider qualifies.

## Amendment 2027-01-02: a work budget for every parser, and a way to stop it

**Status: Proposed** by the planning session of PARSER-BUDGET on 2027-01-02. It answers finding [H6](../plan/reviews/2026-10-27.md#h6-no-parser-can-be-stopped-or-held-to-a-time-budget) of the architecture review of 2026-10-27, and it has to be accepted before anyone builds on it.

**Context.** Decision 5 asks every parser and layout pass to limit size, depth, count and time, and to be cancellable. `bayan-opc` and `bayan-xml`, the parsers that read Word documents, do not limit time, and nothing can stop them once they run. Phase 1 builds the import on them, from [CORE-102](../workpackages/phase-1/core.md#core-102--docx-import-body-content) on, and [REL-05](../plan/02-requirements.md#rel--reliability-and-data-safety) asks for cancellation and clear errors in the same phase. So what these parsers take from their caller has to be settled first. Three facts shape the answer:

- While the engine opens a document, it does nothing else. Every other open document waits, and so does closing the desktop app.
- A limit on size does not limit time, because the time for each byte differs a lot between documents.
- A clock cannot be the limit. The engine never reads one ([ADR-0012](0012-engine-boundary.md), decision 5), and the same document would open on a fast computer and fail on a slow one.

**Decision.** Decision 5 stays as it is. "Time" in it means counted work: every operation has a budget and ends when that is used up, except saving and exporting (item 8). "Cancellable" means that the host, which is the app or tool that runs the engine, can stop the work while it runs.

1. **One counter for each operation.** Opening a document is one operation, with all its parts, every parser it needs and every embedded document that is read along with it. Pasting something is another. Whoever starts an operation makes its counter and passes it to every parser, next to the limits on size, depth and count. Those all stay, because they protect memory and the stack. The counter belongs to the operation, never to the engine.
2. **Units of work.** The code that does the work charges for it in units with fixed weights: for bytes, XML tokens, elements, attributes and whatever else takes time in a format. It charges before the work, or right after a step of limited size. The count depends only on the input and the engine's version, never on the computer, 32 or 64 bits, the size of a buffer, the order of threads or what the engine did before.
3. **A look at least every 65,536 units.** The parser then checks whether the budget is used up and whether the host wants it to stop, also in the middle of a function. That is often enough for a stop to feel immediate, and so rare that we could not measure what looking costs. A library that we did not write gets its input in pieces. Only where that is impossible may one call cost more: the most that it can cost is charged before it, and limits on its input and output keep it short. Where those are impossible too, the library runs in isolation, as [ADR-0008](0008-crdt-engine-and-local-first.md) asks for the import of other people's changes and [ADR-0024](0024-local-ai.md) for language models.
4. **The stop signal** can come at any moment. It names a request by its `id`, and it also works while the request still waits for its turn. It does nothing once the request has ended, and it never stops another one. A counter that has stopped stays stopped.
5. **How each host stops a parser.**
   - **Desktop app:** with a new function of the C interface, which any thread may call. Freeing the engine gives the same signal to everything that still runs or waits, so closing the app no longer waits for a parser. An app that is saving waits for the save first.
   - **Web app:** through a small cell of memory that the page shares with the worker. The WebAssembly module reads it with one new import, a function outside the module that it may call. This amendment accepts that import, which reads this cell and nothing else. Shared memory needs the cross-origin isolation of [SEC-10](../plan/02-requirements.md#sec--security-and-privacy). Without it the budget still holds, but the page can only end the worker, with every document in it.
   - **Server:** it has nothing to stop, because it never sees the content of a document ([ADR-0015](0015-server-architecture.md)) and parses none.
   - **Command-line tools:** they take the budget as an option, and a used-up budget is a result of its own. Ending the program stops them.
   - **Fuzz targets:** they run with a fixed budget, and using it up is a valid result. A run that takes too long all the same has found work that nobody counts.
6. **What the caller gets:** an error that says either "stopped" or "budget used up", and never half a document. In the protocol these are a new code, `cancelled`, and the existing code `limit_exceeded` with a limit name of its own. The engine keeps its state and every other document.
7. **What the person sees.** After a stop, everything is as it was before, and the app reports no error. When the budget is used up, the app says that the document needs unusually much work, and offers to open it anyway, from the start and with a larger budget. That can be stopped too, and all other limits hold. When the larger budget is used up as well, the app says that it cannot open the document, as with the other limits, and offers nothing more. The app uses the larger budget only when the person agrees, for this one document at this moment. Nothing remembers the answer, and whatever opens a document without being asked, such as restoring the last session, never uses the larger budget. A web page that cannot send the stop signal (item 5) does not make this offer, because the only way out would be to end the worker, with every document in it. Both budgets are constants of the engine, and a request only says which one it uses, so the same document gets the same answer in both apps.
8. **Saving and exporting** can be stopped but have no budget, because whoever could open a document must also be able to save it. A save that is stopped leaves the old file as it was.
9. **What this covers.** First `bayan-opc` and `bayan-xml`, then every parser that Phase 1 adds, from its first version on, with the libraries it uses for images and fonts. Layout uses the same counter and signal. Its budget, and what happens when that is used up, are decided with [CORE-113](../workpackages/phase-1/core.md#core-113--paragraph-layout-and-pagination-core), because a document that is already open cannot simply be refused. What an open document reads later, such as an image when its page is first drawn, is an operation of its own, and the work package that builds it says what the person then sees. The messages between app and engine, and the readers that only the Fidelity Lab uses, keep their own limits.
10. **The figures** follow from these goals on the [reference hardware](../plan/02-requirements.md#perf--performance-and-resources). The goals hold natively and in WebAssembly, so the slower of the two decides:
    - A stop takes effect within 0.1 seconds in 95 of 100 cases, and within 1 second inside a library call that cannot be split.
    - The normal budget is used up after about 30 seconds at the latest, and it is at least ten times what any document of the public corpus needs.
    - The larger budget is so large that the limits on size, depth and count decide and no longer the budget. It stays a budget, so that every opening ends, even where a parser has a defect.

    The work package that builds the counter measures, and then sets the weights and both budgets. If about 30 seconds and ten times the public corpus cannot both hold, it asks instead of choosing. Measurements in its pull request show that the goals are met. Its tests check only counts: at most 65,536 units between two looks (item 3), and the exact count for fixed inputs, the same natively and in WebAssembly. So no test depends on the speed of a computer.
11. **Changing the figures.** A changed weight or budget can change which documents open. So it is made like a changed limit on size: the pull request shows what every document of the public corpus needs before and after, and the owner chooses a new budget, as in [bayan-core issue 23](https://github.com/BayanDocs/bayan-core/issues/23). A work package that adds a parser adds its charges, and shows in the same way that the goals still hold.
12. **Recordings.** A recording keeps the request, with the budget that it names, and the count at which a stop took effect, so that a replay ends at the same place. Weights and budgets belong to the engine's version, and a recording from another version is refused, as today ([engine protocol §10](../specs/engine-protocol.md#10-record-and-replay)). Between two development builds with the same version number, the replay names the first entry that differs, as for every other change in the engine.

**Left open.** While one document opens, the others in the same engine still wait. Because the counter belongs to an operation, opening could later pause between two of its steps to let the others work, or run on a thread of its own in the desktop app, without a change to this decision. Both would keep the others usable. Neither is decided here.

**Who builds it.** Two work packages in bayan-core, both of medium size, whose briefs follow once this amendment is accepted.

- **The counter:** `bayan-opc` and `bayan-xml` take the counter with its budget and stop signal, and one value configures the limits of both crates. The package sets the weights and budgets, and the tools and fuzz targets use them. CORE-102 and every later parser wait for it.
- **The hosts:** the C function, the import and the shared cell, the messages and errors with their specification, the recordings, and conformance vectors for both apps. [CORE-125](../workpackages/phase-1/core.md#core-125--engine-api-v1-for-viewing), the interface that opens real documents, waits for it. The apps show the button to stop and the question of item 7 with their viewers ([DESK-101](../workpackages/phase-1/desktop.md#desk-101--viewer-application), [WEB-101](../workpackages/phase-1/web.md#web-101--viewer-application)).

**Options considered.**

- **Today's limits on size, depth and count alone.** There is nothing to build. But nobody could stop a parser, decision 5 would have to be weakened, and REL-05 could not be met. Limits low enough to keep every opening short would refuse large ordinary documents.
- **Parsers that pause,** so that the engine can do other work in between. The other documents would stay usable. But every function, from the import down to the one that reads a single token, would have to be able to pause. In a trial, that made reading about 18% slower for an ordinary document and up to about 53% slower for others, and it would still need a budget.
- **Ending the worker or the process.** Nothing changes in the parsers. But every other open document closes too, and the desktop app would first have to run its engine in a process of its own.
- **A clock.** Nothing has to be counted. But the same document would open on one computer and not on another, and a recording could not be replayed.
- **Only the budget, or only the signal.** With the budget alone, a person has to wait until it is used up. With the signal alone, work that nobody watches, such as a tool in CI, never ends by itself.

**Consequences.**

- A document that needs too much work ends with a clear message, and a person can stop an opening without losing anything.
- The functions of the parsers take one more argument. That costs little now, because only tools and fuzz targets call `bayan-opc` and `bayan-xml` so far.
- In a trial, counting made reading about 1 to 2% slower for ordinary documents and at most about 5% slower for others.
- Whoever writes a parser also says what its work is, and charges for it. Work that nobody counts is a defect, like a missing limit on size.
- The limits on size, depth and count do not change here; bayan-core issue 23 calibrates them.
- This amendment is revisited when counting costs more than 5% on ordinary documents, or when people report that they often meet the question of item 7.
