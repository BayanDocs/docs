# ADR-0016: End-to-end encryption and identity with MLS

- **Status:** Accepted — validation gate (SRV-002), met on 2026-10-07 (see the amendment of that date); external review required before collaboration GA
- **Date:** 2026-10-03
- **Deciders:** Planner
- **Related:** COL-04…COL-06, COL-09, COL-10, SEC-08, SEC-11, ADR-0008, ADR-0015, [specs/threat-model.md](../specs/threat-model.md), SRV-002, SRV-003

## Context

Collaboration must be zero-knowledge: document content, titles, comments, media, history and folder structure are encrypted on the user's device. Groups change over time (sharing, revocation, new devices), so we need efficient group key agreement with forward secrecy and post-compromise security. The IETF standard for this is **Messaging Layer Security** (MLS, RFC 9420; architecture in RFC 9750). Facts verified on 2026-10-03:

- **OpenMLS** 0.9.0 (MIT; Phoenix R&D and Cryspen spin-off CE Labs) builds for WebAssembly; its RustCrypto provider supports the standard ciphersuites and, behind a feature flag, draft post-quantum suites with provisional code points. It had security advisories in 2026 and a storage-format regression in 0.8.x; no public third-party audit was found.
- **mls-rs** 0.56 (Apache-2.0/MIT, AWS Labs) builds for WebAssembly; its post-quantum support is native-only with private code points; it reports no full third-party audit.
- The IETF draft for post-quantum MLS ciphersuites entered Working Group Last Call on 2026-10-01; **code points are not yet assigned.** Its first hybrid suite is ML-KEM-768 + X25519 (X-Wing) with AES-128-GCM, SHA-256 and Ed25519.
- The WebAuthn PRF extension (deriving keys from passkeys) works in current Chrome, Edge, Safari and Firefox, and on Windows Hello only since February 2026; password-manager support is uneven.
- Web code integrity: the WAICT effort (Cloudflare, Mozilla, Meta, Freedom of the Press Foundation) has a Firefox Nightly prototype but has not shipped; the `Integrity-Policy` header (enforced Subresource Integrity) is available in all major browsers.
- Prior art: an academic design for E2EE collaborative documents (USENIX Security 2026) uses an encrypted group broadcast channel (MLS or Signal-style) plus a CRDT, which is our architecture. CryptPad uses fixed per-document keys (no forward secrecy); Proton Docs encrypts Yjs updates.

## Decision

1. **MLS via OpenMLS**, used through the `bayan-mls` crate (in core, shared with the server for validation). **mls-rs** is the fallback behind the same interface.
2. **Ciphersuite:** `MLS_128_DHKEMX25519_AES128GCM_SHA256_Ed25519` (0x0001) on every platform at launch. When IANA assigns code points for the hybrid post-quantum suite (ML-KEM-768 + X25519), new groups use it and existing documents migrate by re-keying into new groups. **Provisional code points are never used for long-lived groups.** Crypto agility is achieved by group re-creation, which the protocol supports from day one.
3. **One MLS group per document** (and per shared folder index). Document updates are MLS application messages (private framing). Membership changes are handshake messages in public framing so the server can validate them and enforce role policy.
4. **Readable history for new members:** MLS forward secrecy means new members cannot decrypt earlier epochs. Clients therefore produce **encrypted snapshots** of document state under per-snapshot keys and share those keys with new members through the group, so a newcomer receives the current state plus whatever history the sharer chooses to include.
5. **Roles** (owner, editor, commenter, viewer) are stored in a signed group-context extension. The server rejects writes from members without write roles; clients independently verify every update's sender role and discard unauthorized updates, so a misbehaving server cannot grant write access.
6. **Identity and devices:** each user has a long-term identity key that cross-signs device keys; MLS credentials bind device signature keys to the user identity, and clients verify the chain. Users can verify each other with safety numbers or QR codes; key transparency is a later enhancement. The server cannot silently add devices to a user.
7. **Recovery:** a recovery kit (a high-entropy key the user saves or prints) is always available. Passkey PRF unlock is an optional convenience, never the only path.
8. **Link sharing:** the link secret travels in the URL fragment (never sent to the server) and unwraps a read capability; detailed design in Phase 3.
9. **Metadata minimization:** titles, folder structure and comments are encrypted; the server sees membership, sizes and timing, and the threat model states this residual leakage.
10. **Compliance for organizations (Phase 4):** an organization-controlled escrow member may be added to groups by policy, with its key held by the organization; the server remains zero-knowledge.
11. **Web client trust:** the desktop app is the highest-assurance client. The web app ships with Subresource Integrity enforced by `Integrity-Policy`, reproducible builds with published hashes, and will adopt web-app transparency standards (such as WAICT) when browsers ship them.
12. **No custom cryptography.** Any primitive not provided by MLS or its providers requires an ADR and expert review. An external audit of the protocol design and implementation is required before collaboration leaves beta.

