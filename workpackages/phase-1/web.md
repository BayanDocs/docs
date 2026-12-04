# Phase 1 — Faithful Viewer: web work packages (drafts)

**Status: Draft**, refined at the Phase-0 gate. All in bayan-web; attach bayan-web and docs (bayan-core read-only).

### WEB-101 — Viewer application
- **Size:** L · **Depends on:** WEB-002, WEB-005, CORE-125 · **Decisions:** ADR-0014, ADR-0019
- **Scope:** open local files (drag and drop, file picker, File System Access where available); engine worker; tile compositor with caching; page views and zoom; navigation pane; find; print and PDF export; consent prompts; interface strings through the engine; themes; responsive layout for tablets and phones (viewing).
- **Exit evidence:** Playwright end-to-end tests over public-corpus documents in three engines; bundle and performance budgets.
- **Note (2026-12-04):** this work package or WEB-102, whichever first needs the text position under a point (here for dropping at a point, there for the mirror under a finger), makes the first call of `query.hit` (`DocumentController.hitAt`) and adds its end-to-end tests: both halves of a character in an English and an Arabic paragraph, in Chromium, Firefox and WebKit, for which `tests/unit/hit-test.test.ts` stands in until then ([bayan-web#27](https://github.com/BayanDocs/bayan-web/pull/27), follow-up 2).

### WEB-102 — Accessibility mirror v1
- **Size:** L · **Depends on:** WEB-002, WEB-005, CORE-128 · **Decisions:** ADR-0020
- **Scope:** production accessibility DOM mirror from the real tree, with caret and selection sync; screen-reader navigation by headings, lists and tables; keyboard-only operation; axe checks in CI; manual screen-reader scripts.
- **Note (2026-12-04):** if WEB-101 has not called `query.hit` yet, this work package does, as WEB-101's note says. The mirror also needs line breaks for scripts that do not put spaces between words: WEB-005's mirror breaks a line only where the engine's line starts after white space, so that a break never splits what a screen reader reads as a word, and so puts no break at all in Chinese, Japanese or Thai, whose lines start mid-text; it could break at the word boundaries of `Intl.Segmenter`, which all three browser engines have, where there is no white space ([bayan-web#27](https://github.com/BayanDocs/bayan-web/pull/27), follow-ups 2 and 3).

### WEB-103 — PWA, offline and deployment
- **Size:** M · **Depends on:** WEB-101 · **Decisions:** ADR-0014, ADR-0026
- **Scope:** installable PWA with a hand-written service worker; offline viewing of local files; lazy font loading with integrity hashes; static-site deployment (a public demo on GitHub Pages) and a container image serving the app with the full security-header set; Subresource Integrity enforced; a "Source code" link to the exact source of the running version, configurable by operators (OPS-08).
