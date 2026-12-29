# main — 3.4.2.x timeline

## 3.4.2.10 — the RF burst was three repeats, not ten

**Branch:** `main` · **Date:** 2026-11-29 · **Type:** bug fix

The 3.4.2.9 diagnostics answered it with measured bytes. Pressing ON on the Duo
Luxorparts device and on the RF Luxorparts device gave:

```
LXDIAG switch  uid=luxorparts_selflearning_1_1 ctrl=TellStickController action=on
  frame=5002 520a 53732327…27192b
LXDIAG rf-in   frame=5002 520a 53732327…27192b  pulses=50 repeats=10
LXDIAG rf-out  repeat=10 timings=50(1150..-250) frame=5002 5203 53732327…27192b
```

Same pause byte, same 50-byte packet — and `R\x03` where the Duo sends
`R\x0a`. The RF path transmitted three repeats instead of ten.

Why: `TellStickRadioFrequency.__init__` set `self._is_duo` with
`entry.data.get(CONF_BACKEND) == BACKEND_DUO`, with no default. Every other
platform reads the backend as `entry.data.get(CONF_BACKEND, BACKEND_DUO)`, so
an entry created before the backend key existed is a Duo entry everywhere
except here. This one fell through to `NET_V1_MAX_PULSES = 199`, and
`timings_to_raw_frame()` then did `repeat = min(repeat, 199 // 50) = 3`.

That is exactly the reported symptom. Three repeats of a correct code switch a
receiver that already knows the code — so on/off looked perfect, and both
devices behaved identically. A receiver in learn mode wants the full burst and
would not learn from three packets, so only the Duo entry taught it.

Fix, two parts:

1. `_is_duo` now defaults the backend to `BACKEND_DUO`, like every other
   platform.
2. `timings_to_raw_frame()` no longer trims repeats against `max_pulses`. The
   frame is `P<pause> R<repeats> S<one packet>+` — the firmware repeats a single
   packet, so the repeat count costs no payload. Only a packet that does not
   fit the limit raises. (The Net v1 *inline* repeat path in `net_client.py`,
   which concatenates packets into `S`, keeps its own trim; that one is real.)

### Verified on the box

3.4.2.10 installed, Core restarted, then ON/OFF pressed on the RF device and ON
on the Duo device. Both now log the same frame byte for byte:

```
RF   rf-out  repeat=10 frame=5002 520a 53732327…27192b
Duo  switch          frame=5002 520a 53732327…27192b
```

3.4.2.11 removes the three `LXDIAG` lines again; the behaviour is unchanged.

## 3.4.2.9 — diagnostic: what the RF path finally transmits

**Branch:** `main` · **Date:** 2026-11-29 · **Type:** diagnostics only

A Luxorparts pair added to an entry on the Duo teaches a receiver when its ON
is pressed; the same pair added to an RF entry controls the receiver once it is
taught, but its ON does not teach it. Learn is not involved: both presses are
the ON burst (see "Settled" below). The working hypothesis is a small
difference in the burst the RF path finally transmits — small enough for a
paired receiver to accept, large enough for the learn decoder to reject.

The offline round trip is byte-identical, but it compares
`timings_to_raw_frame(parse_duo_frame(frame))` with `frame`, i.e. the code's own
two conversions. It never sees what the live chain hands to telldusd. So this
build logs the frame at each stage, at WARNING level so it lands in
**Settings → System → Logs** (debug logs are not reachable on the test box):

- `LXDIAG switch …` — the frame `switch._send_luxorparts_raw()` built (same
  function for the Duo device and the RF device).
- `LXDIAG rf-in …` — the frame `RfController.send_raw_command()` received and
  the pulses/repeats it parsed out of it.
- `LXDIAG rf-out …` — the frame `TellStickRadioFrequency.async_send_command()`
  rebuilt from the OOK timings and handed to the TellStick.

Pressing ON on the Duo device and on the RF device gives two sets of lines. If
`rf-out` differs from `switch` / `rf-in`, the conversion is the difference and
is fixed. If all three match, the frames are identical and the remaining
variable is outside the frame — then the next step is a send counter, not a
frame comparison.

Remove the three lines once the comparison is done.

## 3.4.2.8 — Luxorparts teach frame on RF and Net entries

**Branch:** `main` · **Date:** 2026-11-29 · **Type:** bug fix

Reported as "teaching works on the Duo, not on the RF entry" for the same
Luxorparts pair that controls fine on both.

