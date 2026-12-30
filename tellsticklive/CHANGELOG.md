# TellStick Local — What's new

Home Assistant shows this file under **Settings → Apps → TellStick Local →
Changelog**, and on the update card. It is read straight from here, so keep it
user-facing: what changed, and what to do after updating. Technical detail
belongs in `docs/`.

Newest first. The newest `## ` heading matches the version in
`custom_components/tellstick_local/manifest.json` (CI checks it).

## 4.0.8

Finished the framework migration: repo instructions and rituals now match
framework v0.1.12. No device behaviour changes.

### Changed behaviour

- **Three-part versions.** Version checks and examples use `A.B.C` again.
- **Timeline files.** The 4.0.7 timeline is archived and this stint starts a
  fresh `docs/main-4.0.8.x.md`.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.7

Aligned the branch timeline rule with the global framework and rewrote the
self-research ritual for this repo. No device behaviour changes.

### Changed behaviour

- **Timeline files.** Each version bump now starts a fresh branch timeline
  file, and the old file moves to `docs/old-branch-timelines/`.
- **Self-research ritual.** The ritual now uses this repo's issue tracker,
  `docs/`, `CHORES.md` and `.github/copilot-instructions.md`.
- **Framework pointers.** The repo now points to framework v0.1.12 and
  its Philosophy file.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.6

Removed copied global framework and role rules from the local docs.
No device behaviour changes.

### Changed behaviour

- **Local docs.** The local docs now cite the global framework and role
  files instead of copying their rules.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.5

Recorded the bug-fix rules for accepted reports and for a found cause.
No device behaviour changes.

### Changed behaviour

- **Bug report acceptance.** The local bug-fix ritual now records which
  reports are accepted, when a report goes back to the reporter, and the
  order issues are worked in.
- **Cause-found test.** The local bug-fix ritual now records what the branch
  timeline must name before the cause counts as found.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.4

Updated the repo rituals and framework pointers to framework
v0.1.11. No device behaviour changes.

### Changed behaviour

- **Ritual resources.** The local rituals now name the resources each
  flow uses and point to the shared resource list.
- **Framework pointers.** The repo now points to framework v0.1.11 and
  its Philosophy file.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.3

Finished the move to the global framework. No device behaviour changes.

### Changed behaviour

- **Local rituals.** The repo now has its own rituals in `framework/rituals/`.
- **Agent notes.** Stale four-part version rules and the old `config.yaml` rule are removed.
- **Release version.** `tellsticklive/config.yaml` points at the newest build whose images exist for every arch.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.2

Moved project records to the global framework. The version is now three
parts.

### Changed behaviour

- **New version format.** Versions use three parts from now on. Round by
  round history lives in the branch timeline file.
- **Project records.** The repo refers to the global framework and keeps
  its own parts in `REPO_FRAMEWORK.md`.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.1.8

House codes are checked against the selected protocol, with plain messages
and guidance for Telldus Live codes.

### Fixed

- **Clear message for an out-of-range house code.** The form no longer
  shows the raw "Value ... is too large" text. It names the protocol and its
  range, and tells you what to try next.
- **Comen hint.** A code above 16777215 shows a hint that codes above that
  usually belong to arctech self-learning, and how to add the device.
- **Arctech hint.** A code above 67108863 shows a hint to check the code
  from Telldus Live.

### Changed behaviour

- **House code is a number box.** It accepts 1 to 999999999 and shows the
  valid range for the selected protocol. Unit and other numeric fields stay
  as sliders.
- **User guide.** Section 16 lists the house range for every protocol and
  section 17 explains what to do with a Telldus Live code that is too large.

### After updating

Restart Home Assistant. Existing devices and codes are unchanged.

## 4.0.1.7

Housekeeping on top of 4.0.1.6. Nothing works differently.

### Changed behaviour

- None. This build adds no new behaviour. It exists so the release workflow
  can tag the next version after 4.0.1.6, which was already released.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.1.6

Housekeeping on top of 4.0.1.5. Nothing works differently.

### Changed behaviour

- None. This build adds no new behaviour. It carries the 4.0.1.5 radio
  receiver fix, a checked version number, an updated project history and
  checked help links.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.1.5

Keeps radio frequency receivers working with the newest Home Assistant.

### Fixed

