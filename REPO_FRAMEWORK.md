# Repo framework

Global framework: `framework/FRAMEWORK.md` and `framework/PHILOSOPHY.md` in `R00S/buffy-partnership` at v0.1.12.

TellStick Local additions only:

- Records: branch timeline file `docs/<branch-name>-<A.B.C.x>.md`; version in `custom_components/tellstick_local/manifest.json`, the rootfs mirror `tellsticklive/rootfs/usr/share/tellstick_local/manifest.json` and `tellsticklive/CHANGELOG.md`; old timelines in `docs/old-branch-timelines/`.
- Old timeline files keep their names and stay untouched in `docs/old-branch-timelines/`.
- Version rule: additions to `Version numbers` in `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at v0.1.12: the default for every change is `C + 1`. Never raise `A` or `B` on your own initiative; a new version line is the maintainer's decision. Never move a published version downwards. Old release tags keep their names.
- Research notes and review files live under `docs/`; this repo has no `research/` directory.
- Open gaps: when a ritual step has no repo rule, stop and write `Open: <question>` in the repo issue tracker or a file under `docs/`. Do not invent a step.
- Release notes: each version bump adds a user-facing `## <version>` section at the top of `tellsticklive/CHANGELOG.md` with `### New`, `### Fixed`, `### Changed behaviour` and `### After updating`; newest first; lines 80 characters or less; no tables, images or HTML.
- Release files: `tellsticklive/config.yaml` is not mirrored. Its `version:` is what HAOS offers to users, so it must name a release whose Docker image exists for every arch listed there. Agents never edit `tellsticklive/config.yaml` in a commit; the release workflows own that file. Each version bump adds a `## <version>` section at the top of `tellsticklive/CHANGELOG.md`.
- Release flow: feature branch -> `dev` branch (`edge.yaml` builds `:dev` and `:edge`; the dev repo `R00S/addon-tellsticklive-roosfork` is a thin index) -> `main` branch (`deploy.yaml` builds versioned stable images). On merge to `main`, create a GitHub release.
- Mirrors: when mirroring changes from `custom_components/tellstick_local/` to `tellsticklive/rootfs/usr/share/tellstick_local/`, verify the two files are identical after the change.
- Issues: GitHub issue tracker of this repo: https://github.com/R00S/addon-tellstick-local/issues
- Local rituals: `framework/rituals/`.
- No `TIMELINE.md`, `LOG.md` or `VERSION_TRACKER.md` in this repo.
