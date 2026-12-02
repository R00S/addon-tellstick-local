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
