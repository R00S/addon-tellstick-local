# TellStick Local — User Guide

> **Applies to:** TellStick Local v3.3+ · Home Assistant Core 2025.2+
>
> This guide covers every feature from first installation through advanced use.
> Use the table of contents to jump to the section you need.

---

## Table of Contents

1. [What is TellStick Local?](#1-what-is-tellstick-local)
2. [Prerequisites](#2-prerequisites)
3. [How it works](#3-how-it-works)
4. [Installation](#4-installation)
   - 4.1 [Install the TellStick Local app](#41-install-the-tellstick-local-app)
   - 4.2 [Accept the setup prompt](#42-accept-the-setup-prompt)
5. [Pairing devices](#5-pairing-devices)
   - 5.1 [Automatic add (press-to-discover)](#51-automatic-add-press-to-discover)
   - 5.2 [Self-learning teach (Add device button)](#52-self-learning-teach-add-device-button)
   - 5.3 [Kjell & Company / Tuya-MOES curtain motor (Duo only)](#53-kjell--company--tuya-moes-curtain-motor-duo-only)
   - 5.4 [Pairing, factory reset and end positions](#54-pairing-factory-reset-and-end-positions-the-motors-own-buttons)
   - 5.5 [Import a Flipper .sub / RAW code](#55-import-a-flipper-sub--raw-code)
   - 5.6 [Record a remote (Generic RF)](#56-record-a-remote-generic-rf)
   - 5.7 [RF protocol devices (EV1527, PT2262, Hörmann, Marantec, Pilota Casa)](#57-rf-protocol-devices-ev1527-pt2262-hörmann-marantec-pilota-casa)
   - 5.8 [Somfy RTS, KAKU, Novy and Honeywell String Lights](#58-somfy-rts-kaku-novy-and-honeywell-string-lights)
6. [Editing a device](#6-editing-a-device)
7. [Grouping devices](#7-grouping-devices)
   - 7.1 [Grouping multi-probe sensors](#71-grouping-multi-probe-sensors)
   - 7.2 [Grouping any device under a shared HA device](#72-grouping-any-device-under-a-shared-ha-device)
8. [Mirror / range extender](#8-mirror--range-extender)
9. [Remote Duo without a long cable (USB/IP)](#9-remote-duo-without-a-long-cable-usbip)
   - 9.1 [Attach the Duo to Home Assistant](#91-attach-the-duo-to-home-assistant)
   - 9.2 [The box next to the Duo](#92-the-box-next-to-the-duo)
   - 9.3 [Paid alternative: VirtualHere](#93-paid-alternative-virtualhere)
   - 9.4 [Caveats](#94-caveats)
10. [Removing and ignoring devices](#10-removing-and-ignoring-devices)
11. [Pre-configuring devices in the app YAML](#11-pre-configuring-devices-in-the-app-yaml)
12. [Supported devices](#12-supported-devices)
    - 12.1 [Auto-discoverable (press a button → device appears)](#121-auto-discoverable-press-a-button--device-appears)
    - 12.2 [TX only (add via Add device button)](#122-tx-only-add-via-add-device-button)
13. [Events for automations](#13-events-for-automations)
    - 13.1 [Device events (remote button presses)](#131-device-events-remote-button-presses)
    - 13.2 [Sensor events (temperature, humidity, etc.)](#132-sensor-events-temperature-humidity-etc)
14. [Debugging](#14-debugging)
15. [Troubleshooting](#15-troubleshooting)
16. [Known limitations](#16-known-limitations)
17. [Migrating from the old add-on (with Telldus Live)](#17-migrating-from-the-old-add-on-with-telldus-live)
18. [TellStick as an RF transmitter (for other integrations)](#18-tellstick-as-an-rf-transmitter-for-other-integrations)
19. [Sending through an RF transmitter (no TellStick)](#19-sending-through-an-rf-transmitter-no-tellstick)
20. [TellStick as an RF receiver, experimental](#20-tellstick-as-an-rf-receiver-experimental)
21. [Hearing through an RF receiver (no TellStick)](#21-hearing-through-an-rf-receiver-no-tellstick)

---

## 1. What is TellStick Local?

TellStick Local makes **TellStick Duo** (USB) and **TellStick Net / ZNet** (LAN) 433 MHz
hardware work in Home Assistant OS with no cloud, no Telldus Live account, and no YAML
file editing. Every device is managed entirely through the HA GUI and the HA companion app
(Android/iOS).

**Hardware support status:**

| Hardware | Status | What it means |
|---|---|---|
| **TellStick Duo** (USB) | **Stable** | Every feature in this guide. |
| **TellStick Net v2 / ZNet** (LAN) | **Supported, with limitations** | No longer experimental: event reception, sensor decoding and on/off work. The device's own firmware does the RF encoding, so only `arctech` and `comen` can be sent (`everflourish` under test), and arctech dimmers only switch on at full brightness. |
| **TellStick Net (v1)** (original, C firmware) | **Experimental** | Replays raw RF pulses, so it sends every Duo protocol and dims correctly. Arctech on/off, learn and dim are confirmed on hardware; the other protocols are ported but not yet verified on a v1. |

See [Section 16](#16-known-limitations) for the details behind each limitation.
Release notes for each version are in the app's **Changelog** tab in HAOS.

**What you get:**

| Capability | Description |
|---|---|
| **Auto install prompt** | Install the app → HA automatically offers "Set up TellStick Local?" |
| **Press-to-discover** | Press any 433 MHz remote → device appears in HA |
| **Add device button** | Choose "Add by brand" or "Add by protocol" → send pairing signal |
| **Ignore unwanted devices** | Permanently hide false-positive detections from the discovery form |
| **Learn button per device** | Each switch/light device has a "Send learn signal" button on its device page |
| **Edit existing devices** | Change name, house/unit codes, or sensor ID — with entity history preserved |
| **Replace device (sensor)** | After battery replacement, reassign a new sensor ID to an existing device |
| **Group sensor probes** | Multi-probe weather stations: group extra probes under one device |
| **Group any devices** | Group switches, lights, or covers under one shared HA device card |
| **Multi-select removal** | Select and delete multiple devices at once from integration options |
| **Per-device deletion** | Delete any device from its device page ⋮ menu |
| **Device state info** | Protocol, model, house code and unit code shown as entity state attributes |
| **GUI-only management** | Add, rename, edit and remove devices via HA UI — no YAML, no restart |
| **Local push** | RF events arrive in real time; no polling, no cloud |
| **Automations** | Device triggers on any 433 MHz button press |
| **HA bus events** | Every RF signal fires a `tellstick_local_event` on the HA bus |
| **Mirror / range extender** | Use a second TellStick to extend RF coverage |
| **Companion app** | Identical UX in the HA Android/iOS app |
| **No Telldus Live required** | Zero cloud, zero account, zero internet dependency |

---

## 2. Prerequisites

- **Hardware:** TellStick Duo (USB), TellStick Net, or TellStick ZNet connected or reachable
- **Software:** Home Assistant OS with **HA Core 2025.2 or later**

> **Why 2025.2?** The "Add device" button on the integration card uses the
> ConfigSubentryFlow API introduced in HA 2025.2. Older HA versions still work
> for auto-add and discovery — only the manual "Add device" button requires 2025.2+.

No separate download is required — the integration is bundled inside the app and
installs itself automatically.

---

## 3. How it works

This project has **two components** — the same architecture used by Z-Wave JS,
deCONZ, and other USB-dongle integrations. Both run on the **same HAOS machine**,
but HAOS enforces a hard separation between two execution environments:

| Component | Runs in | USB access | HA entities |
|---|---|---|---|
| **App** | Docker container | ✅ Yes | ❌ No |
| **Integration** | HA Core (Python) | ❌ No | ✅ Yes |

The app gets USB passthrough from the Supervisor, runs the `telldusd` C daemon, and
exposes it via TCP on ports **50800** (commands) and **50801** (events). The
integration connects over those TCP ports to create HA entities.

**The app automatically installs the integration** by copying it to
`/config/custom_components/` at startup — no manual integration install step needed.

---

## 4. Installation

### 4.1 Install the TellStick Local app

1. In HAOS go to **Settings → Apps** (or Add-ons on older versions)
2. Click the **⋮ menu → Repositories** (or "Add custom repository")
3. Add: `https://github.com/R00S/addon-tellstick-local`
4. Select category **App** (or Add-on) and click **Add**
5. Find **TellStick Local** in the app store and click **Install**
6. Click **Start** — wait for the log to show `TellStick Local is ready!`

The app copies the integration into your HA config automatically on startup.

> **TellStick Duo USB:** Plug the USB stick into your HAOS machine before starting
> the app. Go to **Settings → Apps → TellStick Local → Hardware** to confirm the
> device is visible.

> **TellStick Net / ZNet:** No USB needed. The integration connects to the ZNet via
> local UDP on your LAN — no Telldus Live account required.

### 4.2 Accept the setup prompt

When the app starts for the first time, Home Assistant automatically shows a
notification:

> **New device found: TellStick Local — Set up?**

Click it and then **Submit** to confirm. The integration connects to the app
automatically — no host or port entry needed.

**If the notification does not appear:**  
Go to **Settings → Devices & Services → Add Integration**, search for
**TellStick Local**, and click through the manual setup flow.

> **Manual setup hostname:** If the host field is empty, check the app log for
> a line like `use host: e9305338-tellsticklive  ports: 50800 / 50801` and enter
> that hostname. Apps installed from a custom repository include a hex prefix.

---

## 5. Pairing devices

### 5.1 Automatic add (press-to-discover)

Works for any device that transmits 433 MHz when a button is pressed (remotes,
wall switches, wireless sensors).

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Configure** (⚙ icon)
3. Make sure **Automatically add new devices** is enabled and click **Submit**
4. Press the button or remote you want to pair
5. The device appears in HA — click its name to rename it

> **When automatic add is disabled:** Detected devices still show up in the
> **Discovered** section of Devices & Services (like BLE devices). You can review
> them and click **Configure** to accept only the ones you want. Each discovery
> form includes an **"Ignore this device"** checkbox — check it to permanently
> hide false-positive detections. Ignored devices can be un-ignored later from
> **Configure → Manage ignored devices**.

> **Multiple devices from one button press:** `telldusd` runs all protocol decoders
> on every RF signal. A single button press can trigger 2–3 different protocol
> interpretations (e.g. arctech + everflourish + waveman). This is normal. Add only
> the correct one for your device brand and ignore the rest.

> **Wireless sensors (temperature, humidity):** These broadcast automatically on a
> timer — you do not need to press a button. Just wait a few minutes and they should
> appear on their own.

### 5.2 Self-learning teach (Add device button)

Use this for self-learning receivers (Nexa, KAKU, Proove, Intertechno, etc.) that
need to be taught a code before they respond.

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Add device** (the button on the integration card)
3. Choose how to find your device:
   - **Add by brand** — browse supported brands (e.g. "Nexa — Self-learning on/off")
   - **Add by protocol** — pick directly by protocol name (useful if your brand is not listed)
4. Pick your device type and enter a name, then click **Submit**
5. Set the house code in the **number box**, the unit code and any other
   numeric parameter with the **sliders**, and pick letter house codes (A–P)
   from the **list**. They start on the **first free code** — the first
   house/unit combination no device on that protocol uses yet — so a new device
   never collides with an old one by accident. The allowed house range depends
   on the selected protocol (see [House code ranges](#house-code-ranges)).
   Click **Submit**
6. If the code you picked is already used by another device, a warning lists
   the device(s) it would also trigger and offers **Change the code** (back to
   the form, keeping your values) or **Add it anyway**, which adds a second,
   separate device on that code
7. Put the receiver in **learn mode** (hold its button until it blinks)
8. HA sends the pairing signal — the receiver learns the code and blinks confirmation
9. The device appears in HA and can now be controlled

> **Codes that share a signal:** two devices on the same protocol with the same
> house and unit respond to the same RF command. The warning is there so you can
> pick a free combination; **Add it anyway** creates a second, independent entity
> on the same code (both send and receive the identical signal) and leaves the
> device that already uses the code untouched.

> **Re-teaching a device:** Each switch/light device has a **"Send learn signal"**
> button on its device page. Use it to re-pair a receiver without deleting and
> re-adding the device — put the receiver in learn mode and press the button.
>
> **What the pairing signal is:** on the **original TellStick Net (v1)** it is a
> dedicated learn frame. On **Luxorparts / Cleverio** and on **TellStick Net v2 /
> ZNet** it is the **normal ON code** — those protocols have no separate pairing
> signal, and a self-learning receiver stores the ON code its own remote would
> send anyway. Either way: receiver into learn mode, press **Send learn signal**,
> then switch the device once from HA.

> **Luxorparts / Cleverio — learn from a remote (recommended):** on a **TellStick
> Duo** (and Net v1, untested) a physical Luxorparts / Cleverio remote can be
> learned button by button. Add device → **Add by brand** → **"Luxorparts /
> Cleverio — learn from a remote"** (the same entry is under **Add by protocol**).
> Give the device a name, press the remote's **ON** button, submit, then press its
> **OFF** button and submit again. Both codes are stored and replayed verbatim, so
> the switch sends exactly what the remote sends. A remote with only one button
> can be added by ticking **"This remote has no OFF button"**. To add the missing
> button to a switch you already have, pick it under **Add to** instead of creating
> a new device.
>
> When the integration hears a Luxorparts code that no device owns (for example
> while you test the remote), it offers it as a discovered device with an **Add
> to** choice, like every other press-to-discover device.
>
> **Luxorparts / Cleverio 50969, 50970, 50972 by pair number (beta + experimental,
> Duo + Net v1):** the sockets can also be added from a fixed list — "Luxorparts —
> Recorded + confirmed pairs, one slider (beta, Duo + Net v1)" and "Luxorparts —
> Generated pairs, untested, one slider (experimental, Duo + Net v1)". Pick a pair
> number, put the receiver in learn mode and press **Learn** — there is no separate
> pairing signal, **Learn sends the ON burst**. The pair lists are older than the
> learn path: prefer learning the remote when you have it.
>
> **TellStick Net (v1):** sends the same pulse trains from v3.4.0.0, but that path is
> untested. **ZNet / Net v2:** cannot send them at all.
> See [Section 16](#16-known-limitations) for details.

> **Home Assistant's own Add device button is a different button.** The
> **Add device** button on the **Devices** page (Settings → Devices & services →
> Devices) opens Home Assistant's global *Add device or integration* dialog.
> Picking TellStick Local there starts a **new TellStick Local entry**, not a
> device in this one. To add a 433 MHz device to an entry you already have, use
> the **Add device** button on the integration card (step 2 above).

### 5.3 Kjell & Company / Tuya-MOES curtain motor (Duo only)

Some 433 MHz remotes are **transmit-only**: no TellStick can receive them, so
their device can never be discovered by pressing a button. The Kjell & Company /
Tuya-MOES curtain motor from issue #100 is one of those — its handset only ever
sends. The frame format was captured over the air with an RTL-SDR at 433.92 MHz
and is regenerated by the integration.

**The motor is self-learning**, so Home Assistant can be the remote: the device
mints a code of its own and the motor is taught that code during pairing. **No
RTL-SDR is needed.** Users who *did* capture their own remote can paste its code
instead so the handset and Home Assistant share one identity.

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Add device** (the button on the integration card)
3. Choose **Add by brand** → **Kjell & Company — Tuya curtain motor
   (self-learning, Duo only)**, or **Add by protocol** → the same entry under
   `generic_rf`. It has no line of its own on the Add-device menu, because it
   is a brand/protocol choice like any other
4. Enter a name, leave **Captured code** empty, click **Submit**
5. The next screen explains pairing — the cover is added, but the motor does
   not know its code yet
6. Put the motor in pairing mode: press and hold **Stop on the motor** until its
   Stop indicator flashes red
7. Press **Open** on the new cover
8. The Up and Down LEDs flash → paired. **Open**, **Stop** and **Close** now work

> The code Home Assistant minted is logged when the device is added
> (`Adding curtain cover … identity 6c82xxxx`). The three codes are that identity
> followed by `ee` (up), `aa` (stop) and `cc` (down).

**Several motors.** Each added device mints its own identity, so motors can live
side by side — pair each one separately, from its own cover.

**Reusing a real remote's code (RTL-SDR owners).** Record one button press at
433.92 MHz with rtl_433 and copy the decoded 40-bit code (10 hex characters).
Paste it into **Captured code** when adding the device — only the first eight
characters (the identity) are used, because the button bytes are fixed. Home
Assistant then transmits exactly what your handset transmits, the handset keeps
working, and that motor needs no pairing step. Use this when a motor remembers
only one remote, or when the physical remote should stay authoritative.

**Requirements and limits**

- **TellStick Duo, or an original TellStick Net (v1) from v3.4.0.0** (experimental on
  a v1). The replay sends raw pulse trains: a Duo via `tdSendRawCommand`, a v1 via an
  S-only UDP packet. ZNet / Net v2 discard those packets, so the flow stops with an
  explanation instead of creating a device.
- **No feedback.** Nothing receives this remote, so the cover reports an assumed
  state; there is no position and no "it worked" confirmation.
- **The burst matters.** A real button press is five identical 40-bit frames
  with ~16.3–16.8 ms of silence between them, and each frame starts with a
  ~4.9 ms mark. The replay reproduces exactly that — five frames, 17 ms apart.
  Both values are fixed rather than settings: this motor has only ever answered
  this burst, so there is nothing to tune. One frame on its own, or frames a
  couple of milliseconds apart, is ignored by the receiver.
- **Variant** only matters to the debug actions below; the device itself always
  transmits `a`, the reading derived from the captures. `c`/`d` reverse the 40
  bits (bit order cannot be read off the pulse counts) and `e`–`h` repeat the
  four readings with the 1.46 ms frame start that single-frame decodes report.
  `tellstick_local.poc_sweep_blind` (Developer Tools → Actions, `button: down`)
  transmits all eight in turn so the log shows which one a motor answered.
- **Actions:** `tellstick_local.poc_send_blind` transmits one variant
  (`button`, `variant`, `repeat`, `pause_ms`) and
  `tellstick_local.poc_sweep_blind` transmits all eight in sequence
  (`button`, `repeat`, `pause_ms`, and `gap` — the pause in seconds between
  variants). Both return the payload and variant they sent so the log shows
  what the motor heard last.
- **Sending a different code.** Both actions accept an optional `payload`
  (10 hex characters) that overrides the button's own code, e.g.
  `payload: 6c82050ecc`. All three codes are now confirmed on hardware:
  `up` = `6c82050eee`, `stop` = `6c82050eaa`, `down` = `6c82050ecc`. Down was
  never captured in the issue — it was found by sending the doubled-nibble
  family `6c82050e00` … `6c82050eff` one code at a time until the motor moved.
  If another motor of this type answers to a different code, the override lets
  you test it without a rebuild.
- **Devices added before 3.3.2.0** stored the issue #100 remote's own code
  (`6c82050e…`). They still work, but only against a motor paired to that code.
  Delete and re-add them to give each one a code of its own.

### 5.4 Pairing, factory reset and end positions (the motor's own buttons)

These three procedures are performed on the motor and its remote, not in Home
Assistant. They are repeated from the motor's manual because they decide whether
a replay can work at all — a factory reset makes the motor forget the very
remote whose codes §5.3 replays, and no TellStick command can undo that.

**Pair a remote with a motor.** A remote only controls a motor it has been
paired with.

1. Press and hold **Stop** on the motor (the main unit) until the Stop
   indicator flashes red.
2. Press **Up** on the remote — or press **Open** on the cover Home Assistant
   added (§5.3); the motor cannot tell the two apart.
3. The pairing is successful when the **Up and Down** LEDs on the motor flash.

Step 2 is *press Up*: while the motor is in pairing mode it stores whatever
identity it hears on an **up** frame.

**Reset to factory settings.** Press and hold **Up and Down on the motor** — not
on the remote — for about 12 seconds, until the corresponding indicators flash
red, blue and green two to three times. Press **Stop** to finish. The motor
disconnects from the app and forgets its paired remote.

> A factory reset makes the motor forget its paired code, so the cover stops
> moving until it is paired again — repeat the pairing steps above, pressing
> **Open** on the cover instead of Up on a handset.

**Set the open and close positions**

1. Press **Up** until the blind reaches the position you want as open, then
   press **Stop**.
2. Press and hold **Stop** for about 5 seconds, until the indicator above the
   Stop button starts to flash red.
3. Press **Down** until the blind reaches the position you want as closed, then
   press **Stop**.

The motor stores both limits itself. The TellStick can neither set nor read them,
because nothing receives this remote (see the limits in §5.3).

#### Can Home Assistant pair a motor by generating a code?

Yes — confirmed on hardware (2026-11-05). While the motor is in pairing mode it
stores whichever 40-bit code it hears as a five-frame burst, so a code Home
Assistant invented is accepted exactly like a handset's. That is what §5.3
relies on, and why no RTL-SDR is required. It also means only your own mints can
open your blind: the identity is random per device, so it is not a fixed vendor
code shared by every motor of this model.

---

### 5.5 Import a Flipper .sub / RAW code

Some remotes are easiest to bring in as a file rather than by pressing a
button in front of a receiver. Add device → **Generic RF — import a .sub / RAW
code** accepts:

- a Flipper Zero **`.sub`** file whose protocol is `RAW` (a `RAW_Data:` block),
  including the files `rf-protocols` ships in its `codes/` directory, and
- a bare list of signed microsecond timings (for example `codes` copied out of
  an rtl_433 MQTT message).

Name the device, choose switch / light / cover, and paste one code per button
(ON, optionally OFF; a cover needs UP and DOWN). Nothing is recorded, so no
rtl_433 add-on or receiver is needed for this path.

> **Where it is transmitted matters.** On an **RF** entry (ESPHome CC1101,
> Broadlink RM4 Pro, another transmitter) the durations are sent exactly. On a
> TellStick they are rounded to 10 µs and a gap longer than 2550 µs is split
> into chunks with a 10 µs seam, so a code with a long sync space — most
> `rf-protocols` files — will not be recognised. Prefer an RF transmitter for
> imported codes.

A `.sub` that names a protocol (Princeton, Keeloq, …) carries no timings and is
rejected with `invalid_code`: replaying it would need a decoder, which this
import deliberately does not add.

### 5.6 Record a remote (Generic RF)

For a remote whose protocol nothing here implements and that no Home Assistant
integration owns, record the button press itself and replay it. Nothing is
decoded: the pulse train is stored as it was heard and sent again.

Add device → **Add Generic RF device (record from remote)**. Name the device,
choose **Switch (ON/OFF)**, **Dimmer/Light (ON/OFF/DIM)** or
**Cover/Blind (UP/DOWN/STOP)**, and set how many times the stored frame is sent
(1–50, 10 is a good default). Each button then gets its own listen step: press
the remote, click **Check**, confirm. A cover asks for UP, then DOWN, then
optionally STOP; a light can record a separate OFF and individual dim levels.

#### What records the press

Not the TellStick. telldusd and the Net firmware hand over a decoded event
(protocol, model, house, unit, method), never the pulse train, and a remote no
decoder recognises produces no event at all. The flow takes the timings from:

1. the **rtl_433** add-on over MQTT (its `codes` field),
2. the rtl_433 add-on's log, and
3. on an entry added as **Radio frequency transmitter** (§19, §21), the last
   signal one of its **RF receivers** heard — an ESPHome CC1101, or an SDR app
   that publishes `radio_frequency` timings.

Which entry the device is added to therefore decides the sources. A TellStick
entry has no **Receivers** field (only an RF entry does, §21) and its own
receiver is never offered, so it records through rtl_433 only. The capture also
has to arrive after the listen step opened, and it is the last signal the
receiver reported, capped at 600 pulses: press once, cleanly, then **Check**.

#### How well the replay comes out

- On an **RF transmitter** (ESPHome CC1101, Broadlink RM4 Pro, §19) the stored
durations are sent unchanged, so the copy is as good as the capture.
- On a **TellStick Duo or Net v1** every duration is rounded to 10 µs and a gap
  longer than 2550 µs is split into chunks with a 10 µs seam. A frame with a
  long sync space — most gate and blind remotes, and most `rf-protocols` codes
  — is unlikely to be recognised. Prefer an RF transmitter where fidelity
  matters.
- **Net v2 / ZNet cannot send raw pulses** at all, so the device will not
  transmit there.

#### What it cannot do

- **Rolling codes** (most modern garage doors and car remotes) change on every
  press, so a recording is stale by definition.
- One band per entry: 433.92 MHz OOK only, everything else is ignored.
- Nothing is decoded, so there is no position, dim percentage or feedback — it
  is a button that sends a frame.

### 5.7 RF protocol devices (EV1527, PT2262, Hörmann, Marantec, Pilota Casa)

Add device → Add by protocol → **RF protocol device**. These encoders come from
`rf-protocols` and cover protocols that **no Home Assistant integration** owns:

| Protocol | Typical device | What you enter |
|---|---|---|
| **EV1527 / RT1527** | self-learning sockets, cheap remotes | 20-bit device ID, ON data and OFF data (0–15), time base |
| **PT2262 / HX2262** | tri-state sockets, ELRO/Intertechno-compatible remotes | 12 symbols (`0`, `1`, `F`, `X`) for ON and OFF |
| **Hörmann HSM** | fixed-code garage/gate remotes at 433.92 MHz (HS4, HSM4, HSE2) | 44-bit code |
| **Marantec** | fixed-code garage/gate remotes at 433.92 MHz | 49-bit code |
| **Pilota Casa** | group/channel remotes | 16-bit ID, group, channel |

Each device becomes one switch. ON and OFF send their own frame where the
protocol has one; an impulse remote (Hörmann, Marantec) sends the same frame for
both, and only the assumed state differs — use it to trigger the door, exactly
like pressing the handset once.

**Why these are only offered on an RF entry.** Every frame starts with a sync
element of 6.6–12 ms, which a TellStick raw frame cannot represent (§18). The
switch would appear to work and the receiver would hear nothing useful. On an
ESPHome CC1101 or Broadlink RM4 Pro the timings are sent unchanged.

**What is deliberately absent.** Somfy RTS, KAKU/KlikAanKlikUit, Novy Cooker
Hood and Honeywell String Lights are *not* implemented here: each already has
its own Home Assistant integration, and that integration is what you should
install. Three of them send through this hub's **Radio frequency transmitter**
(§18); Somfy RTS needs a radio that can tune to 433.42 MHz, which a TellStick
cannot. Step-by-step setup for all four is in §5.8.

### 5.8 Somfy RTS, KAKU, Novy and Honeywell String Lights

These four devices are **not** added inside this integration. Each one already
has a Home Assistant integration that implements its protocol properly, and a
second copy here would be a worse duplicate. What this project adds is the
radio underneath: every TellStick entry publishes a **Radio frequency
transmitter** entity, and the integration that owns your device sends through
it (§18).

| Your device | Integration that owns it | Can a TellStick send it? |
|---|---|---|
| **KAKU** / KlikAanKlikUit outlets, dimmers, bells | this project's own KlikAanKlikUit entries, **or** Home Assistant's KlikAanKlikUit (2026.7+) | Yes — either route; KAKU is arctech |
| **Novy Cooker Hood** | Novy Cooker Hood (built into Home Assistant 2026.5+) | Yes, on a Duo or Net v1 |
| **Honeywell String Lights** | Honeywell String Lights (built into Home Assistant 2026.5+) | Yes, on a Duo or Net v1 |
| **Somfy RTS** blinds and shutters | Somfy RTS (Marketplace custom integration) | **No** — 433.42 MHz, outside the TellStick crystal |

Only a **TellStick Duo** or an original **TellStick Net (v1)** appears in those
transmitter lists. A Net v2 / ZNet never does (its firmware cannot replay raw
pulse frames), and neither does a mirror entry (§8, §18). This needs Home
Assistant 2026.5 or later, and the TellStick entry has to be set up first.

#### KAKU / KlikAanKlikUit

KAKU outlets use the same `arctech` coding this project already speaks, so there
are two equivalent routes. Pick **one** — adding the same socket both ways makes
Home Assistant transmit it twice and leaves the two states disagreeing.

**Route A — this project's own entries (best if the device is already near your
TellStick):**

1. **Settings → Devices & Services → TellStick Local → Add device**.
2. **Add by brand** → *KlikAanKlikUit — Self-learning on/off* (or *dimmer*,
   *bell*, *code switch*).
3. Enter the house code and unit, then send the teach signal while the receiver
   is in learning mode (hold its learn button until the LED flashes).

**Route B — Home Assistant's KlikAanKlikUit integration:**

1. **Settings → Devices & Services → Add Integration → KlikAanKlikUit**.
2. **Radio frequency transmitter:** pick your TellStick (or an ESPHome CC1101).
3. **Device ID:** any number from 0 to 67,108,863, unique per device.
4. **Channel:** 1–16. **Group:** on only if you want to switch every socket
   paired to that ID at once.
5. Hold the receiver's learn button for more than 2 seconds, then use the
   integration's pairing function during setup.

The two routes describe the same signal: **Device ID is the arctech house code
and Channel is the unit**. A KAKU socket learned as ID 123456 / channel 2 also
answers this project's `arctech` house `123456` unit `2`, so it can be moved from
one route to the other without re-teaching the socket.

As with any KAKU setup it is one-way: Home Assistant assumes the state it last
sent, and dimming depends on the device model.

#### Novy Cooker Hood

1. Note the hood's **pairing code** (1–10). New hoods ship on code 1; if yours
   was changed, the button combination in the Novy manual reads it back — the
   remote's green LED flashes once per code.
2. **Settings → Devices & Services → Add Integration → Novy Cooker Hood**.
3. **Radio frequency transmitter:** pick your TellStick Duo or Net v1.
4. **Code:** enter the pairing code. The flow then toggles the light on and off
   so you can confirm it — **Finish** if the hood reacted, **Retry** with another
   code if it did not.
5. You get one `fan` (25 / 50 / 75 / 100 %) and one `light` entity.

Two hoods on the same transmitter need two different codes. The protocol is
one-way, so the light and fan states are assumed and restored across restarts.

On this project's side there is nothing to add: the hood is not a TellStick
device. It works because the TellStick is listed as a transmitter. That path was
verified on our hardware in 3.4.2.1 — the Novy flow listed the TellStick
uniquely, and `light.turn_on` / `fan.turn_on` each reached telldusd without an
error — but no Novy hood was available, so **nothing has confirmed that a hood
actually reacts**.

#### Honeywell String Lights

1. **Settings → Devices & Services → Add Integration → Honeywell String
   Lights**.
2. **Radio frequency transmitter:** pick your TellStick Duo or Net v1.
3. There is nothing else to enter — the codes are built into the integration.

You get one light entity with assumed state. As with Novy, the TellStick is only
the transmitter; no device is added here, and the send has not been confirmed
against a real string-light set.

#### Somfy RTS

Somfy RTS is the one of the four a TellStick **cannot** send: it runs at
**433.42 MHz**, and the TellStick crystal sits at 433.92 MHz, so the transmitter
advertises 433.79–434.05 MHz and is never offered to a Somfy RTS device
integration (§18). It also carries a rolling code, which the device integration
has to own and advance — another reason it cannot live in a replay path.

1. Install **Somfy RTS** from the Marketplace as a custom repository:
   `https://github.com/MrAdam/somfy-rts`, category *Integration*, then restart
   Home Assistant. (Home Assistant 2026.5+; it is a third-party integration
   maintained outside this project.)
2. Provide a 433.42 MHz transmitter: an ESP32 with a CC1101 module configured as
   an ESPHome `radio_frequency` transmitter, as in the integration's
   `docs/rf_proxy.yaml`. The ESP32 must also be able to hear the remote for the
   capture in step 3, so give it a `remote_receiver` with `dump: raw`.
3. Read the remote's values: press a Somfy button, copy the `Received Raw` lines
   from the ESPHome log into the integration's `scripts/decode_capture.py`. It
   prints the **address**, the current **rolling code** and the key byte.
4. **Settings → Devices & Services → Add Integration → Somfy RTS** → pick the
   CC1101 transmitter → enter the address (hex) and the starting rolling code.
5. Pair the motor with the new sender: put it into programming mode (the PROG
   button on the motor, or the pairing procedure for your model) and send a
   command from the cover entity so the motor stores the address. The
   integration's README has the exact button sequence per motor type.

Do not set up the same blind a second time in another integration with the same
address: two senders advance two separate rolling counters, and the motor starts
rejecting whichever one falls behind.

---

## 6. Editing a device

View and change parameters for any existing device:

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Configure** (⚙ icon) → **Edit a device**
3. Pick the device to edit — its current protocol, model, house and unit are shown
4. Change the name, house code, unit code, or sensor ID as needed

> **Sensor ID change (battery replacement):** When a wireless sensor gets a new
> ID after battery replacement, edit the existing device and enter the new sensor
> ID. The entity ID and all history are preserved — no need to delete and re-add.
>
> **Alternatively**, when the new sensor is discovered, the discovery form shows a
> **"Replace existing device"** dropdown. Select the old device to migrate its
> entity ID and history to the new sensor ID in one step.

---

## 7. Grouping devices

### 7.1 Grouping multi-probe sensors

Weather stations with multiple probes (e.g. an indoor + outdoor temperature sensor)
report each probe with a different sensor ID. By default each probe creates a separate
device in Home Assistant. You can group them under one device for a cleaner UI:

1. When the second probe is discovered, the discovery form shows:
   - **"— Add as new device —"** (default — creates a separate device)
   - **"Add to: _Outdoor station_"** — adds this probe's entities under the existing sensor device
2. Select **"Add to: …"** and give the probe a descriptive name (e.g. "Probe 2 temperature")
3. Both probes now appear as entities under the same device card

### 7.2 Grouping any device under a shared HA device

All device types — switches, lights, covers — can be grouped under a single shared
HA device. This is useful when several remotes or sockets belong to the same room
and you want them to appear as one device card instead of many.

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Configure** (⚙ icon) → **Edit a device**
3. Select the device you want to group
4. Choose **Manage device → Group under a shared device**
5. Enter a group name (e.g. `Living Room`) — all devices with the same name are grouped together
6. Leave the field blank to remove the device from its group (back to standalone)

The integration reloads automatically after saving. The original per-device HA device card
disappears and all its entities appear under the shared group device.

> **Learn button:** The "Send learn signal" button moves with the device — after grouping
> it lives on the shared group device card.

---

## 8. Mirror / range extender

If your 433 MHz coverage does not reach every room, use a **second TellStick** as a
mirror (range extender). The mirror replicates every on/off/dim command to all
registered devices and forwards received RF events back to the primary.

**How to set up:**

1. Make sure the primary TellStick is already set up in HA
2. Connect and start your second TellStick (Duo or Net/ZNet)
3. Go to **Settings → Devices & Services → TellStick Local** and click **Add Hub**
4. Choose the hardware type and enter its connection details
5. On the **"Mirror / range extender"** step, select the primary TellStick from the dropdown
   — it lists TellStick hubs only, never your 433 MHz devices
6. Click **Submit** — the mirror is set up

The mirror entry appears as _"TellStick (mirror of Primary)"_. It has no devices of its
own — all devices belong to the primary. Commands are sent through both units simultaneously.
RF events received by the mirror are forwarded to the primary for device detection.

> **Cross-backend mirroring:** A Duo (USB) can mirror a Net/ZNet (LAN) and vice versa.
>
> **Raw-pulse devices:** Luxorparts sockets, Generic RF record & replay devices and the
> Tuya/Kjell curtain motor are sent as raw pulse trains rather than as a device command,
> so their frames are replicated to mirrors separately (from **v3.4.0.2**). A mirror can
> only relay them if it can transmit raw pulses itself — a **TellStick Duo** or an original
> **TellStick Net (v1)**. A ZNet / Net v2 mirror skips them silently.
>
> **Adding devices:** The **+ Add 433 MHz device** button is available for all entries,
> including mirrors. If you click it while a mirror entry is selected, the flow
> immediately shows _"This TellStick is a mirror — devices must be added through the
> primary hub entry."_ To add or teach devices, open the **primary** entry instead.

**All TellSticks receive events at the same time.** When you run several TellSticks
(a primary plus mirrors, or several independent hubs), each unit's sensor readings
and button-press events reach Home Assistant independently — one unit never blocks
another. This was fixed in **v3.3.1.8**; before that, only one of several Net/ZNet
units received events at a time while the others went silent (GitHub issue #115).

---

## 9. Remote Duo without a long cable (USB/IP)

A **TellStick Duo** has to be plugged into the machine that runs Home Assistant, and
USB cables only reach a few metres. If the Duo has to sit somewhere else — a
central spot in the house, a metal cabinet, another floor — you can attach it
over the network with **USB/IP**: a small box next to the Duo exports it, and an
app on Home Assistant makes it look like a locally plugged stick.

Nothing in the integration changes. Once the Duo appears as a USB device on the
Home Assistant machine, the TellStick Local app finds it exactly like a cabled
one, and you add the hub as usual — with the **app's** host and ports, not the
address of the box next to the Duo. A remote Duo can be your primary hub or a
mirror.

> TellStick Net and ZNet sticks are network devices already and need none of
> this.

### 9.1 Attach the Duo to Home Assistant

1. Install the community app
   **[HA USB/IP Client](https://github.com/cryptedx/ha-usbip-client)**: add
   `https://github.com/cryptedx/ha-usbip-client` as an app repository in
   **Settings → Apps → ⋮ → Repositories**, then install **USB/IP Client**
2. Set `usbipd_server_address` to the IP of the box the Duo is plugged into, and
   add the Duo to `devices` — by bus ID (for example `1-1.1.3`) or by its USB ID
   **`1781:0c31`**, which works whichever port it is in
3. Add the **TellStick Local** app to the client's `dependent_apps` list, so it is
   restarted whenever the Duo is re-attached
4. Start the client app. It loads `vhci-hcd`, attaches the Duo, and reattaches it
   automatically if the link drops

### 9.2 The box next to the Duo

Any always-on Linux machine on the same network can export the stick.

- **Raspberry Pi** — install the `usbip` tools (`apt install usbip`), find the bus
  ID with `usbip list -l`, then `usbipd -D` and `usbip bind -b <busid>`. The bind
  has to run again after every boot; a small systemd unit is enough.
- **ESP32-S3 or ESP32-P4** — USB/IP server firmware turns the board into an
  exporter with no Linux involved:
  [pldrobot/ESP32S3-USBIP-Server](https://github.com/pldrobot/ESP32S3-USBIP-Server)
  (Full-Speed, one device — enough for the Duo),
  [yunsmall/usbipdcpp_esp32](https://github.com/yunsmall/usbipdcpp_esp32) or
  [DatanoiseTV/usbip-esp32p4](https://github.com/DatanoiseTV/usbip-esp32p4)
  (Ethernet, hubs, web UI). The board also has to supply 5 V to the Duo.
- **Another Linux host or NAS** — `usbipd` and `usbip bind` as on the Pi.

The box must be reachable from Home Assistant on **TCP 3240**.

### 9.3 Paid alternative: VirtualHere

[VirtualHere](https://www.virtualhere.com/) does the same job with its own
protocol and a polished client: run the VirtualHere **server** on the box next to
the Duo and install the community **VirtualHere Client** app on Home Assistant. It
is commercial (about $49, node-locked per device) but needs no kernel-module
setup and reconnects on its own. If you already own a VirtualHere licence for
Zigbee or Z-Wave sticks, you can reuse it.

### 9.4 Caveats

- **Exclusive attach** — a USB/IP device is held by one client at a time. Detach
  it from Home Assistant before using it on another machine, and never run two
  exporters for the same Duo.
- **Privileges** — the client app requests `SYS_ADMIN`, `SYS_MODULE` and access to
  `/dev/vhci`, because it has to load a kernel module and create a virtual USB
  controller. It is a community app, not part of this project; install it only if
  you trust its source.
- **Wired Ethernet** — the Duo streams received 433 MHz events over USB. USB/IP
  over Wi-Fi still sends commands, but that event stream goes quiet whenever the
  link stutters, until the client reattaches. Use Ethernet for the exporter and
  for the Home Assistant machine.
- **Restarts** — after a re-attach the TellStick Local app has to restart to pick
  the Duo up again; that is what `dependent_apps` is for.
- **Power** — the Duo needs a solid 5 V supply. A weak charger on a long thin
  cable browns out during transmit; use the exporter board's own supply or a
  powered hub.
- **No authentication** — USB/IP itself is unauthenticated. Keep port 3240 on the
  local network and never expose it to the internet.

Once the Duo is attached it works as a normal hub, or as a **mirror** of a
Net/ZNet or of another Duo — see [§8](#8-mirror--range-extender).

---

## 10. Removing and ignoring devices

### Removing a single device

Go to the device page, click the **⋮ menu** (three dots), and select **Delete**.

> **Deleting sticks.** A removed device is really removed — an RF event or a restart does
> not bring it back. Leave **"Also add to ignore list"** checked (the default) and it also
> stays hidden from auto-discovery; un-ignore it later under **Manage ignored devices**.

### Removing multiple devices

1. Go to **Configure** (⚙) → **Remove multiple devices**
2. Select the devices to remove and click **Submit**
3. Check **"Also add to ignore list"** to prevent them from being re-discovered

### Managing ignored devices

Devices that were ignored (from the discovery form or during deletion) can be un-ignored:

1. Go to **Configure** (⚙) → **Manage ignored devices**
2. Select the devices you want to un-ignore
3. Click **Submit** — they will appear again when detected via RF

---

## 11. Pre-configuring devices in the app YAML

For TX-only devices that never transmit RF (e.g. Brateck projector screens, Comen switches)
you can add them via the app's **Configuration** tab in the Supervisor before pressing any buttons.

At each startup, the integration automatically imports any device listed in the app configuration
that it does not already manage. They appear in **Settings → Devices & Services → TellStick Local**
exactly like GUI-added devices, and can be renamed, edited, or deleted from the integration — no
further YAML editing required.

> **One-way, one-time import.** After a device is imported, the integration owns it. Changes
> made to that device in the app YAML later are **not** automatically reflected — use the
> integration GUI to edit it instead.
>
> **Sensor protocols are excluded.** Devices with `fineoffset`, `oregon`, or `mandolyn`
> protocol are never imported — they appear automatically when the sensor transmits.

See the [app documentation](../tellsticklive/DOCS.md) for the full YAML schema and
learn-signal options.

---

## 12. Supported devices

### 12.1 Auto-discoverable (press a button → device appears)

| Protocol | Entity type | Brands |
|---|---|---|
| `arctech` | Switch / Light | Nexa, Proove, KlikAanKlikUit, Intertechno, HomeEasy, Chacon, CoCo, Kappa, Bye Bye Standby, Elro |
| `everflourish` | Switch | GAO, Everflourish, Rusta |
| `hasta` | Cover | Hasta (v1 + v2), Rollertrol motorised blinds (UP/DOWN/STOP) |
| `mandolyn` | Sensor | Mandolyn / Summerbird (temperature/humidity) |
| `sartano` | Switch | Sartano, Brennenstuhl, Rusta, Elro (**opt-in** — see note) |
| `waveman` | Switch | Waveman |
| `x10` | Switch | X10 |
| `fineoffset` | Sensor | Nexa LMST-606 / WDS-100 thermometers, Fine Offset weather stations |
| `oregon` | Sensor | Oregon Scientific weather sensors (temp, humidity, rain, wind, UV) |

> **Nexa note:** Nexa _switches, dimmers, remotes and buttons_ use the `arctech` protocol.
> Nexa _thermometers and weather sensors_ (LMST-606, WDS-100 etc.) use `fineoffset` — they
> appear automatically as sensor entities.

> **Arctech dimmer note:** Variable-brightness dimming (`selflearning-dimmer`) works fully
> on **TellStick Duo**. It also works on an original **TellStick Net (v1)** from v3.3.3.1
> (dim frames are sent as raw pulse bytes there — part of the experimental v1 path). On
> **ZNet / Net v2** the firmware ignores the level, so any brightness above 0 goes to full
> brightness.
>
> **TellStick Net v1 — full protocol support (experimental):** from **v3.4.0.0** an
> original TellStick Net sends *every* TX protocol this integration supports as raw RF
> pulses, so all Duo devices (blinds, projector screens, Koppla, X10, code switches, …)
> can be controlled from a v1. Arctech is confirmed on hardware; the other protocols are
> ported byte for byte but not yet verified on a v1. ZNet / Net v2 keep the firmware-dict
> behaviour described above.

> **Sartano note:** Sartano/codeswitch auto-detection is **off by default** because
> `telldusd` often falsely decodes arctech signals as sartano. Enable the
> **"Detect sartano/codeswitch devices"** toggle in **Configure → Settings** if you
> have real sartano hardware.

### 12.2 TX only (add via Add device button)

These devices must be added via **Method B** (Add device → Add by brand or Add by protocol).

| Protocol | Entity type | Brands |
|---|---|---|
| `brateck` | Cover | Roxcore projector screens |
| `comen` | Switch | Anslut / Jula |
| `fuhaote` | Switch | HQ |
| `ikea` | Switch | IKEA Koppla |
| `risingsun` | Switch | Conrad, GAO, Kjell & Company, Otio |
| `silvanchip` | Switch | Ecosavers, KingPin KP100 |
| `upm` | Switch | UPM |
| `yidong` | Switch | Goobay |

> **TellStick Net v2 / ZNet cannot send these.** That hardware encodes commands with its
> own firmware, which only handles `arctech` and `comen` (`everflourish` under test), so
> the devices above need a **TellStick Duo** (stable) or an original **TellStick Net (v1)**
> (experimental). See [Section 16](#16-known-limitations).

---

## 13. Events for automations

Every RF signal received by the TellStick fires a **`tellstick_local_event`** on the
Home Assistant event bus. You can listen to these events in automations, scripts, or in
**Developer Tools → Events** (enter `tellstick_local_event` and click **Start listening**).

### 13.1 Device events (remote button presses)

Fired whenever a 433 MHz command signal is received — even from devices not yet in HA.

| Field | Example | Description |
|---|---|---|
| `type` | `turned_on` / `turned_off` | Action type (`turned_on`, `turned_off`, `up`, `down`, `stop`, `bell`, `learn`, `dim`) |
| `device_uid` | `arctech_selflearning_2673666_1` | Stable identifier built from protocol/model/house/unit |
| `protocol` | `arctech` | RF protocol name |
| `model` | `selflearning` | Device model |
| `house` | `2673666` | House code |
| `unit` | `1` | Unit number |

> **Multi-protocol note:** One physical button press can fire 2–3 events with different
> protocols. Filter on `device_uid` in your automation trigger to match only the correct one.

**Example automation trigger (YAML):**

```yaml
trigger:
  - platform: event
    event_type: tellstick_local_event
    event_data:
      type: turned_on
      device_uid: arctech_selflearning_2673666_1
```

### 13.2 Sensor events (temperature, humidity, etc.)

Fired when a wireless sensor sends a reading.

| Field | Example | Description |
|---|---|---|
| `type` | `sensor` | Always `sensor` |
| `sensor_id` | `135` | Integer sensor ID |
| `protocol` | `fineoffset` | Sensor protocol |
| `model` | `temperaturehumidity` | Sensor model string |
| `data_type` | `1` | 1=temp, 2=humidity, 4=rain_rate, 8=rain_total, 16=wind_dir, 32=wind_avg, 64=wind_gust |
| `value` | `21.3` | Sensor reading |

---

## 14. Debugging

### Listen for RF events in Developer Tools

Go to **Developer Tools → Events**, enter `tellstick_local_event`, and click
**Start listening**. Every RF signal received by the TellStick will appear with all
decoded parameters. This is the easiest way to verify the TellStick is receiving signals.

### Debug connection service

Call the **`tellstick_local.debug_connection`** service (from **Developer Tools →
Services**) to log the current connection state and recent event counts to the HA log.
The report is saved to `config/tellstick_local_debug.txt`. For each TellStick Net/ZNet
entry it includes **Last packet received** (when, how long ago, and how many packets) —
this shows whether a unit is receiving anything at all, even when its connection
status shows OK.

### The Health dialog

**Settings → Devices & services → TellStick Local → Health** shows this entry's
setup state and the last connection error. Since 4.0.1.0 a TellStick that is not
reachable yet is shown as *retrying* instead of a permanent failure, and Home
Assistant tries again with backoff. Use the dialog's issue link when the problem
needs a bug report.

The dialog lists recent warnings from this integration. Since 4.0.1.2 the
receiver-subscribe retry and the prototype service registration no longer count
as problems, and since 4.0.1.5 the radio frequency receiver raises no
deprecation warning on Home Assistant 2026.12. A warning that still appears
there is worth a report.

### App log

Open **Settings → Apps → TellStick Local → Log**. Raw RF events appear in the log when
buttons are pressed. Look for `TellStick Local is ready!` at startup.

---

## 15. Troubleshooting

### "A notification appeared saying restart is required"

Go to **Settings → Developer tools → Restart** and restart Home Assistant to load the
newly installed integration version. The notification dismisses itself after restart.

### "No setup prompt appeared after installing the app"

Go to **Settings → Devices & Services → Add Integration**, search **TellStick Local**
and run the manual setup flow.

### "Integration cannot connect"

1. Confirm the app is **running** and the log shows `TellStick Local is ready!`
2. Ports 50800 and 50801 must be reachable from HA Core (they are on the Supervisor
   internal network by default — no firewall config needed)

### "No devices appear after pressing remote"

1. Confirm **Automatically add new devices** is enabled in **Configure → Settings**
2. Go to **Developer Tools → Events**, listen for `tellstick_local_event` — if events
   appear the TellStick is receiving signals correctly
3. Open the app log — raw RF events should appear when a button is pressed
4. Confirm the TellStick Duo USB stick is connected:
   **Settings → Apps → TellStick Local → Hardware**

> **TellStick Net / ZNet in a separate VLAN or subnet:** The ZNet pushes RF events to
> the HA host on **UDP port 42314**. If that port is blocked, no devices will appear.
> Allow UDP 42314 from the ZNet to the HA host.
>
> **Thermometers / wireless sensors** broadcast on a timer — just wait a few minutes.

### "Home Assistant restarts or freezes when I press Confirm in Add device"

Fixed in **v3.4.1.4**. Up to v3.4.1.3, the Add-device form worked out every
possible house code — over 67 million numbers — before it could show the
sliders. That needed gigabytes of memory and stalled Core for seconds, so the
Supervisor watchdog killed it (exit code **137**) and Home Assistant restarted.
The device was never added. Update to v3.4.1.4 or later, restart Home Assistant
and add the device again; already-added devices need no change.

### "Receiver did not learn the code during teach"

1. Make sure the receiver was in learn mode _before_ clicking Submit
2. Try again — the pairing signal can be re-sent as many times as needed
3. Verify house/unit codes match via **Configure → Edit device**

### "On/off commands don't work (TellStick doesn't blink)"

1. Check the HA log for warnings like "No telldusd device ID for …"
2. Try deleting the device and re-adding it via **Add device**
3. Verify house/unit codes via **Configure → Edit device**

### "Sensor values / button presses stopped updating — I have several TellSticks"

Before **v3.3.1.8**, running several Net/ZNet TellSticks could starve all but
one of them (GitHub issue #115) — one unit received everything while the others
went silent. Update to v3.3.1.8 or later and restart Home Assistant. If it still
happens, run `TellStick Local: Debug connection` and check **Last packet
received** for each entry: a unit with no packets for minutes has a network
problem (check that UDP port 42314 is not blocked and the unit's IP is correct).

### "All sensors unavailable after updating Home Assistant (RTL-433)"

Home Assistant **2026.11.0** removed `EntityCategory` from
`homeassistant.components.sensor`. Versions before **v3.3.3.0** imported it from
there when creating RTL-433 **battery** and **voltage** entities, so a stored
battery or voltage entity made the sensor platform fail to import — every
sensor from this integration became unavailable, while switch, light and cover
entities kept working.

Update to **v3.3.3.0** or later and restart Home Assistant. If the sensors stay
unavailable, check the HA log for `ImportError` mentioning
`homeassistant.components.sensor`.

This is correct — mirror entries inherit their devices from the primary. Click
**+ Add 433 MHz device** from the **primary** TellStick hub entry instead.

### "Multiple devices appear from one remote button press"

This is normal — `telldusd` runs all protocol decoders on every RF signal. Add only
the correct one for your device brand. For the false-positive ones, check
**"Ignore this device"** on the discovery form to hide them permanently.

> **Sartano phantom devices:** The most common false positive is sartano/codeswitch
> appearing alongside arctech/selflearning. Sartano auto-detection is **off by default**
> to avoid this. Enable it only if you have real sartano hardware.

---

## 16. Known limitations

### A TellStick cannot send a long silence

One timing byte is at most 2550 µs, and the firmware repeats these bytes with
no way to ask for a longer low. Longer gaps and pulses are split into chunks
joined by a 10 µs mark (§18). Most of the wider RF family therefore cannot be
sent by a TellStick at all: EV1527 and PT2262 start with an 8.5–10.9 ms sync
space, Hörmann with a 12 ms sync mark, Marantec with a 10 ms space, Pilota Casa
with a 6.6 ms pause. Those protocols are offered only on an **RF** entry
(§5.7), where true timings go to the transmitter unchanged. The same applies to
most Flipper `.sub` codes (§5.5).

### An unknown remote is labelled, not decoded

When a receiver hears something no device matches, diagnostics' `last_signal`
gains a `family` hint — `ev1527_or_pt2262`, `pilota_casa`, and so on — derived
from the pulse structure (sync element, symbol shapes, bit count). EV1527 and
PT2262 frames are structurally identical (one PT2262 symbol is two EV1527
pairs), so the hint names both rather than pretending to know which chip sent
it. It is a name for what was heard, never a decoder: no code is added or
replayed from it.

### House code ranges

Each protocol limits the house code it accepts. The add-device form shows the
range for the selected protocol, and rejects a code outside it with a plain
message. This is a protocol limit, not a bug.

| Device type / protocol | House code range |
| ---------------------- | ---------------- |
| comen (Anslut / Jula), self-learning on/off | 1 to 16777215 |
| arctech self-learning switch and dimmer | 1 to 67108863 |
| arctech code switch, waveman, x10, arctech bell | letter A to P |
| risingsun code switch (Kjell & Company) | 1 to 4 |
| risingsun code switch (GAO) | 1 to 4 |
| risingsun self-learning (Conrad, Otio) | 1 to 33554432 |
| everflourish self-learning (GAO) | 0 to 16383 |
| upm self-learning | 0 to 4095 |
| silvanchip ecosavers and KP100 | 1 to 1048575 |
| hasta blinds (v1 and v2, Rollertrol) | 1 to 65536 |
| kangtai self-learning (Clas Ohlson, Net/ZNet only) | 1 to 65535 |
| sartano and fuhaote code switch | 10-digit 0/1 code, no numeric house |
| ikea Koppla | system 1 to 16, no numeric house |
| brateck blinds / projector screen | 8-character 0/-/1 code |
| yidong (Goobay) | unit only, no house code |
| Luxorparts pair devices | pair number 1 to 24 (beta) or 1 to 280 (experimental) |

A code above the selected protocol's range is rejected, so it is never stored
on the wrong protocol. A code above the comen limit of 16777215 often belongs
to **arctech self-learning** instead. Add the device with the **arctech
self-learning** protocol (switch or dimmer) and enter the same code — see
[Section 17](#17-migrating-from-the-old-add-on-with-telldus-live).

This range limit is separate from the hardware limits below. On **ZNet / Net
v2** an arctech self-learning dimmer can be added and switched on and off, but
it only reaches full brightness; real dimming needs a **Duo** (or **Net v1**).

### Arctech dimmers on ZNet / Net v2 — full brightness only

The **ZNet / TellStick Net v2** Python firmware cannot perform variable-brightness
dimming for arctech `selflearning-dimmer` devices: the level is ignored, so any
brightness above 0 goes to full brightness while turning off works normally.
An arctech self-learning dimmer with a house code up to 67108863 can be added
and switched on and off on ZNet / Net v2, but it only reaches full brightness.
Real dimming needs a **TellStick Duo** (or an original **TellStick Net v1**).

An original **TellStick Net (v1, C firmware)** *can* dim — since v3.3.3.1 those
dimmer frames are sent as raw pulse bytes, and the brightness slider works. If a
v1 dimmer still does not dim, the unit's product name could not be detected;
check the log and report it in a GitHub issue.

**Workaround (ZNet / Net v2):** Use a **TellStick Duo** (USB) as your primary device, and add the
Net/ZNet as a **mirror / range extender** — the Duo handles all dimming while the
Net/ZNet relays on/off commands.

### TellStick Net v2 / ZNet — most protocols cannot be sent

Net v2 / ZNet produce the RF frame with their own firmware. Its send handler only
forwards `house` and `unit` (and offsets `unit` by one), so protocols that need other
parameters, extra repeats or pauses encode wrongly or not at all:

- **Works:** `arctech` (on/off/learn/bell) and `comen` (on/off/learn)
- **Still under test:** `everflourish`
- **Cannot be sent:** `hasta`, `brateck`, `ikea`, `x10`, `risingsun`, `silvanchip`,
  `sartano`, `upm`, `waveman`, `fuhaote`, `yidong`

Raw pulse frames do not help — the v2 / ZNet firmware ignores them. Use a TellStick Duo
(stable) or an original TellStick Net (v1) (experimental) when you need those protocols.

### TellStick Net v1 — experimental

An original TellStick Net (v1) is identified by its discovery name `TellStickNet`.
From **v3.4.0.0** it sends all supported TX protocols as raw pulse trains, matching
what a Duo can do: arctech (including dim and a correct learn frame), comen,
everflourish, sartano, yidong, waveman, upm, fuhaote, brateck, risingsun, x10,
hasta (v1 and v2), ikea and silvanchip. `kangtai` is the one exception — it exists
only in the ZNet firmware and the Duo cannot send it either.

**Confirmed on real hardware:** arctech on/off, learn and dim. Everything else in that
list is ported byte for byte from telldus-core but has **not** been verified on a v1 yet,
so treat it as experimental and report what does not work.

Two further v1 limits:

- The device accepts at most **199 bytes** per send, so a command carries fewer repeats
  than the Duo's ten — the Luxorparts code fits three frames.
- If the unit cannot be identified (for example UDP discovery is blocked by a VM or
  NAT), the integration keeps the old firmware-dict behaviour and the newer protocols
  stay silent. Set the log level to Debug and look for the `raw=v1` /
  `raw=firmware-dict` field in the `Net send:` lines to see which path was used.

### Luxorparts / Cleverio 50969, 50970, 50972 — Beta (Duo verified, Net v1 untested)

These Luxorparts / Cleverio 1000W remote-controlled sockets work on **TellStick Duo**
either by learning your own remote (recommended) or via raw RF pulse encoding with
pre-captured Telldus Live codes (LPD 1–24) plus the generated channels of those
receivers, verified at a receiver.

**TellStick Net (v1):** sends the same bytes from v3.4.0.0, but that path has not been
tested on hardware. **ZNet / Net v2:** not supported — their firmware discards raw pulse
packets.

**How to learn a Luxorparts remote (Duo, recommended):**

1. **Configure → Add device → Add by brand** (or **Add by protocol**)
2. Select **"Luxorparts / Cleverio — learn from a remote"**
3. Give the device a name and press the remote's **ON** button within the window
   shown, then click **Submit**
4. Press the same remote's **OFF** button and click **Submit** again. A remote
   with only one button: tick **"This remote has no OFF button"** instead
5. The switch appears with both codes stored and replayed verbatim

To add the missing OFF button to a switch you already have, pick it under
**Add to** in step 3 instead of leaving the field on "Add as a new device".

**How to add a pair-number device (Duo, fallback):**

1. **Configure → Add device → Add by brand**
2. Select **"Luxorparts — Recorded + confirmed pairs, one slider (beta, Duo + Net v1)"**
3. Pick a **pair number** on the slider. Pairs 1–19 are the 19 recorded receivers in
   LPD order (1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 16, 20, 21, 22, 23, 24);
   pairs 20–24 are the five generated pairs that have been confirmed at a receiver —
   LPD 7 channel 7, LPD 7 channel 8, LPD 5 channel 4, LPD 13 channel 12, LPD 6
   channel 16
4. Put the receiver in learn mode (hold button until LED flashes)
5. Press **Learn** in HA

The other **280 generated pairs** are the separate
**"Luxorparts — Generated pairs, untested, one slider (experimental, Duo + Net v1)"**
type — one slider, pair 1 = LPD 1 channel 2, running LPD by LPD in channel order and
skipping the 24 beta pairs. The full table is in
[docs/LUXORPARTS_PAIRS.md](LUXORPARTS_PAIRS.md).

**Two separate paths, one slider each:**

A generated code is one bit-field move on a recording — no cipher work:

```
field = channel field of the family (0x01 … 0x1F, odd)
on    = (recorded_on  & ~0xF8) | (field << 3)
off   = (recorded_off & ~0xF8) | (field << 3)
if (field ^ recorded_field) & 0x04:   # bit 2 picked the other frame
    on, off = off, on
```

Both halves of a pair carry the same field, and channel bit 2 (`0x04`) decides
which of the two frames is the ON. Five recordings are the same receiver as an
earlier one (LPD 4/9, 8/10, 13/18, 14/19, 15/17: bit 2 flipped and the roles
swapped), so the 24 recordings describe **19 receivers**. Those five recordings are
not offered again, and devices already stored with them keep working.
19 × 16 = **304 distinct device codes**, 29 of which have been at a receiver —
the 24 recordings and LPD 7 channels 7/8, LPD 5 channel 4, LPD 13 channel 12 and
LPD 6 channel 16.

Adding a device sends its ON code once, so put the receiver in learn mode first;
a generated channel is learned the same way, by its **on** button.

**Hardware results (2026-11-19), one 50969:** scheme A (remote-family clones) was
refused outright. Scheme B v1 (LPD 7 seeds +1…5) is the only build whose OFF ever
worked: two switches correct both ways, two reversed but working, one reversed and
flawed. Every later build — address-bit offsets, one plaintext record encrypted
twice, a recorded ON with the OFF rebuilt at its own address, and new units of the
recorded address pair — either refused to learn or learned every ON and answered
**no OFF**. v5 (LPD 7 +3/+4, LPD 5 −1, LPD 13 −1, LPD 6 +4) worked **5 of 5**,
which is what the 304-code pool is built on; the four test-device types that
produced those results have been removed.

**Current limitations:**

- The pool is split into the beta list (19 recorded pairs + the 5 confirmed
  generated pairs) and the experimental list (the 280 remaining generated pairs);
  only the recordings and the 5 confirmed pairs have been at a receiver
- A device deleted from its device page is remembered as ignored, so it cannot
  re-add itself from an RF event or the app-config import on the next restart
- Learned devices store both codes in the entry options, so they survive a
  restart and are listed in diagnostics; the code heard from the remote is what
  is replayed, never a generated pair
- For pair-number devices, the learn button sends the ON command (not a
  high-repeat learn signal) because the real learn signal does not flash the Duo
  hardware
- **TellStick Net v1:** sends the same raw pulse bytes, but the v1 `S` payload
  limit (199 bytes) fits 3 frames where the Duo replays 10 — built, **untested on
  hardware**
- **ZNet / Net v2:** not implemented (their firmware discards raw pulse packets)


---

## 17. Migrating from the old add-on (with Telldus Live)

If you were using the previous TellStick add-on that required a Telldus Live account:

1. Remove `enable_live`, `live_uuid`, `live_delay`, and `sensors` from the app configuration
2. Remove `tellstick:` and any `platform: tellstick` entries from `configuration.yaml`
3. Restart HA — accept the new integration setup prompt
4. Re-pair devices using automatic add or the teach flow

To bring over a device that already works with Telldus Live:

1. In Telldus Live, find the **protocol**, **house code** and **unit** for the
   device.
2. In TellStick Local, add the device and pick the same protocol. Enter the
   same house and unit.
3. If the house code is too large for that protocol, the form shows the range
   for the selected protocol. Use the message and the table in
   [Section 16](#house-code-ranges) to pick the right alternative — for example
   an **arctech self-learning** switch or dimmer for a code above the comen
   limit of 16777215.
4. A device keeps its old code in Telldus Live. The two systems do not change
   each other, so the old setup continues to work while you test the new one.

> **Why no migration of old devices?** The old YAML-based integration stored device
> configurations in `configuration.yaml`. The new integration uses HA's config entry
> storage — it cannot automatically import from YAML. Re-pairing takes only a few
> minutes per device.

---

## 18. TellStick as an RF transmitter (for other integrations)

> **Status: beta.** Measured on real hardware — the full 10-repeat burst of
> 3.4.2.10 was confirmed against a receiver — but this half is newer than the
> TellStick paths and has been tried with only a few consumer integrations.

Home Assistant 2026.5 added **Radio frequency** as a building block: one
integration owns the 433 MHz transmitter hardware, and device integrations (for
example **Novy Cooker Hood**, **Honeywell String Lights**, or third-party RF
integrations) send their commands through it. You pick the transmitter when you
set the device up.

A **TellStick Duo** or an original **TellStick Net (v1)** shows up as one of
those transmitters. Nothing to enable: after updating, it appears in the
transmitter dropdown of any such integration.

> **What it means:** the TellStick sends commands it did not build itself. The
> integration that owns the device supplies the signal; the TellStick only
> transmits it. This project still implements no protocols on that path.

**Limits to know about:**

- **TellStick Net v2 / ZNet** never appears in the list. Its firmware discards raw
  pulse packets, so it cannot act as a generic transmitter.
- **Mirror entries** never appear either. Send to the primary — its transmitter
  already replicates every command to the mirror, exactly like your own devices.
- **433.92 MHz only.** The transmitter now advertises the crystal's real band
  (433.79–434.05 MHz, the crystal plus receiver tolerance) instead of the whole
  433 ISM band. A 315 or 868 MHz device integration never offers the TellStick,
  and neither does one that asks for 433.42 MHz (Somfy RTS): a crystal cannot
  tune there, so the old wider range would have transmitted off-frequency and
  silently failed.
- **Repeat counts mean total frames.** This project talks in total frames (the
  Duo's `R` byte, "10 repeats" in the UI). `rf-protocols` counts *additional*
  sends, so an incoming command with `repeat_count=3` becomes four frames here,
  and an outgoing 10-frame burst is handed over as `repeat_count=9`. Both
  directions were one frame off before v4.0.0.1.
- **Very long pulses are split.** A TellStick timing byte holds at most 2550 µs,
  so longer pulses and gaps are emitted as several chunks joined by a 10 µs
  seam. The seam is inaudible to a receiver that expects a long silence, but a
  receiver that expects a *short* one may not answer at all: measured on a
  Luxorparts socket, an inter-packet gap of 2600 µs or more stopped it
  responding, while the natural ~2250 µs worked. On a **Net v1** a very long or
  very repetitive frame can also exceed the 199-byte packet limit; the command
  is then refused with a message in the log instead of being half-sent.
- **Do not add the same physical device twice.** If a device exists both as a
  TellStick device here and through another integration, both will transmit.

---

## 19. Sending through an RF transmitter (no TellStick)

Everything above assumes you own a TellStick. This section is the other way
round: Home Assistant already has a 433 MHz transmitter — an ESPHome device
with a CC1101 module, a Broadlink RM4 Pro, or any other integration that
provides one — and you want this integration's device catalogue and protocols
to use it.

### When to use it

- You have no TellStick, but you do have an RF transmitter in Home Assistant.
- You have a TellStick and want a second sender for a part of the house it
  does not reach. That is the **mirror** case below.

### Add a transmitter entry

1. **Settings → Devices & services → Add integration → TellStick Local.**
2. Choose **Radio frequency transmitter** instead of Duo or Net.
3. Pick the transmitter. Only senders that support 433.92 MHz OOK are listed;
   if the list is empty, add a transmitter first (for example an ESPHome
   device with a CC1101) and try again.
4. Add devices exactly as you would on a TellStick: by brand, by protocol, or
   by pressing the remote. Values (house, unit, code, model) mean the same
   thing, because the same encoders build the signal.

### Use it as a mirror

When you add the entry, Home Assistant also offers to make it a mirror of an
existing TellStick. Pick your TellStick there and every command it sends is
repeated through the transmitter, after the same 0.7 s gap a TellStick mirror
uses. The mirror adds no devices of its own and receives nothing — it is a
sender, not a listener.

### Limits to know about

- **Requires Home Assistant 2026.5 or later** and a transmitter that is
  already working. The integration never talks to the radio itself.
- **Which protocols work:** everything with an encoder — arctech
  (self-learning, code switch, bell, dim, learn), comen, everflourish,
  sartano, yidong, waveman, upm, fuhaote, brateck, risingsun, x10, hasta
  (both variants), ikea and silvanchip. `kangtai` has no encoder on any
  backend.
- **Sensors and remote events do not work.** This path transmits only; it
  does not consume an RF receiver, so `fineoffset`/`oregon`/`mandolyn`
  readings and remote button presses need a TellStick.
- **The transmitter decides the gap between repeats.** We send one frame with
  a repeat count. A receiver that expects a very specific pause may behave
  differently than it does on a TellStick.
- **One physical device, one entry.** If you add the same socket both here and
  through another integration, both will transmit.
- **A transmitter cannot mirror the entry that provides it.** If the sender you
  pick belongs to the TellStick entry you want to mirror, setup refuses it:
  the command would come straight back and repeat on the same hardware. Set it
  up as a standalone entry instead, or pick a different entry to mirror.

---

## 20. TellStick as an RF receiver, experimental

> **Status: experimental.** This project's own receive path (§21, used by the
> Luxorparts learn flow) subscribes through the same mechanism, so a subscriber
> has been exercised on real hardware. No third-party consumer integration has
> been tried with it yet. Expect rough edges.

Home Assistant's **Radio frequency** building block has a receiver half as well:
the integration that owns the hardware publishes the signals it hears, and other
integrations subscribe to them. Every TellStick entry now appears there as an
**RF receiver (experimental)** entity — one per entry, on the same device as
your switches and sensors.

### What a subscriber receives

A consumer integration calls
`radio_frequency.async_subscribe_receiver(hass, entity_id, callback)` and gets a
`RadioFrequencyReceivedSignal` for every code the TellStick hears:

```python
RadioFrequencyReceivedSignal(
    timings=[390, -350, 390, -1110, ...],   # signed µs, mark first
    frequency=433_920_000,
    modulation=ModulationType.OOK,
)
```

### Where the timings come from

This is the important caveat. TellStick hardware does not hand out raw captures:
telldusd (Duo) and the Net firmware deliver an event that is **already decoded**
— `protocol`, `model`, `house`, `unit`, `method` — and no payload of pulse
widths. So the receiver re-encodes that event with the same encoder that would
send it, and publishes *those* timings.

- The timings describe the code correctly, but they are our encoding, not a
  measurement of the air. Two remotes sending the same code produce identical
  timings, even if their real pulses differ slightly.
- A protocol this project has no encoder for is not published at all.
- Signals telldusd cannot decode never reach the integration, so they cannot be
  published either.

### Limits to know about

- **Requires Home Assistant 2026.11 or later.** Receiver entities were added to
  the Radio frequency platform in 2026.11.
- **Receive-only entity.** It publishes; it does not control anything.
- **Net v2 / ZNet are included.** They can receive decoded events even though
  they cannot replay raw pulse trains, so they appear as receivers while they
  still do not appear as transmitters.
- **Mirror entries do not appear**, because a mirror receives nothing of its own.
- **Not verified with a consumer integration.** The TX half has been measured on
  a receiver; the RX half is exercised by this project's own subscription (§21),
  but no external consumer has been tried.

### Checking that signals arrive

Open **Developer Tools → States → `radio_frequency.<your stick>_rf_receiver`**.
Its state is the UTC timestamp of the last signal it published. Press a remote
(or switch a device) and the state changes; if it stays empty, the event either
was not decoded by telldusd or has no encoder here — check the log at debug
level for `RF receiver`. The entry's diagnostics show the last raw train and a
structural `family` hint (for example `ev1527_or_pt2262`) for signals that were
heard but not named.

---

## 21. Hearing through an RF receiver (no TellStick)

> **Status: experimental (receiving) / beta (sending).** This is the mirror
> image of section 19: the integration uses a receiver Home Assistant already
> has, so an entry without a TellStick can *see* codes as well as send them.
> The receive half has been exercised on real air through an SDR receiver that
> publishes RF signals (the Luxorparts learn flow), but no third-party consumer
> has been tried.

An entry added as **Radio frequency transmitter** owns no radio. Until now that
meant it could only send. It can now also listen through receivers that other
integrations expose in the same Radio frequency building block — for example an
ESPHome CC1101 with a receiver entity, or any other integration that registers
one.

### Pick receivers

When you add the entry, the form offers a **Receivers** field below the
transmitter. It is optional: leave it empty and the entry sends only.

To change it later: **Settings → Devices & services → TellStick Local** (the
entry whose title starts with *TellStick RF*) → **Configure** → **RF receivers**.
Saving reloads the entry, which reconnects its subscriptions.

Only entities that Home Assistant registers as `radio_frequency` receivers are
listed, and this project's own receiver entity (section 20) never is: hearing
our own transmission would turn every send into an event.

### Where a receiver has to come from

The field can only offer what some other integration already exposes as a
`radio_frequency` receiver. In practice that is hardware such as:

- an **ESPHome** device with a CC1101 module and a receiver entity (the IR/RF
  proxy is experimental),
- any SDR or third-party integration that publishes raw timings as a
  `radio_frequency` receiver (the reference setup for this project uses an
  RTL-SDR app that does exactly that),
- **Broadlink is not one of them:** its integration publishes a transmitter only
  (RM pro / RM4 pro); listening through a Broadlink needs separate capture
  software.

**An RTL-SDR only works when something publishes it.** Home Assistant Core still
has no RTL-SDR receiver integration, so a bare dongle with the rtl_433 add-on is
*not* selectable: rtl_433 decodes signals with its own protocol table and
publishes sensor values over MQTT, which is the RTL-433 sensor path in the app
docs. What *does* work is an add-on or integration that registers a
`radio_frequency` receiver and forwards raw timings — the reference setup for
this project runs an RTL-SDR app that publishes one, and the Luxorparts learn
flow was verified through it.

If no receiver provider is installed, the **Receivers** field does not appear
at all and the entry stays send-only.

### What happens to a received code

1. The timings are compared with every device the entry knows. The comparison
   uses the encoder that would send that device's command, so it works for
   every protocol this project can transmit — arctech, comen, sartano,
   waveman, everflourish, yidong, upm, fuhaote, brateck, risingsun, x10,
   hasta, ikea and silvanchip. A match updates that device's state exactly as
   a TellStick event would, and fires the usual `tellstick_local_event`.
2. If nothing matches, the code is parsed on its own when it is **arctech
   self-learning** (house, unit and method are inside the frame) or **arctech
   code switch** (a small, enumerable set). That is offered as a new device,
   the same press-to-discover flow a TellStick uses.
3. Any other code is ignored and logged at debug level. A receiver hears far
   more than this project can name. If it is a remote you want to control,
   record it as a Generic RF device (§5.6): that flow takes the same last
   signal and keeps the timings.

Identical codes heard within 0.4 s of each other count as one press, because a
receiver often reports the repeats of a single press separately.

### Limits to know about

- **433.92 MHz OOK only.** Signals carrying another frequency or modulation
  are ignored.
- **Dimmers** are matched against the 16 dim steps the protocol can carry. A
  level between steps still matches the nearest step the device would send.
- **The receiver decides everything else:** its sensitivity, its antenna and
  whether it reports timings at all. This integration only subscribes.
- **Some protocols are ambiguous on air.** The arctech family shares framing,
  so a frame from a protocol without a matching device can be offered as an
  arctech device. Check a discovered device before adding it — the same advice
  as section 5.1.
- **One signal is kept, not a library.** The entry remembers only the last
  signal each receiver reported. Section 5.6 can turn that one into a
  replayable device while its listen step is open; there is no history of past
  codes to choose from.
- **Requires Home Assistant 2026.11 or later** (receiver support), and a
  receiver that is already working. If none is listed, add one first.

### Checking that signals arrive

Enable debug logging for `custom_components.tellstick_local` (section 14) and
press a remote the entry knows. Each decoded code logs
`Heard on RF receiver <entity>: …` with the telldus-style event string; codes
that decode to nothing log `heard a code this integration cannot decode`.
