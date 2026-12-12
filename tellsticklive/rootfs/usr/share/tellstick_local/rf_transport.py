"""Send TellStick pulse trains through any Home Assistant RF transmitter.

This module is the only place that talks to ``homeassistant.components
.radio_frequency``.  It turns a device + method into a pulse train with
:mod:`protocol_encoders` (the same encoders the Net v1 path uses) and hands it
to whatever transmitter the user picked.

Nothing here is specific to a provider: discovery goes through
``async_get_transmitters``, sending through ``async_send_command``, and the
payload is an ``rf_protocols`` OOK command.  An ESPHome CC1101, a Broadlink
RM4 Pro, a HackRF proxy or a transmitter that does not exist yet all work the
same way.

The class is a duck-typed stand-in for ``TellStickController`` /
``TellStickNetController``: platforms call ``turn_on(device_id)`` and friends,
where ``device_id`` is the protocol/model/house/unit dict stored in the entry's
``device_id_map``.  That way no platform code needs to know which backend it is
talking to.
"""
from __future__ import annotations

import logging
import time
from typing import Any, Callable

from homeassistant.components import radio_frequency
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from datetime import timedelta

from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)

try:  # Home Assistant 2026.5+ ships rf-protocols and the radio_frequency domain
    from rf_protocols import ModulationType
    from rf_protocols.commands.ook import OOKCommand

    RF_AVAILABLE = True
except ImportError:  # pragma: no cover - guarded like radio_frequency.py
    ModulationType = None  # type: ignore[assignment]
    OOKCommand = None  # type: ignore[assignment]
    RF_AVAILABLE = False

from .const import (
    CONF_DEVICE_ENCODING,  # noqa: F401 - kept for the mirrored dict shape
    CONF_DEVICE_HOUSE,
    CONF_DEVICE_MODEL,
    CONF_DEVICE_PROTOCOL,
    CONF_DEVICE_UNIT,
    DOMAIN,
    RF_TRANSMITTER_FREQUENCY,
    RF_TRANSMITTER_REPEATS,
    total_frames_to_additional_repeats,
)
from .client import RawDeviceEvent, SensorEvent
from .protocol_encoders import encode_command, raw_frame_to_timings
from .rf_decode import (
    decode_candidates,
    decode_luxorparts as decode_luxorparts_frame,
    decode_sensors,
    event_raw,
    match_devices,
    match_luxorparts,
)

_LOGGER = logging.getLogger(__name__)

# A receiver may report the band loosely; anything this far off is another band.
RF_BAND_TOLERANCE_HZ = 2_000_000


def transmitter_config_entry(hass: HomeAssistant, entity_id: str) -> str | None:
    """Return the config entry that provides *entity_id*, if it still exists."""
    if not entity_id:
        return None
    registry_entry = er.async_get(hass).async_get(entity_id)
    return registry_entry.config_entry_id if registry_entry else None


async def async_list_transmitters(hass: HomeAssistant) -> list[str]:
    """Return entity IDs of every RF transmitter that can reach 433.92 MHz OOK.

    The list is whatever Home Assistant's building block reports — no provider
    is named or preferred.  An empty list means either that the domain is not
    loaded or that no transmitter supports this band.
    """
    if not RF_AVAILABLE:
        return []
    try:
        return sorted(
            radio_frequency.async_get_transmitters(
                hass,
                frequency=RF_TRANSMITTER_FREQUENCY,
                modulation=ModulationType.OOK,
            )
        )
    except HomeAssistantError as err:
        _LOGGER.debug("No radio frequency transmitters available: %s", err)
        return []


