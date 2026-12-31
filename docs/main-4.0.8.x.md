# main: 4.0.8.x timeline

## Round 1, 2026-12-30, orchestrator, planner, coder

- Ran the framework-change ritual for task tree item 1, step 1.1: finished the migration of addon-tellstick-local to framework v0.1.12. Replaced stale four-part version wording and checks, aligned version wording with the global Version numbers rule, added repo additions to `REPO_FRAMEWORK.md`, fixed ritual Resources and citations, moved old timeline 4.0.7 untouched to `docs/old-branch-timelines/`, and updated the old timeline index. Result: passed to review.

## Round 1 review, 2026-12-30, reviewer

- Fresh Reviewer checked U1-U6 against framework v0.1.12 and ran the framework audit. Result: FAIL. Why: the debugger ritual Resources named a `stint timeline` file this repo does not have.

## Round 2, 2026-12-30, coder, reviewer

- Coder changed the debugger ritual Resources to list the branch timeline and source files, and changed the build ritual use-case example path to `docs/use-cases.md`. Fresh Reviewer round 2 checked the fix and all of U1-U6. Result: PASS. Why: the must-fix closed, no new findings, and every piece is in its approved home.

## Record update, 2026-12-31, reviewer

- Moved review protocol to `docs/test-protocol-tellstick-house-code-136.md` and recorded AC25 as PASS on real ZNet, carried from `docs/ac25-real-znet-2026-12-28.md` (2026-12-28), not rerun in this round. Round 4 verdict is now "PASS for AC1 to AC25". Result: recorded.
