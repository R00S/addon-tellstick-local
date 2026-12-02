# Home Assistant: TellStick Local
Home Assistant support for TellSticks (Duo, Net, ZNet) with no need for Telldus Live, any
Telldus software, or any cloud service — and a two-way 433 MHz protocol engine: use any
Home Assistant radio-frequency device instead of a TellStick, and offer a TellStick as a
radio to integrations that bring their own protocols.

> **A TellStick is optional.** This project's device catalogue and protocols also work
> through ESPHome CC1101, Broadlink RM4 Pro and SDR receivers, and a TellStick works as a
> radio for other integrations. Details in the Radio frequency banner below and in
> [RF adapters](#rf-adapters-for-other-integrations).

> **✅ TellStick Duo — Stable**
> Stable and production ready.
> If you hit any problem, please [open an issue][issue].

> **✅ TellStick Net v2 / ZNet — Supported, with limitations**
> No longer experimental. Event reception, sensor decoding and on/off control work, and the
> local UDP link has been verified against the vendor firmware. Commands are encoded by the
> device's own firmware, which only covers part of the protocol list: `arctech` and `comen`
> work, `everflourish` is still under test, and the remaining send protocols cannot be used.
> Arctech dimmers can only switch on at full brightness. ZNet / Net v2 cannot replay raw
> pulse trains, so the Duo's full protocol range is out of reach there.
> See [details below](#known-limitations).

> **🧪 TellStick Net v1 — Experimental**
> The original TellStick Net replays raw RF pulse frames, so from v3.4.0.0 it can send every
> protocol the Duo can send — including correct dimming. Arctech on/off, learn and dim are
> confirmed on real hardware; the other protocols are ported byte for byte from telldus-core
> but have not been verified on a v1 yet. Expect rough edges — feedback and bug reports are
> very welcome.

> **🟡 Home Assistant Radio frequency — send beta / receive experimental**
> Home Assistant 2026.5+ can send RF through any radio it knows, and 2026.11+ can receive
> too. This project plugs into both halves, in both directions:
>
> - **Use a radio you already own.** Any 433.92 MHz OOK sender Home Assistant lists —
>   ESPHome CC1101, Broadlink RM4 Pro, a third-party proxy — sends every device in this
>   catalogue. Any receiver that publishes raw timings — ESPHome CC1101, or an SDR
>   receiver such as an RTL-SDR app — feeds codes back in, so press-to-discover, sensors
>   and the Luxorparts learn flow all work with **no TellStick at all**.
> - **Lend your TellStick.** Every entry publishes an RF transmitter *and* receiver, so an
>   integration with its own protocols (Novy Cooker Hood, Honeywell String Lights,
>   third-party RF remotes) can send through your Duo or Net and subscribe to what it
>   hears. That is how third-party protocols reach TellStick hardware, and how TellStick
>   hardware reaches integrations that do not know it exists.
> - **Bring the protocols HA has no integration for.** On an RF entry you can add EV1527,
>   PT2262, Hörmann HSM, Marantec and Pilota Casa devices, encoded by `rf-protocols`, plus
>   Generic RF devices from a Flipper `.sub` or RAW code. Somfy RTS, KAKU, Novy and
>   Honeywell are deliberately left to their own integrations, which send through this
>   hub's transmitter — except Somfy RTS, which runs at 433.42 MHz and therefore needs a
>   CC1101 rather than a TellStick. Setup for all four:
>   [User Guide §5.8](docs/USER_GUIDE.md#58-somfy-rts-kaku-novy-and-honeywell-string-lights).
>
> Receiver entities need **HA 2026.11+**; the transmitter half needs 2026.5+.
> See [RF adapters](#rf-adapters-for-other-integrations) and
> [User Guide §18–§21](docs/USER_GUIDE.md#18-tellstick-as-an-rf-transmitter-for-other-integrations).

> **✅ Luxorparts / Cleverio 50969, 50970, 50972 — Beta on Duo** – Learn the physical
> remote's ON and OFF buttons, or add a socket from the recorded / generated pair lists.
> Both directions of a learned remote are verified on a TellStick Duo at a receiver,
> including through an SDR receiver instead of the TellStick's own radio.
> See [details below](#known-limitations).
>
> **Net v1: untested. Net v2 / ZNet: not supported.** An original TellStick Net (v1) sends
> the same pulse trains from v3.4.0.0, but that has not been tested on hardware. ZNet /
> Net v2 cannot send them.

![Project Stage][project-stage-shield]

![Supports aarch64 Architecture][aarch64-shield]
![Supports amd64 Architecture][amd64-shield]

[![Github Actions][github-actions-shield]][github-actions]
![Project Maintenance][maintenance-shield]
[![GitHub Activity][commits-shield]][commits]

Local-only TellStick support for Home Assistant – no cloud, no YAML, full GUI. Works with
other Home Assistant radio-frequency hardware in both directions, and publishes your
TellStick as a radio for integrations that bring their own protocols.

**v4.0 highlights:** learn a Luxorparts remote button by button · every Duo protocol sends
on TellStick Net v1 · Home Assistant **Radio frequency** (send and receive) · RTL-433
sensors · Generic RF record, replay and `.sub` import · EV1527 / PT2262 / Hörmann /
Marantec / Pilota Casa devices on an RF transmitter

📊 **Project presentation:** [English][presentation-en] · [Svenska][presentation-sv]

📝 **What's new:** each release is summarised in the app's **Changelog** tab in HAOS
(and in [tellsticklive/CHANGELOG.md](tellsticklive/CHANGELOG.md)).

---

## 📖 User Guide

Full installation, pairing, device management, and troubleshooting documentation:
**[→ docs/USER_GUIDE.md](docs/USER_GUIDE.md)**

---

## About

This project makes **TellStick Duo** (USB) and **TellStick Net / ZNet** (LAN) devices
work in Home Assistant OS exactly like other 433 MHz receivers (e.g. RFXtrx) — controlled
entirely through the HA GUI and the Home Assistant companion app, with no cloud, no Telldus
Live account, and no YAML file editing.

It is also a **433 MHz protocol engine on Home Assistant's Radio frequency platform**, in
both directions:

- **Bring your own radio.** Any 433.92 MHz OOK transmitter Home Assistant lists — an
  ESPHome CC1101, a Broadlink RM4 Pro, a third-party proxy — can send this project's
  devices. Any receiver that publishes raw timings — an ESPHome CC1101, or an SDR
  receiver such as an RTL-SDR app — feeds codes back in, so press-to-discover, button
  presses, sensors and the Luxorparts learn flow all work with no TellStick attached.
- **Lend your TellStick.** Every TellStick entry publishes a `radio_frequency`
  transmitter and receiver, so another integration can use a Duo or Net as its radio:
  device integrations that bring **their own** protocols (Novy Cooker Hood, Honeywell
  String Lights, third-party RF remotes) can send through it, and anything that
  subscribes to a receiver hears what it hears. That adds protocols to a TellStick this
  project does not implement, and adds TellStick hardware to integrations that do not
  know it exists.

So the same device catalogue serves people with no TellStick at all (an ESP32 + CC1101,
Broadlink hub or SDR receiver), and a TellStick becomes a generic 433 MHz bridge for the
rest of Home Assistant.

> **Status:** using another integration's radio is **beta** for sending (measured on
> hardware) and **experimental** for receiving (exercised on air by the Luxorparts
> learn flow, but not yet by a third-party consumer). Receiver entities need
> **Home Assistant 2026.11+**, transmitters **2026.5+**.
> See [RF adapters](#rf-adapters-for-other-integrations) and
> [User Guide §18–§21](docs/USER_GUIDE.md#18-tellstick-as-an-rf-transmitter-for-other-integrations).

> **Hardware support status:**
>
> - **TellStick Duo** (USB stick) — **Stable.** Core features are working and well-tested.
> - **TellStick Net v2 / ZNet** (LAN device) — **Supported, with limitations.** No longer
>   experimental: event reception and sensor decoding (fineoffset, mandolyn, oregon) work,
>   and on/off, learn and bell work for `arctech` and `comen`. The device's own firmware
>   does the RF encoding, and its send handler only covers part of the protocol list —
>   `everflourish` is still under test, the rest are rejected, and arctech dimmers can only
>   switch on at full brightness. No Telldus Live account needed: the integration talks to
>   the device over local UDP.
> - **TellStick Net (v1)** (the original model, C firmware) — **Experimental.** It replays
>   raw RF pulse frames, so from **v3.4.0.0** it sends every protocol the Duo can send
>   (hasta, brateck, ikea, x10, risingsun, silvanchip, code switches, …) and dims
>   correctly. Arctech on/off, learn and dim are confirmed on hardware; the other protocols
>   are ported but not yet verified on a real v1.
> - **Mixing Duo and Net/ZNet:** If you have both, use the **Duo as your primary device**
>   and add the Net/ZNet as a mirror/range extender. The Duo supports full dimming; a
>   Net v2 / ZNet does not.
> - **Mirror / range extender** — **Stable.** Use a second TellStick (any mix of Duo / Net /
>   ZNet) to extend 433 MHz coverage. Commands are replicated to both hardware units; events
>   received by either unit are forwarded to the primary.

> **Terminology note:** HAOS 2026.2 renamed "Add-ons" to "Apps" in the UI. Both names
> refer to the same Supervisor-managed Docker container.

> **Note:** The official Home Assistant TellStick add-on was deprecated in December
> 2024 because the underlying Telldus library is no longer maintained by its original
> manufacturer. This project continues local TellStick Duo support.

### What you get

| Capability                   | Description                                                                                                         |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| **Auto install prompt**      | Install the app → HA automatically offers "Set up TellStick Local?"                                                 |
| **Press-to-discover**        | Press any 433 MHz remote → device appears in HA (auto-add or discovery prompt)                                      |
| **Add device button**        | Click "Add device" → choose "Add by brand" or "Add by protocol" → send pairing signal                               |
| **Ignore unwanted devices**  | Check "Ignore" on the discovery form to permanently hide false-positive detections                                  |
| **Learn button per device**  | Each switch/light device has a "Send learn signal" button on its device page                                        |
| **Edit existing devices**    | Change name, house/unit codes, or sensor ID — with full entity history preserved                                    |
| **Replace device (sensor)**  | After battery replacement, reassign a new sensor ID to an existing device                                           |
| **Group sensor probes**      | Multi-probe weather stations: group extra probes under one device for a clean UI                                    |
| **Group any devices**        | Group switches, lights, or covers from the same room under one shared HA device — via Configure → Edit → Manage device |
| **Multi-select removal**     | Select and delete multiple devices at once from the integration options                                             |
| **Per-device deletion**      | Delete any device from its device page ⋮ menu                                                                       |
| **Device state info**        | Protocol, model, house code and unit code shown as entity state attributes                                          |
| **GUI-only management**      | Add, rename, edit and remove devices via HA UI — no YAML, no restart                                                |
| **Upgrade notifications**    | After an app update, HA shows a persistent notification to restart — go to **Settings → Developer tools → Restart** |
| **Local push**               | RF events arrive in real time; no polling, no cloud                                                                 |
| **Automations**              | Device triggers on any 433 MHz button press, usable directly in HA automations                                      |
| **HA bus events**            | Every RF signal fires a `tellstick_local_event` on the HA bus — use in automations or Developer Tools               |
| **Mirror / range extender**  | Use a second TellStick as a mirror to extend RF coverage — all commands are replicated automatically                |
| **RF transmitter (beta)**    | Other integrations (Novy, Honeywell, third-party) can send their 433 MHz commands through a Duo or Net v1            |
| **RF receiver (experimental)** | Other integrations can subscribe to the signals a TellStick hears, through the same RF subsystem                   |
| **Send through any RF radio** | No TellStick? Send every device in the catalogue through an ESPHome CC1101, Broadlink RM4 Pro or other HA sender     |
| **Hear through any RF radio** | Listen through an SDR or ESPHome receiver: codes update its devices, or are offered as new ones                     |
| **RTL-433 sensors**          | Optional: import rtl_433 add-on sensor values over MQTT (Configure → Settings)                                      |
| **Generic RF replay**        | Record an unknown remote's pulses, or import a Flipper `.sub` / RAW code — switch, dim sequence or cover           |
| **RF protocol devices**      | EV1527, PT2262, Hörmann HSM, Marantec and Pilota Casa on an RF transmitter (no HA integration covers them)         |
| **Debug connection**         | Service action `tellstick_local.debug_connection` logs connection state and last events                             |
| **Companion app**            | Identical UX in the HA Android/iOS app                                                                              |
| **No Telldus Live required** | Zero cloud, zero account, zero internet dependency                                                                  |

---

## Prerequisites

- **Hardware:** TellStick Duo (USB), TellStick Net, or TellStick ZNet connected or
  reachable — **or** any Home Assistant `radio_frequency` transmitter and/or receiver for
  433.92 MHz OOK (ESPHome CC1101, Broadlink RM4 Pro, an SDR receiver). A TellStick is not
  required.
- **Software:** Home Assistant OS with **HA Core 2026.5 or later** (RF receiver entities
  need 2026.11 or later)

> **Why 2025.2?** The "Add device" button on the integration card uses the
> ConfigSubentryFlow API introduced in HA 2025.2. Older HA versions still work
> for auto-add and discovery — only the manual "Add device" button requires 2025.2+.

No separate download is required — the integration is bundled inside the app and
installs itself automatically.

---

## How it works

This project has **two components** — the same architecture used by Z-Wave JS,
deCONZ, and other USB-dongle integrations. Both run on the **same HAOS machine**,
but HAOS enforces a hard separation between two execution environments:

| Component       | Runs in          | USB access | HA entities |
| --------------- | ---------------- | ---------- | ----------- |
| **App**         | Docker container | ✅ Yes     | ❌ No       |
| **Integration** | HA Core (Python) | ❌ No      | ✅ Yes      |

The app gets USB passthrough from the Supervisor, runs the `telldusd` C daemon, and
exposes it via TCP. The integration connects over that TCP link to create HA entities.
This split is unavoidable: HAOS never grants USB access to a Python integration, and
the C daemon cannot run inside Python.

**The app automatically installs the integration** by copying it to
`/config/custom_components/` at startup — no manual integration install step needed.

---

## Installation

### Step 1 – Install the TellStick Local app (via Supervisor)

1. In HAOS go to **Settings → Apps** (or Add-ons on older versions)
2. Click the **⋮ menu → Repositories** (or "Add custom repository")
3. Add: `https://github.com/R00S/addon-tellstick-local`
4. Select category **App** (or Add-on) and click **Add**
5. Find **TellStick Local** in the app store and click **Install**
6. Click **Start** — wait for the log to show `TellStick Local is ready!`

The app will automatically copy the integration into your HA config.

### Step 2 – Accept the setup prompt

When the app starts for the first time, Home Assistant automatically shows a
notification:

> **New device found: TellStick Local — Set up?**

Click it and then **Submit** to confirm. The integration connects to the app
automatically — no host or port entry needed.

If the notification does not appear, go to **Settings → Devices & Services →
Add Integration**, search for **TellStick Local**, and click through the setup.

> **Manual setup hostname:** If the host field is empty, check the app log for
> a line like `use host: e9305338-tellsticklive  ports: 50800 / 50801` and enter
> that hostname. Apps installed from a custom repository include a hex prefix.

---

## Pairing devices

### Method A – Automatic add (press-to-discover)

Works for any device that transmits 433 MHz when a button is pressed (remotes,
wall switches, sensors).

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Configure** (⚙ icon)
3. Make sure **Automatically add new devices** is enabled and click **Submit**
4. Press the button or remote you want to pair
5. The device appears in HA — click its name to rename it

> **Tip:** With automatic add disabled, detected devices still show up in the
> **Discovered** section of Devices & Services (like BLE devices). You can review
> them and click **Configure** to accept only the ones you want. Each discovery
> form includes an **"Ignore this device"** checkbox — check it to permanently
> hide false-positive detections. Ignored devices can be un-ignored later from
> **Configure → Manage ignored devices**.

### Method B – Self-learning teach (Add device button)

Use this for self-learning receivers (Nexa, KAKU, Proove, Intertechno, etc.)
that need to be taught a code before they respond.

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Add device** (the button on the integration card)
3. Choose how to find your device:
   - **Add by brand** — browse a list of supported brands (e.g. "Nexa — Self-learning on/off", "KlikAanKlikUit — Self-learning on/off")
   - **Add by protocol** — pick directly by protocol name (e.g. "arctech — Self-learning on/off") — useful if your brand is not listed
4. Pick your device type and enter a name, then click **Submit**
5. Set the house code, unit code and any other numeric parameter with the **sliders** — they start on the **first free code**, i.e. the first house/unit combination no device on that protocol uses yet
6. If that code is already used by another device, a warning lists it and offers **Change the code** (sliders keep your values) or **Add it anyway**, which adds a second, separate device on that code
7. Put the receiver in **learn mode** (hold its button until it blinks)
8. HA sends the pairing signal — the receiver learns the code
9. The device appears in HA and can now be controlled

> **Two devices on one code:** the same protocol + house + unit is the same RF
> signal, so it would trigger both. The warning lets you pick a free code, or
> add it anyway to create a second, independent device on the same code — the
> device that already uses it is left untouched.

> **Re-teaching a device:** Each switch/light device has a **"Send learn signal"**
> button on its device page. Use it to re-pair a receiver without deleting and
> re-adding the device — put the receiver in learn mode and press the button.

### Editing a device

View and change parameters for any existing device:

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Configure** (⚙ icon)
3. Select **Edit a device** from the menu
4. Pick the device to edit — its current protocol, model, house and unit are shown
5. Change the name, house code, unit code, or sensor ID as needed

> **Sensor ID change (battery replacement):** When a sensor gets a new ID after
> battery replacement, edit the existing device and enter the new sensor ID. The
> entity ID and all history are preserved — no need to delete and re-add.
>
> **Alternatively**, when the new sensor is discovered, the discovery form shows a
> **"Replace existing device"** dropdown. Select the old device to migrate its
> entity ID and history to the new sensor ID in one step.

### Grouping multi-probe sensors

Weather stations with multiple probes (e.g. an indoor + outdoor temperature
sensor) report each probe with a different sensor ID. By default each probe
creates a separate device in Home Assistant. You can group them under one
device for a cleaner UI:

1. When the second probe is discovered, the discovery form shows:
   - **"— Add as new device —"** (default — creates a separate device)
   - **"Add to: _Outdoor station_"** — adds this probe's entities under the
     existing sensor device
2. Select **"Add to: …"** and give the probe a descriptive name (e.g.
   "Probe 2 temperature")
3. Both probes now appear as entities under the same device card

### Grouping any device under a shared HA device

All device types — switches, lights, covers — can be grouped under a single shared
HA device. This is useful when several remotes or sockets belong to the same room
and you want them to appear as one device card instead of many.

1. Go to **Settings → Devices & Services → TellStick Local**
2. Click **Configure** (⚙ icon) → **Edit a device**
3. Select the device you want to group
4. Choose **Manage device → Group under a shared device**
5. Enter a group name (e.g. `Living Room`) — all devices with the same name are
   grouped together
6. Leave the field blank to remove the device from its group (back to standalone)

The integration reloads automatically after saving. The original per-device HA
device card disappears and all its entities appear under the shared group device.

> **Learn button:** The "Send learn signal" button moves with the device — after
> grouping it lives on the shared group device card, not the original device card.

### Mirror / range extender

If your 433 MHz coverage does not reach every room, you can use a **second
TellStick** as a mirror (range extender) for the first one. The mirror
replicates every on/off/dim command sent to the primary TellStick's devices and
forwards any RF events it receives back to the primary for device discovery and
state updates. This works across backend types — a TellStick Net/ZNet can mirror
a Duo and vice versa.

**How to set up:**

1. Make sure the primary TellStick is already set up in HA
2. Connect and start your second TellStick (Duo or Net/ZNet)
3. Go to **Settings → Devices & Services → TellStick Local** and click
   **Add Hub** on the integration card
4. Choose the hardware type (Duo or Net/ZNet) and enter its connection details
5. On the **"Mirror / range extender"** step, select the primary TellStick
   from the dropdown (or choose **"— No, set up as standalone —"** if you don't
   want mirroring)
6. Click **Submit** — the mirror is set up

The mirror entry appears in Devices & Services as _"TellStick (mirror of Primary)"_.
It has no devices of its own — all devices belong to the primary. When you turn on a
switch, the command is sent through both the primary and the mirror simultaneously.
When someone presses a remote near the mirror, the signal is forwarded to the
primary and the device updates in HA as usual.

> **Cross-backend mirroring:** A Duo (USB) can mirror a Net/ZNet (LAN) and vice
> versa. This is useful when you have a TellStick Duo plugged into your HAOS server
> and a TellStick Net in a different part of the house.

> **No Telldus Live required (Net/ZNet):** This integration talks to the Net/ZNet
> locally — no cloud account needed. If you also use Telldus Live on the same
> device, the two do not interfere — both work simultaneously.

> **Limitations:** The mirror step is only offered when at least one standalone
> TellStick entry already exists. You cannot set up a mirror without a primary.
> Mirror entries do not load their own platform entities — they only forward.

> **Adding devices to a mirror:** The global **+ Add 433 MHz device** button
> is available for all entries, including mirrors. If you click it while a mirror
> entry is selected, the flow immediately shows:
> _"This TellStick is a mirror — devices must be added through the primary hub entry."_
> To add or teach devices, open the **primary** TellStick entry instead.

### Pre-configuring devices in the app YAML

If you need a TX-only device available immediately (e.g. a Brateck projector
screen or a Comen switch that can only receive commands, never send RF), you can
add it directly to the app's **Configuration** tab in the HAOS Supervisor before
pressing any buttons.

**What happens when you add devices to the app YAML?**

At each startup, the integration automatically imports any device listed in the
app configuration that it does not already manage. They appear in
**Settings → Devices & Services → TellStick Local** exactly like any device added
through the GUI, and can be renamed, edited, or deleted from the integration's
Configure flow — no further YAML editing required.

> **One-way, one-time import.** The import runs once per unknown device. After a
> device is imported, the integration owns it. Changes you make to that device in
> the app YAML later are **not** automatically reflected in the integration — use
> the integration GUI to edit it instead. If you remove a device from the app YAML,
> the integration entity is **not** deleted automatically; delete it via the
> integration.

> **Sensor protocols are excluded.** Devices with `fineoffset`, `oregon`, or
> `mandolyn` protocol are never imported this way — they appear automatically when
> the sensor transmits.

See the [app documentation](tellsticklive/DOCS.md) for the full YAML schema and
learn-signal options.

---

### Removing devices

- **Single device:** Go to the device page, click the **⋮ menu** (three dots),
  and select **Delete**.
- **Multiple devices:** Go to **Configure** (⚙) → **Remove multiple devices** →
  select the devices to remove and click **Submit**. You can also check
  **"Also add to ignore list"** to prevent them from being re-discovered.

> **Deleting sticks.** A removed device is really removed — an RF event or a restart does
> not bring it back. With **"Also add to ignore list"** checked (the default) it also stays
> hidden from auto-discovery; un-ignore it later under **Manage ignored devices** if you
> change your mind.

### Managing ignored devices

Devices that were ignored (from the discovery form or during deletion) can be
un-ignored:

1. Go to **Configure** (⚙) → **Manage ignored devices**
2. Select the devices you want to un-ignore
3. Click **Submit** — they will appear again when detected via RF

---

## Supported devices

The device picker in the integration shows all brands from the TelldusCenter
device library (56 devices across 25+ brands). The table below summarizes what
each protocol supports.

### Auto-discoverable (press a button → device appears)

| Protocol       | Entity type    | Brands                                                                                          |
| -------------- | -------------- | ----------------------------------------------------------------------------------------------- |
| `arctech`      | Switch / Light | Nexa, Proove, KlikAanKlikUit, Intertechno, HomeEasy, Chacon, CoCo, Kappa, Bye Bye Standby, Elro |
| `everflourish` | Switch         | GAO, Everflourish, Rusta                                                                        |
| `hasta`        | Cover          | Hasta (v1 + v2), Rollertrol motorised blinds (UP/DOWN/STOP)                                     |
| `mandolyn`     | Sensor         | Mandolyn / Summerbird (temperature/humidity)                                                    |
| `sartano`      | Switch         | Sartano, Brennenstuhl, Rusta, Elro (**opt-in** — see note below)                                |
| `waveman`      | Switch         | Waveman                                                                                         |
| `x10`          | Switch         | X10                                                                                             |
| `fineoffset`   | Sensor         | Nexa LMST-606 / WDS-100 thermometers, Fine Offset weather stations                              |
| `oregon`       | Sensor         | Oregon Scientific weather sensors (temp, humidity, rain, wind, UV)                              |

> **Nexa note:** Nexa _switches, dimmers, remotes and buttons_ use the `arctech`
> protocol. Nexa _thermometers and weather sensors_ (LMST-606, WDS-100 etc.) use
> the `fineoffset` protocol — they appear automatically as sensor entities.

> **Arctech dimmer note:** Variable-brightness dimming (`selflearning-dimmer`) works on
> **TellStick Duo**, and on an original **TellStick Net (v1)** from v3.3.3.1 (experimental
> raw-pulse path). On **TellStick Net v2 / ZNet** dimmers are limited: the firmware cannot
> pass a brightness level to the RF encoder, so any non-zero dim command switches the
> receiver on at full brightness. Turning off works. Use a Duo — or a v1, if you accept
> its experimental status — when you need variable dimming.

> **Sartano note:** Sartano/codeswitch auto-detection is **off by default**
> because `telldusd` often falsely decodes arctech signals as sartano. If you
> actually have sartano hardware, enable the **"Detect sartano/codeswitch
> devices"** toggle in **Configure → Settings**.

> **Self-learning receivers (Nexa, KAKU, Proove, etc.):** These receivers
> are dual-protocol — they learn whatever code is sent during pairing. Use
> Method B (Add device → Add by brand → pick your brand → send teach signal) to pair
> them. The TellStick Duo includes a firmware-level repeat patch for reliable pairing
> with picky receivers.

> **🟡 Luxorparts / Cleverio 50969, 50970, 50972 (beta + experimental, Duo / Net v1):**
> On/off works on TellStick Duo and is verified at a receiver in both directions. The
> recommended way to add one is to learn the physical remote: Add by brand → "Luxorparts /
> Cleverio — learn from a remote" → press ON, then press OFF. The socket can also be added
> from the recorded pair list or the untested generated list (one slider each). An
> original TellStick Net (v1) sends the same pulse trains from v3.4.0.0, but that path is
> untested. Not available on ZNet / Net v2.
> See [Known limitations](#known-limitations) for details.

### TX only (can be controlled but not auto-discovered)

These devices must be added via **Method B** (Add device → Add by brand or Add by protocol).

| Protocol     | Entity type | Brands                             |
| ------------ | ----------- | ---------------------------------- |
| `brateck`    | Cover       | Roxcore projector screens          |
| `comen`      | Switch      | Anslut / Jula                      |
| `fuhaote`    | Switch      | HQ                                 |
| `ikea`       | Switch      | IKEA Koppla                        |
| `risingsun`  | Switch      | Conrad, GAO, Kjell & Company, Otio |
| `silvanchip` | Switch      | Ecosavers, KingPin KP100           |
| `upm`        | Switch      | UPM                                |
| `yidong`     | Switch      | Goobay                             |

> **TellStick Net v2 / ZNet cannot send these.** That hardware encodes every command with
> its own firmware, which only handles `arctech` and `comen` (`everflourish` under test),
> so the devices above need a **TellStick Duo** (stable) or an original **TellStick Net
> (v1)** (experimental). See [Known limitations](#known-limitations).

---

## RF adapters (for other integrations)

Home Assistant 2026.5 added **Radio frequency** as a building block: one
integration owns the 433 MHz hardware, and device integrations send and receive
through it. This project plugs a TellStick into both halves.

### Transmitting — beta

A **TellStick Duo** or an original **TellStick Net (v1)** appears in the
transmitter list automatically, so integrations such as **Novy Cooker Hood**,
**Honeywell String Lights** or third-party RF integrations can send through
your TellStick.

- Nothing to enable — the transmitter shows up in the sender dropdown of any
  such integration after you update and restart.
- The device integration supplies the signal; this project implements no
  protocols on that path.
- **Net v2 / ZNet** and **mirror entries** never appear (a ZNet cannot replay
  raw pulse frames, and a mirror is fed by the primary).
- 433 MHz only, and requires Home Assistant 2026.5 or later.

Marked **beta**: measured on real hardware (the 10-repeat burst of 3.4.2.10 was
confirmed against a receiver), but newer than the TellStick paths and tried with
only a few consumer integrations.

Full details, limits and the splitting caveat:
**[→ User Guide §18](docs/USER_GUIDE.md#18-tellstick-as-an-rf-transmitter-for-other-integrations)**

### Devices whose protocol Home Assistant already owns

Four device families are deliberately **not** device types here. Home Assistant
(or, for Somfy, a Marketplace integration) already implements the protocol, and
this project supplies
the radio — you install that integration and point it at your TellStick:

| Your device | What to install | What you enter |
| --- | --- | --- |
| **KAKU** / KlikAanKlikUit outlets, dimmers, bells | nothing — use this project's *KlikAanKlikUit* entries, **or** the built-in **KlikAanKlikUit** (2026.7+) | house + unit, or Device ID + Channel + Group |
| **Novy Cooker Hood** | built-in **Novy Cooker Hood** (2026.5+) | the hood's pairing code (1–10) |
| **Honeywell String Lights** | built-in **Honeywell String Lights** (2026.5+) | nothing else — codes are built in |
| **Somfy RTS** blinds and shutters | **Somfy RTS** from the Marketplace (`MrAdam/somfy-rts`) | a 433.42 MHz ESP32 + CC1101, plus the remote's address and rolling code |

A **Duo** or an original **Net (v1)** is what appears in those transmitter lists;
Net v2 / ZNet and mirror entries never do (§18). Somfy RTS is the exception that
no TellStick can serve: it runs at 433.42 MHz, outside the crystal, so it needs a
CC1101 transmitter of its own.

Step-by-step setup, pairing and the limits of each:
**[→ User Guide §5.8](docs/USER_GUIDE.md#58-somfy-rts-kaku-novy-and-honeywell-string-lights)**

### Receiving — experimental

The same building block has a receiver half, and every TellStick entry now
appears in it as **RF receiver (experimental)**, so a consumer integration can
subscribe to what the TellStick hears.

- TellStick hardware hands out no raw capture: telldusd and the Net firmware
deliver an event that is already decoded (protocol, model, house, unit,
method). The receiver re-encodes that event with this project's own encoder
and publishes those timings.
- So the timings describe the code, not the air: two remotes with the same code
produce identical timings, and a protocol this project cannot encode is not
published at all.
- **Experimental:** exercised by this project's own receiver subscription (the
Luxorparts learn flow), but no third-party consumer has been tried with it.

**[→ User Guide §20](docs/USER_GUIDE.md#20-tellstick-as-an-rf-receiver-experimental)**

### The other direction: no TellStick at all

The same platform also lets this integration **use** a transmitter instead of
providing one. Add the integration, pick **Radio frequency transmitter**, and
every device in the catalogue is sent through an ESPHome CC1101, a Broadlink
RM4 Pro or any other sender Home Assistant lists — the same encoders, the same
house/unit values, no TellStick needed. A TellStick entry can also use such a
transmitter as its mirror.

**[→ User Guide §19](docs/USER_GUIDE.md#19-sending-through-an-rf-transmitter-no-tellstick)**

**Receiving is new and experimental.** The same entry can also listen through
receivers Home Assistant already has: pick them when the entry is added, or
later under **Configure → RF receivers**. Codes heard on them update the
devices of that entry, and an arctech code that matches no device is offered as
a new one. This project's own receiver entity is never used as an input, so a
send cannot echo back as an event.

A receiver has to come from another integration: an ESPHome CC1101, an SDR
integration that publishes raw timings, or anything else that registers a
`radio_frequency` receiver. **A bare RTL-SDR with rtl_433 is not one** — rtl_433
decodes with its own protocol table and publishes values over MQTT (the RTL-433
sensor path in the app docs), not timings. Receiver support needs Home Assistant
2026.11 or later. With no receiver provider installed the field does not appear
and the entry stays send-only.

**[→ User Guide §21](docs/USER_GUIDE.md#21-hearing-through-an-rf-receiver-no-tellstick)**

---

## RTL-433 sensors and Generic RF replay

Both are available, behind optional settings:

- **RTL-433 sensors (MQTT).** With the rtl_433 add-on publishing to MQTT, the
  integration can import its sensor values as Home Assistant sensors — **Configure →
  Settings → RTL-433 sensors**. Off by default.
- **Generic RF record and replay.** For a remote no protocol can decode, the
  add-device flow records its raw pulses and replays them: on/off, a dim
  sequence, or up/down/stop for a cover. Stored per device.

  The TellStick never records: it hands over decoded events, not air captures.
  The flow takes the last signal the **rtl_433** add-on reports (MQTT first,
  then its log), or — on an entry added as **Radio frequency transmitter** —
  the last signal its **RF receivers** heard. A TellStick entry can therefore
  record through rtl_433 only. Replay is exact through an RF transmitter; a Duo
  or Net v1 rounds to 10 µs and splits a gap longer than 2550 µs, so a frame
  with a long sync space may not be recognised. See
  [User Guide §5.6](docs/USER_GUIDE.md#56-record-a-remote-generic-rf).

Neither replaces the protocol paths: Duo, Net v1 and Net v2 / ZNet work as described
above.

---

## Migrating from the old add-on (with Telldus Live)

1. Remove `enable_live`, `live_uuid`, `live_delay`, and `sensors` from the
   app configuration
2. Remove `tellstick:` and any `platform: tellstick` entries from `configuration.yaml`
3. Restart HA — accept the new integration setup prompt
4. Re-pair devices using automatic add or the teach flow

---

## Events for automations (`tellstick_local_event`)

Every RF signal received by the TellStick fires a **`tellstick_local_event`** on the
Home Assistant event bus. You can listen to these events in automations, scripts, or
in **Developer Tools → Events** (enter `tellstick_local_event` and click **Start
listening**).

### Device events (remote button presses)

Fired whenever a 433 MHz command signal is received — even from devices that are
not registered in Home Assistant.

| Field        | Example                          | Description                                                                           |
| ------------ | -------------------------------- | ------------------------------------------------------------------------------------- |
| `type`       | `turned_on` / `turned_off`       | Action type (`turned_on`, `turned_off`, `up`, `down`, `stop`, `bell`, `learn`, `dim`) |
| `device_uid` | `arctech_selflearning_2673666_1` | Stable identifier built from protocol/model/house/unit                                |
| `protocol`   | `arctech`                        | RF protocol name                                                                      |
| `model`      | `selflearning`                   | Device model                                                                          |
| `house`      | `2673666`                        | House code                                                                            |
| `unit`       | `1`                              | Unit number                                                                           |

> **Multi-protocol note:** One physical button press can fire 2–3 events with
> different protocols (e.g. arctech + everflourish + waveman). This is normal.
> Filter on `device_uid` in your automation trigger to match only the correct one.

**Example automation trigger** (YAML mode):

```yaml
trigger:
  - platform: event
    event_type: tellstick_local_event
    event_data:
      type: turned_on
      device_uid: arctech_selflearning_2673666_1
```

### Sensor events (temperature, humidity, etc.)

Fired when a wireless sensor sends a reading.

| Field       | Example               | Description                                                                           |
| ----------- | --------------------- | ------------------------------------------------------------------------------------- |
| `type`      | `sensor`              | Always `sensor`                                                                       |
| `sensor_id` | `135`                 | Integer sensor ID                                                                     |
| `protocol`  | `fineoffset`          | Sensor protocol                                                                       |
| `model`     | `temperaturehumidity` | Sensor model string                                                                   |
| `data_type` | `1`                   | 1=temp, 2=humidity, 4=rain_rate, 8=rain_total, 16=wind_dir, 32=wind_avg, 64=wind_gust |
| `value`     | `21.3`                | Sensor reading                                                                        |

### ZNet raw packets (debugging)

When using the ZNet backend, every decoded UDP packet also fires with
`type: znet_raw_packet`, including unrecognized protocols. Useful for
debugging unknown device traffic.

---

## Debugging

### Developer Tools → Events

Go to **Developer Tools → Events**, enter `tellstick_local_event`, and click
**Start listening**. Every RF signal received by the TellStick will appear in
the event log with all decoded parameters. This is the easiest way to verify
that the TellStick is receiving signals.

### Debug connection service

Call the **`tellstick_local.debug_connection`** service (from **Developer Tools →
Services**) to log the current connection state and recent event counts to the
Home Assistant log.

---

## Troubleshooting

### "A notification appeared saying restart is required"

Go to **Settings → Developer tools → Restart** and restart Home Assistant to load the
newly installed integration version. The notification will dismiss itself after restart.

### "No setup prompt appeared after installing the app"

Go to **Settings → Devices & Services → Add Integration**, search **TellStick Local**
and run the manual setup flow.

### "Integration cannot connect"

1. Confirm the app is **running** and the log shows `TellStick Local is ready!`
2. Ports 50800 and 50801 must be reachable from HA Core (they are on the Supervisor
   internal network by default — no firewall config needed)

### "No devices appear after pressing remote"

1. Check that **Automatically add new devices** is enabled in the integration options
   (Configure → Settings → enable toggle)
2. Go to **Developer Tools → Events**, listen for `tellstick_local_event` — if events
   appear when you press buttons, the TellStick is receiving signals correctly
3. Open the app log — raw RF events should appear when a button is pressed
4. Confirm the TellStick Duo USB stick is connected:
   **Settings → Apps → TellStick Local → Hardware**

> **TellStick Net / ZNet in a separate VLAN or subnet:** The ZNet pushes RF events
> to the HA host on **UDP port 42314**. If that port is blocked by a firewall, no
> devices will appear. Also note that UDP broadcasts do not cross VLANs — if you had
> to type the ZNet IP manually during setup (instead of it being auto-discovered), your
> network is isolated enough that return traffic is likely blocked too. Allow UDP 42314
> from the ZNet to the HA host to fix this.
>
> **Thermometers / wireless sensors:** These broadcast automatically on a timer — you
> do not need to press a button. Just wait a few minutes after setup and they should
> appear on their own.

### "Receiver did not learn the code during teach"

1. Make sure the receiver was in learn mode _before_ clicking Submit
2. Try again — the pairing signal can be re-sent as many times as needed

### "On/off commands don't work (TellStick doesn't blink)"

1. Check the HA log for warnings like "No telldusd device ID for …"
2. Try deleting the device and re-adding it via the "Add device" button
3. Verify house/unit codes via Configure → Edit device

### "Add device shows 'This TellStick is a mirror' message"

This is correct — mirror entries inherit their devices from the primary and
cannot hold devices of their own. To add or teach a device, click **+ Add 433 MHz device**
from the **primary** TellStick hub entry instead.

### "Multiple devices appear from one remote button press"

This is normal — `telldusd` runs all protocol decoders on every RF signal. A single
button press can trigger 2-3 different protocol interpretations (e.g. arctech +
everflourish + waveman). Add only the correct one for your device brand. For the
false-positive ones, check **"Ignore this device"** on the discovery form to hide
them permanently.

> **Sartano phantom devices:** The most common false positive is sartano/codeswitch
> appearing alongside arctech/selflearning. To avoid this, sartano auto-detection
> is **off by default**. If you have real sartano hardware, enable the
> **"Detect sartano/codeswitch devices"** toggle in **Configure → Settings**.

---

## Known limitations

### Arctech dimmers on TellStick Net v2 / ZNet — full brightness only

The **Net v2 / ZNet** firmware cannot perform variable-brightness dimming for arctech
`selflearning-dimmer` devices. Its `handleSend()` never passes the brightness level to the
RF encoder, so any non-zero dim command becomes a full-brightness on command. Dimmer
entities still appear in HA, but the brightness slider has no effect; turning off works.
An original **TellStick Net (v1)** is _not_ affected — it replays raw dim frames
(experimental, see below).

**Workaround:** Use a **TellStick Duo** (USB) as your primary device, or an original
TellStick Net (v1). The Duo's `telldusd` daemon supports the full arctech dim command
including variable brightness. If you have both a Duo and a Net v2 / ZNet, add the
Net v2 / ZNet as a **mirror/range extender** so it only relays on/off commands and the
Duo handles all dimming.

### TellStick Net v2 / ZNet — most protocols cannot be sent

On Net v2 / ZNet the RF frame is produced by the device's own firmware, not by this
integration. Its send handler only forwards `house` and `unit` to the protocol encoder
(and offsets `unit` by one), so a protocol that needs other parameters, extra repeats or
pauses encodes wrongly or not at all. In practice:

- **Works:** `arctech` (on/off/learn/bell) and `comen` (on/off/learn).
- **Still under test:** `everflourish`.
- **Cannot be sent:** `hasta`, `brateck`, `ikea`, `x10`, `risingsun`, `silvanchip`,
  `sartano`, `upm`, `waveman`, `fuhaote`, `yidong`.

Raw pulse frames are not an alternative — the v2 / ZNet firmware ignores them. If you need
the full protocol list on a LAN device, use an original **TellStick Net (v1)** (experimental)
or a **TellStick Duo** (stable).

### TellStick Net v1 — raw pulse transmission is experimental

From v3.4.0.0 an original TellStick Net (v1) is sent every command as raw RF pulse frames,
the same pulses a Duo sends, so the full Duo protocol list is available on it.

- **Confirmed on real hardware:** arctech on/off, learn and dim.
- **Ported but not yet verified on a v1:** hasta (both variants), brateck, comen,
  everflourish, ikea, risingsun, sartano, silvanchip, upm, waveman, x10, yidong.
- **Payload limit:** the device accepts at most 199 bytes per send, so a command carries
  fewer repeats than the Duo's ten — the Luxorparts code fits three frames.

### Luxorparts / Cleverio 50969, 50970, 50972 — Beta (Duo verified, Net v1 untested)

These Luxorparts / Cleverio 1000W remote-controlled sockets work on
**TellStick Duo** either by learning your own remote (recommended) or via raw RF
pulse encoding with pre-captured Telldus Live codes (LPD 1–24) plus the generated
channels of those receivers, verified at a receiver.

**TellStick Net (v1):** sends the same bytes from v3.4.0.0, but that path has not been
tested on hardware. **ZNet / Net v2:** not supported — their firmware discards raw pulse
packets.

**How to learn a Luxorparts remote (Duo, recommended):**

1. Go to **Configure → Add device → Add by brand** (or **Add by protocol**)
2. Select **"Luxorparts / Cleverio — learn from a remote"**
3. Name the device, press the remote's **ON** button and submit
4. Press the remote's **OFF** button and submit again — or tick **"This remote
   has no OFF button"**
5. Both codes are stored and replayed verbatim; the switch now works both ways

To add the missing OFF button to a switch you already have, pick it under **Add to**
in step 3 instead of creating a new device.

**How to add a pair-number device (Duo, fallback):**

1. Go to **Configure → Add device → Add by brand**
2. Select **"Luxorparts — Recorded + confirmed pairs, one slider (beta, Duo + Net v1)"**
3. Pick a **pair number** on the slider. Pairs 1–19 are the 19 recorded receivers in
   LPD order (1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 16, 20, 21, 22, 23, 24);
   pairs 20–24 are the five generated pairs that have been confirmed at a receiver —
   LPD 7 channel 7, LPD 7 channel 8, LPD 5 channel 4, LPD 13 channel 12, LPD 6
   channel 16
4. Put the receiver in learn mode (hold button until LED flashes)
5. Press **Learn** in HA — the Duo sends the ON code to teach the receiver
6. The receiver should now respond to on/off commands

The other **280 generated pairs** — every remaining channel of those receivers, none
of them ever at a receiver — are the separate
**"Luxorparts — Generated pairs, untested, one slider (experimental, Duo + Net v1)"**
type. Same one-slider flow: pair 1 is LPD 1 channel 2, and the numbers run LPD by LPD
in channel order, skipping the 24 beta pairs. The full table is in
[docs/LUXORPARTS_PAIRS.md](docs/LUXORPARTS_PAIRS.md).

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
  only the 29 pairs in the recordings and the 5 confirmed ones have been at a
  receiver
- The learn button sends the ON command (not a high-repeat learn signal) because
  the real learn signal does not flash the Duo hardware
- **TellStick Net v1:** sends the same raw pulse bytes, but the v1 `S` payload
  limit (199 bytes) fits 3 frames where the Duo replays 10 — built, **untested on
  hardware**
- **ZNet / Net v2:** not implemented (their firmware discards raw pulse packets)

If you have an RTL-SDR and can capture additional working codes, please
[open an issue][issue].

---

## Future-proofing your TellStick ZNet (optional)

> **Context:** Telldus Live has shown signs of reduced maintenance. This
> integration does **not** use Telldus Live — it talks to the ZNet locally
> via UDP — so you are already independent of the cloud for normal use.
> The tip below is extra insurance in case Telldus discontinues the ZNet
> firmware update service or changes the device's local UDP protocol.

If you own a **TellStick ZNet**, you can install the open-source
**tellstick-plugin-mqtt-hass** plugin directly onto the device. With this
plugin installed, the ZNet can publish RF events to your local MQTT broker
and receive on/off commands over MQTT — fully independently of Telldus Live
and of this project.

**Why this is worth doing:**

- If Telldus Live is shut down, your ZNet continues to work via MQTT.
- The plugin survives on the device through firmware updates.
- Installation is free and requires no hardware modification.

**How to get the plugin installed:**

1. Download the latest release from the plugin repository:
   <https://github.com/quazzie/tellstick-plugin-mqtt-hass/releases>
2. The plugin requires your device to have **local plugin support** enabled.
   Open a support ticket at <http://support.telldus.com> and ask for an
   updated firmware with support for local plugins. In your request, also
   ask for the supported developer **quazzie@gmail.com** with the public key
   from the plugin repository. Based on community experience (April 2026),
   responses typically arrive in up to a month.
3. Once the support request is accepted, log in to your ZNet at
   <http://tellstick.local> using your Telldus Live credentials. Go to
   **Plugins (beta)** → **Manual upload** (↑) and upload the downloaded
   package. Reboot after install.

> **Note:** This plugin is independent of this integration. You do not
> need it for this project to work. It is purely an insurance measure —
> a ZNet with the plugin installed is safe from future Telldus Live
> disruptions regardless of what happens to the cloud service or to this
> project.

---

## Support

- [Open an issue on GitHub][issue]
- [☕ Buy me a coffee](https://buymeacoffee.com/r00s)

---

## License

GNU General Public License v3.0 or later

Copyright (c) 2019–2024 Erik Hilton
Copyright (c) 2025–2027 R00S — <https://github.com/R00S>

See [LICENSE.md](LICENSE.md) and [NOTICE](NOTICE) for full details.

## Acknowledgments

- **Erik Hilton (erik73)** – Original add-on and telldus-core fork
  — <https://github.com/erik73/addon-tellsticklive> / <https://github.com/erik73/telldus>
- **Erik Johansson (erijo)** – `tellcore-py` Python bindings
  — <https://github.com/erijo/tellcore-py>
- **Telldus Technologies AB** – Original TellStick hardware and telldus-core daemon
- **Home Assistant Team** – Platform and original TellStick add-on (Apache 2.0)

[aarch64-shield]: https://img.shields.io/badge/aarch64-yes-green.svg
[amd64-shield]: https://img.shields.io/badge/amd64-yes-green.svg
[commits-shield]: https://img.shields.io/github/commit-activity/y/R00S/addon-tellstick-local.svg
[commits]: https://github.com/R00S/addon-tellstick-local/commits/main
[github-actions-shield]: https://github.com/R00S/addon-tellstick-local/workflows/CI/badge.svg
[github-actions]: https://github.com/R00S/addon-tellstick-local/actions
[issue]: https://github.com/R00S/addon-tellstick-local/issues
[maintenance-shield]: https://img.shields.io/maintenance/yes/2026.svg
[presentation-en]: https://htmlpreview.github.io/?https://github.com/R00S/addon-tellstick-local/blob/main/presentation.html
[presentation-sv]: https://htmlpreview.github.io/?https://github.com/R00S/addon-tellstick-local/blob/main/presentation-sv.html
[project-stage-shield]: https://img.shields.io/badge/project%20stage-stable-brightgreen.svg
