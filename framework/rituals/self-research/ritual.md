# Self-research ritual

Framework version: v0.1.12 from R00S/buffy-partnership.

Global files a reader must open: `framework/FRAMEWORK.md` and `framework/PHILOSOPHY.md` in `R00S/buffy-partnership` at v0.1.12, and the role files under `framework/roles/` in `R00S/buffy-partnership` at v0.1.12.

Records: TellStick keeps its records in `REPO_FRAMEWORK.md`: the branch timeline file `docs/<branch-name>-<A.B.C.x>.md` and the version bump in `custom_components/tellstick_local/manifest.json`, `tellsticklive/rootfs/usr/share/tellstick_local/manifest.json` and `tellsticklive/CHANGELOG.md`. Agents never edit `tellsticklive/config.yaml` in a commit; the release workflows own that file. The partnership records `TIMELINE.md`, `LOG.md` and `VERSION_TRACKER.md` live in `R00S/buffy-partnership` only.

The cyclic loop between jobs.

## Roles used

- `framework/roles/orchestrator.md` (Buffy)
- `framework/roles/planner.md`
- `framework/roles/researcher.md`
- `framework/roles/reviewer.md`
- `framework/roles/task-doer.md`
- `framework/roles/roos.md`

Roles with no local addition in this copy: orchestrator, planner, researcher, reviewer, roos, task-doer.

## Purpose

Keep the repo current and its open questions answered in small, honest steps.

```mermaid
flowchart LR
  R["Roos"]
  B["Buffy (orchestrator)"]
  P["Planner"]
  RS["Researcher"]
  V["Reviewer"]
  T["Task Doer"]
  G["repo"]
  B --- TK(("task (one chore)<br/>One chore; source and needs recorded")) -.- S1(["task (one chore)"]) --- R
  P --- PL(("plan<br/>One question; known, unknown, done, cheapest source")) -.- S2(["plan"]) --- B
  RS --- NT(("note under docs/<br/>Sources, date, facts, guesses, open questions, labels")) -.- S3(["note under docs/"]) --- B
  V --- RV(("review file under docs/<br/>Claims checked; first pass and 7 classes; sign-off or short fix list; stop rule")) -.- S4(["review file under docs/"]) --- B
  T --- RP(("report<br/>Task read back; smallest action; done, partly done or stuck; money rule; record changes when asked")) -.- S5(["report"]) --- B
  G --- CM(("commit<br/>Read back; text matches; questions to the issue tracker or docs/")) -.- S6(["commit"]) --- B
```

The ball and socket side is strict; inside each role the work follows the pull.

## Interfaces

| Edge | Rule inputs | Artifact in | Artifact out | Contract |
|---|---|---|---|---|
| Roos and Buffy | none | task | task (one chore) | One chore; source and needs recorded |
| Buffy to Planner | role file, ritual file | task | plan | One question; known, unknown, done, cheapest source |
| Buffy to Researcher | role file, ritual file | plan | note under `docs/` | Sources, date, facts, guesses, open questions, labels |
| Buffy to Reviewer | role file, ritual file, rule copies, named commit | note, plan | review file under `docs/` | Claims checked; first pass and 7 classes; sign-off or short fix list; stop rule |
| Buffy to Task Doer | role file, ritual file | task | report | Task read back; smallest action; done, partly done or stuck; money rule; record changes when asked |
| Buffy to repo | none | record update | commit | Read back; text matches; questions to the issue tracker or `docs/` |

## Order

Do the steps in order. Take the first step that has something open to do. If a step has nothing to do, go to the next step.