- **No deprecation warning from the radio receiver.** Home Assistant 2026.12
  changes a radio frequency receiver's state only when a listener says the
  signal is meant for it. This integration now answers that question: a code
  it can decode counts as recognized even when no device uses it yet, and
  noise is ignored. Older Home Assistant versions do not ask, and nothing
  changes there.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.1.4

Setup is much faster on installs with many devices.

### Fixed

- **No more "Failed to set up" with many devices.** Registering the stored
  devices with the TellStick daemon read the daemon's whole device list, and
  every device's parameters, again for each device. Around 40 devices meant
  thousands of short connections, and on slower hardware Home Assistant
  could cancel the setup ("Bootstrap stage 2 timeout"). The list is now read
  once per startup and kept up to date as devices are added or removed, so
  setup time grows with the number of devices instead of its square.

### After updating

Restart Home Assistant. Devices, codes and automations are unchanged.

## 4.0.1.3

Stops a warning when a receive-only hub is used as a mirror.

### Fixed

- **No more "Mirror raw command failed" warning.** A hub added only as an RF
  receiver — an SDR, for example — can mirror another hub to extend range,
  but it has no transmitter. Recorded and replayed RF codes sent to it are
  now skipped quietly instead of raising an error in the log and the Health
  dialog. The primary hub and other mirrors still transmit normally.

### After updating

Restart Home Assistant. Nothing else needs reconfiguring.

## 4.0.1.2

Clears the last warnings from the 2026.12 Health dialog.

### Fixed

- **No more startup warning about the RF receiver.** A receiver that another
  integration creates during its own startup was reported as a warning while
  the hub waited for it. The first attempts are now debug-only, and a receiver
  that is still missing after a minute gets one warning instead of one every
  ten seconds.
- **The prototype services no longer log at warning level.** Registering the
  three `poc_*` services is normal; it now logs at info, so the Health dialog
  does not count it as a problem.

### After updating

Restart Home Assistant. Nothing else needs reconfiguring.

## 4.0.1.1

Stops a Home Assistant 2026.12 deprecation warning when a device is deleted.

### Fixed

- **No more `deleted_devices` warning.** Deleting a device cleared Home
  Assistant's internal device tombstone, which 2026.12 reports as deprecated.
  The old area, labels and name are now cleared before the device is removed,
  so a re-added device still starts fresh without touching the internal
  registry.

### After updating

Restart Home Assistant. Nothing else needs reconfiguring.

## 4.0.1.0

Works with Home Assistant 2026.12 and recovers by itself when the TellStick is
not reachable yet.

### New

- **Listed by type in Home Assistant's new Add device dialog.** TellStick Local
  now appears under **Hubs & protocols**, so it can be found by what it is,
  not only by name.
- **The Health dialog has a report link.** The integration declares its issue
  tracker, so the Health dialog can send you to the right place.

### Fixed

- **A TellStick that is not up yet no longer leaves the integration failed.**
  If the app is still starting, Home Assistant now retries the connection with
  backoff instead of showing a permanent setup error.
- **Reconfiguring the host is warning-free.** Changing the hostname or ports no
  longer uses a deprecated Home Assistant reload path.

### Changed behaviour

- **Home Assistant's global Add device button adds a new entry.** The button on
  the **Devices** page opens Home Assistant's *Add device or integration*
  dialog and creates a new TellStick Local entry. Use the integration card's
  **Add device** button to add a 433 MHz device to an entry you already have.

### After updating

Restart Home Assistant. No reconfiguration is needed.

## 4.0.0.2

Fixes RF protocol devices never appearing.

### Fixed

- **RF protocol devices now appear.** Adding an EV1527 / PT2262 / Hörmann /
  Marantec / Pilota Casa device created nothing: Home Assistant rejected the
  integration's own `rf_protocol` platform with "Integration not found", so no
  switch was ever created. Those switches are now created by the switch
  platform.

### After updating

Restart Home Assistant (the app offers it), then add the device again if it is
still missing. Nothing else needs reconfiguring.

## 4.0.0.1

Adds the protocols Home Assistant has no RF integration for, imports codes from
files, and fixes two off-by-one repeat counts.

### New

- **RF protocol devices** (RF entry only): EV1527 / RT1527, PT2262 / HX2262,
  Hörmann HSM, Marantec and Pilota Casa, encoded by `rf-protocols`. Add device →
  Add by protocol → **RF protocol device**. Each device is one switch; the
  impulse remotes send the same frame for ON and OFF.
