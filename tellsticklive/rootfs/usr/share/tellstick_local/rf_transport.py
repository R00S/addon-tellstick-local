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
from typing import Any

from homeassistant.components import radio_frequency
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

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
)
from .protocol_encoders import encode_command, raw_frame_to_timings

_LOGGER = logging.getLogger(__name__)

TRANSMITTER_DOMAIN = "radio_frequency"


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


async def async_send_pulses(
    hass: HomeAssistant,
    transmitter: str,
    frame: bytes,
    repeats: int = RF_TRANSMITTER_REPEATS,
) -> None:
    """Transmit one pulse-train frame through *transmitter*.

    ``frame`` is encoder output: one byte per mark/space, 10 µs per unit.  It is
    converted to signed microsecond timings and sent as an OOK command.

    The repeat count is the only hint we give about framing; the gap between
    repeats is the transmitter's business, because we deliberately do not model
    provider-specific pause behaviour here.
    """
    if not RF_AVAILABLE:
        raise HomeAssistantError(
            "This Home Assistant version has no radio_frequency support"
        )
    if not frame:
        raise HomeAssistantError("Nothing to transmit (empty pulse frame)")

    command = OOKCommand(
        frequency=RF_TRANSMITTER_FREQUENCY,
        timings=raw_frame_to_timings(frame),
        repeat_count=max(1, min(255, int(repeats or 1))),
    )
    await radio_frequency.async_send_command(hass, transmitter, command)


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

    async def send_raw_command(
        self, command: bytes, reserved: int = 0, quiet: bool = False
    ) -> int:
        """Transmit a ready-made Duo wire frame.

        Used by the protocols that build their own pulse trains (Luxorparts,
        Generic RF replay, Tuya curtain).  The ``P``/``R`` values in the frame
        are honoured as repeat hints; the frame's ``S`` bytes are the signal.
        """
        pulses, _pause, repeats = parse_duo_frame(command)
        _LOGGER.warning(
            "LXDIAG rf-in tx=%s frame=%s pulses=%d repeats=%d",
            self.transmitter, command.hex(), len(pulses), repeats,
        )
        if not pulses:
            if not quiet:
                _LOGGER.warning("RF %s: empty raw frame refused", self.transmitter)
            return -1
        try:
            await async_send_pulses(self.hass, self.transmitter, pulses, repeats)
        except (HomeAssistantError, OSError, ValueError):
            if quiet:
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
