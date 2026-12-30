# main: 4.0.3.x timeline

## Round 1, 2026-12-29, orchestrator

- Completed the framework transition against KCE: added `framework/rituals/`, updated `REPO_FRAMEWORK.md`, `AGENTS.md`, `CHORES.md`, `.github/copilot-instructions.md`, version files and timelines. Checked GHCR tags for both archs and set `tellsticklive/config.yaml` to `4.0.1.7`, the newest tag with images on amd64 and aarch64. Set version `4.0.3`. Result: passed.

## Round 2, 2026-12-29, orchestrator

- Fixed the review items: three-part version comment in both `const.py` files, TellStick version files in the self-research ritual, one `config.yaml` rule in five documents, and three-part tag support in `sync-release-version.yaml`. Result: passed.

## Round 3, 2026-12-30, orchestrator

- Updated the repo rituals and framework pointers to framework v0.1.11: added Philosophy pointers, synced the build and self-research rituals, added Resources sections and shared-list pointers, fixed old role labels, bumped both manifests to 4.0.4, and added the top 4.0.4 CHANGELOG section. Result: pass.

## Round 4, 2026-12-30, orchestrator

- Replaced the two `Open:` lines in `framework/rituals/bugfix/ritual.md` with the two Roos decisions of 2026-12-30 on accepted bug reports and the cause-found test. Checked the Gates and Flow sections: no change needed. Bumped both manifests to 4.0.5 and added the top 4.0.5 CHANGELOG section. Result: pass.

## Round 5, 2026-12-30, orchestrator

- Closing check for task tree item 1.2: replaced four copied global rules or role duties in `AGENTS.md` and the local bug-fix and debugger rituals with citations to `framework/FRAMEWORK.md` and `framework/roles/debugger.md`; bumped both manifests to 4.0.6 and added the top 4.0.6 CHANGELOG section. Result: pass.