- **Generic RF — import a .sub / RAW code.** Paste a Flipper `.sub` RAW file or
  a timing list instead of recording: ON/OFF for a switch or light, UP/DOWN/STOP
  for a cover.
- **Recording works with an RF receiver.** Generic RF capture now also takes the
  last signal heard by this entry's receiver (an SDR or ESPHome CC1101), not
  only rtl_433's log or MQTT.
- **Unknown signals get a family hint.** Diagnostics' `last_signal` now says
  whether an unrecognised train looks like EV1527/PT2262 or Pilota Casa.

### Fixed

- **Repeat count was one frame off in both directions.** `rf-protocols` counts
  *additional* sends, this integration counts total frames. Incoming commands
  sent one frame too many on an RF transmitter; commands sent out to another
  integration's consumer produced one frame too few.
- **The RF transmitter advertised the whole 433 band.** It now reports the
  crystal's real range (433.79–434.05 MHz), so an integration asking for
  433.42 MHz (Somfy RTS) is no longer offered a transmitter that would send
  off-frequency.
- **Generic RF replay on an RF transmitter** now sends the recorded timings
  unchanged, instead of rounding them to 10 µs and clamping long gaps.

### Changed behaviour

Somfy RTS, KAKU, Novy and Honeywell String Lights are not added here: their
own Home Assistant integrations can already send through this hub's RF
transmitter.

## 4.0.0.0

The first stable release since 3.4.2.3. It bundles everything built and
tested in 3.4.2.x, 3.5.0.x and 3.6.0.x: Luxorparts support, Home
Assistant's **Radio frequency** platform, and a long list of fixes.

### New

- **Learn a Luxorparts / Cleverio remote.** Add device → Add by brand (or
  Add by protocol) → **Luxorparts / Cleverio — learn from a remote**. Press
  the remote's ON button, then its OFF button. The switch replays exactly
  what the remote sent, so no pair number, house or unit has to be guessed.
  A remote with only one button can be added with ON only.
- **Luxorparts / Cleverio 50969, 50970, 50972 by pair number.** The sockets
  can also be added from the recorded list, or from the generated list that
  has not been tried at a receiver.
- **Radio frequency support (Home Assistant 2026.5+).** A TellStick Duo or
  an original TellStick Net (v1) now appears as an RF **transmitter**, so
  integrations such as Novy Cooker Hood or Honeywell String Lights can send
  through it.
- **TellStick RF entry.** Add the integration with no TellStick of its own
  and send this project's devices through an ESPHome CC1101, a Broadlink
  RM4 Pro or any other 433.92 MHz sender Home Assistant lists.
- **Hear through receivers in Home Assistant (2026.11+, experimental).**
  The same entry can listen through RF receivers other integrations expose.
  Codes heard update its devices, or are offered as new ones.
- **TellStick as an RF receiver (experimental).** Every TellStick entry can
  publish what it hears to other integrations.
- **TellStick Net (v1)** sends every Duo protocol as raw pulse frames
  (experimental; arctech verified on hardware).
- **RTL-433 sensors** can be imported from the rtl_433 add-on over MQTT.
- **Generic RF record/replay** for remotes no protocol can decode.

### Changed behaviour

- A Luxorparts code heard on air that no device owns is offered as a new
  device, with **Add to** so a missing OFF button can be added to an
  existing switch instead of creating a second one.
- A device added while the entry is set not to enable new entities now
  appears enabled instead of being hidden.
- Many fixes for sensors, dimming, mirrors, duplicate devices and Net/ZNet
  command handling across the 3.4.2.x and 3.6.0.x lines.

### After updating

Restart Home Assistant. For a Luxorparts remote, use the new learn path:
press the ON button, then the OFF button, and the switch will send both.

## 3.6.0.20

### Fixed

- **New switches appear even when the entry is set to not enable new
  entities.** Home Assistant registers such entities as disabled by the
  integration, so a learned or newly discovered device was created but never
  showed up. The switch entity is now claimed as enabled before it is added.

### After updating

Restart Home Assistant. Devices added while the entity was hidden will appear.

## 3.6.0.19

### Fixed