async def async_send_timings(
    hass: HomeAssistant,
    transmitter: str,
    timings: list[int],
    repeats: int = RF_TRANSMITTER_REPEATS,
    frequency: int = RF_TRANSMITTER_FREQUENCY,
) -> None:
    """Transmit true OOK timings through *transmitter*.

    Unlike a TellStick raw frame this path does not quantise to 10 µs ticks and
    does not split long spaces, so protocols with sync gaps (EV1527, PT2262,
    CAME, `.sub` imports) survive.  The gap between repeats is the
    transmitter's business; we only state how many frames to send.
    """
    if not RF_AVAILABLE:
        raise HomeAssistantError(
            "This Home Assistant version has no radio_frequency support"
        )
    if not timings:
        raise HomeAssistantError("Nothing to transmit (empty timings)")

    values = [int(v) for v in timings if v]
    # A command must begin with a mark; a capture may begin on a space, and a
    # trailing space is the inter-frame gap the provider inserts itself.
    while values and values[0] < 0:
        values.pop(0)
    while values and values[-1] < 0:
        values.pop()
    if not values:
        raise HomeAssistantError("Nothing to transmit (no marks in timings)")

    command = OOKCommand(
        frequency=int(frequency or RF_TRANSMITTER_FREQUENCY),
        timings=values,
        repeat_count=total_frames_to_additional_repeats(repeats),
    )
    await radio_frequency.async_send_command(hass, transmitter, command)


async def async_send_pulses(
    hass: HomeAssistant,
    transmitter: str,
    frame: bytes,
    repeats: int = RF_TRANSMITTER_REPEATS,
) -> None:
    """Transmit one pulse-train frame through *transmitter*.

    ``frame`` is encoder output: one byte per mark/space, 10 µs per unit.  It is
    converted to signed microsecond timings and sent as an OOK command.

    ``repeats`` is the total number of frames (the Duo ``R`` byte), which is
    converted to the library's additional-repeat meaning by
    :func:`async_send_timings`.
    """
    if not frame:
        raise HomeAssistantError("Nothing to transmit (empty pulse frame)")
    await async_send_timings(
        hass, transmitter, raw_frame_to_timings(frame), repeats
    )


def parse_duo_frame(command: bytes) -> tuple[bytes, int, int]:
    """Split a Duo wire command (``P<pause> R<repeats> S<pulses> +``).

    The raw protocols built by this integration (Luxorparts, Generic RF replay,
    the Tuya curtain motor) all produce this form whatever the backend, so the
    RF transport can carry them without knowing what they are.
    """
    pause = 2
    repeats = RF_TRANSMITTER_REPEATS
    index = 0
    while index + 1 < len(command) and command[index : index + 1] in (b"P", b"R"):
        if command[index : index + 1] == b"P":
            pause = command[index + 1]
        else:
            repeats = command[index + 1]
        index += 2
    rest = command[index:]
    if rest.startswith(b"S"):
        rest = rest[1:]
    if rest.endswith(b"+"):
        rest = rest[:-1]
    return rest, pause, repeats


