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

**Decision.** Decision 5 stays as it is. "Time" in it means counted work: every operation has a budget and ends when that is used up, except writing a file (item 8). "Cancellable" means that the host, which is the app or tool that runs the engine, can stop the work while it runs.

1. **One counter for each operation.** Opening a document is one operation, with all its parts, every parser it needs, every embedded document that is read along with it, and what the import does in the document model. Pasting something is another. Whoever starts an operation makes its counter and passes it to every parser, next to the limits on size, depth and count. Those all stay, because they protect memory and the stack. The counter belongs to the operation, never to the engine.
2. **Units of work.** The code that does the work charges for it in units with fixed weights: for bytes, XML tokens, elements, attributes and whatever else takes time in a format. It charges before the work, or right after a step of limited size. The count depends only on the input and the engine's version, never on the computer, 32 or 64 bits, the size of a buffer, the order of threads or what the engine did before. So what comes from a cache is charged as if it were made anew.
3. **A look at least every 65,536 units.** The parser then checks whether the budget is used up and whether the host wants it to stop, also in the middle of a function. That is often enough for a stop to feel immediate, and so rare that we could not measure what looking costs. A library that we did not write gets its input in pieces. Where that is impossible or costs too much, one call may cost more if limits on its input and output keep it short; it then counts as one step of item 2. Where such limits are impossible too, the library runs in isolation, as [ADR-0008](0008-crdt-engine-and-local-first.md) asks for the import of other people's changes and [ADR-0024](0024-local-ai.md) for language models.
4. **The stop signal** can come at any moment and names a request by its `id`. It does nothing once that request has ended. It never stops another one, because an app's `id`s only grow, for as long as the engine lives and on the web for as long as the worker does. A request that still waits can be stopped too: it is answered in its turn, without any of its work being done, and the app does not have to wait for that answer.
5. **How each host stops a parser.**
   - **Desktop app:** with a new function of the C interface, which any thread may call. It stops one request, or everything but a save at once. When the app closes, it does the latter, waits for the save and for its own calls to return, and only then frees the engine. So closing the app no longer waits for a document that is still opening.
   - **Web app:** through a small cell of memory that the page shares with the worker. The WebAssembly module reads it with one new import, a function outside the module that it may call. This amendment accepts that import, which reads this cell and nothing else. Shared memory needs the cross-origin isolation of [SEC-10](../plan/02-requirements.md#sec--security-and-privacy). Without it the budget still holds, but the page can only end the worker, with every document in it, after asking the person. That is also the last way out if a stop ever takes no effect.
   - **Server:** it has nothing to stop, because it never sees the content of a document ([ADR-0015](0015-server-architecture.md)) and parses none.
   - **Command-line tools:** they take the budget as an option, and a used-up budget is a result of its own. Ending the program stops them.
   - **Fuzz targets:** they run with a fixed budget, and using it up is a valid result. A run that takes too long all the same has found work that nobody counts.
6. **What the caller gets:** an error that says either "stopped" or "budget used up", and never half a document. In the protocol these are a new code, `cancelled`, and the existing code `limit_exceeded` with a limit name of its own. The engine keeps its state and every other document.
7. **What the person sees.**
   - **After a stop,** everything is as it was before, and the app reports no error. If the document opened just before the stop arrived, the app closes it again. A paste or a save that had finished by then stays; the paste can be undone. While an opening waits for a password or for consent, the app ends it with its answer to that question.
   - **When the budget is used up,** the app says that the document needs unusually much work, and offers to open it anyway with a larger budget. The offer says that this can take much longer and that other documents wait meanwhile. The app then reads the file again from the start. That can be stopped too, and all other limits hold. When the larger budget is used up as well, the app says that it cannot open the document, as with the other limits, and offers nothing more.
   - **The larger budget** is used only when the person agrees, for this one document at this moment. Nothing remembers the answer, and whatever opens a document without being asked, such as restoring the last session, never uses it. A web page that cannot send the stop signal (item 5) does not offer it, because the only way out would be to end the worker, with every document in it.
   - **Pasting** gets no larger budget. When its budget is used up, nothing is pasted, and the app says so.
   - **Screen readers** announce the stop, the offer and these messages, like those of [engine protocol §12.1](../specs/engine-protocol.md#121-recovery-in-the-shells).

   Both budgets are constants of the engine. A request only says which one it uses, and one that names none uses the normal one. So the same document gets the same answer in both apps.
8. **Saving and exporting** can be stopped. Writing the file has no budget, because whoever could open a document must also be able to save it. That includes unpacking the original parts to check them before they are copied. Every other parser that an export needs, such as an image decoder, keeps its budget. A save that is stopped leaves the old file as it was.
9. **What this covers.**
   - **Parsers:** first `bayan-opc` and `bayan-xml`, then every parser that comes later, in Phase 1 and after it, from its first version on, with the libraries it uses for images and fonts.
   - **What an open document reads later,** such as an image when its page is first drawn, is an operation of its own with the normal budget, even if the document was opened with the larger one. What is read for one page shares one budget, whether the page is drawn or exported. The work package that builds it says what the person sees when that is used up.
   - **Layout** counts with the same kind of counter. Where a request waits for it, such as an export, stopping the request ends it. In the background it works in short steps between two messages, so an ordinary message, such as closing the document, ends it, and it needs no signal of its own. [CORE-113](../workpackages/phase-1/core.md#core-113--paragraph-layout-and-pagination-core) decides its budget, how it charges for what it keeps from before, and what happens when the budget is used up, because a document that is already open cannot simply be refused.
   - **Not covered** are the messages between app and engine and the readers that only the Fidelity Lab uses, which keep their own limits, and loading a document from the form in which BayanDocs itself stores it, for which [ADR-0008](0008-crdt-engine-and-local-first.md) has the rules.
10. **The figures** follow from these goals on the [reference hardware](../plan/02-requirements.md#perf--performance-and-resources). The goals hold natively and in WebAssembly, so the slower of the two decides:
    - Work that runs stops within 0.1 seconds in 95 of 100 cases, and within 1 second inside a library call that cannot be split.
    - The normal budget is as large as it can be while it is still used up after about 30 seconds at the latest. That leaves the most room for later parsers. It has to be at least ten times what any document of the public corpus needs.
    - The larger budget is so large that the limits on size, depth and count decide and no longer the budget. It stays a budget, so that every opening ends, even where a parser has a defect.

    The work package that builds the counter measures, and then sets the weights and both budgets. If about 30 seconds and ten times the public corpus cannot both hold, it asks instead of choosing. Measurements in its pull request show that the goals are met. Its tests check only counts: at most 65,536 units between two looks, outside the library calls of item 3, and the exact count for fixed inputs, the same natively and in WebAssembly. So no test depends on the speed of a computer.
11. **Changing the figures.** A changed weight or budget can change which documents open. So it is made like a changed limit on size: the pull request shows what every document of the public corpus needs before and after, and the owner chooses a new budget, as in [bayan-core issue 23](https://github.com/BayanDocs/bayan-core/issues/23). A work package that adds a parser adds its charges, and shows in the same way that the goals still hold.
12. **Recordings.** A recording keeps every entry with the budget that it names and, where a stop took effect, the count at which it did, over all operations of that entry. So a replay ends each entry where it ended before. All entries of a replay together, saves included, get one more budget: the normal one, unless whoever starts the replay chooses another. So a recording from somebody else never uses more than that person agreed to. A stop reaches the replay through the `id` of the request that started it, never through an `id` in the recording. Weights and budgets belong to the engine's version, and a recording from another version is refused, as today ([engine protocol §10](../specs/engine-protocol.md#10-record-and-replay)).

**Left open.**

- While one document opens, the others in the same engine still wait. Because the counter belongs to an operation, opening could later pause between two of its steps to let the others work, or run on a thread of its own in the desktop app, without a change to this decision. Both would keep the others usable. Neither is decided here.
- The call with which the desktop app draws a page has no `id`. [CORE-122](../workpackages/phase-1/core.md#core-122--images-and-drawingml-rendering-v1) decides how to stop an image that is read during it; the new function leaves room for that.
- Drawing a page is neither a parser nor a layout pass. [CORE-121](../workpackages/phase-1/core.md#core-121--display-list-and-reference-rasterizer-v1) and [CORE-122](../workpackages/phase-1/core.md#core-122--images-and-drawingml-rendering-v1) say what limits it.

**Who builds it.** Two work packages in bayan-core, both of medium size, whose briefs follow once this amendment is accepted.

- **The counter:** `bayan-opc` and `bayan-xml` take the counter with its budget and stop signal, and one value configures the limits of both crates. The package sets the weights and budgets, and the tools and fuzz targets use them. CORE-102 and every later parser wait for it.
- **The hosts:** the C function, the import and the shared cell, the messages and errors with their specification, the recordings, and conformance vectors for both apps. [CORE-125](../workpackages/phase-1/core.md#core-125--engine-api-v1-for-viewing), the interface that opens real documents, waits for it. The apps show the button to stop and the question of item 7 with their viewers ([DESK-101](../workpackages/phase-1/desktop.md#desk-101--viewer-application), [WEB-101](../workpackages/phase-1/web.md#web-101--viewer-application)).

**Options considered.**

- **Today's limits on size, depth and count alone.** There is nothing to build. But nobody could stop a parser, decision 5 would have to be weakened, and REL-05 could not be met. Limits low enough to keep every opening short would refuse large ordinary documents.
- **Parsers that pause,** so that the engine can do other work in between. The other documents would stay usable. But every function, from the import down to the one that reads a single token, would have to be able to pause. In a trial, that made reading about 18% slower for an ordinary document and up to about 53% slower for others, and it would still need a budget.
- **Ending the worker or the process.** Nothing changes in the parsers. But while one engine holds every open document, all of them close.
- **An engine for each document,** as the stronger form of that. Then only the document that is still opening would close, the others would stay usable meanwhile, and the web app would need no shared memory. Three things speak against it for now: work that nobody watches needs a budget all the same; a thread cannot be ended safely from outside, so the desktop app would need a process for each document; and every engine needs its own memory for fonts and caches. It stays possible later, beside the counter.
- **A clock.** Nothing has to be counted. But the same document would open on one computer and not on another, and a recording could not be replayed.
- **Only the budget, or only the signal.** With the budget alone, a person has to wait until it is used up. With the signal alone, work that nobody watches, such as a tool in CI, never ends by itself.

**Consequences.**

- A document that needs too much work ends with a clear message, and a person can stop an opening without losing anything. The exception is a web page without shared memory (item 5).
- The functions of the parsers take one more argument. That costs little now, because only tools and fuzz targets call `bayan-opc` and `bayan-xml` so far.
- In a trial, counting made reading about 1 to 2% slower for ordinary documents and at most about 5% slower for others.
- Whoever writes a parser also says what its work is, and charges for it. Work that nobody counts is a defect, like a missing limit on size.
- The limits on size, depth and count do not change here; bayan-core issue 23 calibrates them.
- This amendment is revisited when counting costs more than 5% on ordinary documents, or when people report that they often meet the question of item 7.