- **A newly learned switch is not disabled any more.** Learning the second
  button reloaded the entry, which made Home Assistant disable the entities it
  had just created. The switch now takes the second code directly.

### After updating

Restart Home Assistant. If a learned Luxorparts switch shows as disabled, enable
it in its device page (or remove it and learn the remote again).

## 3.6.0.18

### Fixed

- **A deleted learned device no longer blocks its code.** The learned code
  pairs outlive the device they belonged to, so learning the same remote again
  was refused as "already added". Only pairs whose device still exists count
  now.
- Diagnostics lists the learned pairs and whether each device is still there.

### After updating

Restart Home Assistant.

## 3.6.0.17

### Fixed

- **A learned Luxorparts device gets the right identity.** The UID was derived
  before the heard code was stored, so a new device came out as
  `luxorparts_learned_0` and only its OFF code was usable.

### After updating

Restart Home Assistant, then delete any device named `luxorparts_learned_0`
and learn the remote again.

## 3.6.0.16

### Fixed

- **Learning on a hub whose receiver is a mirror finds the code.** The
  receiver belongs to the mirror entry while the devices belong to the hub, so
  the learn step looked at the wrong one and never heard anything.

### After updating

Restart Home Assistant. Learn a Luxorparts remote from the hub entry (Add
device → by brand/by protocol → Luxorparts); both buttons are asked for.

## 3.6.0.15

### New

- **Learning a Luxorparts remote asks for both buttons.** After the ON code
  is heard, a second step waits for the OFF button and stores it on the same
  device, so the switch can send in both directions from the start.
- **Luxorparts is now a device type inside "Add by brand" and "Add by
  protocol"** instead of an entry of its own in the Add device menu.

### Fixed

- A learned Luxorparts switch that only had one button could not turn the
  other way; learning the missing button now rebuilds it with both codes.

### After updating

Restart Home Assistant. An existing learned device missing a button can be
completed with Add device → by brand/by protocol → Luxorparts → choose it
under "Add to".

## 3.6.0.14

### Added

- **Pressing a Luxorparts remote raises a discovery card.** The frame is
  decoded and offered for adding, with a "which button did you press" choice,
  instead of being kept for the learn form only. Discovery is used even with
  automatic add on, because a raw code does not say whether it turns the device
  on or off — the stored code is replayed exactly as heard.

## 3.6.0.13

### Fixed

- **Both buttons of a learned Luxorparts remote work.** Learning the second
  button into a device updated the stored pair but left the switch with only
  the first code, so one direction did nothing. The entry now reloads when the
  second button is learned.
- **A learned device on a receive-only hub no longer fails to send.** Pressing
  it reports a warning instead of a service error; it still follows the remote
  it hears.

### After updating

Restart Home Assistant. If a learned Luxorparts device was created with only
one button before this version, learn the other button again — it now applies.

## 3.6.0.12

### New

- **Luxorparts codes can be learned from a remote.** A Luxorparts remote
  sends a 25-bit code this app could not hear at all before. Put the remote
  next to a radio frequency receiver, open **Add device → Add Luxorparts
  device (learn from a remote)**, press the button and submit: the code the
  receiver heard is stored and replayed verbatim, so the switch sends exactly
  what the remote sent. Learn ON first, then OFF and add it to the same device
  for a complete on/off switch.
- **Receivers decode Luxorparts frames.** A Luxorparts burst used to be heard
  and dropped — it is not a telldus protocol, so no decoder covered it. A
  learned code, and the generated pair of a Luxorparts device added the normal
  way, is now recognised, so the switch follows the remote.

### After updating

Restart Home Assistant, then add the device with **Add device → Add Luxorparts
device (learn from a remote)**. Receiving needs a radio frequency receiver on
the same hub; a TellStick's own radio does not decode Luxorparts.

## 3.6.0.11

### New

- **Clear all ignored devices, in one click.** Removing a device ticks "also
  ignore" by default, so emptying a hub also blacklists every code it had on
  it and nothing ever shows up there again. Options → **Clear all ignored
  devices** now drops that whole list in one click, so the next signal is
  detected again — no restart needed.

### After updating

Restart Home Assistant. If a hub has stopped detecting anything, open it in
**Settings → Devices & services → TellStick Local → Configure** and choose
**Clear all ignored devices**.

## 3.6.0.10

### Fixed