The confirm step chose its teach strategy with this order:

1. `backend in (BACKEND_NET, BACKEND_RF)` → build a parameter dict and call
   `controller.learn(dict)`
2. `protocol == "luxorparts"` → send the ON burst as the teach frame

Luxorparts has no protocol stack anywhere, so the second branch was the only
correct one — but 3.4.2.6/3.4.2.7 put RF into the first, which asked the
transport for a learn frame that does not exist (`encode_command()` has no
`luxorparts` entry, and `RfController._send()` returns -1 quietly for a missing
learn frame). The device was added, on/off worked (it uses the ON burst the
receiver already knew), and nothing was ever transmitted for the teach. The Duo
entry was fine because it always reached branch 2.

Fix: the Luxorparts branch runs first, before the backend split, so every
backend that can send raw pulses (Duo, Net v1, RF) transmits the same ON burst
the on/off path uses.

### The signal itself is identical — checked, not assumed

The worry was that the RF route sends a slightly different ON burst than the
Duo. It cannot: `RfController.send_raw_command()` parses `P/R/S`, turns the `S`
payload into OOK timings, and `TellStickRadioFrequency.async_send_command()`
rebuilds a Duo frame from them. `tests/test_rf_timings.py` now asserts that this
round trip is byte-for-byte lossless for the Luxorparts ON and OFF frames
(pause byte, repeat byte and all 50 pulse bytes unchanged), so a receiver hears
exactly what a Duo would have sent. The receiver's last-send timestamp also
confirmed that the learn button transmitted.

### Settled: there is no separate learn signal

Luxorparts learn and ON are the same burst — same code, same `P\x02 R<10>
S<50 bytes>+` packet, same encoder (`luxorparts_build_raw_command()`). A
receiver in learn mode stores the ON code it hears, and the "Send learn signal"
button sends exactly that ON burst on Duo, Net v1 and RF. All testing, here and
on hardware, uses ON as the learning signal.

So when a receiver refuses to learn from one entry while on/off on that same
entry works, the difference is *when or whether* the burst is sent — not what it
contains. That is what the bug above was: nothing was transmitted at all. Do not
reopen the learn-vs-ON signal question; it has been measured, documented and
ruled out.

### Version

3.4.2.7 → **3.4.2.8** in both manifests and `tellsticklive/config.yaml`.

## 3.4.2.7 — the model suffix reaches the encoder

**Branch:** `main` · **Date:** 2026-11-29 · **Type:** bug fix

First end-to-end send from a radio-frequency entry, found by switching the
Proove code-switch device added in 3.4.2.6:

```
WARNING rf_transport: no encoder for arctech/codeswitch:proove turnon (house=C unit=3)
```

A stored device keeps the catalog model with its vendor suffix
(`codeswitch:proove`, `bell:proove`), while `_encode_net_v1_raw()` dispatches on
the base model (`codeswitch`, `bell`). `TellStickNetController._send_rf()` has
always stripped the suffix before calling the encoder; `RfController` passed the
stored string straight through, so every code-switch or bell device was refused.

Fix: `encode_command()` strips the suffix itself, so no transport can forget.
`encode_raw_pulses()` is untouched (its callers already pass the base model).
`tests/test_rf_timings.py` gains four golden checks: `codeswitch:proove`,
`codeswitch:nexa` and `bell:proove` now encode exactly like their base models.

### Version

3.4.2.6 → **3.4.2.7** in both manifests and `tellsticklive/config.yaml`.

## 3.4.2.6 — letter houses are letters again, devices on an RF entry add

**Branch:** `main` · **Date:** 2026-11-29 · **Type:** bug fixes

Two regressions found by adding a Proove code-switch device (house C, unit 3).

### 1. The letter house field showed numbers

`0c11d4d` turned every numeric parameter into a slider. For a `letter` field it
built a `NumberSelector` over `1..len(letters)`, so an arctech code switch asked
for house `1..16` where telldusd and the encoder expect `A..P`. The submit side
kept mapping the number back to a letter, which hid the mistake: the device was
stored correctly, but the form never showed the code the user was choosing.

Every manual add path goes through `async_step_params()`, so all of them were
affected: by brand, by protocol, raw, native, and both Net variants.

Fix: `_build_params_schema()` renders a `SelectSelector` (dropdown) with the
letters themselves, defaulting to the first free one. `_letter_param()` accepts
a letter or, for API clients and old flows, the 1..N number and returns the
letter, so nothing that already worked changes.

