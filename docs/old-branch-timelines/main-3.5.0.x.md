# main — 3.5.0.x timeline

Previous versions (3.4.2.x) are in [`main-3.4.2.x.md`](main-3.4.2.x.md).

## 3.5.0.0 — TellStick as an RF receiver (experimental)

**Branch:** `main` · **Date:** 2026-11-29 · **Type:** new feature, experimental

Home Assistant 2026.5's `radio_frequency` building block is not send-only. It
defines `RadioFrequencyReceiverEntity`, `async_get_receivers(hass, frequency=…,
modulation=…)` and `async_subscribe_receiver(hass, entity_id, callback)`, and the
unit of data is:

```python
RadioFrequencyReceivedSignal(timings=[…µs…], frequency=433920000,
                             modulation=ModulationType.OOK)
```

Raw timings. This project had only the transmitter half, and could not publish
timings because the hardware never gives us any: a Duo arrives as telldusd's
`TDRawDeviceEvent` and a Net/ZNet as a `7:RawData` packet, both already decoded
(`class:command;protocol:arctech;house:…;unit:…;method:turnon`). There is no
raw-capture mode in telldusd.

So the receiver is built the only way it can be: **re-encode the decoded event**.
`protocol_encoders.event_to_timings()` runs the same encoder that would send the
code and returns its pulse train as signed µs timings; the entity publishes
that through `_handle_received_signal()`.

Consequences, all documented for users:

- The timings describe the code, they are not a measurement of the air. Two
  remotes sending the same code produce identical timings.
- A protocol with no encoder produces no signal at all.
- Undecodable signals never reach us — telldusd drops them.

### Implementation

- `radio_frequency.py`: new `TellStickRadioFrequencyReceiver`
  (`RadioFrequencyReceiverEntity`), subscribed to the entry's `SIGNAL_EVENT`
  dispatcher, translation key `rf_receiver`, unique id `<entry>_rf_receiver`.
- `async_setup_entry()` now builds a list: the receiver is added for **every**
  non-RF, non-mirror entry (a Net v2 / ZNet can receive even though it cannot
  send raw frames), while the transmitter is still only added when
  `supports_raw_pulses()` is true.
- `_async_register_transmitter()` became `_async_register_entity(hass, entry,
  key, suggested)` so both entities get the same
  `disabled_by=integration` handling.
- `protocol_encoders.event_to_timings(protocol, model, house, unit, method,
  param=None)` — HA-free and unit tested.
- `strings.json` / `translations/en.json`: `rf_receiver` →
  "RF receiver (experimental)".

### Why "experimental"

The owner has only Duos and ZNets, so this was built and reviewed without a
consumer integration and without hardware observation of a subscriber. The
transmit half is beta (it has been measured on a receiver); the receive half has
not been exercised end to end at all.

### Tests

`tests/test_rf_timings.py` gained receiver checks: arctech self-learning and
`codeswitch:proove` events produce timings, the timings alternate from a mark,
and an unknown protocol yields `None`. `tests/test_net_protocol_encoding.py`
cannot run in this sandbox (no `voluptuous`) — unchanged from before this work.

### Version

3.4.2.11 → **3.5.0.0** in both manifests and `tellsticklive/config.yaml`.