- **Receivers now decode the frames a real radio hears.** Tested on air (a Duo
  transmits every protocol, an RTL-SDR hub receives): repeats are decoded one at
  a time instead of as one long train, the 10 us pulses no receiver resolves are
  folded into their neighbours (x10, hasta, KP100, Ecosavers), and a decoded
  frame has to end its transmission, so a doorbell press is no longer reported
  as an arctech code switch and a risingsun frame is no longer reported as UPM.

## 3.6.0.9

### New

- **Diagnostics show the last signal a receiver heard.** Settings → Devices &
  services → TellStick Local → Download diagnostics now includes
  `rf_receivers.last_signal`: the raw durations a receiver reported, whether or
  not they decoded. That is the one thing this app cannot see for itself, so
  it is also what a report about "it hears my remote but names nothing" needs.

## 3.6.0.8

### New

- **A receiver hub now understands every protocol this app can send.** A
  button or a sensor heard on a radio frequency receiver is decoded for
  arctech (self-learning, code switch, doorbell), comen, waveman, sartano,
  yidong, everflourish, upm, fuhaote, x10, brateck, hasta (both variants),
  ikea, silvanchip (KP100 and Ecosavers) and risingsun. A remote you never
  added still shows up, and automatic add can create the device.
- **Temperature and humidity sensors appear through a receiver too.** A
  fineoffset (Telldus/Nexa) sensor heard on a receiver hub creates the same
  sensor entities a TellStick creates, including automatic add.

### Changed behaviour

- A code that two protocols describe identically (arctech code switch and
  waveman send the same ON frame) is reported once, under the first name,
  so one remote cannot auto-add two devices.

### Not yet

- **mandolyn and oregon sensors are not decoded on the receive path.** Their
  frame layouts live in the TellStick firmware, not in telldus-core, so
  there is nothing to port from the source this app is built on. They keep
  working through a TellStick, whose radio decodes them.

### After updating

- Restart Home Assistant. Codes heard on a receiver hub still appear as
  `Heard on RF receiver ...` at info level, and a sensor that is heard is
  added when automatic add is on.

## 3.6.0.7

### Fixed

- **Codes heard on a radio frequency receiver were decoded and then dropped.**
  The decoded code was handed to Home Assistant with `hass.add_job()`, which
  runs a plain function in an executor thread, so every code died with
  "custom integration 'tellstick_local' calls async_dispatcher_send from a
  thread other than the event loop" before reaching the event bus or
  automatic add. Received codes are now scheduled on the event loop, so a
  receiver hub decodes and reacts like a TellStick does.

**Note:** 3.6.0.6 was a temporary diagnostic build (extra logging only, no
behaviour change) and can be skipped.

## 3.6.0.6

### Fixed

- **Temporary diagnostics for the receiver path.** Logs each subscription and
  the first signals a hub hears, so a hub that hears nothing can be traced.


### Fixed

- **A hub that could not subscribe at startup never tried again.** When a
  receiver's integration loads after the hub (the usual order after a
  restart), the first subscription failed and the hub stayed deaf for the rest
  of the session. It now keeps retrying every 10 seconds until the receiver is
  there, and re-subscribes whenever a receiver reports a signal, so a receiver
  integration that reloads does not leave the hub on a dead handle.

### Added

- **Receiver state in diagnostics.** Download diagnostics for a hub to see its
  receivers, which ones are subscribed, how many signals were heard, how many
  codes decoded and the last decoded code. That separates "not hearing" from
  "hearing but cannot decode".

### After updating

- Restart Home Assistant once so the new code is loaded, then check
  **Settings → Devices & services → TellStick Local → [the SDR hub] →
  Download diagnostics** if a hub still hears nothing.

## 3.6.0.4

### Fixed

- **A hub that could not subscribe to its receiver said nothing.** The failure
  was logged at debug level, which no one sees, so a hub looked configured
  while hearing nothing. It is now a visible warning, and a successful start
  says which receivers the hub is listening on.

### After updating

- If a hub hears nothing, look for "Could not subscribe to RF receiver" in
  **Settings → System → Logs**. Receiving stays experimental.

## 3.6.0.3

### New

- **Add a receiver-only hub.** **Add hub → Radio frequency device** no longer
  insists on a transmitter. Pick the receivers a device has, the transmitter,
  or both: an SDR that only hears can now be added as a hub of its own, and it
  decodes what it hears into devices just like a TellStick does.
