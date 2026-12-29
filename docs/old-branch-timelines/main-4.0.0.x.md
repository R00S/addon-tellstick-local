# main — 4.0.0.x timeline

The 3.5.0.x and 3.6.0.x lines are in
[`main-3.5.0.x.md`](main-3.5.0.x.md) and
[`main-3.6.0.x.md`](main-3.6.0.x.md). Earlier work (3.4.x) is in
[`main-3.4.2.x.md`](main-3.4.2.x.md) and `main-3.2.0.x.md`.

## 4.0.0.1 — RF protocols without an integration, `.sub` import, repeat fix

**Branch:** `main` · **Date:** 2026-11-30

### What ships

- **`rf_protocol` platform** (`rf_protocol.py`, `rf_protocols_devices.py`): one
  optimistic switch per stored device. Protocols: EV1527, PT2262, Hörmann HSM,
  Marantec, Pilota Casa. Each builder passes the 433.92 MHz frequency and its
  timings go through `RfController.send_timings`, so sync spaces survive.
  Devices are stored in `options[CONF_DEVICES]["rfp_<token>"]` with
  `rf_protocol_key`, `rf_protocol_on`, `rf_protocol_off`; the uid prefix keeps
  `button.py`, the device maps and the mirror registration away from them.
- **Coverage rule:** a protocol is not ported when Home Assistant already has a
  `radio_frequency` consumer for it. Excluded: Somfy RTS (`somfy-rts`, HACS),
  KAKU (core KlikAanKlikUit), Novy and Honeywell String Lights (core). CAME is
  also absent: `rf-protocols` 4.3.0 has no `came` module (it exists on `main`
  upstream only), so importing it would break the flow on current HA.
- **`.sub` import** (`rf_codes.py`): Flipper RAW files and bare timing lists;
  `generic_rf_import` step in the by-brand/by-protocol menus.
- **Generic RF on an RF backend** now sends true timings (`send_timings`) in
  switch/light/cover instead of the clamped Duo tick frame.
- **Capture from RF receivers:** `_check_rtl433_logs_for_signal` falls back to
  the entry listener's `last_signal` (freshness bounded by the listen start).
- **Structural family hint** (`rf_decode.classify_family`) stored in
  `last_signal["family"]`, shown by diagnostics.
- **Repeat semantics:** `timings_to_raw_frame(timings, command.repeat_count + 1)`
  on the provider; `total_frames_to_additional_repeats()` (const) on the
  consumer path.
- **Frequency honesty:** `SUPPORTED_FREQUENCY_RANGES` narrowed to
  433.79–434.05 MHz for the crystal-fixed front end.

### Verified

- `tests/test_rf_protocols_devices.py` (registry exclusions, defaults encode for
  all five protocols, >2550 µs sync present, repeat conversion, parameter
  validation, `.sub`/RAW parsing, family hint), run against `rf-protocols`
  4.3.0.
- `py_compile` of every touched module; both translation files parse and
  contain the three new steps.
- Existing `test_rf_decode`, `test_rf_timings`, `test_rf_luxorparts`,
  `test_rf_captures` still pass.

### Not verified

- No Home Assistant 2026.11 instance here (`.venv` is 2025.1 without the
  `radio_frequency` component), so the config flow, platform setup and a real
  transmit were not exercised; `tests/test_device_types.py` and
  `test_radio_frequency.py` fail for that pre-existing environment reason.
- No over-the-air test: no EV1527/PT2262/Hörmann/Marantec/Pilota remote or
  receiver was available, so "the encoder produces the documented frame" is
  all that is proven.
- TellStick transmission of imported `.sub` codes remains limited by the
  2550 µs timing byte (documented, not fixed).

## 4.0.0.0 — first stable release since 3.4.2.3

**Branch:** `main` · **Date:** 2026-11-30
**Type:** stable release (maintainer-approved version line)

