# CHORES.md

**Purpose:** This file contains important but mechanical maintenance tasks that keep the repository healthy and ready for releases and future work.

**When to run:** When I say "do CHORES.md", please carry out the tasks below.

---

### Tasks:

* Bump the version by one in the **third** part of `A.B.C` for every change
  (`4.0.2` -> `4.0.3` -> `4.0.4`), never by raising the first or second part on
  your own initiative. See `AGENTS.md` -> *Version and release rules* and the
  global framework `framework/FRAMEWORK.md` in `R00S/buffy-partnership` at
  v0.1.2. The same rule decides the timeline file: patches in one line append a
  section to the existing `docs/<branch>-<A.B.C>.x.md` file, they do not start a
  new file. Update the version in
  `custom_components/tellstick_local/manifest.json`, the rootfs mirror
  `tellsticklive/rootfs/usr/share/tellstick_local/manifest.json`, and add a
  `## <version>` section at the top of `tellsticklive/CHANGELOG.md`.
  **Never** edit `tellsticklive/config.yaml` in a commit: it must name the last
  release whose images exist on every arch, and `create-stable-release.yaml` /
  `deploy.yaml` write it after a successful build (see `AGENTS.md`, issue #132).
* Update the branch history file with any missing information about what has been done in this branch
* Update the user guide with changes made in this branch, and update any user guide links in `strings.json` (and `translations/en.json`) descriptions that link to sections whose headings have changed (links appear as markdown in `"description"` fields and use anchors of the form `docs/USER_GUIDE.md#section-anchor`)
* When mirroring changes from `custom_components/tellstick_local/` to `tellsticklive/rootfs/usr/share/tellstick_local/`, verify the two files are identical after the change (e.g. `diff custom_components/tellstick_local/<file> tellsticklive/rootfs/usr/share/tellstick_local/<file>` should produce no output)

---

**Note to Agent:**  
These are routine but necessary tasks. Please do them carefully and completely. Once finished, feel free to return to the previous work with the same focus and quality you had before.
