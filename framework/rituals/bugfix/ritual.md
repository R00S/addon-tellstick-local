# Bug-fix ritual

Framework version: v0.1.12 from R00S/buffy-partnership.

Home: `addon-tellstick-local`.

The TellStick bug-fix flow, built only from what this repo and the global framework record. Where the repo records no rule, stop and write `Open: <question>` per `REPO_FRAMEWORK.md` instead of an invented step.

## Roles used

- Orchestrator (Buffy): general role file `framework/roles/orchestrator.md` in the partnership copy. There is no separate bug-fix role. When the cause stays unclear after the source files are read, or a fix failed, use the debugger ritual `framework/rituals/debugger/ritual.md`.

Roles with no local addition in this copy: orchestrator.

Role additions: none. The ritual uses the orchestrator role with no local addition.

## Purpose

Turn a reported bug into a source fix, a matching version bump, and a verified release, with the branch timeline as the record.

## Interface diagram

```mermaid
flowchart LR
  R["Reporter"]
  D["Orchestrator (Buffy)"]
  G["repo"]
  H["HAOS with TellStick hardware"]
  R --- BR(("bug report<br/>issue number; steps, expected vs actual; logs or test output")) -.- S1(["bug report"]) --- D
  D --- TL(("branch timeline file<br/>root cause, files read, fix, tests, version bump recorded")) -.- S2(["branch timeline file"]) --- G
  D --- FX(("source fix, version bump<br/>source of truth edited; mirror updated; integration test run; manifests and changelog match")) -.- S3(["source fix, version bump"]) --- G
  G --- RL(("test release, hardware check result<br/>result reported honestly; if a step cannot be done, say so and stop")) -.- S4(["test release, hardware check result"]) --- H
```

The ball and socket side is strict; inside each role the work follows the pull.

## Interfaces

| Edge | Rule inputs | Artifact in | Artifact out | Contract |
|---|---|---|---|---|
| Reporter to Orchestrator (Buffy) | `CONTRIBUTING.md` | bug report | bug report | Issue at the repo tracker; steps, expected vs actual, logs or test output |
| Orchestrator (Buffy) to repo | source files, `CHORES.md`, `.github/copilot-instructions.md` | bug report | branch timeline file, source fix, version bump | Timeline records cause, fix and checks; edit source of truth only; mirror checked; integration test run; manifests and changelog match |
| repo to HAOS with TellStick hardware | `AGENTS.md`, `.github/copilot-instructions.md` | source fix, version bump | test release, hardware check result | Result reported honestly; if a step cannot be done, say so and stop |

## Order

### 1. Branch timeline first

