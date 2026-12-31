# 09 — Owner Checklist: Things Only You Can Do

Agents can write code and documents, but some steps need your accounts, your money, your hardware or your judgement. They are listed in the order they become necessary. Tick them off by editing this file (or ask a planning session to do it).

## Now — before handing off the first work package

- [x] **1. Switch the default branch to `main` in all five repositories.** The repositories were empty, so GitHub treated the first pushed branch (`claude/exciting-mccarthy-rcc9vt`) as the default. `main` has been pushed (2026-10-04); in each repository go to Settings → General → Default branch, switch to `main`, and confirm. Afterwards the old planning branch can be deleted. Done 2026-10-04; the repositories were also made public the same day.
- [x] **1a. Give agent sessions their tools.** Paste [scripts/cloud-environment-setup.sh](../scripts/cloud-environment-setup.sh) into the BayanDocs cloud environment (the **⋯** menu after a cloud session's title → **Edit environment** → **Setup script**). If the environment's network access is **Trusted**, switch to **Custom**, keep the default list of package managers, and add `download.qt.io` and `master.qt.io` (needed only for the desktop app's Qt). Re-paste the script whenever the monthly dependency session updates it. Details: [06-agent-workflow.md](06-agent-workflow.md#cloud-environment-for-agent-sessions). Done 2026-12-30: version 2026-12-24.1 of the script was pasted, and new threads report it in `bayandocs-tools`.
- [x] **1b. Run every agent on Opus 5.6 at max effort.** In the same environment settings, under Environment variables, add `CLAUDE_CODE_EFFORT_LEVEL=max`, `ANTHROPIC_MODEL=claude-opus-5-6`, `CLAUDE_CODE_SUBAGENT_MODEL=claude-opus-5-6` and `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1`, one per line. Without them Opus 5.6 runs at medium effort, and helper agents inside a session may use smaller models; the orchestrator starts no more work until they are set ([plan/12](12-orchestration.md#what-the-owner-sets-up-once)). Done: all four were set in the environment when this was checked on 2026-11-24, and you changed the model from Opus 5.5 to Opus 5.6 on 2026-12-30.
- [x] **1c. Optional: let the orchestrator run the work.** Start it as [plan/12](12-orchestration.md) describes. It then chooses and starts the work, decides in your place, and merges reviewed pull requests with your sign-off ([ADR-0003, amendment of 2026-10-27](../adr/0003-licensing-and-contribution-model.md#amendment-2026-10-27-the-orchestrator-signs-off-for-the-owner)). It asks you only about the matters plan/12 leaves to you. Done 2026-10-27: the orchestrator has run since then, and since 2026-12-30 as the chat of a claude.ai project.
- [x] **2. Confirm the licensing decision ([ADR-0003](../adr/0003-licensing-and-contribution-model.md)).** Confirmed 2026-10-04: GPL-3.0-or-later for engine, desktop and web; AGPL-3.0-or-later for the server; Apache-2.0 for protocol specifications and integration kits; plain-language FAQ in [LICENSING.md](../LICENSING.md).
- [x] **2a. Decide on the app-store permission ([ADR-0003 §4](../adr/0003-licensing-and-contribution-model.md#4-app-store-permission--in-force)).** Adopted 2026-10-04 and in force with the license files since the same day. It lets BayanDocs be distributed through Apple's App Store (Mac App Store now, iPad and iPhone later) while keeping the source free.
- [ ] **2b. Optional: have an open-source lawyer review the app-store permission wording.** The licenses are in force without a review. If you want one, send the lawyer ADR-0003 §4 and [LICENSING.md](../LICENSING.md) (expect a few hours of their time, or ask organizations that provide legal help to free-software projects), and do it before anyone outside the project contributes: until then you are the only copyright holder and can change the wording on your own.
Items 3–6a are applied by [scripts/github-settings.py](../scripts/github-settings.py), which keeps these settings as code: follow [developer/github-settings.md](../developer/github-settings.md) (create a 7-day token, run `audit`, then `apply`, do the few steps the report says only the web interface can do, then delete the token), and tick 3–6a once `audit` reports no differences. The items below say what the script sets.

- [ ] **3. Protect `main` in each repository** (a ruleset, Settings → Rules → Rulesets): require a pull request before merging (with no approving review while you are the only maintainer, because GitHub does not let anyone approve their own pull request), require the CI checks to pass on a branch that is up to date with `main`, require a linear history, block force pushes and deletions, and allow nobody to bypass the rules. The required checks include `DCO` and `REUSE lint` in every repository (X-001). Squash merging only (Settings → General → Pull Requests), and sign-off required on commits made in the web interface (Settings → General), so GitHub adds your `Signed-off-by:` line when you merge a pull request there. Release tags (`v*`) can never be moved or deleted.
- [ ] **4. Turn on security alerts only, never update bots** (Settings → Advanced Security), in each repository:
  - enable **Dependabot alerts** (this also gives malware alerts), and pass each one on to the orchestrator in the project's chat, because GitHub shows them only to you: neither the orchestrator nor its threads can read them;
  - leave **Dependabot security updates** and grouped security updates **disabled**, and never commit a `.github/dependabot.yml`;
  - enable **secret scanning** and **push protection**;
  - enable **private vulnerability reporting**.
- [ ] **5. Harden GitHub Actions** (Settings → Actions → General), in each repository or once at organization level:
  - require actions to be pinned to a full-length commit SHA;
  - allow only GitHub-authored actions plus an explicit allowlist (X-002 proposes none: Scorecard, zizmor and pinact run as checksum-verified programs instead of third-party actions, so the list stays empty);
  - set the default `GITHUB_TOKEN` permission to read-only;
  - do not allow Actions to create or approve pull requests;
  - require approval before workflows from outside contributors' forks run.
- [ ] **6. Enable immutable releases** for each repository (release settings), so published release tags and assets cannot be altered.
- [ ] **6a. Restrict access in the organization:**
  - require two-factor authentication for everyone (organization settings → Authentication security; the script checks this but GitHub's API cannot set it, and members without two-factor authentication are removed when you turn it on);
  - set the members' base permission to none, so that access comes only from teams (the script creates two empty ones, Maintainers and Triage), and let only owners create repositories;
  - require approval for fine-grained personal access tokens and restrict classic ones (organization settings → Personal access tokens).
- [ ] **7. Reserve the npm organization `@bayandocs`** (free for public packages) so nobody else can take the scope used for the WebAssembly package.
- [x] **8. Choose a security contact address** (for example `security@` on a project domain) for `SECURITY.md`. Registering a project domain (for example `bayandocs.org`) is worthwhile now. Done 2026-10-06: `security@bayandocs.org`, in `SECURITY.md` in all five repositories next to GitHub's private vulnerability reporting. The domain's mail goes through Cloudflare Email Routing; keep a routing rule that forwards `security@` (and `conduct@`, item 13) to an inbox you read.

## Soon — before Wave 3 of Phase 0

- [ ] **9. Set up the Word reference machine** for the Fidelity Lab (needed by LAB-002, LAB-005 and CORE-008). This is the only proprietary software the project uses, and only as a measuring instrument. Agent sessions operate it for you and do the rest of its configuration; it opens only documents that passed an automatic safety check ([ADR-0031](../adr/0031-agent-operated-reference-machine.md)). Once, on a Windows 11 computer or virtual machine with a Microsoft 365 subscription that includes desktop Word (these six steps done 2026-12-07, as you reported that day; the item stays open for the steps that follow them):
  - [x] **A lab account with nothing personal in it.** Create a Windows account used only for the lab: a standard account, not an administrator, and a local account rather than one signed in with your Microsoft account. Keep personal files, mail, browser sign-ins and GitHub out of it.
  - [x] **Word activated there.** Install Microsoft 365's desktop apps, and sign in to Word in the lab account to activate it. If your subscription lets you, use a Microsoft account that is used for nothing else, so that no personal mail or files can be reached from the machine.
  - [x] **Internet access for that account**, which the Claude app, Word's activation and the downloads of public documents need.
  - [x] **The Claude desktop app, signed in**, installed in the lab account.
  - [x] **One folder shared through Remote Control:** in the app, under Settings, Claude Code, Remote Control, share a folder of the lab account, for example `BayanLab` in its user folder (not the user folder itself). On Windows not every version of the app can do this; if the setting is missing, tell the orchestrator.
  - [x] **Kept on, with the app running.** Leave the machine on and the app open. After Windows restarts, for example for updates, sign in to the lab account again so that the app starts.

  Afterwards, the orchestrator asks you only for the following, and tells you each time what to do:
  - **Approve its sessions' requests** to use the computer: only the requests it announced, and on your own device rather than on the lab machine.
  - **Until your Claude account can use the folder from a cloud session** (it cannot yet), start one Claude Code session on the machine instead, in the lab account and the shared folder, with the prompt the orchestrator gives you, and allow the orchestrator to send it messages when your own device asks you to.
  - **Wake the machine** when it does not answer.
  - **Now and then, run a reviewed script as administrator**, for example the ones that pin the Office build and keep the machine awake, in the way the orchestrator describes: your elevated session fetches the script and its reviewed fingerprint from GitHub itself, so you never copy a script from the lab folder or type a hash.

  Optional later: a Mac with Word for spot checks of Word for Mac differences.
- [ ] **10. Decide where the private corpus lives.** Not needed until T2 returns: ADR-0031 postpones the private corpus, the real-world documents found on the open web, so nothing has to be stored yet. If a later decision brings T2 back, these documents cannot be redistributed and need private storage (for example a private S3-compatible bucket or a private repository with Git LFS); LAB-001 proposed options, and you would choose and create the account then.

## After DESK-004 and WEB-004 — before the accessibility work packages

- [ ] **10a. Run the manual screen-reader and input-method passes** that the validation gates of the two shells still need. The desktop app ([ADR-0013](../adr/0013-desktop-shell.md), DESK-002's manual tests, with their script): NVDA or Narrator on Windows, VoiceOver on macOS and Orca on Linux, and real Japanese, Chinese and Korean input methods on Windows and macOS. The web app ([ADR-0014](../adr/0014-web-shell.md), its amendment of 2026-10-12, "Outstanding before the gate counts as fully met"): NVDA with Firefox or Chrome and VoiceOver with Safari, and real Japanese, Chinese and Korean input methods in Firefox and Safari. You decided on 2026-11-24 ([architecture review of 2026-11-20](reviews/2026-11-20.md), M9) to run them after DESK-004 and WEB-004 have merged, and before the accessibility work packages start: CORE-128, DESK-103 and WEB-102.

## Before the first public release (Phase 1)

- [ ] **11. Code signing:**
  - Windows: apply to the SignPath Foundation (free code signing for open-source projects) or buy a commercial certificate;
  - macOS: join the Apple Developer Program (annual fee) for signing and notarization;
  - Linux: create a Flathub account for the Flatpak.
- [ ] **12. Trademark:** run a basic search for "BayanDocs" in your main jurisdictions, register it, and approve the trademark policy an agent drafts. With the GPL licensing, the trademark is what stops others from selling or hosting their versions under the BayanDocs name, so do this before the project becomes widely visible.
- [ ] **13. Community spaces:** enable GitHub Discussions; choose a chat space (for example Matrix); name a Code of Conduct contact. The Code of Conduct contact is named (2026-10-06): `conduct@bayandocs.org`, in `CODE_OF_CONDUCT.md` in all five repositories; Discussions and the chat space remain.

## Before collaboration GA (Phase 3)

- [ ] **14. External security audit** of the cryptographic design and server. Budget for it, or apply to programmes that fund or provide audits for open-source privacy software.
- [ ] **15. People with lived expertise:** recruit screen-reader users for accessibility testing, native readers of Arabic, Hebrew, Chinese, Japanese and Korean for typography review, and ideally a cryptographer to review the protocol design.

## Funding to consider

Several public programmes fund exactly this kind of open, sovereignty-focused software. Calls and eligibility change, so check current rules before applying: NLnet's NGI Zero funds (EU), the Sovereign Tech Agency (Germany), the Prototype Fund (Germany, individuals), and the Open Technology Fund (privacy and security tools, including security audits). A good application leans on this plan: the Fidelity Contract, zero-knowledge collaboration, and the public Word Behavior Notes as a commons.

## Expected recurring costs

| Item | Why | Rough cost | When |
|---|---|---|---|
| Microsoft 365 with desktop Word, plus a Windows license if using a VM | Fidelity Lab ground truth | A personal or small-business subscription | Phase 0 |
| Apple Developer Program | macOS signing and notarization | Annual membership fee | Phase 1 |
| Windows code signing | SmartScreen reputation, user trust | Free through SignPath Foundation if accepted; otherwise a commercial certificate | Phase 1 |
| Domain name and email | Security contact, website | Small | Now |
| Private corpus storage | Lab | Small | Only if T2 returns (ADR-0031) |
| External security audits | Collaboration GA, 1.0 | Significant (usually five figures); grants may cover | Phase 3, Phase 6 |
| Font commissioning (Aptos-compatible and other gaps) | Fidelity | Significant per family; grants may cover | Phase 1–4 |

GitHub Actions minutes, including macOS and Windows runners, are free for public repositories.
