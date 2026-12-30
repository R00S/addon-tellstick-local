# Agent notes

First read the branch timeline file for the current branch: `docs/<branch-name>-<A.B.C.x>.md` (rule in `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12, Timeline). Then read the global framework `framework/FRAMEWORK.md` and `framework/PHILOSOPHY.md` in `R00S/buffy-partnership` at v0.1.12, then `REPO_FRAMEWORK.md`, then your role file in `R00S/buffy-partnership` at v0.1.12 (for example `framework/roles/orchestrator.md`).

## Version and release rules

Versions follow `Version numbers` in `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12: three parts, `A.B.C`, and no fourth digit. Repo additions: the default for every change is `C + 1`; never raise `A` or `B` on your own initiative; promoting a new version line is the maintainer's decision; never move a published version downwards. Old release tags keep their names.

The version is written in `custom_components/tellstick_local/manifest.json` (that file is the load gate: Home Assistant keeps the old code until this version changes) and mirrored in `tellsticklive/rootfs/usr/share/tellstick_local/manifest.json`.

`tellsticklive/config.yaml` is not mirrored. Its `version:` is what HAOS offers to users, so it must always name a release whose Docker image exists for every arch listed there. Agents never edit `tellsticklive/config.yaml` in a commit; the release workflows own that file. Copying the manifest version into it offers every HAOS user a version with no image at all ("manifest unknown", issue #132).

Every version bump adds a new `## <version>` section at the very top of `tellsticklive/CHANGELOG.md`, matching the version in `custom_components/tellstick_local/manifest.json`. Write for users: what changed, and what to do after updating. Engineering detail stays in `docs/<branch>-<version>.x.md`. Use `### New`, `### Fixed`, `### Changed behaviour` and `### After updating` under each version; newest first; lines 80 characters or less; no tables, images or HTML. `create-stable-release.yaml` publishes the top section as the GitHub release body, and `create-test-release.yaml` and `create-release.yaml` write a one-entry changelog into the dev-channel repository.

Branch timeline files follow the global Timeline rule in `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12: start a fresh file per version bump, and park the old one in `docs/old-branch-timelines/`.

## Release flow

Two repositories give users a choice between a stable channel and a dev (edge) channel:

| Repo | Purpose | Docker tag | HAOS repo URL |
| --- | --- | --- | --- |
| `R00S/addon-tellstick-local` | Stable releases | `:X.Y.Z` + `:latest` | `https://github.com/R00S/addon-tellstick-local` |
| `R00S/addon-tellsticklive-roosfork` | Dev/edge channel | `:dev` + `:edge` | `https://github.com/R00S/addon-tellsticklive-roosfork` |

1. Feature work happens on feature branches in this repo.
2. When ready for wider testing, merge to the `dev` branch.
3. `edge.yaml` automatically rebuilds `:dev` and `:edge` Docker images.
4. When the feature is stable, open a PR from `dev` to `main`.
5. On merge to `main`, create a GitHub release. `deploy.yaml` builds and publishes versioned stable images.

The dev repo is a thin index. It only contains `repository.json` and `tellsticklive/config.yaml` with `version: dev`. Whenever the schema in `tellsticklive/config.yaml` changes, mirror the same change in the dev repo's `tellsticklive/config.yaml`.

Never put a `config.yaml` with `slug: tellsticklive` anywhere in this repo except `tellsticklive/config.yaml`. A duplicate with `version: dev` makes the Supervisor use the "dev" version and hides the real stable release.

## Mirrors and testing

When mirroring changes from `custom_components/tellstick_local/` to `tellsticklive/rootfs/usr/share/tellstick_local/`, verify the two files are identical after the change (e.g. `diff custom_components/tellstick_local/<file> tellsticklive/rootfs/usr/share/tellstick_local/<file>` should produce no output).

There is an automated integration test that verifies the custom integration loads correctly in a real Home Assistant instance:

```bash
pip install homeassistant pyflakes
python tests/test_ha_integration.py
```

Always run `python tests/test_ha_integration.py` after any integration Python change to catch broken imports early. Full end-to-end testing requires the Docker image and TellStick hardware.

## Architecture and protocol notes

Architecture, protocol notes, shell pitfalls, lint commands, known Home Assistant breaking changes and hardware testing steps are in `.github/copilot-instructions.md`. User documentation is in `tellsticklive/DOCS.md` and `docs/USER_GUIDE.md`.
