# main: 4.0.3.x timeline

## Round 1, 2026-12-29, orchestrator

- Completed the framework transition against KCE: added `framework/rituals/`, updated `REPO_FRAMEWORK.md`, `AGENTS.md`, `CHORES.md`, `.github/copilot-instructions.md`, version files and timelines. Checked GHCR tags for both archs and set `tellsticklive/config.yaml` to `4.0.1.7`, the newest tag with images on amd64 and aarch64. Set version `4.0.3`. Result: passed.

## Round 2, 2026-12-29, orchestrator

- Fixed the review items: three-part version comment in both `const.py` files, TellStick version files in the self-research ritual, one `config.yaml` rule in five documents, and three-part tag support in `sync-release-version.yaml`. Result: passed.

## Round 3, 2026-12-30, orchestrator

- Updated the repo rituals and framework pointers to framework v0.1.11: added Philosophy pointers, synced the build and self-research rituals, added Resources sections and shared-list pointers, fixed old role labels, bumped both manifests to 4.0.4, and added the top 4.0.4 CHANGELOG section. Result: pass.