### 2. No device could be added to a radio-frequency entry

`c5fe5cd` taught the platforms to send through `RfController`, but
`async_step_confirm()` still chose between `BACKEND_NET` and "everything else is
a Duo". An RF entry fell into the Duo branch and called
`controller.add_device()`, which `RfController` does not have (it has no
daemon registry), so the step ended on `teach_failed` and nothing was stored.
The same device on a Duo entry added fine, which is how the two paths diverge.

Fix: the Net branch now covers `(BACKEND_NET, BACKEND_RF)` — build the
parameter dict, send the teach frame, store the dict in `device_id_map`. Also,
a protocol with no teach frame (arctech code switch) no longer logs a warning
when the pairing signal is "sent"; there is nothing to send, and the device is
still added.

### Files

- `config_flow.py` — `_letter_param()`, the letter branch of
  `_build_params_schema()`, the submit mapping, and the confirm-step branch.
- `rf_transport.py` — `_send()` treats a missing learn frame as a debug note.
- `strings.json` / `translations/en.json` — the params description says letter
  houses come from a list.
- `docs/USER_GUIDE.md` §5.2, `tellsticklive/CHANGELOG.md`.

### Version

3.4.2.5 → **3.4.2.6** in both manifests and `tellsticklive/config.yaml`.

## 3.4.2.5 — TellStick protocols over any radio_frequency transmitter

**Branch:** `main` · **Date:** 2026-11-29 · **Type:** new feature

Until now the integration was only a *provider* on Home Assistant's
`radio_frequency` building block (3.4.2.0): a Duo or Net v1 could send for
other integrations. This release adds the other direction — the integration
becomes a **consumer**, so its own device catalogue and protocols work for
users who own no TellStick at all, through an ESPHome CC1101, a Broadlink
RM4 Pro or any transmitter added later.

### Why this is small

The work was already done. `net_client.py` has carried raw pulse-train
encoders for every TX protocol since 3.4.0.0 (the Net v1 firmware only speaks
arctech natively, so everything else had to be built as pulses). This release
re-aims them at a new transport instead of writing new protocol code.

### Files

- `protocol_encoders.py` (new) — encoders and the arctech/everflourish
  constants moved verbatim out of `net_client.py`, plus
  `raw_frame_to_timings()`, `encode_raw_pulses()` and `encode_command()`.
  No Home Assistant imports: it is testable with plain Python.
- `net_client.py` — keeps a re-export so the Net path and both test suites
  keep their import sites; behaviour unchanged (all 21 golden frames match).
- `rf_transport.py` (new) — `async_list_transmitters()`,
  `async_send_pulses()`, `parse_duo_frame()` and `RfController`. The only
  module that imports `homeassistant.components.radio_frequency`.
- `const.py` — `BACKEND_RF`, `CONF_RF_TRANSMITTER`,
  `RF_TRANSMITTER_FREQUENCY = 433_920_000`, `RF_TRANSMITTER_REPEATS = 10`.
- `config_flow.py` — third menu option `rf`, a transmitter picker, and
  `_is_hub_entry()` accepts an RF entry (it has no host).
- `__init__.py` — an `elif backend == BACKEND_RF` branch that builds the
  controller and a parameter `device_id_map`; `_register_mirror_devices()`
  treats an RF mirror like a Net mirror (parameter dicts, no telldusd).
- `radio_frequency.py` — an RF-backend entry **returns early**, so it never
  registers itself as a transmitter (no self-send loop).
- `strings.json` / `translations/en.json` — menu option, `rf` step,
  `no_transmitters` abort.
- `tests/test_rf_timings.py` (new) — 21 golden frames, frame↔timings
  round trip, and the transport-limit split (`_s_only` caps only when the
  caller passes a limit).

### Decisions

- **The 199-byte limit moved to the transport.** `_s_only()` no longer
  refuses long frames by default; that number is `sendPacket[200]` in the Net
  v1 firmware, not a property of a protocol. Other transmitters have other
  (or no) limits and the platform exposes no way to query them, so the RF path
  sends and lets the provider raise its own error.
- **Provider-agnostic by construction.** Discovery uses
  `async_get_transmitters(433_920_000, OOK)` and sending uses
  `async_send_command`; no provider module is imported and no entity class is
  inspected. An RFXtrx provider (drawn but not implemented upstream), a
  HackRF proxy or a future integration all work with no change here.