class RfController:
    """Backend that sends through a system ``radio_frequency`` transmitter.

    Mirrors the surface ``TellStickController`` exposes, so ``switch.py``,
    ``light.py``, ``cover.py`` and ``button.py`` are unchanged: they pass the
    dict from ``device_id_map`` and this class decides how it becomes pulses.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        transmitter: str,
        title: str = "",
    ) -> None:
        """Initialise with the chosen transmitter entity ID."""
        self.hass = hass
        self.transmitter = transmitter
        self.title = title or transmitter

    # -- lifecycle -----------------------------------------------------
    async def connect(self) -> None:
        """Nothing to connect: the transmitter is an entity, not a socket."""

    async def disconnect(self) -> None:
        """Nothing to close."""

    async def reconnect(self) -> None:
        """No-op, kept for the mirror lifecycle."""

    def start_event_listener(self) -> None:
        """No-op: receivers are not consumed by this backend."""

    def add_callback(self, callback: Any) -> None:
        """No-op: an RF transmitter sends, it does not deliver events."""

    def remove_callback(self, callback: Any) -> None:
        """No-op counterpart to :meth:`add_callback`."""

    def add_raw_packet_callback(self, callback: Any) -> None:
        """No-op: kept so backend-agnostic callers do not need a type check."""

    def supports_raw_pulses(self) -> bool:
        """A pulse train is exactly what this backend sends."""
        return True

    @property
    def available(self) -> bool:
        """Return True while the chosen transmitter entity still exists."""
        registry = er.async_get(self.hass)
        entry = registry.async_get(self.transmitter)
        return entry is not None and entry.disabled_by is None

    @property
    def supports_raw_timings(self) -> bool:
        """Return True: this backend sends true µs timings, not 10 µs ticks."""
        return True

    # -- commands ------------------------------------------------------
    async def turn_on(self, device_id: Any) -> int:
        """Send a self-learning ON (or the protocol's on equivalent)."""
        return await self._send(device_id, "turnon")

    async def turn_off(self, device_id: Any) -> int:
        """Send a self-learning OFF."""
        return await self._send(device_id, "turnoff")

    async def learn(self, device_id: Any) -> int:
        """Send the pair/teach frame."""
        return await self._send(device_id, "learn")

    async def bell(self, device_id: Any) -> int:
        """Send a doorbell frame."""
        return await self._send(device_id, "bell")

    async def dim(self, device_id: Any, level: int) -> int:
        """Send a dim command with an absolute level (0-255)."""
        return await self._send(device_id, "dim", level)

    async def up(self, device_id: Any) -> int:
        """Send UP (covers)."""
        return await self._send(device_id, "up")

    async def down(self, device_id: Any) -> int:
        """Send DOWN (covers)."""
        return await self._send(device_id, "down")

    async def stop(self, device_id: Any) -> int:
        """Send STOP (covers)."""
        return await self._send(device_id, "stop")

    async def send_timings(
        self,
        timings: list[int],
        repeats: int = RF_TRANSMITTER_REPEATS,
        frequency: int = RF_TRANSMITTER_FREQUENCY,
    ) -> int:
        """Transmit true timings (repeats = total frames)."""
        if not self.transmitter:
            # A receive-only hub (an SDR hears and sends nothing) can still be
            # a mirror for range, but it has no radio to send through.  The
            # entity registry rejects an empty entity id, so say why nothing
            # was sent instead of raising.
            _LOGGER.debug(
                "RF hub %s has no transmitter, so timings were not sent",
                self.title,
            )
            return -1
        try:
            await async_send_timings(
                self.hass, self.transmitter, timings, repeats, frequency
            )
        except (HomeAssistantError, OSError, ValueError):
            _LOGGER.debug(
                "RF %s could not send timings", self.transmitter, exc_info=True
            )
            return -1
        return 0

    async def send_raw_command(
        self, command: bytes, reserved: int = 0, quiet: bool = False
    ) -> int:
        """Transmit a ready-made Duo wire frame.

        Used by the protocols that build their own pulse trains (Luxorparts,
        Generic RF replay, Tuya curtain).  The ``P``/``R`` values in the frame
        are honoured as repeat hints; the frame's ``S`` bytes are the signal.
        """
        if not self.transmitter:
            # A mirror may be receiver only (an SDR hears and sends nothing),
            # so replicating a raw frame to it goes nowhere by design.  This
            # must not reach ``radio_frequency``: it validates the entity id
            # and raises on an empty one.
            if quiet:
                _LOGGER.debug(
                    "RF mirror %s has no transmitter; raw frame skipped",
                    self.title,
                )
            else:
                _LOGGER.warning(
                    "RF hub %s has no transmitter, so the raw frame was not sent",
                    self.title,
                )
            return -1
        pulses, _pause, repeats = parse_duo_frame(command)
        if not pulses:
            if not quiet:
                _LOGGER.warning("RF %s: empty raw frame refused", self.transmitter)
            return -1
        try:
            await async_send_pulses(self.hass, self.transmitter, pulses, repeats)
        except Exception:  # noqa: BLE001 - a mirror is best effort
            if quiet:
                # Includes a transmitter entity that disappeared after setup:
                # Home Assistant raises on the stale entity id, and a mirror
                # must not turn that into a warning on every command.
                _LOGGER.debug(
                    "RF mirror %s could not send raw frame", self.transmitter,
                    exc_info=True,
                )
                return -1
            raise
        return 0

    # -- internals -----------------------------------------------------
    async def _send(
        self, device_id: Any, method: str, param: Any = None
    ) -> int:
        """Encode one command for one device and transmit it."""
        if not self.transmitter:
            # A hub may be a receiver only (an SDR hears and sends nothing),
            # so say why the command went nowhere instead of raising.
            _LOGGER.warning(
                "RF hub %s has no transmitter, so %s was not sent",
                self.title, method,
            )
            return -1

        if not isinstance(device_id, dict):
            _LOGGER.warning(
                "RF %s: no protocol parameters for %s (device map not built?)",
                self.transmitter, method,
            )
            return -1

        protocol = device_id.get(CONF_DEVICE_PROTOCOL, "")
        model = device_id.get(CONF_DEVICE_MODEL, "")
        house = device_id.get(CONF_DEVICE_HOUSE, "")
        unit = device_id.get(CONF_DEVICE_UNIT, "")

        encoded = encode_command(protocol, model, house, unit, method, param)
        if encoded is None:
            if method == "learn":
                # Protocols such as arctech code switch have no teach frame
                # (there is nothing to pair), so adding the device still
                # works and there is nothing to report.
                _LOGGER.debug(
                    "RF %s: %s/%s has no learn frame",
                    self.transmitter, protocol, model,
                )
                return -1
            _LOGGER.warning(
                "RF %s: no encoder for %s/%s %s (house=%s unit=%s)",
                self.transmitter, protocol, model, method, house, unit,
            )
            return -1

        frame = encoded.get("S")
        if not frame:
            return -1
        repeats = int(encoded.get("R", RF_TRANSMITTER_REPEATS) or RF_TRANSMITTER_REPEATS)

        await async_send_pulses(self.hass, self.transmitter, frame, repeats)
        _LOGGER.debug(
            "RF %s: %s %s/%s house=%s unit=%s -> %d pulses x%d",
            self.transmitter, method, protocol, model, house, unit,
            len(frame), repeats,
        )
        return 0


async def async_list_receivers(hass: HomeAssistant) -> list[str]:
    """Return entity IDs of every RF receiver this integration may listen to.

    Like :func:`async_list_transmitters`, the list comes from Home Assistant's
    building block and names no provider.  It cannot come from the entity
    registry: Home Assistant leaves ``original_device_class`` empty on
    ``radio_frequency`` entities, so a registry filter finds nothing and the
    picker stayed empty whatever receiver the user had installed.

    This integration's own receiver entities are left out, because hearing our
    own transmission back would turn every send into an event.
    """
    if not RF_AVAILABLE:
        return []
    own_entries = {
        entry.entry_id for entry in hass.config_entries.async_entries(DOMAIN)
    }
    try:
        candidates = radio_frequency.async_get_receivers(
            hass,
            frequency=RF_TRANSMITTER_FREQUENCY,
            modulation=ModulationType.OOK,
        )
    except HomeAssistantError as err:
        _LOGGER.debug("No radio frequency receivers available: %s", err)
        return []
    return sorted(
        entity_id
        for entity_id in candidates
        if transmitter_config_entry(hass, entity_id) not in own_entries
    )


class RfReceiverListener:
    """Hear codes on the user's ``radio_frequency`` receivers.

    Subscribes exactly like any other consumer (``async_subscribe_receiver``),
    takes the timings a receiver reports and turns them into the same decoded
    event a TellStick would have produced, so platforms, automations and
    device triggers need no special case.

    The receiver set is fixed for the lifetime of one setup; changing it
    reloads the entry.  A receiver that is not up yet is retried when its
    state changes, and one that disappears is dropped, because Home Assistant
    replaces the entity object across a reload and a handle on the old object
    would hear nothing.

    Home Assistant 2026.12 asks a consumer callback to return True when a
    train is a frame meant for it: the receiver's state only changes then, so
    unknown remotes and noise no longer trigger automations.  The handler
    here returns that bool; older versions ignore the return value.
    """

    #: One press can be reported as several signals; identical events this
    #: close together are the same physical press.
    DEDUPE_SECONDS = 0.4

    #: Retries happen every 10 seconds.  A receiver that another integration
    #: creates during its own startup is missing for the first few attempts;
    #: only a receiver still missing after this many is worth a warning.
    SUBSCRIBE_WARN_ATTEMPTS = 6

    def __init__(
        self,
        hass: HomeAssistant,
        receivers: list[str],
        devices: Callable[[], dict[str, Any]] | dict[str, Any],
        emit: Callable[[Any], None],
        learned: Callable[[], dict[str, Any]] | dict[str, Any] | None = None,
    ) -> None:
        """Remember what to listen to and where decoded events go."""
        self.hass = hass
        self.receivers = [r for r in receivers or [] if r]
        self.devices = devices
        self.emit = emit
        # Luxorparts codes learned from a remote, supplied by the entry.
        self.learned = learned
        # Recent Luxorparts frames, newest last: what a press produced even
        # when no device claims it.  The learn flow reads this; it is bounded
        # because only the last few presses matter.
        self.luxorparts: list[dict[str, Any]] = []
        self.last_luxorparts: dict[str, Any] | None = None
        self._unsubs: dict[str, Callable[[], None]] = {}
        self._state_unsub: Callable[[], None] | None = None
        self._retry_unsub: Callable[[], None] | None = None
        self._last: dict[str, float] = {}
        # Failed subscription attempts per receiver, and the ones already
        # reported, so a slow provider start stays out of the log and the
        # entry's Health dialog while a receiver that never appears still
        # produces one warning.
        self._subscribe_attempts: dict[str, int] = {}
        self._subscribe_warned: set[str] = set()
        # Visible in the entry's diagnostics, so a hub that hears nothing can
        # be told apart from one that is not subscribed at all.
        self.subscribe_errors = 0
        self.heard = 0
        self.decoded = 0
        self.last_event: dict[str, Any] | None = None
        # The raw train of the last signal heard, whether or not it decoded.
        # A receiver's slicer is the one thing this integration cannot see,
        # so "it hears my remote but names nothing" is only diagnosable when
        # the durations are visible somewhere.  Bounded: a capture is short.
        self.last_signal: dict[str, Any] | None = None

    # -- lifecycle -----------------------------------------------------
    async def async_start(self) -> None:
        """Subscribe to every configured receiver that is available now.

        A receiver that is set up after this hub (a provider entry that loads
        later) is not in the radio frequency component yet, so subscribing now
        fails.  Keep retrying until it lands: a hub that looks configured but
        hears nothing is worse than a slower start.
        """
        for entity_id in list(self.receivers):
            self._subscribe(entity_id)
        if self.receivers:
            self._state_unsub = async_track_state_change_event(
                self.hass, list(self.receivers), self._async_receiver_state
            )
            self._schedule_retry()

    async def async_stop(self) -> None:
        """Release every subscription."""
        if self._retry_unsub is not None:
            self._retry_unsub()
            self._retry_unsub = None
        if self._state_unsub is not None:
            self._state_unsub()
            self._state_unsub = None
        for unsub in list(self._unsubs.values()):
            try:
                unsub()
            except Exception:  # noqa: BLE001 - a provider may already be gone
                _LOGGER.debug("Error releasing RF receiver subscription", exc_info=True)
        self._unsubs.clear()

    # -- subscriptions -------------------------------------------------
    @callback
    def _async_receiver_state(self, event: Any) -> None:
        """Take a fresh subscription when a receiver reports a signal.

        Home Assistant replaces the entity object when a provider reloads, and
        a handle on the old object hears nothing, so every signal is also a
        chance to move onto the current entity.  It costs one set insert.
        """
        entity_id = (event.data or {}).get("entity_id")
        if not entity_id or entity_id not in self.receivers:
            return
        if self.hass.states.get(entity_id) is None:
            return
        unsub = self._unsubs.pop(entity_id, None)
        if unsub is not None:
            try:
                unsub()
            except Exception:  # noqa: BLE001 - the old provider may be gone
                pass
        self._subscribe(entity_id)

    @callback
    def _schedule_retry(self) -> None:
        """Retry the receivers that are not subscribed yet, every 10 seconds."""
        if self._retry_unsub is not None:
            return
        self._retry_unsub = async_track_time_interval(
            self.hass, self._async_retry_subscriptions, timedelta(seconds=10)
        )

    @callback
    def _async_retry_subscriptions(self, _now: Any) -> None:
        """Subscribe to whatever was missing last time, then stop retrying."""
        for entity_id in list(self.receivers):
            if entity_id not in self._unsubs:
                self._subscribe(entity_id)
        if len(self._unsubs) >= len(self.receivers) and self._retry_unsub is not None:
            self._retry_unsub()
            self._retry_unsub = None

    @callback
    def _subscribe(self, entity_id: str) -> None:
        """Subscribe to one receiver, tolerating one that is not ready."""
        if entity_id in self._unsubs:
            return
        try:
            unsub = radio_frequency.async_subscribe_receiver(
                self.hass, entity_id, self._handler(entity_id)
            )
        except Exception:  # noqa: BLE001 - the platform may not be loaded yet
            # A provider that sets up after this hub is not in radio_frequency
            # yet, so the first attempts fail by design and resolve on the
            # next retry.  Keep them out of the log and the entry's Health
            # dialog, and report only a receiver that stays missing.
            self.subscribe_errors += 1
            attempts = self._subscribe_attempts.get(entity_id, 0) + 1
            self._subscribe_attempts[entity_id] = attempts
            if (
                attempts >= self.SUBSCRIBE_WARN_ATTEMPTS
                and entity_id not in self._subscribe_warned
            ):
                self._subscribe_warned.add(entity_id)
                _LOGGER.warning(
                    "Could not subscribe to RF receiver %s after %d attempts; "
                    "still retrying. Codes heard on it will not reach this hub "
                    "until it is subscribed",
                    entity_id,
                    attempts,
                    exc_info=True,
                )
            else:
                _LOGGER.debug(
                    "RF receiver %s is not available yet (attempt %d); retrying",
                    entity_id,
                    attempts,
                )
            return
        self._unsubs[entity_id] = unsub
        self._subscribe_attempts.pop(entity_id, None)
        self._subscribe_warned.discard(entity_id)
        _LOGGER.info("Listening on RF receiver %s", entity_id)

    def _handler(self, entity_id: str) -> Callable[[Any], bool]:
        """Return the per-receiver signal callback.

        The bool it returns is the contract Home Assistant 2026.12 added:
        True when the train is a frame this integration recognizes.
        """

        @callback
        def _on_signal(signal: Any) -> bool:
            return self._on_signal(entity_id, signal)

        return _on_signal

    # -- decoding ------------------------------------------------------
    @callback
    def _on_signal(self, entity_id: str, signal: Any) -> bool:
        """Turn one received signal into zero or more decoded events.

        Returns True when the train is a frame this integration understands,
        even if it changes no state (a repeat press inside the dedupe window,
        or a code no device claims yet).  Home Assistant 2026.12 uses that to
        decide whether the receiver's state changes; a callback that returns
        None counts as "not recognized" and logs a deprecation warning.
        """
        self.heard += 1
        timings = list(getattr(signal, "timings", None) or [])
        if len(timings) < 8:
            return False
        if not _on_our_band(signal):
            return False

        # A structural family guess makes an otherwise anonymous capture
        # useful: "it hears my remote but names nothing" can at least say the
        # signal looks like EV1527 or PT2262.
        try:
            from .rf_decode import classify_family  # noqa: PLC0415

            family = classify_family(timings)
        except Exception:  # noqa: BLE001 - a hint must never break reception
            family = None

        self.last_signal = {
            "receiver": entity_id,
            "pulses": len(timings),
            "timings": timings[:600],
            "frequency": getattr(signal, "frequency", None),
            "modulation": str(getattr(signal, "modulation", "") or ""),
            "at": time.time(),
            "family": family,
        }

        # A Luxorparts frame is not a telldus protocol, so it is captured here
        # before any matching: the learn flow needs the code itself, whether or
        # not a device already claims it.
        luxor_frame = decode_luxorparts_frame(timings)
        # A structurally valid Luxorparts frame is ours even when no device
        # claims it: the learn flow keeps the code, so it is not noise.
        recognized = luxor_frame is not None
        if luxor_frame is not None:
            capture = {
                "code": f"0x{int(luxor_frame['code']) << 3:x}",
                "bits": int(luxor_frame["code"]),
                "pulses": len(timings),
                "at": time.time(),
                "receiver": entity_id,
            }
            self.luxorparts.append(capture)
            del self.luxorparts[:-20]
            self.last_luxorparts = capture
            _LOGGER.info(
                "Heard Luxorparts code %s on RF receiver %s",
                capture["code"],
                entity_id,
            )

        events, sensors = self._decode(timings)
        if not events and not sensors:
            _LOGGER.debug(
                "RF receiver %s heard a code this integration cannot decode", entity_id
            )
            return recognized

        now = time.monotonic()
        for raw in events:
            if now - self._last.get(raw, 0.0) < self.DEDUPE_SECONDS:
                continue
            self._last[raw] = now
            self.decoded += 1
            self.last_event = {"receiver": entity_id, "raw": raw}
            _LOGGER.info("Heard on RF receiver %s: %s", entity_id, raw)
            # call_soon, not add_job: add_job runs a plain function in an
            # executor thread, and the handler dispatches to entities.
            self.hass.loop.call_soon(
                self.emit, RawDeviceEvent(raw=raw, controller_id=0)
            )

        for sensor in sensors:
            for data_type, value in sensor.get("readings") or []:
                key = "sensor:{protocol}:{id}:{data_type}".format(
                    protocol=sensor.get("protocol", ""),
                    id=sensor.get("sensor_id", ""),
                    data_type=data_type,
                )
                if now - self._last.get(key, 0.0) < self.DEDUPE_SECONDS:
                    continue
                self._last[key] = now
                self.decoded += 1
                self.last_event = {
                    "receiver": entity_id,
                    "sensor": {
                        "protocol": sensor.get("protocol", ""),
                        "model": sensor.get("model", ""),
                        "sensor_id": sensor.get("sensor_id"),
                        "data_type": data_type,
                        "value": value,
                    },
                }
                _LOGGER.info(
                    "Heard on RF receiver %s: %s %s %s=%s",
                    entity_id,
                    sensor.get("protocol", ""),
                    sensor.get("model", ""),
                    sensor.get("sensor_id"),
                    value,
                )
                self.hass.loop.call_soon(
                    self.emit,
                    SensorEvent(
                        sensor_id=int(sensor.get("sensor_id") or 0),
                        protocol=sensor.get("protocol"),
                        model=sensor.get("model"),
                        data_type=data_type,
                        value=value,
                    ),
                )
        if len(self._last) > 128:
            cutoff = now - self.DEDUPE_SECONDS
            self._last = {k: v for k, v in self._last.items() if v >= cutoff}
        # Decoded: ours, whether or not the dedupe window dropped the event.
        return True

    def _decode(self, timings: list[int]) -> tuple[list[str], list[dict[str, Any]]]:
        """Return decoded events and sensor readings for one received train."""
        devices = self.devices() if callable(self.devices) else self.devices
        raws: list[str] = []

        # Luxorparts first: a raw frame this project builds itself, which no
        # telldus encoder can match.  A learned code is ground truth.
        learned = self.learned() if callable(self.learned) else self.learned
        luxor = match_luxorparts(timings, devices or {}, learned or {})
        if luxor is not None:
            # A code no device claims still becomes an event: pressing a remote
            # has to surface somewhere, and the UID carries the code itself so
            # discovery can offer it for adding.
            code = int(luxor["code"])
            uid = str(luxor.get("uid") or f"luxorparts_learned_{code:x}")
            config = (
                (devices or {}).get(uid)
                or (learned or {}).get(uid)
                or {}
            )
            raw = event_raw(
                {
                    "protocol": "luxorparts",
                    "model": "selflearning",
                    "house": config.get("house", ""),
                    "unit": config.get("unit", ""),
                    "method": luxor.get("method", "") or "turnon",
                }
            )
            raw = f"{raw}code:{code << 3};"
            return [f"_device_uid:{uid};{raw}"], decode_sensors(timings)

        for uid, method, level in match_devices(timings, devices or {}):
            config = (devices or {}).get(uid, {})
            raw = event_raw(
                {
                    "protocol": config.get("protocol", ""),
                    "model": config.get("model", ""),
                    "house": config.get("house", ""),
                    "unit": config.get("unit", ""),
                    "method": method,
                    "level": level,
                }
            )
            # The store key is authoritative: shared codes get a suffix.
            raws.append(f"_device_uid:{uid};{raw}")
        sensors = decode_sensors(timings)
        if raws:
            return raws, sensors

        candidates = decode_candidates(timings)
        if not candidates:
            return [], sensors
        return [event_raw(candidates[0])], sensors


def _on_our_band(signal: Any) -> bool:
    """Return True when a received signal is 433.92 MHz OOK."""
    frequency = getattr(signal, "frequency", None)
    if frequency:
        try:
            hz = int(frequency)
        except (TypeError, ValueError):
            hz = 0
        if hz and abs(hz - RF_TRANSMITTER_FREQUENCY) > RF_BAND_TOLERANCE_HZ:
            return False
    modulation = getattr(signal, "modulation", None)
    label = str(getattr(modulation, "name", modulation) or "").upper()
    return not label or "OOK" in label