- Every branch has a timeline file `docs/<branch-name>-<A.B.C.x>.md` (`.github/copilot-instructions.md`, Branch Timeline Files).
- Read it FIRST before reading any other file or writing code. If it does not exist, CREATE it before doing anything else. After each discovery, failed attempt or implemented fix, UPDATE it. This prevents debug loops and lost discoveries (`.github/copilot-instructions.md`, Branch Timeline Files).
- Add one line per round (`framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Timeline).

### 2. Bug report

- `CONTRIBUTING.md` asks for an issue at `https://github.com/R00S/addon-tellstick-local/issues` before a change.
- Roos decision (2026-12-30): A bug report is accepted when it states the version, the steps, what was expected and what happened. A hardware-only report the reporter can test is welcome. Reports missing the basics go back to the reporter once. Work issues in the order filed, unless Roos marks one urgent. Record the chosen issue number in the branch timeline.
- Record the issue number in the branch timeline.

### 3. Find the cause

- Record the root cause analysis from the actual source code, with the files read named in the branch timeline.
- Always read the source first. Open the actual source file where a method or property is defined, find the real name by reading the code, and copy the exact name. Do not generate names from patterns or assume a method exists (`.github/copilot-instructions.md`, NEVER Fabricate Code).
- Never guess or invent when the information is in the repo or other documentation (`.github/copilot-instructions.md`, NEVER Fabricate Code).
- Be honest about what is not known. Do not write a partial fix and present it as complete, add placeholder code, move on while the current task is broken, or leave syntax errors (`.github/copilot-instructions.md`, NEVER Fabricate Code).
- Record each discovery, failed attempt and implemented fix in the branch timeline (`framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Timeline).
- Roos decision (2026-12-30): The cause is found when the branch timeline names the source file, the faulty line or function, and a reproduction that shows the bug before the fix and not after. Exception: an intermittent hardware bug may stand on logs plus the reporter's steps, and the timeline says so.

### 4. Fix the source of truth

- Edit the correct source file. `const.py` holds domain constants, method bitmasks, device catalog and signal templates. `client.py` holds the asyncio TCP client and the telldusd text protocol (`.github/copilot-instructions.md`, Key Files).
- Never use binary framing. The protocol is text-based (`.github/copilot-instructions.md`, source of truth block).
- After any integration Python change, run `pip install homeassistant pyflakes` and `python tests/test_ha_integration.py` (`.github/copilot-instructions.md`, Testing).
- When mirroring changes from `custom_components/tellstick_local/` to `tellsticklive/rootfs/usr/share/tellstick_local/`, verify the two files are identical after the change (for example `diff custom_components/tellstick_local/<file> tellsticklive/rootfs/usr/share/tellstick_local/<file>` should produce no output) (`CHORES.md`).
- Update the user guide with changes made in this branch, and update any user guide links in `strings.json` and `translations/en.json` descriptions whose headings changed (`CHORES.md`).

### 5. Version and record

- Version rule: see `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Version numbers, and `REPO_FRAMEWORK.md`, Version rule.
- Bump the version in `custom_components/tellstick_local/manifest.json`, the rootfs mirror `tellsticklive/rootfs/usr/share/tellstick_local/manifest.json`, and add a new `## <version>` section at the top of `tellsticklive/CHANGELOG.md` (`AGENTS.md`, Version and release rules).
- Never edit `tellsticklive/config.yaml` in a commit. It must name the last release whose images exist on every arch, and `deploy.yaml` writes it after a successful build (`AGENTS.md`, Version and release rules).
- Add the fix to the branch timeline.

### 6. Test release and hardware check

- Create a test release from the branch using the Create Test Release workflow, or merge to the `dev` branch so `edge.yaml` builds `:dev` and `:edge` images (`AGENTS.md`, Release flow; `.github/copilot-instructions.md`, Hardware testing on real HAOS).
- Install the app from this repository and the integration, restart Home Assistant, add the TellStick Local integration, and check the fixed behaviour (`.github/copilot-instructions.md`, Hardware testing on real HAOS).
- Report the result per `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Ways of working item 6.

## Flow

Reporter -> bug report -> Orchestrator (Buffy) -> branch timeline file, source fix, version bump -> test release -> hardware check -> record update -> commit.

## Debugger use

Use the debugger ritual `framework/rituals/debugger/ritual.md` when the cause stays unclear after the source files are read, or a fix failed.

## Gates

- The branch timeline exists and is read before any code is changed.
- The fix edits only the source of truth.
- The integration test `python tests/test_ha_integration.py` runs after any integration Python change.
- The mirror check for `custom_components/tellstick_local/` and `tellsticklive/rootfs/usr/share/tellstick_local/` is done.
- The two manifest versions match and the top changelog section matches the manifest version.
- `tellsticklive/config.yaml` is not changed by the commit.
- The branch timeline records each discovery, failed attempt and implemented fix.
- The test release and hardware check result are reported honestly; if a step cannot be done, say so and stop.
- The commit is read back and matches the saved files (`framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Proof of save).
- If a step has no rule, stop and write `Open: <question>` per `REPO_FRAMEWORK.md`.

## Resources

- The repo.
- The branch timeline file, `docs/<branch-name>-<A.B.C.x>.md`.
- The bug report, source files, `AGENTS.md`, `CHORES.md`, `CONTRIBUTING.md` and `.github/copilot-instructions.md`.
- The ritual file for this flow.
- The full shared resource list is in `framework/roles/orchestrator.md`.

## Folder layout

```text
framework/rituals/bugfix/
  ritual.md
  roles/
    (none: the ritual uses the orchestrator role with no local addition)
```

One role addition file per role the ritual uses. General role files live in `R00S/buffy-partnership` under `framework/roles/`.