- **Mirrors need not match their parent.** A mirror may hear through receivers
  the hub it mirrors has none of, so it can complement what the parent lacks
  as well as extend its range.

### Fixed

- **Nothing is sent from a hub without a transmitter.** It now says so in the
  log instead of failing quietly.

### After updating

- Add the SDR as a hub: **Settings → Devices & services → Add integration →
  TellStick Local → Radio frequency device**, pick the receiver under
  **Receivers**, then add devices as usual.
- Existing hubs and their devices are untouched. Receiving stays experimental.

## 3.6.0.2

### Fixed

- **No receivers to pick.** The list in **Configure → RF receivers** was
  always empty, even with a receiver installed, because it looked for a device
  class Home Assistant does not store on radio frequency entities. It now asks
  the Radio frequency building block, so any receiver covering 433.92 MHz OOK
  is offered — an SDR through SDR RF, for example.

### After updating

- Open **Settings → Devices & services → TellStick Local → Configure →
  RF receivers** again: receivers are now listed.
- Receiving stays experimental.

## 3.6.0.1

### New

- **Use other RF receivers (experimental).** A radio frequency entry can now
  listen through receivers Home Assistant already has, not only send through a
  transmitter. Pick one or more receivers for the entry, and codes heard on
  them update the devices that entry knows — the same events a TellStick
  produces, so automations and device triggers work unchanged.

### Changed behaviour

- A received code is matched against your own devices first, with the same
  encoders that send them, so every protocol this project can transmit is
  recognised. A code that matches nothing is offered as a new device when it
  is arctech self-learning or arctech code switch; other codes are ignored.
- Receiving is experimental: without its own radio, the entry can only listen
  to what another integration's receiver actually delivers.

### After updating

- Nothing to reconfigure. To use a receiver, open the radio frequency entry's
  **Configure** menu and pick **RF receivers**. This project's own receiver
  entity is never used as an input, so a send cannot echo back as an event.

## 3.5.0.0

### New

- **TellStick as an RF receiver (experimental).** Every TellStick entry now
  also exposes a receiver in Home Assistant's Radio frequency subsystem, so
  other integrations can subscribe to the signals it hears. TellStick
  hardware and its daemon hand over an already decoded event, so the timings
  published to the subscriber are rebuilt from the code with this project's
  own encoder — they describe the signal, they are not a capture of it. A
  protocol the project cannot encode is not published at all.

### Fixed

- Unchanged from 3.4.2.10, and worth repeating: a radio frequency entry sends
  the full 10-repeat burst again, so a receiver in learn mode accepts it.

### After updating

- Nothing to reconfigure. A new **RF receiver (experimental)** entity appears
  on each TellStick device. Nothing in this project uses it yet, and no
  consumer integration has been tried with it.

## 3.4.2.11

### Changed behaviour

- The temporary `LXDIAG` diagnostic log lines are gone again. The fix from
  3.4.2.10 is unchanged: a radio frequency entry sends the full 10-repeat
  burst.

### After updating

- Nothing to reconfigure.

## 3.4.2.10

### Fixed

- A radio frequency entry now sends the full 10-repeat ON burst. Any entry
  created before the backend was stored was treated as a TellStick Net v1,
  and Net v1's 199-byte payload budget silently shortened every frame it sent
  to 3 repeats. A receiver that already knows the code still switches on
  three packets, which is why on/off looked fine — but a receiver in learn
  mode needs the whole burst and refused to learn from it.
- That budget no longer shortens repeats at all: the repeat count is a
  firmware byte, not payload, so only a packet that is itself too long is
  refused.

### After updating

- Nothing to reconfigure. If a receiver did not learn from an RF entry, put
  it in learn mode and switch the device on again.
- Diagnostic log lines (`LXDIAG`) are present in this build only; 3.4.2.11
  removes them.

## 3.4.2.9

### Changed behaviour

- Temporary diagnostic logging (level WARNING, prefix `LXDIAG`) for every
  Luxorparts transmission: the frame the switch builds, the frame a radio
  frequency entry hands to its transmitter, and the frame that transmitter
  finally sends. Used to compare the ON burst of a Duo entry with the ON
  burst of an RF entry byte for byte. No behaviour changes.

