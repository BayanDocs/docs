# Phase 1 — Faithful Viewer: core work packages (drafts)

**Status: Draft**, except CORE-131, CORE-101 and CORE-132, which are Ready and have [briefs of their own](#core-101--document-model-v1). The drafts are scoped and ordered but will be refined into individual Ready briefs (using [TEMPLATE.md](../TEMPLATE.md)) at the Phase-0 gate, because the spikes (CORE-003, CORE-004, LAB-005, DESK-002, WEB-002, SRV-002) may change them. That reason does not hold for the three Ready ones: the work that could change them is Done, and they need nothing from the Word reference machine, so they need not wait for the gate, which may still change them. All are in bayan-core; attach bayan-core and docs.

Phase-1 goal: open common `.docx` files and lay them out like Word, render them identically everywhere, export PDF, and re-save losslessly. See [plan/04-roadmap.md](../../plan/04-roadmap.md#phase-1--faithful-viewer) for exit criteria.

**Critical path:** CORE-131 → CORE-101 → CORE-102/103/105 → CORE-108 → CORE-110/111/112 → CORE-113 → CORE-115/116 → CORE-121 → CORE-125. CORE-132 follows CORE-101, and CORE-108 needs it.

## Model and import

### CORE-101 — Document model v1
This draft became three Ready briefs, which are carried out in this order:

- **[CORE-131](CORE-131-safe-import-of-other-peoples-changes.md)** (M): every way in which other people's changes reach `bayan-crdt` gets the same guard, before the model builds on that crate's interface.
- **[CORE-101](CORE-101-document-model-v1-stored-form.md)** (L): part 1 of the model, with every entity, the stored form and normalization. The DOCX import builds on it.
- **[CORE-132](CORE-132-document-model-v1-changes-and-speed.md)** (L): part 2, with change sets, derived views, and fast updates and undo. The style cascade, pagination, the viewing interface and the accessibility tree build on it.

### CORE-102 — DOCX import: body content
- **Size:** L · **Depends on:** CORE-101, CORE-005, CORE-006 · **Decisions:** ADR-0007, ADR-0018
- **Scope:** paragraphs, runs and every run-content element; text sanitization (WBN-0011); hyperlinks; bookmarks; complex and simple fields; inline and block content controls; revision containers; comment anchors; custom XML and smart-tag elements (preserved); unknown content preserved; source spans; `lastRenderedPageBreak` diagnostics table.
- **Exit evidence:** every public-corpus document imports without error; preservation tests; fuzz target running in CI.

### CORE-103 — DOCX import: styles, defaults, theme, settings, fonts
- **Size:** M · **Depends on:** CORE-101, CORE-006
- **Scope:** `styles.xml` (document defaults, latent styles, all style types), theme, `settings.xml` as typed fields for everything layout-affecting (including every compatibility option) plus preserved remainder, `fontTable.xml` with embedded-font de-obfuscation, web settings preserved.
- **Exit evidence:** list of typed settings versus the standard; round-trip tests.

### CORE-104 — DOCX import: numbering
- **Size:** S · **Depends on:** CORE-101, CORE-006
- **Scope:** abstract numbering, instances, level overrides, picture bullets, numbering styles.

### CORE-105 — DOCX import: tables, sections, headers and footers, notes, comments
- **Size:** M · **Depends on:** CORE-102
- **Scope:** all table, row and cell properties and merges; section properties; header and footer parts and their references; footnotes and endnotes including separator notes; comments with their extension parts (threads, done state, durable IDs, people).

### CORE-106 — DOCX import: drawings
- **Size:** L · **Depends on:** CORE-102
- **Scope:** DrawingML inline and anchored objects (pictures, shapes, groups, canvases, text boxes); legacy VML mapped to the same objects with originals preserved; `mc:AlternateContent` policy; charts, SmartArt, OLE objects and ink as objects with their caches and preview images; content-addressed media store.

### CORE-107 — Lossless export and verbatim pass-through
- **Size:** L · **Depends on:** CORE-102…CORE-106 · **Decisions:** ADR-0004 (Tier B), ADR-0018
- **Scope:** OOXML writer from the model; raw copy of untouched parts; verbatim untouched paragraphs and tables from source spans; regeneration of dirty elements with preserved children; namespace management; identifier uniqueness.
- **Exit evidence:** Tier B gate passing on the public corpus; Word re-open check via LAB-108.

### CORE-108 — Style cascade engine
- **Size:** M · **Depends on:** CORE-103, CORE-104, CORE-132
- **Scope:** effective run, paragraph, table, row and cell properties from defaults, table styles (with conditional formatting and table look), numbering, paragraph and character styles and direct formatting; toggle-property semantics; theme fonts and colors; caching and incremental invalidation.

### CORE-109 — Numbering engine
- **Size:** M · **Depends on:** CORE-108
- **Scope:** list labels for every number format Word supports (including ordinal and cardinal text in the main languages, alphabetic systems for Hebrew and Arabic, East Asian counting systems), restart and override logic, legal numbering, level text, suffixes, bullets through the symbol-font mapping.

## Text and fonts

### CORE-110 — Font system v1
- **Size:** M · **Depends on:** CORE-008, CORE-103 · **Decisions:** ADR-0010
- **Scope:** bundled library from CORE-008; resolution order; host font provider; embedded fonts; font hashing and reporting; machine-dependence flags; per-script fallback chains; caches.

### CORE-111 — Text pipeline v1
- **Size:** L · **Depends on:** CORE-003, CORE-110, LAB-005 · **Decisions:** ADR-0009
- **Scope:** itemization by Word's font slots (ASCII, high ANSI, East Asian, complex script) and hint rules; shaping cache; the Word measurement model from WBN-0001 to WBN-0003 and later notes; OpenType features applied as Word applies them.

### CORE-112 — Line breaking, justification, tabs and bidi
- **Size:** L · **Depends on:** CORE-111, LAB-102
- **Scope:** Word-tailored line breaking; East Asian rules; automatic spacing between Asian and Latin text; justification modes; tab stops of every kind with leaders and positional tabs; bidirectional reordering; WBN-0004 to WBN-0006.

## Layout

### CORE-113 — Paragraph layout and pagination core
- **Size:** L · **Depends on:** CORE-112, CORE-108, CORE-132
- **Scope:** indents, spacing (including contextual and automatic spacing), line spacing, borders and shading with merging, drop caps and frames; keep-with-next, keep-lines-together, widow and orphan control; page and column flow; **incremental re-pagination** that stops when page boundaries realign; layout tree in BLU; `bayan-cli` layout JSON dump for the lab.

### CORE-114 — Headers, footers and page numbering
- **Size:** M · **Depends on:** CORE-113
- **Scope:** first, even and default headers and footers with inheritance across sections; header and footer growth into the body; page number formats and restarts; watermarks.

### CORE-115 — Table layout v1
- **Size:** L · **Depends on:** CORE-113, LAB-103
- **Scope:** fixed layout and the autofit algorithm (WBN-0007); cell margins and spacing; border conflict resolution; merges; row height rules; rows splitting across pages; repeated header rows; nested and floating tables; right-to-left tables; cell text direction and vertical alignment.

### CORE-116 — Floating objects and text wrapping
- **Size:** L · **Depends on:** CORE-113, LAB-104
- **Scope:** anchor positioning for every reference frame; wrap modes and polygons; z-order and overlap; layout in table cells; positioned paragraphs and frames; WBN-0008.

### CORE-117 — Footnotes and endnotes layout
- **Size:** M · **Depends on:** CORE-113, LAB-105
- **Scope:** placement, separators and continuation, numbering formats and restarts, endnotes at section or document end; interaction with pagination (WBN-0009).

### CORE-118 — Columns and section breaks
- **Size:** M · **Depends on:** CORE-113
- **Scope:** equal and unequal columns, separators, column breaks, column balancing at continuous section breaks, section break types including even and odd pages.

### CORE-119 — Fields v1
- **Size:** M · **Depends on:** CORE-113
- **Scope:** field-code parser with all switches; evaluation of page, date, document-information and sequence fields; cached results for everything else; table-of-contents display from cached results; external and active fields never refreshed (CORE-130).

### CORE-120 — Comments and tracked-changes display
- **Size:** M · **Depends on:** CORE-113
- **Scope:** inline revision markup; comment indicators; the four markup views (simple, all, none, original). Balloons in the margin follow in Phase 2.

## Rendering and output

### CORE-121 — Display list and reference rasterizer v1
- **Size:** L · **Depends on:** CORE-003, CORE-113 · **Decisions:** ADR-0011
- **Scope:** production `bayan-render` and `bayan-raster` from the spike; every border style; tiling and caching; interactive mode if recommended by CORE-003; `bayan-cli` PNG rendering.

### CORE-122 — Images and DrawingML rendering v1
- **Size:** L · **Depends on:** CORE-106, CORE-121
- **Scope:** pure-Rust image decoders with limits; all preset geometries; fills (solid, gradient, pattern, picture); lines and arrowheads; basic effects; text in shapes; SVG through resvg.

### CORE-123 — EMF, WMF and EMF+ renderer
- **Size:** L · **Depends on:** CORE-121
- **Scope:** evaluate existing pure-Rust crates (for example emfsdk, emf-core/wmf-core); contribute upstream or write our own; render to the display list; fuzzing.

### CORE-124 — PDF export v1
- **Size:** M · **Depends on:** CORE-121 · **Decisions:** ADR-0011
- **Scope:** krilla-based export with subset fonts, links, outline from headings, metadata, basic structure tags; groundwork for PDF/A-2b; `bayan-cli` conversion command; veraPDF syntax validation in CI.

### CORE-125 — Engine API v1 for viewing
- **Size:** L · **Depends on:** CORE-014, CORE-121, CORE-132 · **Decisions:** ADR-0008, ADR-0012
- **Scope:** completes protocol v1, which [CORE-013](../phase-0/CORE-013-protocol-v1-session-keys-and-vectors.md) introduces and [CORE-014](../phase-0/CORE-014-protocol-v1-text-input-clipboard-and-a11y.md) extends ([spec §14](../../specs/engine-protocol.md#14-protocol-v1-the-agreed-changes)), with additive changes only (§9): opening real documents with prompts (passwords later, external content consent), page information, tiles, read-only selection overlays, find, outline, copy as plain text and HTML (`text/html` in `clipboard.copy`, §14.5), accessibility tree, record and replay; published JSON Schema, TypeScript declarations and conformance vectors (§15); first tagged core release consumed by both shells.
- **Protocol questions** that the shells' recovery work (FU-7 and FU-8) and the architecture reviews' findings [H5](../../plan/reviews/2026-10-27.md#h5-the-engine-protocol-leaves-behavior-to-the-shells-and-they-already-decide-differently) and [H8](../../plan/reviews/2026-11-20.md#h8-the-shells-keep-diverging-while-the-protocol-work-of-h5-waits) recorded. The planning session PLAN-PROTO answered all of them on 2026-11-21 in spec §14, and CORE-013, CORE-014 and the shells' work packages carry the answers out:
  - **Accessibility trees deeper than 64 levels:** answered. The limit is part of the protocol, and the engine keeps it by appending the text below level 64 to the node at level 64, line by line, so that no text is lost; shells treat a deeper tree as a protocol violation (§14.7).
  - **Restarting after a protocol violation:** answered. A message from the engine that breaks the protocol, and a refused `hello`, end the shell's use of the engine without a restart, because a restart would run the same code again; after `unsupported_protocol_version` the shell shows the update prompt that §5 asks for, which neither shell showed. An error in the reply to another request, such as a refused `view.set`, ends nothing (§14.1 items 3–5).
  - **A length limit for the engine's version string:** answered. `engine_version` is at most 64 ASCII characters, which the engine guarantees (§14.1 item 6).
  - **A node limit for the web's accessibility mirror:** answered. One message holds at most 200,000 nodes; the engine leaves out the children of some nodes instead of cutting text off, and shells load them with `query.a11y` when they need them (§14.7).
  - **The differences that H8 found unrecorded:** answered. Ctrl+=, Ctrl+− and Ctrl+0 reach the engine only when the manifest binds them, and on the web never, where they stay the browser's page zoom (§14.3); both shells check `v` on every message (§14.1 item 1); and the update prompt is item 3 of §14.1.
- **Before it links `bayan-crdt` into the engine,** which no earlier work package does:
  - **The condition from the review of [bayan-core#65](https://github.com/BayanDocs/bayan-core/pull/65)** must be met, in the words of that pull request: "Before a work package links bayan-crdt into the engine, or anything that ships links Loro, one of two things must hold: Loro is at a release with the import hardening of 1.20 and 1.21, among them loro-dev/loro#1349. Or bayan-crdt bounds Loro's decoder allocations itself." CORE-131 builds no such bound.
  - **The check of the engine module's imports** ([M1 of the review of 2026-10-27](../../plan/reviews/2026-10-27.md#m1-conditions-from-adr-amendments-and-the-core-004-report-are-missing-from-the-phase-1-drafts)) will fail on the imports of Loro's two calls that ADR-0012 accepts, its randomness and its clock ([amendment of 2026-10-08](../../adr/0012-engine-boundary.md#amendment-2026-10-08-loros-randomness-and-clock-a-temporary-exception)). This work package adds them to `WASM_IMPORTS` in bayan-core's `xtask/src/artifacts.rs`, each with its reason; any other import still fails the check.
- **Still open, for this work package:** which side scrolls the view when keys move the caret out of it, for example PageDown while selecting (§14.9). Recommendation: a flag on `overlay.update` with which the engine asks the shell to bring the caret into view. And the clipboard's formats once `text/html` comes (§14.9): before it lists `text/html` for copying, whether `welcome` names the formats that the engine writes apart from those it reads, and how the desktop exchanges HTML on Windows and macOS, where Qt changes `text/html` on its way. Recommendation for the lists: one for the formats that the engine reads and one for those it writes ([bayan-web#27](https://github.com/BayanDocs/bayan-web/pull/27), follow-up 5).

### CORE-126 — Equation (OMML) rendering v1
- **Size:** L · **Depends on:** CORE-111, CORE-121
- **Scope:** OpenType MATH-table-based layout of OMML structures with the interim open math font; documented fidelity limits (Cambria Math gap).

### CORE-127 — Chart and SmartArt rendering v1
- **Size:** L · **Depends on:** CORE-122
- **Scope:** bar, column, line, pie, area, scatter and combination charts from cached data; SmartArt from Word's stored drawing cache.

### CORE-128 — Accessibility tree v1
- **Size:** M · **Depends on:** CORE-113, CORE-014, CORE-132 · **Decisions:** ADR-0020
- **Scope:** `bayan-a11y`: headings, paragraphs, lists, tables with headers, links, images with alternative text, comments and revisions, reading order, incremental updates; within the protocol's limits, with language, direction, line starts and the selection ([spec §14.7](../../specs/engine-protocol.md#147-accessibility-trees-limits-and-content)); and how the text of one node that is larger than a message is split (§14.9).

## Quality and security

### CORE-129 — Performance and memory budgets
- **Size:** M · **Depends on:** CORE-113, CORE-121
- **Scope:** reference document set; benchmarks for PERF-02, PERF-03, PERF-05 and PERF-06; incremental-layout hardening; nightly performance gate with stored baselines.

### CORE-130 — Active-content blocking and malicious-sample suite
- **Size:** M · **Depends on:** CORE-102, CORE-106 · **Decisions:** ADR-0023
- **Scope:** detection and blocking of every vector in the plan's document-borne threat table; consent prompts through the protocol; a synthetic malicious-sample corpus run in CI.
