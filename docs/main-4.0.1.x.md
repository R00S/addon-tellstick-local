# main — 4.0.1.x timeline

The 4.0.0.x line is in [`main-4.0.0.x.md`](main-4.0.0.x.md).

## 4.0.1.0 — Home Assistant 2026.12: setup retry, Health, categories

**Branch:** `main` · **Date:** 2026-12-02

### What ships

- **Setup retries instead of failing.** Both connection failures (`BACKEND_NET`
  and the Duo daemon) now raise `ConfigEntryNotReady` with the host and error
  instead of logging and returning `False`. Home Assistant retries with
  backoff, and the 2026.12 Health dialog shows the entry as retrying with the
  last error rather than a permanent setup failure.
- **Reconfigure no longer trips the 2026.12 update-listener report.**
  `async_step_reconfigure` updates the entry with
  `hass.config_entries.async_update_entry()` (data and, when the unique_id is
  host-based, the new `host:port` unique_id), calls `async_schedule_reload()`
  and aborts with `reconfigure_successful`. It no longer calls
  `_abort_if_unique_id_configured(updates=…)` (which could rewrite another
  entry's data) or `async_update_reload_and_abort()` while the entry has an
  update listener. That helper reports `has an update listener and should use
  it for scheduling a reload` in 2026.12; for custom integrations it logs
  rather than raises. The listener is kept because device edits must not
  reload the integration.
- **Manifest metadata.** Both copies of `manifest.json` gain
  `issue_tracker` (the Health dialog's report link) and
  `categories: ["hubs_protocols"]` (the new Add device or integration dialog
  and the Marketplace browse by type).
- **Docs.** Marketplace instead of HACS in the install paths, a Health-dialog
  subsection in §14, and the §5.2 note that Home Assistant's global Add device
  button creates a new entry rather than adding a device to an existing one.
  Release-note templates and the agent instructions were updated too.

### Verified

- Home Assistant **2026.12.0b5** in a Python 3.14.10 venv with
  `rf-protocols==4.3.0`: `tests/test_ha_integration.py` passes all 7 tests,
  including loading `TellStick Local v4.0.1.0`, both config flows, the options
  flow and every module import.
- Both manifests parse, the integration loader accepts the new `categories`
  key, and the rootfs mirror copies are byte-identical to the source files.

### Not verified

- The reconfigure flow was not driven when this section was written. It was
  driven later on the 4.0.1.1 build (see below), which uses the same code.
- The Health dialog and the global Add device dialog were not rendered; there
  is no Home Assistant frontend in this workspace.
- `tellsticklive/config.yaml` is intentionally untouched: the dev channel's
  config names `dev`, and stable is written by `deploy.yaml` after a build.

## 4.0.1.1 — no deprecated device-tombstone access

Patch on the 4.0.1.0 line, found by testing the 4.0.1.0 build on the live
Home Assistant 2026.12 instance.

### Cause

Deleting a device read and popped `device_registry.deleted_devices`, which HA
2026.12 reports as deprecated and an internal implementation detail (removal
planned for 2027.9.0). The startup cleanup also iterated that container, and
the same log entry flagged `DeletedDeviceEntry.config_entries`.

### Fix

- The three device removal paths (device page, options-flow delete, discovery
delete) now clear `area_id`, `labels` and `name_by_user` with
`async_update_device()` before `async_remove_device()`. HA copies those three
fields into the tombstone it writes, so the tombstone carries no stale details
and the deprecated container is never read. Issue #33 behaviour is unchanged:
a re-added device still starts with a fresh area, labels and name.
- The startup device-tombstone sweep was removed. Entity tombstones are still
cleared at startup, which is what prevents a re-added entity from inheriting
the old UUID and recorder history.
- No other logic changed.

### Verified

- HA 2026.12.0b5 venv: `tests/test_ha_integration.py` passes all 7 tests after
the change, and no Python code references `deleted_devices` any more.

### Verified on the live instance

- App `4.0.1.0.20261202091329` was installed first. All three entries loaded and
49 entities were present. Its log is what exposed the `deleted_devices`
warning this patch removes.
- App `4.0.1.1.20261202093244` was installed on the same HAOS instance
(Home Assistant 2026.12.0b5). All three entries load (the Duo and its two
mirrors), 49 entities are present, and the system log has no
`deleted_devices` or `update listener` entry after a full restart.
- The reconfigure flow was driven through
`POST /api/config/config_entries/flow` with `entry_id` and the Duo's current
host and ports. It returned `abort` / `reconfigure_successful`, the entry
reloaded to `loaded`, and no deprecation or update-listener entry appeared.
- The device tombstone path was exercised live. An arctech bell was added
through the Add device subentry flow, given an area, a user name and a label,
then removed with `config/device_registry/remove` (the command behind the
device page's Delete action). The device was gone afterwards, the log had no
`deleted_devices` entry, and re-adding the same code restored the same device
id with `name_by_user`, `area_id` and `labels` all empty. The test device was
deleted again, leaving the registry as it was.

### Not verified

- The Health dialog and the global Add device dialog were not rendered; there
is no Home Assistant frontend in this workspace.

## 4.0.1.3 — receive-only mirror must not raise

**Branch:** `main` · **Date:** 2026-12-02

### What ships

- **`RfController.send_raw_command()` and `send_timings()` guard a missing
  transmitter.** An RF-backend entry with only a receiver (an SDR via
  `rtl_tcp`, for example) is a valid mirror: it extends reception. But it
  builds an `RfController` whose `transmitter` is `""`, and only `_send()`
  checked for that. A Generic RF recorded code mirrored to it reached
  `radio_frequency.async_send_command()`, which validates the entity id and
  raised `probatio.error.Invalid: Unknown entity registry entry` — logged by
  `async_mirror_raw_command()` as "Mirror raw command failed" with a full
  traceback on every command.
- **Quiet mirrors swallow every send failure.** With `quiet=True` the raw
  send now logs at debug whatever it raises, including a transmitter entity
  deleted after setup; a non-quiet send still re-raises, so a primary hub
  with a broken transmitter keeps reporting the problem.

### Verified

- `tests/test_mirror_raw.py` gains a receiver-only `RfController` case:
  `send_raw_command(..., quiet=True)` and `send_timings()` both return `-1`
  and raise nothing. `tests/test_ha_integration.py` and pyflakes still pass.
- Source and `tellsticklive/rootfs/usr/share/tellstick_local/` are identical;
  `tellsticklive/config.yaml` is untouched.

### Verified on the live instance

- App `4.0.1.3.20261202110649` installed on the HAOS instance; diagnostics
  report `integration_manifest.version` 4.0.1.3 and `issues: []`.
- All three entries are `loaded` after a full restart: the Duo primary, the
  ZNet mirror and the receive-only `TellStick RF (sdr … ook receiver)` mirror.
- Reproduced the reported action: `cover.stop_cover` on the Generic RF curtain
  motor (`generic_rf_ad42cb4c`), the device name in the user's log. The same
  command produced "Mirror raw command failed" with the `probatio` traceback
  on 4.0.1.2; after the update `system_log` has no TellStick entry at all.
- The only mirror without a transmitter is the SDR entry, so the Duo still
  transmitted the STOP and the receive-only mirror was skipped quietly.

## 4.0.1.2 — quiet the Health dialog

**Branch:** `main` · **Date:** 2026-12-02

### What ships

- **RF receivers that start late are debug, not warnings.** The listener
  retries every 10 seconds; a provider that sets up after this hub (the SDR
  receiver entry) is not in `radio_frequency` on the first attempts. Those
  attempts now log at debug, keeping the entry's 2026.12 Health dialog clean.
  A receiver still missing after `SUBSCRIBE_WARN_ATTEMPTS` (6 attempts, about
  a minute) produces one warning with the traceback and keeps retrying; the
  count resets on success, so a receiver that disappears later is reported
  again.
- **PoC service registration logs at info.** The three `poc_*` services are
  always registered; the Health dialog counts recent warnings, so the
  registration lines no longer add to that count. The services themselves are
  unchanged.

### Verified

- `tests/test_ha_integration.py` passes all 7 tests. pyflakes reports only
  the pre-existing `CONF_DEVICE_ENCODING` import in `rf_transport.py`, which
  carries `# noqa: F401` and is kept for the mirrored dict shape.
- Source and `tellsticklive/rootfs/usr/share/tellstick_local/` are identical;
  `tellsticklive/config.yaml` is untouched.

### Verified on the live instance

- App `4.0.1.2.20261202101044` installed on the HAOS instance; its diagnostics
  report `integration_manifest.version` 4.0.1.2, so the new code is loaded.
- After a full restart all three entries are `loaded`, and `system_log` has no
  TellStick warning or error at all. The four entries this patch targets (the
  RF subscribe retry and the three PoC registrations) are gone.
- Diagnostics for the RF mirror list the receiver under both `configured` and
  `subscribed`, with `subscribe_errors: 1` — the expected first attempt before
  the SDR entry existed — and signals arriving. That attempt used to be the
  logged warning.

## 4.0.1.4 — one registry read per setup, not one per device

**Branch:** `main` · **Date:** 2026-12-02

Issue
[#133](https://github.com/R00S/addon-tellstick-local/issues/133): on an
Odroid M1 with 41 stored devices, Home Assistant cancelled setup
("Bootstrap stage 2 timeout") while `async_setup_entry` was re-registering
the stored devices with telldusd.

### Cause

`async_setup_entry` calls `find_or_add_device_params()` (or
`find_or_add_device()`) for every stored device. Each of those called
`list_devices()`, which reads `tdGetNumberOfDevices`, `tdGetDeviceId`,
`tdGetProtocol` and three `tdGetDeviceParameter` calls per device — one
fresh TCP connection per command, because telldusd closes the connection
after every message. `find_or_add_device_params()` then read every
candidate's parameters again, one connection each, to compare them.

With N stored devices the registry alone cost Σ(1 + 5i) ≈ 2.5N²
connections — about 4,100 for 41 devices — the parameter comparison added
about 800 more, and each missing device still needs six connections (one
command each) for its own writes. That is roughly 5,000 short-lived
connections for the reporter's 41 devices, and it grows with any hardware
that answers slower than localhost.

### Fix

- **The registry is cached on the controller.** `list_devices()` reads
  telldusd at most once per `DEVICE_LIST_CACHE_SECONDS` (60 s) and returns
  copies, so a caller mutating an entry cannot corrupt the cache.
  `connect()` and `disconnect()` clear it.
- **The cache follows our own writes.** `add_device()` records the device it
  just created — replacing an entry with the same ID, which a registry read
  overlapping the add could have produced — and `remove_device()` drops it,
  so a setup pass never re-reads the registry merely because it added
  something.
- **Parameters are compared in memory.**
  `find_or_add_device_params()` matches against the cached entry. A
  parameter the entry does not know yet (`system`, `units`, …) is read once
  from telldusd and remembered on that entry; the per-candidate
  `tdGetDeviceParameter` loop is gone.
- **The cache cannot drift from telldusd.** A partially failed add —
  telldusd creates the device before the field writes — removes the
  half-configured device again and invalidates the cache, so a retry does not
  leave a stub behind. A read that failed on any device is returned to that
  caller but not cached, and a generation counter stops a read that was
  already in flight from repopulating a cache that `connect()`/`disconnect()`
  cleared.
- **Why a 60 s window at all:** to notice a registry changed outside the
  integration (`tdtool` in the app console, or a daemon restart). A reload
  creates a new controller, so it always starts from a fresh read.

### Verified

- New `tests/test_client_device_cache.py` runs the real
  `TellStickController` against a fake telldusd that counts connections:
  36/36 checks pass.
  - A cold 40-device setup uses **241** connections; the old code path made
    about **4,960** (Σ(7 + 6i) for i = 0…39: registry re-read, parameter
    comparison, and six connections per device for its own writes).
  - 40 devices cost less than 6× a 10-device setup (linear, not quadratic).
  - A reload with 41 devices uses 206 connections with the test's
    `house`/`unit` devices, and 288 when the stored parameters are
    `system`/`units` (one extra read per unknown parameter). Both find every
    device by its telldusd ID and create no duplicate.
  - Also covered: repeated lookups are free, the TTL expires, `add_device`
    and `remove_device` keep the cache correct, a read overlapping an add
    leaves one entry, `connect()`/`disconnect()` invalidate, a failed add
    removes its stub so a retry registers one device, a partial read is not
    cached, non-house parameters are read once and reused, and the app-config
    import path reuses the setup read.
- `tests/test_ha_integration.py` loads the integration on Home Assistant
  2026.12.0b5 in a Python 3.14.10 venv; `pyflakes` is clean on the changed
  files.
- Source and `tellsticklive/rootfs/usr/share/tellstick_local/` are identical;
  `tellsticklive/config.yaml` is untouched.

### Verified on the live instance

- Stable **v4.0.1.4** published (tag `v4.0.1.4`, images for amd64 and
  aarch64) and the dev channel rebuilt the same commit as
  `4.0.1.4.20261202172204`; the amd64 HAOS instance runs that build.
- All three entries are `loaded` after a full restart of Home Assistant
  2026.12.0b6: the Duo primary, the ZNet mirror and the receive-only SDR
  mirror. Diagnostics report `integration_manifest.version` 4.0.1.4 and
  `issues: null` for all three.
- `homeassistant.reload_config_entry` on the primary — the path that used to
  re-register every device — returned in **0.38 s** and the entry was
  `loaded` again after **0.58 s**. That entry has 21 devices already
  registered in telldusd: the old loop re-read that registry once per device
  (21 × 106 = 2,226 connections, plus a parameter read per candidate); a
  reload now reads it once (106 connections).
- `system_log` has no entry from the integration. Two entries about
  `/addons/…/logs` appeared only because this verification fetched the app
  log through the Supervisor WebSocket proxy (the endpoint returns
  `text/plain`, the proxy expects JSON); they were cleared with
  `system_log.clear`.

### Not verified

- Not reproduced on the reporter's Odroid M1 with 41 devices. The fix is
  measured as TCP connections against a local fake daemon — the quantity
  that produced the timeout — not as wall-clock time on that hardware.
- The live instance has 21 devices in the primary entry, not 41, so startup
  was not timed at the reporter's size.

## 4.0.1.5 — a receiver callback says whether the frame is ours

Home Assistant 2026.12 changes `radio_frequency` receiver entities (core PR
#196465): the receiver's state updates only when a subscribed consumer says
the signal is a frame meant for it, so unknown remotes, other devices and
noise no longer trigger automations on that state. A consumer callback now
returns a `bool`; one that returns `None` still works but counts as "not
recognized" and logs a deprecation warning. Older versions ignore the value.

- `rf_transport.RfReceiverListener._on_signal()` returns `bool`, and the
  per-receiver wrapper `_handler()` passes it back to
  `async_subscribe_receiver()`:
  - `True` when the train decodes to an event or a sensor reading, whether
    or not that changes state — a repeat press inside the 0.4 s dedupe
    window, and a code no stored device claims yet, both count.
  - `True` for a structurally valid Luxorparts frame, which the learn flow
    keeps even when no device matches it.
  - `False` for a train shorter than 8 pulses, a signal off 433.92 MHz OOK,
    and a train none of the decoders name.
- No version check: the return value is ignored before 2026.12, and the
  callback keeps doing exactly what it did.
- `_decode()` is unchanged, so recognition and state changes stay separate:
  saying "ours" never creates an event by itself.

### Verified

- New `tests/test_rf_receiver_bool.py` loads the real `rf_transport` with the
  few Home Assistant names it imports stubbed, and runs 12 checks, all pass:
  a real receiver capture returns True and still raises an event; the same
  capture inside the dedupe window returns True with no second event; a
  seeded noise train returns False; a 4-pulse train and an 868 MHz signal
  return False; the wrapper Home Assistant calls returns the same values.
- `tests/test_rf_captures.py` still decodes all 11 real captures.
- `tests/test_rf_timings.py`, `tests/test_rf_decode.py`,
  `tests/test_rf_luxorparts.py` and `tests/test_radio_frequency.py` pass.
- CI on `main` is green. The first run (`3e95557`) failed only at ShellCheck:
  `integration.sh` used `cp -r`, whose behaviour is implementation-defined
  (SC2336). Commit `c61dfff` changes it to `cp -R`; nothing else in that file
  moved.
- Source and `tellsticklive/rootfs/usr/share/tellstick_local/` are identical;
  `tellsticklive/config.yaml` is untouched (the release workflow writes it).

### Not verified

- Not run on a live Home Assistant 2026.12 with a real `radio_frequency`
  receiver. The bool contract is exercised against stubbed Home Assistant
  names, and the decoding against recorded captures.

## 4.0.1.6 — housekeeping pass

**Branch:** `main` · **Date:** 2026-12-12

Routine `CHORES.md` pass on top of 4.0.1.5. No code and no behaviour change;
this build exists so the next test build carries a new version and the
verification notes below can be written.

### What ships

- **Version:** both manifests move 4.0.1.5 → 4.0.1.6 (fourth digit only), so
  Home Assistant reloads the integration instead of keeping the loaded copy.
- **History:** this section, and the missing CI note in 4.0.1.5 above.
- **User guide:** §14 *The Health dialog* now says which warnings the
  4.0.1.2–4.0.1.5 patches removed from the dialog.
- **Help links:** every `docs/USER_GUIDE.md#…` link in `strings.json` and
  `translations/en.json` was checked against the guide's headings. All of them
  resolve; nothing had to change.
- **Mirror:** `custom_components/tellstick_local/` and
  `tellsticklive/rootfs/usr/share/tellstick_local/` are identical.
- `tellsticklive/config.yaml` is untouched: the release workflows write it
  after a successful build.

### Verified

- Anchor check over both translation files: no missing heading. The script
  derives anchors the way GitHub does (lowercase, punctuation removed, spaces
  to hyphens).
- `diff -r` between the integration and its rootfs mirror reports only the
  untracked `__pycache__` directory.
- Both manifests parse as JSON and name 4.0.1.6; the changelog's top heading
  matches them.
- Changelog lines are 80 characters or less.

### Verified on the live instance

- Test release `4.0.1.6.20261212174808` was built by `create-test-release.yaml`
  (run 49005973589, success, amd64) and the dev-channel repository was updated
  to it. CI on `e159388` is green.
- The app was updated through the Supervisor API and raised
  `restart_required`. After one Home Assistant restart, on Home Assistant
  2026.12.2 / Home Assistant OS 18.5.rc1, all three entries are `loaded`: the
  Duo primary, the ZNet mirror and the receive-only SDR mirror. Diagnostics
  report `integration_manifest.version` 4.0.1.6 and `issues: []` for all
  three, and `system_log` holds no TellStick entry.
- The receiver callback was not exercised on air. The SDR receiver
  (`radio_frequency.sdr_433_92_mhz_rtl_tcp_ook_receiver`) delivered 0 frames:
  its state is stuck at 2026-12-02T15:07:56 and reloading its entry cleared a
  recorded `[Errno 104] Connection reset by peer` but produced no frame. A
  fineoffset frame sent through the Duo with `tellstick_local.poc_rf_command`
  did reach the radio (the Duo transmitter's state moved to 17:57:08), but the
  mirror's `signals_heard` stayed 0 and no sensor device was created. The bool
  return is therefore still covered by `tests/test_rf_receiver_bool.py` only.

## 4.0.1.7 — housekeeping pass

**Branch:** `main` · **Date:** 2026-12-22

Routine housekeeping bump on top of 4.0.1.6. No code and no behaviour change;
`main` has had no commits since the 4.0.1.6 release, and the release workflow
needs the next version to run.

### What ships

- **Version:** both manifests move 4.0.1.6 → 4.0.1.7 (fourth digit only), so
  the release workflow can tag a version after 4.0.1.6.
- **Changelog and history:** the new `## 4.0.1.7` section and this section.
- **Help links:** every `docs/USER_GUIDE.md#…` link in `strings.json` and
  `translations/en.json` was checked against the guide's headings. All 16
  unique anchors resolve, including the one ending in `ö`; nothing had to
  change.
- **Mirror:** `custom_components/tellstick_local/` and
  `tellsticklive/rootfs/usr/share/tellstick_local/` are identical.
- `tellsticklive/config.yaml` is untouched: the release workflow writes it
  after a successful build.

### Verified

- Anchor check over both translation files: no missing heading. The script
  derives anchors the way GitHub does (lowercase, punctuation removed, spaces
  to hyphens).
- `diff -r` between the integration and its rootfs mirror reports only the
  untracked `__pycache__` directory.
- Both manifests parse as JSON and name 4.0.1.7; the changelog's top heading
  matches them.
- The new `## 4.0.1.7` changelog section has no line over 80 characters
  (three older lines elsewhere in the file do).
- The `lint-changelog` and `lint-integration-versions` CI checks pass locally:
  the top changelog heading base equals the manifest base, and both manifests
  carry the same version.

### Failed run 51035448845

- "Create Stable Release" was dispatched on `main` (commit `0e1f1fd`) and
  failed in the "Determine release version" step with "Tag v4.0.1.6 already
  exists — bump the version first". Both manifests and the top of
  `tellsticklive/CHANGELOG.md` still named 4.0.1.6, which was released on
  12 Dec; `main` had no commits since. The deploy job was skipped, so no
  images were built and `config.yaml` stayed at 4.0.1.6.

## 4.0.1.8 — house code range validation (issue #136)

**Branch:** `fix/issue-136-house-code-range` · **Date:** 2026-12-27

### What ships

- **Cause:** the house `NumberSelector` capped each protocol in the form
  before `async_step_params()` ran. A comen code above 16777215 therefore
  showed the raw voluptuous text `Value XXXXXXXX.0 is too large` and gave no
  hint that the code fits arctech self-learning.
- **House field:** a number box, min 1, max 999999999, step 1. Unit and other
  numeric fields stay sliders. The parameter description shows the house range
  for the selected protocol and no longer says "sliders" for the house code.
- **Shared validation:** `_validate_house_code()` in `config_flow.py` checks
  the submitted house code against the real `min`/`max` from `WIDGET_PARAMS`.
  All five manual add flows (`by_brand`, `by_protocol`, `by_protocol_raw`,
  `by_protocol_native`, `by_protocol_native_nofix`) reach it through
  `async_step_params()`; no second check was added.
- **Messages:** the generic `house_out_of_range` names the protocol and its
  range. `comen_too_large` and `arctech_too_large` follow as hints for comen
  and arctech self-learning (widget 8). The generic message appears under the
  house field first, then the hint at the bottom of the form. No device is
  stored when a code is rejected.
- **Texts and docs:** new keys in `strings.json` and `translations/en.json`
  plus the rootfs mirrors; `docs/USER_GUIDE.md` §5.2, §16 (house code ranges
  and the ZNet dimmer limit) and §17 (Telldus Live migration).
- **Version:** both manifests move 4.0.1.7 → 4.0.1.8; new top
  `tellsticklive/CHANGELOG.md` section. `tellsticklive/config.yaml` is
  untouched.
- **Commits in one PR:** code, texts and tests; user guide; release prep.
  R8 prefers three PRs and allows one PR when Buffy asks for one; this request
  asked for one PR, with the release bump in its own commit.

### Verified

- `python3 tests/test_house_code_validation.py`: all checks pass, including
  boundaries, WIDGET_PARAMS ranges, number box config, translation keys,
  user guide anchors, comen transform and rootfs mirror equality.
- `pyflakes` on the changed Python files.
- JSON parse of `strings.json`, `translations/en.json`, both manifests and
  the rootfs mirrors; mirror `diff`.
- Changelog line length check (new 4.0.1.8 section) and the
  `lint-changelog` / `lint-integration-versions` comparisons locally.

### Not verified

- `python tests/test_ha_integration.py` needs a Home Assistant build with
  `homeassistant.components.radio_frequency` (2026.5+). The local Python 3.12
  environment can install only Home Assistant 2025.1.4, so the run stops at
  import before reaching these changes.
- Real ZNet hardware: 53656497, 56992275 and 24120058 as arctech
  self-learning are not verified here; test on the dev build with the
  reporter.

### Review round 1 (2026-12-27)

Reviewer passed AC1–AC24; AC25 not run (no hardware). Three findings fixed:

- **F2:** the comen hint no longer names "(TellStick native, unit-1 fix)";
  it says "Add the device with the arctech self-learning protocol and enter
  the same code." The arctech hint is unchanged and backend-neutral.
- **F3:** the comen and arctech hints now appear only when the code is above
  the protocol max. A code below the minimum shows only the generic
  `house_out_of_range` message.
- **F4:** the range sentence is shown only when the widget has a numeric or
  letter house field. `_house_range_text()` returns an empty string instead
  of a hard-coded "not applicable", and the params description adds the
  sentence through `{house_range_note}` only when there is one.

### Review round 3 (2026-12-28)

AC11 failed because the params description still said "The house code is a
number box" for widgets without a house field, such as Luxorparts 20. The
house-box sentence now uses the same condition as the range sentence. Widgets
without a numeric or letter house field get neither sentence.