### After updating

- Nothing to reconfigure. The extra log lines are removed again once the
  comparison is done.

## 3.4.2.8

### Fixed

- Adding a Luxorparts device to an entry that sends through a radio
  frequency transmitter (or through a Net/ZNet) now sends the pairing
  signal. That protocol has no learn frame of its own — its receivers
  learn from the ON code — and the add step asked for a learn frame
  instead, so a receiver in learn mode heard nothing. The Duo entry was
  unaffected because it already took the Luxorparts path.

### After updating

- Nothing to reconfigure. Devices already added keep their codes.
- Requires Home Assistant 2026.5 or later.

## 3.4.2.7

### Fixed

- Devices added to a radio frequency transmitter now send correctly. The
  stored model keeps its brand suffix (for example `codeswitch:proove`) and
  the encoder only understood the bare model, so every command was refused.
- Same release as 3.4.2.6 otherwise: letter house codes are a letter list
  again, and devices can be added to a radio frequency entry.

### After updating

- Nothing to reconfigure. Requires Home Assistant 2026.5 or later.

## 3.4.2.6

### Fixed

- Letter house codes (arctech code switch, A–P) are a letter list again. A
  number slider had replaced it, so the form showed 1–16 where the device
  expects A–P. Every add path uses that step, so all of them are fixed.
- Adding a device to an entry that sends through a radio frequency
  transmitter no longer fails. It went down the TellStick Duo path and
  tried to register the device with a daemon that is not there.

### After updating

- Nothing to reconfigure. Devices already added keep their codes.
- Requires Home Assistant 2026.5 or later.

## 3.4.2.5

### New

- TellStick Local can now send through any radio frequency transmitter
  Home Assistant knows about, so you no longer need a TellStick of your
  own. Add the integration and pick **Radio frequency transmitter**, then
  choose the sender: an ESPHome device with a CC1101 module, a Broadlink
  RM4 Pro, or whatever else Home Assistant lists. Devices are added
  exactly as before; this integration still supplies the protocol.
- A TellStick entry can use such a transmitter as its mirror, so one
  extra sender covers a part of the house your TellStick does not reach.
  The transmitter must not be the one the mirrored entry provides itself:
  that would repeat the same command on the same hardware in a loop, so
  the setup asks you to choose another entry or set it up standalone.

### After updating

- Requires Home Assistant 2026.5 or later, and a radio frequency
  transmitter that is already visible under Settings, Connectivity.
- Nothing to reconfigure. Existing devices, codes and automations are
  untouched, and no new entry is created until you add one.

## 3.4.2.3

### Changed behaviour

- None — nothing works differently in Home Assistant. This release carries
  the documentation for the RF transmitter feature and the corrected note
  about very long pulses, and it exists so the app delivers that
  documentation instead of leaving the old text on your system.

### After updating

- Nothing to reconfigure. Requires Home Assistant 2026.5 or later.

## 3.4.2.2

### New

- A diagnostic action, `tellstick_local.poc_rf_command`, that sends raw
  433 MHz timings through the TellStick the same way another integration
  does. It exists so a transmitter can be tested without installing a
  consumer integration first. Nothing is stored and nothing changes for
  your own devices.

### After updating

- Requires Home Assistant 2026.5 or later. Safe to ignore unless you are
  testing.
- This is the first stable release since 3.3.3.0: everything from 3.4.0.x and
  3.4.1.x is included, and the sections below describe those changes.

## 3.4.2.1

### Fixed

- The transmitter entity added in 3.4.2.0 never appeared. Home Assistant
  registered it as disabled — a preference stored on the integration entry —
  so it was hidden and could not be chosen as a sender. It is now registered
  enabled, whatever that preference says. If you already installed 3.4.2.0,
  update and restart: the entity switches itself back on.

### After updating

- Requires Home Assistant 2026.5 or later.
- Nothing to reconfigure; your own devices, codes and automations are
  untouched.

## 3.4.2.0

### New

- The TellStick can now be used as a radio frequency transmitter by other
  integrations. Until now it only controlled its own 433 MHz devices; it can
  now send whatever another integration asks it to send — for example a Novy
  cooker hood or a set of Honeywell string lights added through Home
  Assistant's own device integrations. Pick the TellStick as the transmitter
  when that integration asks, and its commands go out through your TellStick.
  Works on a TellStick Duo and on the original TellStick Net (v1).