- **`RfController` is duck-typed on purpose.** Platforms call
  `controller.turn_on(device_id)` with the dict from `device_id_map`, exactly
  as on the Net backend, so `switch.py`, `light.py`, `cover.py` and
  `button.py` were not touched. Luxorparts, Generic RF replay and the curtain
  motor work through `send_raw_command()`, which parses the Duo wire form.
- **Repeats are a hint, the gap is the provider's.** `R` from the encoder
  becomes `repeat_count`; we do not model inter-packet pause behaviour per
  provider, because the Luxorparts measurement showed how receiver-specific
  that is.

### One loop the live test found

An RF mirror pointing at a transmitter that the *mirrored entry itself*
provides feeds back: the entity sends → the mirror sends through the platform
→ the provider transmits and mirrors that frame → the mirror sends again,
forever. The guard is the relationship, not the hardware: `RfController` may
keep pointing at our own transmitter (an RF entry with devices of its own,
or a mirror of a *different* entry), and third-party transmitters mirror
freely, because their providers do not mirror anything back. Only the
self-mirror is refused — in `async_step_mirror_setup` with an error, and
again in `_setup_mirror_entry()` for entries that already exist.

### Not verified in the sandbox

No Home Assistant here (2026.11.3 requires Python 3.14.2, this sandbox has
3.12), so the HA-importing suites were not run locally. Local
checks were `py_compile` on every module, `pyflakes` on the changed files and
`tests/test_rf_timings.py`. The device-side check follows on the test
instance.

### Version

3.4.2.3 → **3.4.2.5** in both manifests and `tellsticklive/config.yaml`.
The app only copies the integration when the manifest version changes, so a
fix without a bump never reaches Home Assistant.

## 3.4.2.3 — version bump for the documentation release

**Branch:** `main` · **Date:** 2026-11-27 · **Type:** release housekeeping

The documentation work was committed and released as 3.4.2.2 without bumping
the fourth digit, which is the one mistake that always causes trouble: the
app's `cont-init.d/integration.sh` copies the bundled integration into
`/config/custom_components/tellstick_local` only when the manifest versions
differ. A rebuilt image whose version equals the installed one therefore keeps
the old files on disk — silently.

3.4.2.2 → **3.4.2.3** in `manifest.json` (both copies), `tellsticklive/config.yaml`
and the changelog. No code changed; the previous 3.4.2.2 sections stay below.

## 3.4.2.2 — PoC service that sends raw OOK through radio_frequency

**Branch:** `main` · **Date:** 2026-11-27 · **Type:** diagnostic

Needed to test split frames against a real Luxorparts socket without
installing a consumer integration, and without putting the protocol into this
project.

### What it does

`tellstick_local.poc_rf_command` takes `timings` (signed µs), `repeat` and
`frequency`, builds an `rf_protocols.commands.ook.OOKCommand` and calls
`homeassistant.components.radio_frequency.async_send_command()` — the exact
call Novy and Honeywell make. The protocol lives in the service call, not in
the code. It returns the frame bytes our provider emitted, so they can be
diffed against a reference capture.

Guarded by `RF_CONSUMER_AVAILABLE` so an older Core only loses this action.

### Version

3.4.2.1 → **3.4.2.2**.

### Hardware result — what the radio_frequency path can and cannot do

Measured on the test instance against three real Luxorparts sockets, using a
throwaway consumer integration (`tools/luxorparts_consumer/`, not shipped) that
sends the 24 verified pairs through `radio_frequency.async_send_command()`:

- **The provider path works.** A consumer integration with no TellStick code
  in it switches real sockets on and off: consumer → `rf_protocols.OOKCommand`
  → `async_send_command()` → our transmitter → telldusd → Duo → air.
- **The Homey cipher never works.** Every generated code was tried over months
  of use and none has ever switched a socket. Only the 24 pairs recorded from
  Telldus Live (`LX_LPD_LIST`) do. The consumer carries that table.
- **Every frame is byte-identical to the proven encoder.** All 24 pairs, ON and
  OFF: `timings_to_raw_frame()` output equals
  `luxorparts_build_raw_command(code, "lx_live")`.