1. **Roos tasks.** Read the repo issue tracker at `https://github.com/R00S/addon-tellstick-local/issues` and take the oldest open issue or task from Roos, or an answer from Roos to an open question in `docs/`, and do that as the one chore. Report back when it is done or stuck.
2. **Plan.** Pick one small open question from the issue tracker or `docs/` and write a short one-question plan with the Planner role.
3. **Research.** A fresh Researcher role looks into the question, writes notes with sources, and saves the findings in the repo under `docs/`.
4. **Review.** A fresh Reviewer role checks the work for honesty, usefulness and unsupported claims, and checks that the findings file is in the repo under `docs/`. Use the named-copy gate below.
5. **Record.** Write the result and any new questions in the issue tracker or in `docs/`, add a line to the branch timeline file, bump the version in `custom_components/tellstick_local/manifest.json`, `tellsticklive/rootfs/usr/share/tellstick_local/manifest.json` and `tellsticklive/CHANGELOG.md` per `CHORES.md` and `AGENTS.md`, and mark the chore done in the branch timeline file. When a note recommends one change, apply it after its review, or ask Roos when the change needs his yes per Decisions in `framework/roles/roos.md` in `R00S/buffy-partnership` at v0.1.12. Then read back each file changed in that save from GitHub at the commit ID the save returned; check that the text is the text that was meant to be saved (see the Proof of save rule in `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12); when it matches, the loop starts again at step 1.

## Flow

Roos and Buffy -> task -> Planner -> plan -> Researcher -> note under `docs/` -> Reviewer -> review file under `docs/` -> Buffy -> record update -> commit -> back to step 1. Task Doer takes one task from the issue tracker to a report.

## Plans and use cases

- **Planner-picked topic.** The Planner writes the short plan: the one question, what the answer holds, what is out of scope, and one done-when line. No use case.
- **Assigned topic.** When Roos or Buffy assigns the topic, Buffy writes a short use case before the Researcher starts, in the asking side's words: one goal, what is out of scope, what done looks like. It is saved with the plan and named in the brief. A use case fixes what the stint must answer; it does not fix the answer.
- **Review baseline.** The Reviewer checks the note against the plan, and against the use case for an assigned topic.
- **Correction.** When a stint drifts in scope, or a Researcher answers a nearby question instead of the one asked, the use case (or the plan) is the baseline for the correction: the Reviewer names the drift as a finding, and Buffy sends the fix. Record the correction in the branch timeline file.

## Gates

- The loop stops after one useful result per `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Chores, trials and research, or when Roos sends a task in the thread.
- Follow the role files listed above.
- Each role runs as its own pass.
- Keep planner, researcher and reviewer in separate passes so one voice does not pass its own work.
- Every research stint saves its findings in the repo under `docs/` and adds one line to the branch timeline file.
- Briefs name the working folder, `framework/roles/<role>.md` and this ritual file, say what to ignore, and do not repeat their steps.
- Each record save is read back and the text matches (`framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Proof of save).
- If a step has no rule, stop and write `Open: <question>` per `REPO_FRAMEWORK.md`; do not invent a step.

### Named-copy gate

**Named copy for the review.** The brief names the latest repo commit ID (the commit from the last step 5 record save) and the version. The note under review stays a file in the review project until it is saved and is attached from there. Buffy reads the rule and record files the review checks from GitHub at that commit and attaches copies made at that commit: `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, `framework/PHILOSOPHY.md`, `framework/roles/reviewer.md`, `framework/rituals/self-research/ritual.md`, `REPO_FRAMEWORK.md`, `AGENTS.md`, `CHORES.md`, `.github/copilot-instructions.md`, `custom_components/tellstick_local/manifest.json`, the branch timeline file, and any other file the review needs. The Reviewer reports visible text from the attached copies at the top of its report: the note's own date and status line, the item count of the Ways of working list in `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, and the version in `manifest.json`. An old copy attached under the new commit label then shows itself.

### Stop rule

**Stop rule.** A review ends only when both are true after a full Reviewer round:
(a) the round added no gap class not seen in an earlier round of this review (the 7 classes are P, N, R, C, F, D, S), and
(b) no finding tagged close-by-reading is open.

A close-by-reading finding is open until the Researcher fixes it and a later Reviewer round confirms the fix by re-reading the cited source or the text. A finding in a known class is added to the open list with a tag. If it is tagged close-by-reading, (b) is false, so the review does not end; the next round checks the fix. Findings tagged needs-live-test or needs-Roos stay on the open list once recorded and do not count against (b). Do not raise them again as a new finding while they wait. When a needs-live-test item is tested, a passed test closes it; a failed test keeps it open and sends it back to the Researcher with the failure evidence.

### Brief for a fresh Reviewer

Before a fresh Reviewer starts, give it only: the classes already seen in earlier rounds, the open item IDs with their tags, and the exact wording of the brief and the stop rule. Do not give it earlier scores, verdicts or judgments beyond what an open item says. Record in the branch timeline file the round count, the classes seen, and the reason for stopping.

## Task sources

For now: Roos files an issue in the repo issue tracker at `https://github.com/R00S/addon-tellstick-local/issues` or asks in the thread to put something in the work list. Buffy adds it to the issue tracker or `docs/`. No mailbox or chat app is read for tasks yet.

## Resources

- The repo.
- The branch timeline file, `docs/<branch-name>-<A.B.C.x>.md`.
- The issue tracker: `https://github.com/R00S/addon-tellstick-local/issues`.
- `docs/` for research notes, timelines and open questions.
- `CHORES.md`, `AGENTS.md`, `REPO_FRAMEWORK.md` and `.github/copilot-instructions.md`.
- Web sources when a fact needs a fetched source.
- The full shared resource list is in `framework/roles/orchestrator.md`.
