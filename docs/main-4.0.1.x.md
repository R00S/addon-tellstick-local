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

- The reconfigure flow was not driven end-to-end against a live entry; the
  warning-free path is verified by reading 2026.12's `config_entries.py` and
  by the import/flow tests, not by a running reconfigure.
- The Health dialog and the global Add device dialog were not rendered; there
  is no Home Assistant frontend in this workspace.
- `tellsticklive/config.yaml` is intentionally untouched: the dev channel's
  config names `dev`, and stable is written by `deploy.yaml` after a build.