3.4.2.4 through 3.6.0.20 were built and tested but never published to the
stable channel, because `tellsticklive/config.yaml` stayed at 3.4.2.3: no
Docker image existed for the later versions, so offering them would have
handed HAOS users a version to install that did not exist (issue #132).
This release promotes the tested line and publishes images for it.

### What ships

Everything below was already merged on `main`; this release only names it.

- **Luxorparts / Cleverio**, the whole feature:
  - raw 25-bit PWM frame building and decoding (`const.py`,
    `protocol_encoders.py`, `rf_decode.py`), code << 3 as the stored value;
  - a physical remote can be **learned** (`luxorparts_capture` +
    `luxorparts_off` in `config_flow.py`): the ON code is captured, then the
    OFF code, and the pair is stored verbatim in
    `options["luxorparts_learned"]` under `luxorparts_learned_<hex>`;
  - the learn device type sits inside the by-brand and by-protocol lists
    (`LX_LEARN_LABEL`), not in a menu of its own;
  - an unknown Luxorparts press raises an `integration_discovery` card with
    `button` and `target`, so a raw code is never auto-added as a guess;
  - the pair lists (`LX_BETA_MODEL`, `LX_EXPERIMENTAL_MODEL`) remain for the
    sockets added by pair number;
  - learned pairs of removed devices no longer reserve their codes.
- **Home Assistant Radio frequency** (`radio_frequency.py`, `rf_transport.py`):
  - provider: a Duo or Net (v1) entry publishes a transmitter; every entry
    publishes a receiver (experimental, timings re-encoded from the decoded
    telldus event);
  - consumer: a `BACKEND_RF` entry with no radio of its own sends through any
    433.92 MHz OOK transmitter and listens through any receiver Home
    Assistant lists;
  - provider discovery goes only through `async_get_transmitters` /
    `async_get_receivers`; no provider is named in code.
- **TellStick Net (v1)** raw-pulse sending for every Duo protocol
  (arctech verified; the rest ported byte for byte).
- **RTL-433 sensors** over MQTT and **Generic RF record/replay**, both behind
  optional settings.
- The 40+ fixes and behaviour changes catalogued in
  `tellsticklive/CHANGELOG.md` under 3.4.2.4–3.6.0.20 and narrated in the
  two older timeline files.

### Verified on air

- Luxorparts learn flow on a Duo (entry `01KHYHN6H4E03DN2QCPX88S96W`, mirror
  `01M8P2V9JB2XKNASD6B95VV4FA` owning the SDR receiver): ON captured as
  `0x5e14538`, OFF as `0x5a59738`, `turn_on`/`turn_off` both heard back on
  the receiver, entity state correct both ways.
- The transmitter half of the RF platform, measured at a receiver.
- Receiving through a `radio_frequency` receiver (the learn flow above is one
  of its consumers).

### Not verified

- A third-party consumer integration subscribing to this project's receiver.
- Broadlink or ESPHome as the transmitter for a `BACKEND_RF` entry.
- A TellStick Net (v1) for anything except arctech.

### Known gaps in the RF platform support

- `radio_frequency.py` imports the receiver classes in the same `try` as the
  transmitter class, so on Home Assistant 2026.5–2026.10 (transmitter
  platform only; receiver support landed in 2026.11) the import fails and
  **no** transmitter is published. `rf_transport.async_list_receivers()`
  also calls `async_get_receivers()` unguarded and catches only
  `HomeAssistantError`, so the RF add flow raises `AttributeError` there.
  The manifest minimum is 2026.5, so this is a real compatibility gap, left
  as is by maintainer decision for this release.
- The consumer path uses the documented helper functions directly instead of
  `RadioFrequencyTransmitterConsumerEntity` /
  `RadioFrequencyReceiverConsumerEntity`, so provider availability is not
  tracked and a receiver update causes one unsubscribe/resubscribe.
- `async_send_command` is called without a `context`, so the logbook cannot
  attribute a transmission to the automation that caused it.
- The receiver's timings are this project's encoding of the decoded code,
  not an air capture; protocols without an encoder publish nothing.

### Release mechanics

- Stable: **Actions → Create Stable Release** on `main`. It writes
  `tellsticklive/config.yaml` to 4.0.0.0, tags `v4.0.0.0`, publishes the
  GitHub release from the top `CHANGELOG.md` section, then calls
  `deploy.yaml` for `:4.0.0.0` and `:latest` on aarch64 + amd64.
- Dev channel: **Actions → Create Release** (`release_type: test`) rebuilds
  a timestamped `4.0.0.0.<timestamp>` for all arch and writes the dev
  repository's `tellsticklive/config.yaml` and one-entry changelog, so dev
  users get the same code as a normal update.

## 4.0.0.2 — RF protocol devices could never appear

Patch on the 4.0.0.1 line. Fix only; no new behaviour.

### Cause

`const.PLATFORMS` listed a platform called `rf_protocol`, backed by
`custom_components/tellstick_local/rf_protocol.py`. Home Assistant does not
allow a config-entry integration to invent a platform name: every forwarded
platform is resolved as an integration domain
(`homeassistant/setup.py::async_prepare_setup_platform` calls
`loader.async_get_integration(hass, platform_name)`, and
`ConfigEntries._async_forward_entry_setup` calls `async_setup_component()` with
the platform name). `rf_protocol` is not an integration, so setup logged

    Setup failed for 'rf_protocol': Integration not found.

and no RF protocol switch was ever created — on every backend, not only `rf`.
`4.0.0.1` shipped this; the entity code itself was never exercised on HA.

### Fix

- `rf_protocol.py` is no longer a platform. Its `async_setup_entry` became
  `async_setup_rf_protocol_entities`, called from `switch.py`'s
  `async_setup_entry` after the ordinary switch devices.
- `"rf_protocol"` removed from `PLATFORMS`; a comment there now records the
  rule so a private platform name is not added again.
- `switch.py`'s own discovery handler ignores `protocol:rf_protocols` events
  (`_is_switch()` sees a model that is not in `_SWITCH_MODELS`), so the two
  paths do not create duplicate entities for one stored device.

### Verified

- `rf_protocol.py`, `switch.py` and `const.py` compile, and `PLATFORMS` no
  longer contains `rf_protocol` (`.venv/bin/python -m py_compile`).
- Import graph: `switch` → `rf_protocol` → `rf_protocols_devices`, no cycle and
  no third-party import at module level.
- `tests/test_rf_protocols_devices.py` — encodes unchanged, still skips without
  `rf-protocols`.

### Not verified

- No HA 2026 runtime here (`.venv` is HA 2025.1.4 without
  `homeassistant.components.radio_frequency`), so the entity itself was not
  created, clicked or state-restored. The load path is fixed by matching HA's
  documented platform rule, not by an observed entity in a running Core.
