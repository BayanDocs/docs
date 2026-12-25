# CORE-015: Fuzzing as a required check — every pull request and the merge queue, three new targets, a formatted and linted fuzz workspace

| Field | Value |
|---|---|
| Phase | 0 — Bedrock |
| Stream | SECURITY / LAB |
| Repository | bayan-core (`.github/workflows/fuzz.yml`, `fuzz/`, `xtask/src/verify.rs`, `AGENTS.md`) |
| Attach to session | `bayan-core` with push access; `docs` to read this brief, the ADRs and the review (this work package changes nothing in `docs`) |
| Size | M |
| Depends on | CORE-002, CORE-010, CORE-011, LAB-003, LAB-004 (all Done) |
| Unblocks | The required check `Fuzzing` in the ruleset of bayan-core's `main` (a docs pull request after this work package, then the owner: see [The required check](#the-required-check)); LAB-106, whose comparison on every pull request is then fuzzed |
| Status | Kept in the [work package index](../README.md) |
| Requirements | SEC-07, SEC-05, REL-05, FID-04 |
| Decisions | ADR-0006 (decisions 5 and 6), ADR-0017 (with its amendment of 2026-10-08, libFuzzer's license), ADR-0025 (decisions 4 and 6), ADR-0008 (its note of 2026-11-11, for `crdt_import` only) |
| Specs | [threat-model.md §11](../../specs/threat-model.md#11-principal-threats) (T1, T3, T16); [fidelity-lab.md §6](../../specs/fidelity-lab.md#6-comparison-and-metrics) |

## Context

*Fuzzing* feeds a parser millions of random and mutated inputs to find crashes, hangs and runaway memory. A *fuzz target* is the small program that hands each input to the code under test and checks what comes back. bayan-core keeps its targets in `fuzz/`, a Cargo workspace of their own that cargo-fuzz builds on a pinned nightly toolchain with AddressSanitizer (a compiler option that stops the program at the first memory error), and `.github/workflows/fuzz.yml` runs them with `fuzz/ci.py`, which holds each target's settings in `TARGETS`. The architecture review of 2026-10-27 found that fuzzing never ran in CI ([H2](../../plan/reviews/2026-10-27.md#h2-fuzzing-never-runs-in-ci-and-four-kinds-of-untrusted-input-have-no-fuzz-target)); bayan-core#21, CORE-010 and CORE-011 fixed most of it. The review of 2026-11-20 lists what is left as finding [L13](../../plan/reviews/2026-11-20.md#l13-fuzzing-the-remaining-gaps), which this work package fixes.

### What is there today

Checked on bayan-core's `main` at [`5d1446a`](https://github.com/BayanDocs/bayan-core/tree/5d1446a752f256c2da3feaba1b31fc4f9d967815) (2026-12-25):

- **Eighteen targets**, listed in [`fuzz/README.md`](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/fuzz/README.md). Seventeen are fuzzed by the automatic runs. `crdt_import` is *parked*: CI builds it and runs the tests of its harness, but the automatic runs leave it out, as [ADR-0008's note of 2026-11-11](../../adr/0008-crdt-engine-and-local-first.md#note-2026-11-11-the-import-path-is-fuzzed-by-hand-only-while-crdt_import-is-parked) records. It stays parked (see [Out of scope](#out-of-scope)).
- **When the workflow runs.** On a pull request that changes a path of its filter ([fuzz.yml:11](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/.github/workflows/fuzz.yml#L11-L29)): the eight crates that the targets build from folders of the repository (bayan-opc, bayan-xml, bayan-units, bayan-engine, bayan-crdt, bayan-lab, bayan-lab-layout and bayan-lab-compare), `fuzz/`, the root `Cargo.toml`, `.cargo/` and the workflow itself; every night at 02:23 UTC; and on demand. It does not run in the merge queue, and it is not a required check, because the filter skips it on most pull requests ([fuzz.yml:5](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/.github/workflows/fuzz.yml#L5)).
- **How long it takes.** `ci.py` runs four targets at a time, the longest first. Each target runs for its *share* of `FUZZ_SECONDS`: one share for most, two for the two default-limits targets. The eighteen targets, the parked one included because it will come back, hold 20 shares, and five *rounds* of four hold exactly 20, so every target has had its time after five rounds: 12.5 minutes at 150 seconds a share on a pull request, 75 minutes at 15 minutes a share at night ([fuzz.yml:51](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/.github/workflows/fuzz.yml#L51-L52)). A pull request's run takes about 25 minutes in all: the checkout, the toolchains and the supply-chain checks, building every target with AddressSanitizer (about four minutes since CORE-010) and the tests of the targets' harness (about two) come on top. `fuzz/test_ci.py` checks that the job's timeouts, 40 minutes on a pull request and 120 at night ([fuzz.yml:59](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/.github/workflows/fuzz.yml#L59)), leave every target its full time, counting 15 and 30 minutes for everything but the fuzzing ([test_ci.py:306](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/fuzz/test_ci.py#L306-L379)). The next target needs a sixth round.
- **The rules it keeps**, which this work package keeps too:
  1. Before anything of the fuzz workspace is fetched or built, the job runs the gate's supply-chain checks, `cargo xtask check-exact-pins` and `cargo xtask check-lockfile-age`, on a checkout of the full history (bayan-core#22). The xtask test `every_job_that_builds_runs_the_supply_chain_checks_first` holds every job that builds to that: each check a step of its own, without a condition and not allowed to fail, before anything that builds ([verify.rs:1303](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/xtask/src/verify.rs#L1303)).
  2. The job may only read the repository (`contents: read`), and keeps no credentials after the checkout.
  3. Only scheduled and manual runs in which every target passed minimize the corpus (the inputs that reached new code, from which the next run starts) and save it in the Actions cache; a pull request only reads it (the xtask test `the_fuzz_workflow_saves_no_corpus_from_a_failed_run`, [verify.rs:1332](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/xtask/src/verify.rs#L1332)).
  4. Of a target that fails, the job log, an annotation and the job summary show only its name and the kind of failure (crash, timeout, out of memory or leak). No step uploads an input that failed or a log, and `ci.py` prints no target's log, because libFuzzer writes the input into it, and an input that mutation made fail is a working proof of concept, possibly of an undisclosed vulnerability in another project's code (FU-6; `fuzz/README.md`, "When a run fails").

### What L13 found, and what is still true

1. **Not every pull request, not the merge queue, not required.** A workflow that a path filter skips never starts, so its check never reports, and a ruleset that required it would make such pull requests wait forever. A workflow with a required check must also run on `merge_group` ([AGENTS.md, workflow conventions](../../AGENTS.md#workflow-conventions)), which the xtask test `the_workflows_with_required_checks_run_in_the_merge_queue` enforces for every workflow that runs on every pull request ([verify.rs:1422](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/xtask/src/verify.rs#L1422)). So a pull request that breaks a target can still merge with the fuzzing job red; `fuzz/README.md` only asks people to look at it before merging.
2. **Parsers without a target.** bayan-units' eight parsers of OOXML measurements ([ooxml.rs:42](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/crates/bayan-units/src/ooxml.rs#L42-L111)), with the rounding of what `parse_universal_measure` reads ([ooxml.rs:206](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/crates/bayan-units/src/ooxml.rs#L206-L231)), have property tests only. bayan-lab-layout's layout JSON reader, `Layout::from_json` ([layout.rs:403](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/lab/bayan-lab-layout/src/layout.rs#L403-L407)), and bayan-lab-compare's comparison of two layouts, `metrics::compare` ([metrics.rs:269](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/lab/bayan-lab-compare/src/metrics.rs#L269)), have none, although the comparison will read files that come from the Word reference machine (LAB-002) and LAB-106 will run it on every bayan-core pull request. Today `pdf_extract` reads back only the JSON that the PDF extractor itself writes, and of bayan-lab-compare only the hint reader is fuzzed, by `docx_hints`.
3. **The fuzz workspace is neither formatted nor linted.** Its 4,204 lines of Rust (4,085 when the review counted them) are outside the workspace that `cargo xtask verify` formats and lints ([verify.rs:524](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/xtask/src/verify.rs#L524-L526)), and `fuzz.yml` runs neither. Formatting, and lints with warnings as errors, are gates of every repository ([ADR-0025](../../adr/0025-quality-gates.md) decision 6, [ADR-0006](../../adr/0006-rust-core-and-memory-safety.md) decision 6).

### The decision inside the job

The workflow runs on every pull request, on every *merge group* (the commit that GitHub's merge queue builds from `main` and the pull requests queued ahead, to test before it merges), every night and on demand. One of its steps decides whether a *fuzzed path* changed: a path that can change what the targets build, read or run. If none did, every later step is skipped and the job passes within a few minutes. This is the point of deciding inside the job: a job whose steps a condition skips still runs and reports its result, while a workflow that a path filter skips never reports, and a job that a job-level condition skips reports "skipped", which GitHub counts as passed for a required check ([AGENTS.md, workflow conventions](../../AGENTS.md#workflow-conventions)). If a fuzzed path did change, the job fuzzes as today.

What the step compares:

| Event | Compared | Why |
|---|---|---|
| `pull_request` | the pull request's head with the merge base of its head and its base (`github.event.pull_request.base.sha`) | these are the files that the pull request changes: the "three-dot" comparison that GitHub's own path filters and a pull request's list of changed files make |
| `merge_group` | the merge group's base commit (`github.event.merge_group.base_sha`, the commit it is built on) with its head (`github.event.merge_group.head_sha`, the commit the job checked out) | this is what the merge group adds to `main`, or to the entries ahead of it in the queue |
| `schedule`, `workflow_dispatch` | nothing: these runs always fuzz | they fuzz a branch as a whole |

*Fail closed* means that the step never lets the job skip fuzzing because something went wrong. When it cannot tell, for example because a commit it needs is missing from the checkout, an object ID in the event is not one, a Git command fails, or the commits are not related as the event says they are, it decides to fuzz, and says in the job summary that it could not tell and why. An event that the workflow does not handle fails the job. Only a step that ran to its end and found no fuzzed path among the changed files lets the later steps skip.

The fuzzed paths are those of today's filter, the folders that the seeds come from, and the files that the new lint step reads: every folder from which the targets build a crate, directly or through another (today the eight crates above); every folder outside them that `ci.py seeds` reads (the new targets may add `lab/schema/samples/`); `fuzz/`; the root `Cargo.toml` and `.cargo/`; `.github/workflows/fuzz.yml`; the root `.gitattributes`, which decides the bytes that a checkout writes for the seed files; and, because Clippy will check the fuzz workspace with them, the root `clippy.toml` and `rust-toolchain.toml`. A test keeps the list complete, as `test_the_workflow_runs_when_a_crate_that_the_targets_build_changes` keeps today's filter complete ([test_ci.py:353](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/fuzz/test_ci.py#L353)).

**The settings baseline switches no merge queue on**: `main` requires a branch to be up to date before it merges instead, and the baseline notes that a merge queue would remove the cost of re-running CI after `main` moves but needs every required workflow to run on `merge_group` ([developer/github-settings.md](../../developer/github-settings.md#decisions-built-into-the-baseline)). The workflow runs there all the same, as the workflow conventions require of every workflow with a required check, so that the check works as soon as the owner switches a queue on; until then, its run in the queue cannot be shown.

### The time budget

Three new targets of one share each make 21 targets with 23 shares, which need a sixth round. Six rounds hold 24 shares, so one stays free for the next target (CORE-101 plans more for the CRDT import path).

| | Today | With this work package |
|---|---|---|
| Targets, the parked one counted, and their shares | 18 and 20 | 21 and 23 |
| Rounds of four | 5 | 6 |
| Fuzzing on a pull request, and from now on in the merge queue | 12.5 minutes (150 s a share); none in the merge queue | 15 minutes at 150 s a share, and never less than 12 minutes (120 s a share) |
| Fuzzing at night and on demand | 75 minutes (15 minutes a share) | 90 minutes (15 minutes a share, unchanged) |
| Whole job on a pull request or merge group that changes a fuzzed path | about 25 minutes | at most 30 minutes |
| Whole job on a pull request or merge group that changes none | not run | at most 5 minutes |
| Job timeout: pull request and merge queue, night | 40 and 120 minutes | 40 and about 150 minutes, as the measurements give them |

**The ceiling is 30 minutes** for a pull request's or a merge group's job that fuzzes, from the job's start to its end, and 5 minutes for one that fuzzes nothing. Why 30:

- It allows what this work package adds on top of today's 25 minutes, a sixth round of 2.5 minutes, Clippy on the fuzz workspace and the build of three more targets, and no more.
- Once the check is required, it is on the way to merging for most bayan-core pull requests, because the fuzzed paths cover the parser crates, the engine, the CRDT adapter, the lab and the workspace's build settings. With `main`'s rule that a branch be up to date before merging, every update of such a pull request after `main` moves runs it again, and with the merge queue it runs once more on the merge group, so each extra minute is paid each time.
- 30 minutes leaves 10 below the job's timeout of 40, so that ordinary differences between runners do not turn into timeouts, on which a required check would block.
- The long fuzzing happens at night, at six times a pull request's time a share, and a pull request's run starts from the corpus that the nightly runs saved: a pull request's run is one of the "short fuzz runs" of ADR-0025 decision 4.

If the measured job does not fit at 150 seconds a share, lower `FUZZ_SECONDS` for pull requests and the merge queue, but not below 120 seconds, so that adding targets does not quietly thin out the fuzzing of each; if 120 does not fit either, stop and ask ([Escalate if](#escalate-if)).

**The merge queue gets a pull request's budget**, the same `FUZZ_SECONDS` and timeout: the merge group's commit is the one that lands on `main`, and once the queue is on, its runs replace the re-runs that the up-to-date rule causes today rather than adding to them. A shorter run in the queue is an option for the owner when the queue is switched on, not part of this work package.

**Figures to measure and record**, in the pull request, in the budget paragraph of `fuzz/README.md`, and in the comments above `FUZZ_SECONDS` and `timeout-minutes` in `fuzz.yml` and above `OTHER_MINUTES` in `fuzz/test_ci.py`:

1. On at least two runs of the work package's pull request: the duration of each step (the checkout, the stable toolchain, the two supply-chain checks, the helper's tests, the decision, the nightly toolchain and cargo-fuzz, Clippy, the build, the harness's tests, the seeds, restoring the corpus, the fuzzing) and of the whole job.
2. On the run of AC-3 that fuzzes nothing: the whole job and each step.
3. On one run on demand (`workflow_dispatch`) on the work package's branch, which runs as the nightly runs do: the whole job, the fuzzing, and minimizing and saving the corpus.
4. For each new target, in those runs and in its 30-minute run in the session: executions, executions per second, coverage (edges and features), corpus and peak memory, which the job summary's table already shows.
5. From these, the minutes each kind of run takes besides fuzzing, with the margin that `OTHER_MINUTES` keeps, and the chosen `FUZZ_SECONDS` and timeouts.

### Formatting and lint: where they run

The fuzz workspace is built only on Linux x86-64 in CI, while the gate, `cargo xtask verify`, runs on Linux, Windows and macOS with the pinned stable toolchain. The options weighed:

| Option | For | Against |
|---|---|---|
| A. The gate runs both | one place, and agents see both before every push | Clippy would compile the fuzz workspace on all three systems, running its build scripts (libfuzzer-sys compiles libFuzzer's C++) on Windows and macOS, where the targets never run, and adding minutes to each of the three runs of the gate |
| B. `fuzz.yml` runs both, on the nightly | the toolchain that builds the targets | a formatting slip shows only in CI, never in the gate that agents run; the nightly needs its `clippy` and `rustfmt` components in CI and in the cloud environment, whose setup script would change and need the owner to paste it again, and each month's nightly must have both; a nightly's Clippy also brings lints that are still in development, which change with every monthly move of the nightly |
| C. The gate formats, `fuzz.yml` runs Clippy with the stable toolchain | formatting needs no build and gives the same result on every system, so the gate catches it before every push, with the rustfmt that the rest of the repository uses; Clippy runs where the workspace is built, and is the gate's own Clippy, so all of bayan-core's Rust meets the same lints, with a tool that is already installed in the job and in every session | Clippy's findings in the fuzz workspace show in CI, or when someone runs the README's command; the workspace must compile with the stable toolchain, which it should: it uses no nightly feature (cargo-fuzz adds its flags only when it builds the targets), and its `Cargo.lock` is already resolved with the stable toolchain |
| D. The gate formats, `fuzz.yml` runs Clippy on the nightly | Clippy on the compiler that builds the targets | B's costs of components and of lints in development, for Clippy alone |

This work package does C. If the fuzz workspace turns out not to compile with the stable toolchain, stop and ask; D is the fallback.

### The required check

The job keeps its name, `Fuzzing`, which is the name of the check that GitHub shows on a pull request and that a ruleset (GitHub's current form of branch protection) requires. After this work package merges:

1. a docs pull request adds `"Fuzzing"` to bayan-core's list of required checks in [scripts/github-settings.py](../../scripts/github-settings.py) (`REPOSITORIES`), with a comment that says why it can be required (it runs on every pull request and merge group and skips steps, never the job), and to bayan-core's row of the table in [developer/github-settings.md](../../developer/github-settings.md#rulesets);
2. the owner applies the baseline (`python3 scripts/github-settings.py apply`; [developer/github-settings.md](../../developer/github-settings.md#3-apply), issue [#15](https://github.com/BayanDocs/docs/issues/15)).

Never in another order: until this work package is on `main`, pull requests that change no fuzzed path never get the check, and requiring it would block them. The implementer changes no setting and no file of the docs repository.

## Objective

The fuzzing job runs on every pull request and in the merge queue, fuzzes whenever a fuzzed path changed or it cannot tell, and can therefore be a required check; bayan-units' measurement parsers, the layout JSON reader and the comparison of two layouts have fuzz targets within a time budget that keeps a pull request's wait at most 30 minutes; and the fuzz workspace is formatted and linted like the rest of bayan-core.

## Scope

### In scope

- **Triggers.** `fuzz.yml` runs on `pull_request` without a path filter, on `merge_group` with `types: [checks_requested]`, on its nightly schedule and on `workflow_dispatch`. The job has no job-level condition and no `needs:`. Its concurrency stays as it is: only a newer push to the same pull request cancels a run.
- **The decision**, as [above](#the-decision-inside-the-job), in a step of its own after the supply-chain checks and the helper's tests and before anything else of the fuzz workspace; preferably as a subcommand of `fuzz/ci.py` (standard library only), tested in `fuzz/test_ci.py`. It reads the event from the file that `GITHUB_EVENT_PATH` names, as the shared DCO check does (`.github/dco/check_dco.py`), or takes the commit IDs through `env:`, never with `${{ … }}` inside a script; checks that every object ID is 40 or 64 hexadecimal digits; lists the changed files in a way that counts both sides of a rename or copy and reads every name exactly (for example `git diff --no-renames --name-only -z`); writes its decision as a step output; and writes into the job summary what it compared and what it decided, naming only commit IDs and the entries of its own list that matched, never a file name from the pull request, which could hold text that GitHub reads as a workflow command. Every later step that installs, lints, builds, tests the harness, writes the seeds, restores the corpus or fuzzes runs only if the decision is to fuzz, with a condition that fuzzes for any output but the one exact value that means "nothing to fuzz" (for example `if: steps.<id>.outputs.fuzz != 'false'`), so that a missing or unexpected output fuzzes. The steps that minimize and save the corpus keep their conditions exactly as they are: those already require a scheduled or manual run, in which the decision is always to fuzz, and a fuzzing step that succeeded, which a skipped one has not.
- **The steps that keep running on every run**: the checkout of the full history, the stable toolchain, the two supply-chain checks (without a condition, as today), the tests of `fuzz/test_ci.py`, and the decision.
- **The list of fuzzed paths**, computed from the manifests or checked against them: a test fails when a crate that the targets build from a folder of the repository, directly or through another, or a folder that `ci.py seeds` reads, is missing from it.
- **Three new targets**, each with its settings in `TARGETS` (one share each, unless the measurements give a reason), seeds that `ci.py seeds` writes from public files of the repository only, a dictionary in `fuzz/dictionaries/` where it helps, and a row in both tables of `fuzz/README.md`. The names are suggestions; the pull request explains any other.
  - `ooxml_measures`: every public parser of `bayan_units::ooxml` (`parse_twips`, `parse_emus`, `parse_half_points`, `parse_eighth_points`, `parse_fiftieths_of_a_percent`, `parse_thousandths_of_a_percent`, `parse_angle` and `parse_universal_measure`) on the input as text (attribute values reach them decoded, so an input that is not UTF-8 is left out), and `UniversalMeasure`'s `to_blu`, `to_blu_exact`, `to_units` and `to_units_exact` with every `Rounding` and every `LengthUnit`. Properties besides "no crash, no hang": each integer parser accepts exactly the texts that an independent reading accepts (for example Rust's own `i64` parsing after XML white space is trimmed), and gives that value scaled as its documentation says (to BLU for a length, to the type's own unit for a percentage or an angle), or `OutOfRange` exactly when the scaled value does not fit; for every universal measure it accepts, the rounding modes agree with one another, in BLU and in every unit (`Floor` gives at most what every other mode gives and `Ceiling` at least, the two differ by at most one, and `to_blu_exact` and `to_units_exact` give a value exactly when the two are equal); and for texts short enough for 128-bit integers, the result equals an exact computation. Seeds: integers with signs, leading zeros and the white space that XML allows, the bounds of `i64` and one beyond them, every unit, many decimals, and the near misses that the parsers refuse (`1e3`, `0x10`, `.5in`, `5.in`, `1 pt`, `+1pt`, an empty text).
  - `layout_json`: `Layout::from_json` on the input as text (bayan-lab refuses a file that is not UTF-8 before it reads it, so the target leaves such inputs out). Properties: the same text gives the same result twice; an accepted layout passes `check` again; its `to_json` reads back as the same layout and writes the same bytes again. Seeds: the samples of `lab/schema/samples/` (0.4 to 35 KB as compact JSON, 0.7 to 91 KB as committed) and small layouts that `ci.py` writes, with each kind of field and each rule of `check`, kept and broken; a dictionary of the layout JSON's field names and values.
  - `layout_compare`: `metrics::compare` on two layouts that `Layout::from_json` accepted, both taken from the input (for example two layout JSON texts separated by a NUL byte, which JSON text cannot hold unescaped), with the limits lowered as `docx_hints` lowers its own ([docx_hints.rs:13](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/fuzz/fuzz_targets/docx_hints.rs#L13-L26); the alignment's default `max_work` is 4,000,000,000, [align.rs:49](https://github.com/BayanDocs/bayan-core/blob/5d1446a752f256c2da3feaba1b31fc4f9d967815/lab/bayan-lab-compare/src/align.rs#L49-L50)), so that an input cannot keep it busy for seconds and libFuzzer's timeout catches only work that grows faster than its input. Properties: the same pair gives the same result twice; every count of agreed breaks is at most its total, and the matched text is at most either side's; and a layout compared with itself, when the alignment completes, agrees fully: M1's difference is zero, every break of M2 and M3 agrees, and every distance of M4 is zero. Seeds: pairs that `ci.py` writes from the samples and from small layouts: the same layout twice, a page break moved, a line break moved, a glyph moved, text missing on one side, and a right-to-left line.
- **The time budget** of [above](#the-time-budget): `FUZZ_SECONDS` and `timeout-minutes` for pull requests, the merge queue and the nightly and manual runs; `OTHER_MINUTES` and the budget tests of `fuzz/test_ci.py` for all three; and the comments and the README's budget paragraph that state them.
- **Formatting**: format the fuzz workspace once with the pinned stable rustfmt, in a commit that changes nothing else; then the gate's `fmt` step checks every Rust file of the fuzz workspace too, on all three systems.
- **Lint**: in every run that fuzzes, after the supply-chain checks and before the build, `fuzz.yml` runs Clippy on the fuzz workspace with the pinned stable toolchain and warnings as errors (for example `cargo clippy --manifest-path fuzz/Cargo.toml --all-targets --locked -- -D warnings`), and the workspace is fixed until it passes. Clippy reads the root `clippy.toml` there too. A lint exception is an `#[expect(…, reason = "…")]` written out in full, as in the main workspace, never a `clippy.toml` of the fuzz workspace's own, which the gate's preflight refuses.
- **Documentation in bayan-core**: `fuzz/README.md` (its first paragraph, the two tables, "In CI", the budget paragraph, and the format and lint commands in "Running them" and "Rules"), the comments of `fuzz.yml`, and `AGENTS.md` (the `fuzz/` and `fuzz.yml` rows, the gate's `fmt` step, and the workflows that run on every pull request); and the expected lists of the xtask tests that read the workflows.

### Out of scope

- `crdt_import`: it stays parked, with its entry in `TARGETS`, its reason included, unchanged, and it is counted in the budget as today. Nothing more is written about why it is parked than [ADR-0008's note of 2026-11-11](../../adr/0008-crdt-engine-and-local-first.md#note-2026-11-11-the-import-path-is-fuzzed-by-hand-only-while-crdt_import-is-parked) says. The work on the CRDT import path of review finding [M14](../../plan/reviews/2026-11-20.md#m14-the-crdt-import-path-will-meet-other-peoples-bytes-without-automatic-fuzzing-or-full-guards) belongs to [CORE-101](../phase-1/core.md#core-101--document-model-v1).
- Fuzzing only the targets that a change affects, instead of all or none.
- More runners: splitting the job, larger (paid) runners, ClusterFuzzLite or OSS-Fuzz.
- The nightly runs' time a share, which stays 15 minutes, and a shorter run in the merge queue.
- The main workspace's lint tables (`[workspace.lints]`) for the fuzz workspace: Clippy's default lints with warnings as errors are what this work package adds; more is a follow-up.
- Any GitHub setting (the required checks, the merge queue) and any file of the docs repository: see [The required check](#the-required-check).
- The lab's other readers, such as `Summary::from_json` (the comparison's baseline) and `Manifest::from_json` (the corpus manifest), which read files that the repository commits and which L13 does not name.

## Deliverables

- `.github/workflows/fuzz.yml`: the triggers, the decision step, the conditions of the later steps, the Clippy step, `FUZZ_SECONDS` and `timeout-minutes` for every kind of run, and its comments.
- `fuzz/ci.py` and `fuzz/test_ci.py`: the decision and its tests, the list of fuzzed paths and its test, the new targets' settings and seeds, and budget tests for pull requests, the merge queue and the nightly runs.
- `fuzz/fuzz_targets/` (the three targets), `fuzz/Cargo.toml` (the targets and, for `ooxml_measures`, a path dependency on bayan-units), `fuzz/Cargo.lock` (no new package), `fuzz/dictionaries/` where useful, and `fuzz/src/` if the targets share code that tests should check.
- `xtask/src/verify.rs`: the gate's `fmt` step for the fuzz workspace with a unit test, and the expected list of `the_workflows_with_required_checks_run_in_the_merge_queue`.
- The formatting commit and the Clippy fixes in `fuzz/`.
- `fuzz/README.md` and `AGENTS.md`.
- In the pull request: the measured figures, the 30-minute runs, the links to the demonstration runs, and the check name for the docs pull request.

## Acceptance criteria

- [ ] AC-1 **Triggers.** `fuzz.yml` runs on every pull request without a path filter, on `merge_group` with `types: [checks_requested]`, nightly and on demand; `the_workflows_with_required_checks_run_in_the_merge_queue` lists it; its job, still named `Fuzzing`, has no job-level condition and no `needs:`.
- [ ] AC-2 **The decision, tested.** `fuzz/test_ci.py` shows, with temporary Git repositories and event files: a change in each kind of fuzzed path fuzzes; a change only outside them skips; a file renamed or moved out of a fuzzed folder fuzzes; for a pull request, changes that its base branch made after it branched do not count; for a merge group, the comparison is with its base commit; scheduled and manual runs always fuzz; each failure (a missing commit, an object ID that is not one, a base that is not an ancestor where the event says it is, a Git command that fails, an event file that cannot be read) fuzzes and says why; and an event that the workflow does not handle fails. Another test fails when a crate that the targets build, or a folder that the seeds come from, is missing from the list of fuzzed paths.
- [ ] AC-3 **The decision in CI.** The work package's pull request runs every step and fuzzes every target that is not parked (link). A draft pull request against the work package's branch that changes only a file outside the fuzzed paths (for example bayan-core's `README.md`) shows the job passing within 5 minutes, every step after the decision skipped, and the job summary saying that nothing was fuzzed and why (link; close the draft afterwards). Until a merge queue is switched on (the settings baseline has none), AC-2's tests stand for its runs.
- [ ] AC-4 **The rules kept.** `every_job_that_builds_runs_the_supply_chain_checks_first` passes with `fuzz.yml fuzz` in its list; the job holds only `contents: read`, and its checkout keeps `persist-credentials: false`; `the_fuzz_workflow_saves_no_corpus_from_a_failed_run` passes unchanged, so only scheduled and manual runs that passed save a corpus, and no pull request or merge group does; no step uploads a workflow artifact, or prints `fuzz/artifacts/` or `fuzz/logs/`; the workflow uses no new action and no `${{ … }}` with event data inside a script; and the workflow lint (zizmor and pinact) and CodeQL pass.
- [ ] AC-5 **Failures stay private.** On a test branch on which one new target panics on purpose, the job fails, and its log, annotation and summary name only the target and `crash` (link; then remove the panic, as CORE-010 did).
- [ ] AC-6 **Three new targets.** `ooxml_measures`, `layout_json` and `layout_compare` (or the names the pull request gives them) build with cargo-fuzz on the pinned nightly, check the properties that [In scope](#in-scope) lists for them, have their settings in `TARGETS`, seeds from `ci.py seeds` (public files only) and rows in both tables of `fuzz/README.md`, and run in the pull request's job with their executions and coverage in its summary. `fuzz/Cargo.lock` gains no package.
- [ ] AC-7 **Long runs.** Each new target ran for at least 30 minutes in the session with CI's settings (`python3 -I fuzz/ci.py run <target> --seconds 1800 --seeds fuzz/seeds`) without a failure, with its executions per second, coverage and peak memory in the pull request. A failure is reported privately to the orchestrator, as `fuzz/README.md` ("When a run fails") says, and the pull request says only that a report was made.
- [ ] AC-8 **The budget.** Every target that is not parked gets its full time in every kind of run: the budget tests of `fuzz/test_ci.py` check pull requests, the merge queue and the nightly runs, counting the parked target, with `OTHER_MINUTES` taken from the measured figures plus a margin; `FUZZ_SECONDS` for pull requests and the merge queue is at least 120.
- [ ] AC-9 **The ceiling, measured.** The figures of [The time budget](#the-time-budget) are in the pull request and in `fuzz/README.md`. The longer of two pull-request runs that fuzz took at most 30 minutes, the run of AC-3 at most 5, and the run on demand finished within its timeout.
- [ ] AC-10 **Formatting.** The fuzz workspace is formatted in a commit that changes nothing else; the gate's `fmt` step checks it with the pinned stable rustfmt on all three systems; a unit test of xtask keeps it in that step; and a run of the gate with one line of `fuzz/src/` misformatted fails at that step (its output in the pull request).
- [ ] AC-11 **Lint.** In every run that fuzzes, `fuzz.yml` runs Clippy on the fuzz workspace with the pinned stable toolchain and `-D warnings`, after the supply-chain checks and before the build, and a test keeps that step and its `-D warnings`; the pull request's run shows it passing, and a run on a test branch with one deliberate warning in `fuzz/src/` shows it failing (link). Every lint exception in the fuzz workspace is an `#[expect]` with its reason.
- [ ] AC-12 **`crdt_import` unchanged.** Its entry in `TARGETS` is as it was, and `test_only_crdt_import_may_be_parked_and_only_with_a_reason` passes unchanged.
- [ ] AC-13 **Gates.** `cargo xtask verify` passes; the tests of the harness and of `fuzz/ci.py` pass; every target builds.
- [ ] AC-14 **Documentation and hand-off.** `fuzz/README.md`, the comments of `fuzz.yml` and bayan-core's `AGENTS.md` say that the job runs on every pull request and in the merge queue, decides inside the job whether to fuzz, and becomes a required check once the owner applies the baseline. The pull request's hand-off notes give the check's name for the docs pull request, `Fuzzing`, and what that pull request changes ([The required check](#the-required-check)).

## Verification

In the session, from the root of bayan-core, with the nightly that `FUZZ_TOOLCHAIN` in `fuzz.yml` pins (today `nightly-2026-12-23`):

```sh
cargo xtask verify
cargo clippy --manifest-path fuzz/Cargo.toml --all-targets --locked -- -D warnings
cargo +nightly-2026-12-23 fuzz build --target x86_64-unknown-linux-gnu
cargo +nightly-2026-12-23 test --locked --manifest-path fuzz/Cargo.toml --lib
python3 -I -m unittest discover --start-directory fuzz --pattern 'test_*.py'
python3 -I fuzz/ci.py seeds fuzz/seeds
python3 -I fuzz/ci.py run ooxml_measures layout_json layout_compare --seconds 1800 --seeds fuzz/seeds
```

In CI: the pull request's runs (AC-3, AC-9), the run that fuzzes nothing (AC-3), the run on demand (AC-9), and the failing runs of AC-5 and AC-11.

## Dependencies and conflicts

**Done before it starts.** CORE-002 (bayan-units and its parsers), CORE-010 (the engine's targets and today's budget), CORE-011 (`lab_scan`, which took the last share), LAB-003 (the layout JSON and `pdf_extract`) and LAB-004 (`metrics::compare` and `docx_hints`), and the follow-ups that the rules above come from: FU-4, whose xtask test makes every workflow that runs on every pull request run in the merge queue too (bayan-core#39); FU-6, which keeps failures private (bayan-core#40); FU-29, which runs the supply-chain checks first in every job that builds and gave the xtask tests their reader of the workflows (bayan-core#61); and FU-36's second wave (bayan-core#64).

**In flight or planned, and how they meet this work package:**

- **PY-ISOLATE** ([bayan-core#71](https://github.com/BayanDocs/bayan-core/pull/71) and [docs#86](https://github.com/BayanDocs/docs/pull/86), opened on 2026-12-25) makes it a written rule that Python started from a checkout runs in isolated mode, `python3 -I`, and changes the shared workflows. `fuzz.yml` already starts Python that way, and every call this work package adds must too. It may also change bayan-core's `AGENTS.md` near the lines this work package changes: whichever merges second rebases.
- **LAB-002 part 2** (In progress, waiting for the reference machine) adds `lab/word-harness/` and may change `lab/`, for example the Word side of the layout JSON in bayan-lab-layout, or bayan-lab's safety check, which `lab_scan` fuzzes. A change to the layout JSON's types or to `Layout::check` changes the seeds and properties of `layout_json` and `layout_compare`. Do not run the two on the same files at the same time; if LAB-002 part 2 merges first, build the seeds from the layout JSON as it then is.
- **[LAB-106](../phase-1/lab.md#lab-106--fidelity-gate-activation)** (a Phase-1 draft, after CORE-113) turns on the fidelity gate with stored baselines and runs `metrics::compare` on every pull request. Nothing conflicts today; its brief should name `layout_compare`, and keep the target's limits in step with any limits it adds to the comparison.
- **The monthly dependency session of bayan-core for January 2027** moves `FUZZ_TOOLCHAIN`, cargo-fuzz, `fuzz/Cargo.lock` and the workflow's pins. It must not run at the same time as this work package; whichever merges second rebases, and re-measures the budget if the build's time changed.
- **[CORE-101](../phase-1/core.md#core-101--document-model-v1)** (a Phase-1 draft, refined at the Phase-0 gate with M14) will extend `crdt_import` and may add a target for the document model. The free share is for one such target; a second needs a seventh round, which the budget tests will catch.

**After this work package**, and not part of it: the docs pull request and the owner's step of [The required check](#the-required-check), in that order.

## Risks

| Risk | What could happen | How this brief limits it |
|---|---|---|
| A longer way to merging | The required job becomes the slowest check of most bayan-core pull requests and runs again on every update | The 30-minute ceiling, measured; a few minutes and no fuzzing for pull requests that change no fuzzed path; a question instead of a silent overrun |
| A skip that should have fuzzed | A wrong comparison or an incomplete list lets a change that affects a target merge unfuzzed | Fail closed; both sides of a rename counted; names read exactly; tests for every event and every failure; a test that keeps the list complete; the nightly runs, which fuzz `main` whatever changed |
| A pull request that changes its own judge | A pull request's own `fuzz.yml` and `ci.py` decide whether it is fuzzed, as for every check that a pull request triggers | Both are fuzzed paths themselves; `.github/` and `fuzz/` are code-owned, so a change to them gets a security review; the nightly runs use `main`'s copies |
| New findings | A new target finds a bug in bayan-units, in the lab or in another project's code (serde_json), to report privately before anything else | AC-7 and [Escalate if](#escalate-if): the orchestrator decides whether a fix joins this work package |
| Flaky timeouts or memory | The comparison's work, or AddressSanitizer's memory, fails runs that should pass | Limits lowered as for `docx_hints`; executions per second and peak memory measured; the same 2,048 MiB limit as every target |
| Lint findings | Clippy finds many warnings in 4,200 lines that were never linted | Fix them, with an `#[expect]` and its reason where a fix would be wrong; ask before any lint configuration of the workspace's own |
| Blocking every pull request | The check is required before this work package is on `main` | The order of [The required check](#the-required-check) |
| Merge conflicts | PY-ISOLATE, LAB-002 part 2 or January's dependency session change the same files | [Dependencies and conflicts](#dependencies-and-conflicts) |

## Estimate

Size M: about three sessions and one pull request to bayan-core, then a small docs pull request by someone else. Much of the time is CI's: two or three pull-request runs of about 30 minutes, one run on demand of about two hours, the run of AC-3 (minutes), the failing runs of AC-5 (about 30 minutes) and AC-11 (about 10), and the three 30-minute runs in the session, which can run side by side. About two days from the start to a pull request that is ready for review.

## Notes and pitfalls

- **The merge queue's run** cannot be produced before the queue is switched on, and the merge group's event is the only place its base commit comes from; check the event's fields against GitHub's description of the `merge_group` event when writing the tests.
- **A pull request's checkout** is GitHub's merge commit of the pull request and its base, whose second parent is the pull request's head (`github.event.pull_request.head.sha`). Check that it is, and fuzz if it is not.
- **Keep `fetch-depth: 0`**: the age check and the decision both need the history.
- **No new action**: a third-party action that filters paths would need the owner's approval and an entry in the allowed list of `scripts/github-settings.py` ([AGENTS.md, workflow conventions](../../AGENTS.md#workflow-conventions)); Git and Python are enough.
- **Python** is started in isolated mode, `python3 -I`, as `fuzz.yml` already starts it (PY-ISOLATE, above).
- **The xtask tests read the workflows with readers of their own** (`xtask/src/workflows.rs`, and `strict.rs` for the checks of artifacts), which read block-style YAML only: write the new steps in the forms the existing ones use, without folded scalars, flow mappings or anchors.
- **Overflow checks**: whether a target is built with overflow checks depends on cargo-fuzz's options (`--debug-assertions`), which the workflow does not pass today; do not rely on an overflow panicking in `ooxml_measures`. Its comparisons with an independent reading are what catch a wrong value.
- **Seeds come from public files of the repository only**: the corpora that grow from them are saved in the Actions cache, which pull requests can read. The two PDF samples of `lab/schema/samples/` are about 34 and 35 KB as compact JSON, so a pair of them does not fit inputs of 64 KiB; shorten them, or choose `-max_len` with the measured executions per second.
- **The run on demand** on the work package's branch saves its corpus into that branch's cache, which pull requests against `main` never read.
- **The first formatting** of 4,204 lines can change many of them: keep it in its commit, so that a reviewer can run rustfmt on the commit before it and compare.
- **Clippy compiles libfuzzer-sys's build script**, which compiles libFuzzer's C++, so its step comes after the supply-chain checks, like the build; the xtask test sees it as a step that builds.
- **The ceiling counts the job's own time**, not the time it waited for a runner. If GitHub cancels a run because no runner picked it up, re-run it once.
- **Reviews**: the pull request changes `.github/`, `fuzz/` and `xtask/`, which bayan-core's `CODEOWNERS` lists, so it gets a security review session besides the normal review ([plan/06](../../plan/06-agent-workflow.md#how-to-hand-off-a-work-package-owners-procedure), [plan/07 §3](../../plan/07-quality-security-testing.md#3-security-program), item 2).

## Escalate if

- The fuzz workspace does not compile with the stable toolchain, so that Clippy cannot run on it there: propose option D of [Formatting and lint](#formatting-and-lint-where-they-run), with the changes to the cloud environment's setup script and to the dependency update runbook that it needs.
- The job does not fit 30 minutes even at 120 seconds a share: give the measured figures, with options such as one share for the default-limits targets on pull requests, two jobs that split the targets (two required checks, each with its own supply-chain checks), or a higher ceiling.
- A new target needs a package that `fuzz/Cargo.lock` does not have, or a license or advisory exception.
- A new target fails in a way that needs a decision, for example a size limit for the layout JSON reader or a change to the layout JSON's rules, or fails every run so that the pull request cannot pass: report it privately. Parking a second target would mean changing `test_only_crdt_import_may_be_parked_and_only_with_a_reason`, which needs the orchestrator's decision.
- The decision would need a third-party action, a write permission, a secret or a `pull_request_target` trigger.
- Clippy would need a lint configuration of the fuzz workspace's own, such as a `clippy.toml` or a lint turned down for the whole workspace.
- Anything here would need the owner to change a setting before this work package merges.