- **Split frames cannot be validated with a Luxorparts receiver.** The protocol
  has no duration above 2550 µs, so the only way to force a split is a longer
  inter-packet gap, and that is exactly what the receiver rejects:

  | gap | frame | wire value | socket reacts |
  |---|---|---|---|
  | 250 µs | 56 B | `…19` (2250 µs with the Duo pause) | yes |
  | 2600 µs | 58 B | `…ff 01 05` (255+5) | no |
  | 3000 µs | 58 B | `…ff 01 2d` (255+45) | no |
  | 6000 µs | 60 B | `…ff 01 ff 01 5a` | no |

  The split logic itself is correct — the bytes are what they should be — but a
  receiver that expects ~2.25 ms of silence before the next packet treats the
  longer pause as the end of the message. The same split gap is worth testing
  with a protocol that has genuinely long durations, not with this one.

### Release documentation (CHORES)

- `README.md` gained an **RF transmitter** section pointing at User Guide §18.
- `docs/USER_GUIDE.md` §18: the splitting bullet now carries the measurement —
  a receiver that expects the natural short silence stops answering at 2600 µs
  and above, so "split" is not a free win on every device.
- `tellsticklive/DOCS.md`: one sentence of the same in the transmitter section.
- `tellsticklive/CHANGELOG.md` 3.4.2.2: notes that this is the first stable
  release since 3.3.3.0, so readers know where the 3.4.0.x/3.4.1.x sections
  come from.
- Version unchanged at **3.4.2.2** — documentation only, no code changed.

## 3.4.2.1 — the transmitter entity was registered disabled

**Branch:** `main` · **Date:** 2026-11-27 · **Type:** bug fix

Found by testing 3.4.2.0 on a real instance: the platform ran, the config
entry had `backend=duo`, the controller answered `supports_raw_pulses() ==
True`, and still no entity existed — and the log was empty.

### Cause

The entity *was* created, but the registry entry came out with
`disabled_by: integration`. Home Assistant does that when the config entry has
`pref_disable_new_entities` set: `async_get_or_create()` overrides its
`disabled_by=UNDEFINED` with `RegistryEntryDisabler.INTEGRATION`. A disabled
entity is never added to the component, so it is invisible in the UI **and**
invisible to `async_get_transmitters()` — the feature could never have worked
on such an entry.

### Fix

`radio_frequency.async_setup_entry()` now claims the registry entry itself
before adding the entity, with `disabled_by=None`, which bypasses the
preference. An entry already disabled by 3.4.2.0 is switched back on and the
config entry reloads once, which picks the entity up in the same start.

### Verified live

On the instance: enabling the entity by hand and reloading the entry produced
`radio_frequency.tellstick_duo_<host>_rf_transmitter` with
`device_class=transmitter` and state `unknown` — the platform, the `duo`
backend and the entity all work.

Then 3.4.2.1 was installed on the same instance (dev channel, the app updated
and restarted Core itself) with the registry entry deleted first, so the
entity had to be registered from scratch while the entry still carried
`pref_disable_new_entities: true`. Result: the entity came back on its own,
`disabled_by: None`, `hidden_by: None`, `device_class: transmitter`, state
`unknown`. The fix holds for a fresh registration; the re-enable path for
entries already disabled by 3.4.2.0 is unit-tested only.

What is still unproven is a transmission: that needs a consumer integration
(Novy / Honeywell / third-party) and something that listens.

### Consumer side verified live (3.4.2.1)

Home Assistant's own Novy Cooker Hood integration was added through its config
flow, driven over the REST config-flow API:

- The `transmitter` selector was built from `async_get_transmitters(433.92 MHz,
  OOK)` and contained exactly one entry: our
  `radio_frequency.tellstick_duo_<host>_rf_transmitter`. That is the proof the
  provider is selectable, which a disabled entity never is.
- Picking it and submitting ran Novy's own `test_light` step, which sends the
  LIGHT command twice with 1.5 s in between. The flow landed on the
  `test_light` menu (not `test_failed`), so both transmissions returned without
  an error.
- Finishing created the entry: `fan.novy_cooker_hood` and
  `light.novy_cooker_hood_light`.
- `light.turn_on` and `fan.turn_on` were then called: both answered 200 and the
  transmitter's state advanced to each send's timestamp
  (`2026-11-27T01:24:04.584`, `…01:24:10.320`), i.e. every command went through
  `TellStickRadioFrequency.async_send_command` and came back 0 from telldusd.
  No `frame_too_long`, `no_timings` or `transmit_failed` anywhere in
  `system_log`.

So: a protocol that lives entirely outside this project (Novy's, from
`rf_protocols`) can be added, bound to a device, and sent through our hardware.