## Consequences

- A standards-based design that auditors and cryptographers recognize.
- Server-side search, previews and content in notifications are impossible; clients index locally, render previews locally and receive content-free notifications.
- Group re-creation for algorithm migration must be a well-tested path.

## Alternatives considered

- **Fixed per-document symmetric keys (CryptPad-style):** simple, but no forward secrecy or post-compromise security, and revocation requires re-encrypting everything.
- **Signal-style pairwise sender keys (Megolm):** proven, but scales worse for membership changes than MLS.
- **Keyhive/BeeKEM (Ink & Switch):** promising local-first access control, but explicitly pre-alpha and unaudited.
- **mls-rs as primary:** viable; OpenMLS chosen for its WebAssembly-capable post-quantum path and broader community.

## Validation gate

SRV-002 must demonstrate, natively and in WebAssembly: group creation, adding and removing members, updates, encryption and decryption of CRDT update payloads, public-framing validation of commits by a server component, and performance at 2, 10, 100 and 1,000 members, with a recommendation on library and ciphersuite plan.

## Revisit when

IANA assigns post-quantum MLS code points; an OpenMLS or mls-rs audit is published; WAICT or similar ships in browsers; the external audit recommends changes.

## Amendment 2026-10-04: post-quantum encryption from the first release

Decided by the owner on 2026-10-04 during SRV-001 ([BayanDocs/bayan-server pull request 1](https://github.com/BayanDocs/bayan-server/pull/1)), after discussing "harvest now, decrypt later" (threat T22 in the [threat model](../specs/threat-model.md)): an adversary, including a hostile server operator who keeps every encrypted message, can store MLS ciphertext today and decrypt it once a large quantum computer can break X25519. Re-keying into a new group later protects only what is sent afterwards.

This amendment replaces the first sentence of Decision 2:

- **Collaboration ships with the hybrid post-quantum ciphersuite from its first release, beta and GA alike.** No real user's document is ever protected only by a classical key exchange. The suite is the first one IANA assigns from the IETF draft for post-quantum MLS ciphersuites (draft-ietf-mls-pq-ciphersuites, in Working Group Last Call since 2026-10-01): as the context above notes, ML-KEM-768 + X25519 (X-Wing) with AES-128-GCM, SHA-256 and Ed25519. Collaboration is planned for Phase 3, so the code point is expected well before then.
- **Until the code point is assigned,** the classical suite `MLS_128_DHKEMX25519_AES128GCM_SHA256_Ed25519` (0x0001) is used only in development and tests, never for real users' documents. Provisional code points remain forbidden for persistent groups (Decision 2).
- **If the code point is still unassigned at the Phase-3 gate,** that gate decides between delaying the collaboration beta and launching with the classical suite, a clear warning to users and the planned re-keying migration, accepting that whatever is shared before the migration stays exposed to harvest-now-decrypt-later.
- **Later decisions, not made now:** post-quantum signatures (signatures are not exposed to harvest-now-decrypt-later, so migration by group re-creation, Decision 2, covers them), and a higher-assurance suite (for example ML-KEM-1024 with AES-256, which the NSA's CNSA 2.0 requires for US national security systems) if such customers become a target.

SRV-002 already measures the hybrid suite's size and time cost natively and in WebAssembly; its ciphersuite recommendation (AC-5) must show how the plan meets this amendment.

## Amendment 2026-10-07: results of the SRV-002 validation gate

Decided by the owner on 2026-10-09 during SRV-002 ([BayanDocs/bayan-server pull request 5](https://github.com/BayanDocs/bayan-server/pull/5), which proposed it on 2026-10-07), answering the four open questions of [BayanDocs/docs pull request 22](https://github.com/BayanDocs/docs/pull/22) as recommended there: the amendment is accepted as proposed; the server is not told whether an update is an edit or a comment (design detail 3); the scale target stands (design detail 5); and the recovery design takes the direction given in requirement 6. The spike's full report is [`spikes/mls/REPORT.md`](https://github.com/BayanDocs/bayan-server/blob/4bc4633f80e6ccce49a975587990875cdd0597eb/spikes/mls/REPORT.md) in bayan-server.

**Validation result.** SRV-002 met the validation gate above with OpenMLS 0.9.0 and its RustCrypto provider (`openmls_rust_crypto` 0.6.0), natively and in WebAssembly (in Node.js 24 and in headless Chromium 153): creating groups, publishing and fetching key packages, adding, removing and re-keying members, joining from Welcomes, encrypting and decrypting update payloads of 100 B to 100 KB, a server-side validator that follows each group's public state from commits in public framing and enforces the role policy without holding any key, clients that check every decrypted sender's role, encrypted snapshots for newcomers, moving a group to another ciphersuite, saving and loading a device's state, and measurements at 2, 10, 100 and 1,000 members with the classical suite and with the hybrid post-quantum suite. The same 53 tests pass on all three platforms. Decision 1 (OpenMLS, with mls-rs as the fallback) and Decision 3 (one group per document, commits in public framing, updates in private framing) stand. mls-rs 0.56 runs the same flows natively and in WebAssembly, but only with classical suites: its post-quantum suites need its AWS-LC provider, which is C code (ADR-0006) and does not build for WebAssembly, so it remains a fallback for the classical suite only.

**The post-quantum plan (amendment of 2026-10-04) needs no change.** OpenMLS 0.9.0 already implements the hybrid suite that amendment names (ML-KEM-768 + X25519 with AES-128-GCM, SHA-256 and Ed25519) in pure Rust, behind its draft feature flag and under the provisional code point `0x004F`. It builds for WebAssembly and every flow works with it. The spike used it only behind a feature flag, labeled as provisional, and refused to save anything made with it, groups and key packages alike. Compared with the classical suite it leaves updates and signatures unchanged, makes key packages about 8.5 times larger (2.6 KiB), adds about 1.1 KiB to every public-key encryption in commits and Welcomes, makes commits take two to three times as long to create and three to six times as long to process and validate, and makes device and server state 6 to 7 times larger.

**Design details settled by the spike.** They make Decisions 2 to 5 precise; none needs cryptography beyond MLS and its providers (Decision 12).

1. *Welcomes (Decision 3).* Welcomes carry no ratchet tree. The server keeps every group's public tree anyway, to validate commits, and gives it to newcomers, who check it against the tree hash in the Welcome's signed group information and refuse a tree that does not match.
2. *Snapshots (Decision 4).* A member who may edit encrypts a snapshot of the current document under a fresh random key with the group's AEAD, through the MLS crypto provider, with the group ID and a random snapshot ID as associated data. The server stores the encrypted blob. The key, the snapshot ID and the SHA-256 hash of the blob travel to the group in an MLS application message. A newcomer checks that the sender's role allows editing and that the blob's hash matches before decrypting it. By default a snapshot holds the current state without edit history (threat T10). The construction and the security properties in the report go to the external review (SEC-08), together with the migration announcement of detail 4.
3. *Roles (Decision 5).* Roles belong to users, not devices, and live in a private-use group-context extension that every member's capabilities must list. "Signed" means MLS's own authentication of the group context: the roster is covered by the signature on every group information message, bound into the key schedule, and changes only through a commit that its sender signs; no additional signature is used. Only owners add or remove other users' devices, change roles, or change anything else in the group context, even with a commit that keeps the roster as it is; a user's devices may add and remove each other; every commit must leave exactly one role for each user who has a device in the group, no role for anyone else, and at least one owner. The group context always holds exactly two extensions, the roster and the required-capabilities extension that requires the roster's type and basic credentials: no external senders (keys with which someone outside the group could propose changes) and nothing else. The server checks all of this on every commit before relaying it and when a group is registered, and clients check it again before applying a commit or accepting a Welcome. An update's sender and content are encrypted, so the server accepts updates only over connections of devices whose user may send updates at all (owner, editor or commenter) and refuses viewers; clients enforce the difference between edits and comments after decrypting, judge a late update by the roles of the epoch it was sent in as well as the current one, and discard any update the sender's role does not allow. The server is not told whether an update is an edit or a comment: carrying that in MLS's authenticated data, which the server can read, would let it refuse a commenter's edits as well, but would tell it which updates are comments, and clients refuse those edits anyway. SRV-003 confirms this choice in the threat model.
4. *Ciphersuite migration (Decision 2).* OpenMLS 0.9 does not implement MLS's re-initialization (`ReInit` proposals with a resumption pre-shared key, RFC 9420 §11.2). Until it does, an owner moves a document by creating a new group with the same members and roles from fresh key packages, and announcing the move in the old group with an update that only owners may send; every member checks that the new group has exactly the old group's members and roles and the announced ciphersuite before switching.
5. *Scale (Decision 3).* One group per document is designed for documents of up to a few hundred members, with 1,000 as a supported upper bound that needs the mitigations in the report. In a 1,000-member group with the hybrid suite, a member's first commit after many members were added at once (as moving a document produces) can reach 1.1 MiB, and a device keeps about 9.5 MiB of state for that document. Very large read-only audiences need a design that does not make every viewer an MLS member, to be settled in Phase 3 together with link sharing (Decision 8).

**Requirements for `bayan-mls` and the server.**

1. Joining from a Welcome is one storage transaction. OpenMLS deletes the key package's private keys before it has validated the rest of the Welcome, so a failed join must be rolled back; otherwise a server could make a newcomer's Welcome unusable by sending a bad tree.
2. OpenMLS's stored state can change format between versions without any version signal: from 0.8.1 to 0.9.0 the stored numbers of GREASE values and custom extension, credential and proposal types changed for compact binary encodings, while OpenMLS's storage version number stayed the same (JSON storage was unaffected, and a state saved by 0.8.1 kept working in 0.9.0). `bayan-mls` versions its own stored data, keeps stored fixtures from every released version, tests loading them in CI, and upgrades OpenMLS only together with a migration step whenever those fixtures show one is needed.
3. Devices keep at most one past epoch's keys: OpenMLS 0.9 rewrites the members of every kept epoch with each update, so at 1,000 hybrid members each kept epoch adds about 25 ms to every update in the browser and 4.4 MiB to the stored state.
4. Stored state uses a compact binary encoding, and on the web an IndexedDB storage provider; both are encrypted at rest (SEC-11). OpenMLS ships only an in-memory provider that stores JSON text and one for SQLite.
5. The members and roles of each epoch are cached, not rebuilt for every update.
6. A recovery for commits that the server accepts but the members refuse (see Consequences): two-phase acceptance at the server as the direction, with an owner's move to a new group that may leave users out as the manual last resort. SRV-003 designs the details; SRV-103 and `bayan-mls` build it by the time collaboration ships in Phase 3 (nothing of it is needed earlier).

**Consequences.** The external audit before collaboration leaves beta (Decision 12, SEC-08) also covers the young post-quantum crates OpenMLS uses (RustCrypto's `ml-kem` 0.3 and `x-wing` 0.1), for which no third-party audit was found. The threat model (SRV-003) records what the validator's design lets the server see and do: each group's members and their roles, who commits and when, and the sizes and timing of updates and snapshots; it can withhold, delay or reorder messages and split a group, but cannot read, forge or alter them.

Members, not only the server, can split or stall a group. The server cannot check the parts of a commit that are keyed with the epoch's secrets (its membership and confirmation tags, and the path secrets it encrypts to the other members), so any member, a viewer included, can send a commit that the server accepts and every other member refuses. The server then follows the group into an epoch the members never reach and refuses all their later commits, including the owner's removal of that member; nothing is read or forged, but the group can no longer change. The spike documents and tests this limitation without a fix. The spike's report weighs three recovery options that need no cryptography beyond MLS: two-phase acceptance at the server, which keeps the previous epoch's public state until a device of another user confirms the new epoch and otherwise drops the commit and quarantines its sender; MLS's resync external commits, by which each stuck member rejoins at the server's epoch; and an owner's move to a new group that may leave users out. The owner chose the first as the direction and the third as the manual last resort (requirement 6).

## Amendment 2026-10-17: details in ADR-0029 and ADR-0030

Decided by the owner on 2026-10-17 during SRV-003 ([BayanDocs/docs pull request 42](https://github.com/BayanDocs/docs/pull/42), which proposed both ADRs on 2026-10-14), answering the open questions of that pull request. The threat model v1 found four problems in this ADR's design as amended on 2026-10-07, and two new ADRs fix them; where they differ from this ADR, they apply:

- [ADR-0029](0029-identity-devices-and-recovery.md) makes Decisions 6 and 7 concrete: three signing keys per account, device approval authenticated out of band, a generated recovery kit, a key backup and opt-in passkey unlock. It changes design detail 3 of the amendment of 2026-10-07 in two points: groups accept resyncs and recovery joins, which are MLS external commits, and the group context requires ADR-0029's credential type instead of basic credentials.
- [ADR-0030](0030-commit-acceptance-and-group-repair.md) gives the details of requirement 6 of that amendment, two-phase acceptance, with three departures from the direction the owner chose on 2026-10-09: owners' commits take effect at once, a commit that nobody checks within 72 hours is dropped without quarantine, and quarantine covers the sender's account. It also adds leave requests, which the server accepts from every role, viewers included, as the one exception to design detail 3's refusal of viewers' messages, a version of the role policy and catch-up after a server restore, and confirms design detail 3's decision that the server is not told whether an update is an edit or a comment.

## Amendment 2027-01-02: a device sends only its own changes

**Status: Proposed** by the planning session of SENDER-BINDING on 2027-01-02. It answers the second part of finding [M2](../plan/reviews/2026-10-27.md#m2-the-crdt-adapter-does-not-guard-every-path-that-untrusted-bytes-take) of the architecture review of 2026-10-27, and has to be accepted before anyone builds on it.

**Context.** MLS proves which device sent an update, and clients check its user's role (decision 5), but nothing checks whose changes the update holds. Each change names the editing *session* that made it (Loro's peer ID) and its number in that session. So a member who may edit (an *editor*) or only comment could send changes under another member's session. We tried it with the version of Loro that bayan-core pins: a forged change that takes another member's next number keeps the real change out of the other copies, which then differ for good.

**Decision.**

1. **A session belongs to one device.** Each opening of a document starts a new one, also in a second tab, after a crash or from a copied profile. Its identifier is the first 64 bits of a SHA-256 hash (from the MLS provider, whatever the group's suite) in the form of RFC 9420 §5.2, over a label of our own, the device's public key and a *seed* of 16 random bytes. IPv6's cryptographically generated addresses rest on the same idea (RFC 3972). A session ends with the device's key. Without a sign-in there is no key, so the identifier is random, and the changes reach others only in the first snapshot.
2. **An update holds only changes of its sender's session** and carries the seed. Before importing it, every receiver computes the identifier from the seed and the key that MLS verified, and refuses an update with changes of any other session. In bayan-core, `bayan-mls` names the sender, `bayan-sync` checks, and `bayan-crdt` lets in only the session it is given.
3. **All copies decide alike.** History is trimmed, and by default a newcomer's snapshot has none ([ADR-0008](0008-crdt-engine-and-local-first.md), decision 6; design detail 2 of 2026-10-07), so a copy that began with one cannot place a change that builds on the missing part, while an older copy can. Whether an update counts therefore follows only from the update, its sender and the server's numbered list of messages, never from what one copy holds:
   - It counts as a whole or not at all. The first change with a number in its session stays, and a repeated one alters nothing.
   - It may change only what exists in the version it builds on, and every copy refuses any other.
   - Its sender's role is judged in the epoch it was sent in and at its place in the list, not when a copy reads it.
   - It waits while something it builds on is missing or was refused. How long follows from the list, too.
   - An editor's message moves the *trim point*, the version up to which copies may trim their history. After that message in the list, an update that builds on something older is refused. What counted before still counts.

   Limits that refuse updates are such rules, too: they count, never measure, and are the same natively and in WebAssembly. A group uses one version of all these rules, as with the role policy ([ADR-0030](0030-commit-acceptance-and-group-repair.md), decision 8), and our own code applies them before Loro imports anything. A copy that joined too late to read an update, cannot tell whether it counts, cannot place it, runs out of memory or crashes has refused nothing: it loads a newer snapshot, and until then shows that changes are missing.
4. **Other devices' changes travel in an editor's snapshot.** A device sends only its own, also when it sends them again. What cannot come in as it was made comes in as new edits of whoever brings it: the history in a file merged into a shared document (COL-12), and offline edits that are too old or were made under an earlier key.
5. **Snapshots can be checked.** A snapshot is the word of the editor who made it. The review accepts that risk, but it reaches everyone who loads one or later starts from such a copy. So the message with a snapshot's key also names the last message that it holds, the document's version there, and a SHA-256 *digest* of the content, read in a way that is the same in every copy. Whoever loads the snapshot checks the digest, and the others can compare it with their own copies. That finds false snapshots, a server that shows members different orders, and defects in our own code. A difference never decides who is right: the app shows it, an owner decides, and nobody loses text without being told.
6. **After a refusal,** nothing of the update stays in the document. If no honest app would have sent it, the members see which person and device did, without its content, and an owner can remove them. People whose own edits are refused are told, keep them, and can bring them in as new ones while their role allows it.

**What this reveals.** Nothing new to the server: updates grow by 16 bytes, and the new messages look like updates. Whoever has the document sees which changes share a session, for as long as it exists. Only members who received the updates know whose session it was.

**What remains.**

- **False snapshots,** until somebody compares them.
- **Hits.** Loro's identifiers have 64 bits. Finding a seed that hits one certain session takes about 2⁶⁴ tries, and any one of 10,000 about 2⁵¹, which graphics cards can do. The copies still stay alike, but the attacker can write on in that session, and its owner's next change is refused. So a session never proves who wrote something: the author is the sender that MLS verified. RFC 3972 §7.2 shows how to make the search dearer, if the external review asks for it.
- **A server that shows members different orders** can make copies differ: around the trim point or a change of roles, or together with a member who sends two versions of one change. Comparing finds it.
- **An editor who moves the trim point too far** keeps out edits that were made offline or are still on their way.

**Who builds it.** [SRV-104](../workpackages/phase-1/server.md#srv-104--sync-protocol-specification-v1-and-reference-client) settles the messages, who may move the trim point and how far, and how the result depends on the server's order as little as possible. No package imports other people's changes before every rule of item 3 is checked.

**Options considered.**

- **Leave it as it is:** free, and an editor can spoil a document anyway. But everyone sees that, knows who did it and can repair it. Nobody notices that copies differ, because nothing compares them, and even a commenter could keep an editor's text out of the others.
- **One session for each device, for good:** no seed. But a profile that exists twice or lost its last changes would use a number twice.
- **The first device seen with a session owns it:** no hits, undo lasts through the first sharing, and it fits item 3. But every copy and snapshot would carry a table of sessions and devices for good. The hash needs no table, also after a false snapshot, a restore or a move, and before anything is shared.
- **A signature on every change:** members could pass on each other's changes. But a snapshot has no history by default (T10), and each change would carry 64 bytes more and prove its author to everyone who gets the document. It can still come later.

**Consequences.**

- As long as the server shows everyone the same list, no update can make copies differ (COL-01).
- Checking the session takes about 1% of the import of a keystroke natively and 2% in WebAssembly. What item 3's other rules cost is not measured yet. Comparing a document of 500 pages takes at most about 0.4 s natively and 0.6 s in WebAssembly. Each session with a change adds 30 to 70 bytes to the document for good.
- Undo ends with a session, for example when somebody signs in only to share a document.