- Long pulses and gaps are split into several shorter ones, so signals with a
  long start or end pulse can be sent too. A mirror reinforces these commands
  exactly like your own devices' commands.

### After updating

- Requires Home Assistant 2026.5 or later.
- Nothing to reconfigure: devices, codes and automations are untouched. No
  new device or entity appears unless another integration asks for a
  transmitter.

## 3.4.1.5

### Changed behaviour

- None — this is housekeeping on top of 3.4.1.4, with nothing new to see or
  do. After removing the huge house-code list from the add-device dialog, the
  same review was run over the rest of the integration, starting with the
  unit slider in that dialog. No other place builds a list of every possible
  code, and the unit slider now walks its range instead of copying it, so a
  wide widget can never freeze Core this way again.

### After updating

- Nothing to reconfigure. Devices, codes and automations are untouched.

## 3.4.1.4

### Fixed

- Pressing **Confirm** in the add-device dialog no longer freezes or restarts
  Home Assistant Core. Building the house/unit sliders for self-learning
  devices (Nexa, Proove, Anslut and similar) prepared a list of every possible
  house code — over 67 million numbers — needing gigabytes of memory and a
  multi-second stall. The first free code is now found without that list.
- This was the real cause of the Core restarts reported while pairing on a
  TellStick Net v2 / ZNet (issue #131).

### After updating

- Adding a device works as before: pick a brand, confirm, and the sliders
  start on the first code no stored device uses.
- Devices already added need no change.

## 3.4.1.3

### Fixed

- The **"set up as a mirror"** picker no longer lists your 433 MHz devices as
  if they were TellSticks. Only real hubs (a Duo, or a Net/ZNet) are offered;
  discovered or ignored device entries are left out.
- **Move device to another hub** uses the same filter and no longer offers
  those entries either.

### After updating

- Nothing to reconfigure. If you picked a device by mistake while setting up
  a mirror, delete that mirror entry and add it again.

## 3.4.1.2

### Fixed

- Pairing a self-learning switch (Nexa, Proove, Anslut and similar) through a
  TellStick Net v2 / ZNet now sends the normal ON code instead of a dedicated
  learn frame. Receivers store the ON code, which is what their own remotes
  send, so pairing completes.
- This also stops the learn step from asking the Net v2 / ZNet firmware for a
  frame it cannot build properly, which is the suspected cause of Home
  Assistant Core restarting while pairing (issue #131).
- TellStick Net v1 is unchanged: it still sends its raw learn pulse train,
  which is confirmed on hardware.

### After updating

- Put the receiver in learn mode, then press **Send learn signal** (or add the
  device again) to pair it.
- Devices that already work need no change.

## 3.4.1.1

### Fixed

- Choosing **Add it anyway** for a code another device already uses now adds a
  second device on that code instead of replacing the existing one. Reported
  with Anslut/comen devices.
- Renaming a device that shares its code with another device no longer moves it
  back onto the other device's entry.

### After updating

- Existing devices keep working; nothing has to be reconfigured.
- If an earlier attempt replaced a device, add that device once more.

Coming from 3.3.3.0 (last stable)? This update also contains everything in the
3.4.0.x sections below: TellStick Net v1 support, Luxorparts, and devices that
stay deleted once removed.

## 3.4.1.0

### New

- Adding a device now uses sliders for the house code and the unit, starting at
  the next code no other device uses instead of an empty text field.
- If the code you pick is already used by another device, a warning names that
  device first, with **Change** and **Add it anyway** to choose from.

## 3.4.0.15

### Fixed

- Deleting a device now really deletes it, including a card that holds several
  switches at once. Deleted devices no longer come back on the next radio event
  or after a restart.

## 3.4.0.0 – 3.4.0.14

### New

- TellStick Net v1 (and ZNet): dimming works, and every protocol the Duo can
  send now goes out as raw pulse frames instead of being dropped by the
  firmware. Issue #130.
- Mirror units get the same raw pulse support.
- Luxorparts: a generated pool of 304 distinct code pairs. The beta device type
  offers the 24 pairs proven on hardware behind one slider, the experimental
  type the remaining 280.

### Fixed

- Deleting a device no longer lets auto-add or a restart bring it back.