Still not proven: that the pulses leave the antenna. Nothing in this setup
listens on 433 MHz, so the evidence stops at "telldusd accepted and transmitted
the frame". A real Novy hood — or any receiver — is needed for that last step.

### Version

3.4.2.0 → **3.4.2.1**.

## 3.4.2.0 — TellStick as a `radio_frequency` transmitter

**Branch:** `main` · **Date:** 2026-11-27 · **Type:** new feature

### What was added

Home Assistant 2026.5 introduced the `radio_frequency` building block: an
integration owns RF hardware and exposes it as a transmitter entity, and device
integrations send through it. A TellStick Duo or an original TellStick Net (v1)
now registers such an entity, so any consumer integration (Novy Cooker Hood,
Honeywell String Lights, third-party ones, and anything added later) can send
through our hardware. **No protocol code was added to this project** — the
consumer supplies `get_raw_timings()`, we only translate.

### Files

- `custom_components/tellstick_local/radio_frequency.py` (new) — platform and
  `TellStickRadioFrequency` entity. Skips mirror entries and any backend whose
  `supports_raw_pulses()` is false.
- `const.py` — `PLATFORMS` gains `radio_frequency`; `NET_V1_MAX_PULSES = 199`;
  new `timings_to_raw_frame()` + `_timing_ticks()`.
- `net_client.py` — `supports_raw_pulses()` (true only for product
  `TellStickNet`); `_NET_V1_MAX_PULSES` now aliases the const value.
- `client.py` — `supports_raw_pulses()` returns `True` for a Duo.
- `manifest.json` (both copies) — `3.4.2.0`, `homeassistant: 2026.5.0`,
  `dependencies: ["radio_frequency"]`.
- `strings.json` / `translations/en.json` — `rf_transmitter` entity name plus
  `no_timings`, `frame_too_long`, `transmit_failed` exceptions.
- `tests/test_radio_frequency.py` (new) — conversion, splitting, repeat
  clamping, Net v1 trimming and refusal, empty timings.
- `docs/USER_GUIDE.md` §18, `README.md`, `tellsticklive/CHANGELOG.md`.

### Decisions

- **Min HA raised to 2026.5.0** (user decision), and the platform still guards
  its import: Home Assistant does not enforce the `homeassistant` key for
  custom integrations, so without the guard an older Core would fail to set up
  the *whole* integration. With it, only this optional feature is skipped.
- **Long timings are split, not clamped.** A timing byte saturates at 2550 µs,
  so anything longer becomes chunks separated by a one-tick (10 µs) seam — the
  construct already proven for the ~4.9 ms start mark of a replayed blind
  remote (`2550 + 10 + 2340`).
- **Simplest mirror handling** (user decision): the provider awaits
  `async_mirror_raw_command()` with the existing `_RF_MIRROR_DELAY_S = 0.7`.
  No task, no burst model, no change to `entity.py`.
- **Mirror entries and ZNet never get an entity.** A mirror is infrastructure
  and a ZNet cannot replay raw frames, so neither may appear in a consumer's
  transmitter dropdown.
- **`timings_to_tellstick_bytes()` and `generic_rf_build_raw_command()` are
  untouched**, so Luxorparts, Generic RF replay and the Tuya curtain motor
  transmit byte-for-byte as before.

### Not verified

- No Home Assistant instance or TellStick hardware in the build sandbox, so
  `tests/test_ha_integration.py` could not run here and no RF transmission was
  observed. The splitting seam and the 10 µs quantisation still need hardware
  confirmation with one consumer integration (Novy or Honeywell) and one
  split-heavy protocol before this is called proven.

### Live check on a real instance (read-only)

A live HAOS instance was inspected over the REST API before this version was
installed: Core **2026.11.3**, `radio_frequency` present among loaded
components, `tellstick_local` loaded, 26 TellStick entities including
`selflearning-switch:lx_live` devices and three covers — i.e. raw-pulse capable
hardware (Duo and/or Net v1), the case this feature exists for. As expected,
`radio_frequency` entities were still **0**, because 3.4.1.5 does not contain the
platform. `/api/error_log` answers 404 on 2026.11 for a user token, so logs must
be read in the UI.

### Not covered by tests

The consumer side (Novy / Honeywell / third-party) is not installed on the test
instance, so the entity's presence in a transmitter dropdown is unverified, and
no RF transmission has been observed.

### Version

3.4.1.5 → **3.4.2.0** in both manifests and in `tellsticklive/config.yaml`.
