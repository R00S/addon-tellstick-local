"""Radio frequency platform — TellStick as a generic RF sender and listener.

Home Assistant's ``radio_frequency`` building block (2026.5+) lets device
integrations send raw OOK commands through a transmitter they do not own: the
user picks a transmitter, and the integration hands over a
``RadioFrequencyCommand`` carrying signed microsecond timings.

Registering a TellStick here means *any* such integration — the built-in Novy
Cooker Hood and Honeywell String Lights, third-party ones, and whatever is
added later — can transmit through a TellStick without this project
implementing a single protocol of its own.  We only translate timings into
the Duo / Net v1 pulse wire format.

Only raw-capable hardware is exposed as a **transmitter**: a Duo, or an
original TellStick Net (v1).  A Net v2 / ZNet drops raw frames in its firmware
and must never appear as a selectable transmitter, and mirror entries are
infrastructure — they are never offered, because a command sent to a mirror
would not be mirrored.

Every backend also exposes a **receiver** (beta/experimental), so other
integrations can subscribe to signals the TellStick hears.  Receivers work from
the *decoded* event telldusd or the Net firmware delivers, re-encoded into
timings by :func:`protocol_encoders.event_to_timings` — the timings describe
the code, they are not a capture of the air.
"""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

try:
    from homeassistant.components.radio_frequency import (
        RadioFrequencyReceivedSignal,
        RadioFrequencyReceiverEntity,
        RadioFrequencyTransmitterEntity,
    )
    from rf_protocols import ModulationType, RadioFrequencyCommand

    RF_TRANSMITTER_AVAILABLE = True
except ImportError:  # Home Assistant older than 2026.5
    # The manifest asks for 2026.5, but Home Assistant does not enforce that
    # key for custom integrations.  Without this guard the whole integration
    # would fail to set up on an older Core; with it, only this optional
    # feature is skipped.
    RF_TRANSMITTER_AVAILABLE = False

    class RadioFrequencyTransmitterEntity:  # type: ignore[no-redef]
        """Stand-in base so this module still imports on older Core."""

    class RadioFrequencyReceiverEntity:  # type: ignore[no-redef]
        """Stand-in base so this module still imports on older Core."""

    ModulationType = Any  # type: ignore[misc,assignment]
    RadioFrequencyCommand = Any  # type: ignore[misc,assignment]
    RadioFrequencyReceivedSignal = Any  # type: ignore[misc,assignment]

from .client import RawDeviceEvent
from .const import (
    BACKEND_DUO,
    BACKEND_RF,
    CONF_BACKEND,
    CONF_MIRROR_OF,
    DOMAIN,
    ENTRY_TELLSTICK_CONTROLLER,
    NET_V1_MAX_PULSES,
    RF_TRANSMITTER_FREQUENCY,
    SIGNAL_EVENT,
    timings_to_raw_frame,
)
from .entity import async_mirror_raw_command
from .protocol_encoders import event_to_timings

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0

# The TellStick front end is a crystal-fixed 433.92 MHz OOK device: it cannot
# tune across the band.  Advertising the whole 433 ISM band (433.05–434.79 MHz)
# made Home Assistant offer this transmitter for commands it cannot send
# correctly, Somfy RTS at 433.42 MHz being the notable case.  These ranges are
# the crystal frequency plus the tolerance an OOK receiver accepts, so a
# consumer asking for another frequency is filtered out instead of being
# transmitted off-frequency.
SUPPORTED_FREQUENCY_RANGES: list[tuple[int, int]] = [(433_790_000, 434_050_000)]

# tdSendRawCommand answers -5 (TELLSTICK_ERROR_COMMUNICATION) when the
# firmware ACK times out on a long transmission; the hardware still sends it.
_ACK_TIMEOUT = -5


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Expose a raw-capable TellStick as a radio frequency transmitter."""
    if not RF_TRANSMITTER_AVAILABLE:
        _LOGGER.debug(
            "Radio frequency transmitters need Home Assistant 2026.5 or newer; "
            "skipping for %s",
            entry.title,
        )
        return

    if entry.data.get(CONF_BACKEND) == BACKEND_RF:
        # An RF-backend entry has no TellStick of its own.  It *consumes* a
        # system transmitter, so it must never register itself as one (that
        # would let a user pick the entry as its own sender).
        return

    if entry.data.get(CONF_MIRROR_OF):
        # A mirror has no devices of its own and is never a send target; the
        # primary's transmitter already replicates every frame to it.
        return

    controller = (
        hass.data.get(DOMAIN, {})
        .get(entry.entry_id, {})
        .get(ENTRY_TELLSTICK_CONTROLLER)
    )
    if controller is None:
        return

    entities: list[Any] = []

    # The receiver needs decoded events, which every backend delivers (a Net
    # v2 / ZNet included — it just cannot send raw frames back).
    _async_register_entity(hass, entry, "rf_receiver", "RF receiver")
    entities.append(TellStickRadioFrequencyReceiver(entry))

    supports_raw = getattr(controller, "supports_raw_pulses", None)
    if supports_raw is not None and await supports_raw():
        _async_register_entity(hass, entry, "rf_transmitter", "RF transmitter")
        entities.append(TellStickRadioFrequency(entry, controller))
    else:
        _LOGGER.debug(
            "TellStick %s cannot send raw pulses; not exposed as an RF transmitter",
            entry.title,
        )

    async_add_entities(entities)


@callback
def _async_register_entity(
    hass: HomeAssistant,
    entry: ConfigEntry,
    key: str,
    suggested: str,
) -> None:
    """Register a radio_frequency entity enabled, before it is added.

    Home Assistant registers an entity of a config entry that has
    ``pref_disable_new_entities`` set as ``disabled_by=integration``.  A
    disabled entity is not added to the state machine, so no consumer
    integration could ever pick it — the feature would silently do nothing.
    Claiming the registry entry ourselves with ``disabled_by=None`` keeps it
    enabled regardless of that preference, and an entry left disabled by an
    earlier build is switched back on and picked up by a single reload.
    """
    ent_reg = er.async_get(hass)
    unique_id = f"{entry.entry_id}_{key}"
    entity_id = ent_reg.async_get_entity_id("radio_frequency", DOMAIN, unique_id)
    if entity_id is None:
        ent_reg.async_get_or_create(
            "radio_frequency",
            DOMAIN,
            unique_id,
            config_entry=entry,
            disabled_by=None,
            has_entity_name=True,
            suggested_object_id=f"{entry.title} {suggested.lower()}",
        )
        return

    registry_entry = ent_reg.async_get(entity_id)
    if (
        registry_entry is not None
        and registry_entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    ):
        _LOGGER.info(
            "Re-enabling disabled RF transmitter %s and reloading to add it",
            entity_id,
        )
        ent_reg.async_update_entity(entity_id, disabled_by=None)
        hass.config_entries.async_schedule_reload(entry.entry_id)


class TellStickRadioFrequency(RadioFrequencyTransmitterEntity):
    """A TellStick exposed as a raw OOK transmitter."""

    _attr_has_entity_name = True
    _attr_translation_key = "rf_transmitter"

    def __init__(self, entry: ConfigEntry, controller: Any) -> None:
        """Initialise the transmitter."""
        super().__init__()
        self._entry_id = entry.entry_id
        self._controller = controller
        # Entries created before the backend key existed are Duo entries, which
        # is how every other platform reads it.  Without the default this entry
        # was treated as a Net v1 and its 199-pulse budget silently trimmed the
        # repeat count of every frame it sent (10 → 3).
        self._is_duo = entry.data.get(CONF_BACKEND, BACKEND_DUO) == BACKEND_DUO
        # A Duo has no payload ceiling; a Net v1 packet is 199 bytes.
        self._max_pulses = None if self._is_duo else NET_V1_MAX_PULSES
        self._attr_unique_id = f"{entry.entry_id}_rf_transmitter"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_hub")},
            name=entry.title,
            manufacturer="Telldus",
            model="TellStick Duo" if self._is_duo else "TellStick Net",
        )

    @property
    def supported_frequency_ranges(self) -> list[tuple[int, int]]:
        """Return the RF band this TellStick can transmit on."""
        return SUPPORTED_FREQUENCY_RANGES

    async def async_send_command(self, command: RadioFrequencyCommand) -> None:
        """Transmit a radio frequency command through the TellStick."""
        timings = command.get_raw_timings()
        try:
            # rf-protocols counts *additional* sends (0 = one frame); our
            # firmware R byte counts total frames.
            frame = timings_to_raw_frame(
                timings,
                command.repeat_count + 1,
                max_pulses=self._max_pulses,
            )
        except ValueError as err:
            _LOGGER.warning(
                "RF transmitter %s cannot send this command (%s): %s",
                self.entity_id,
                err,
                "no timings" if not timings else "frame exceeds the backend limit",
            )
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="frame_too_long" if timings else "no_timings",
                translation_placeholders={
                    "pulses": len(timings),
                    "limit": self._max_pulses or len(timings),
                },
            ) from err

        result = await self._controller.send_raw_command(frame)
        if result not in (0, _ACK_TIMEOUT):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="transmit_failed",
                translation_placeholders={"result": result},
            )
        if result == _ACK_TIMEOUT:
            _LOGGER.debug(
                "RF transmitter %s: ACK timeout on a long transmission "
                "(the hardware still sends it)",
                self.entity_id,
            )

        _LOGGER.debug(
            "RF transmitter %s: sent %d timings as %d bytes "
            "(repeat=%s, %s Hz, backend=%s)",
            self.entity_id,
            len(timings),
            len(frame),
            command.repeat_count,
            command.frequency,
            "duo" if self._is_duo else "net-v1",
        )

        # Mirrors reinforce our own devices' commands, so they must reinforce
        # these too.  The helper sleeps the RF-collision window and is a no-op
        # when the entry has no mirrors.
        await async_mirror_raw_command(self.hass, self._entry_id, frame)


class TellStickRadioFrequencyReceiver(RadioFrequencyReceiverEntity):
    """A TellStick exposed as an OOK receiver (beta, experimental).

    telldusd and the Net firmware deliver events that are already decoded
    (``class:command;protocol:arctech;house:A;unit:1;method:turnon;``), not a
    pulse train.  Each such event is re-encoded with the encoder that would
    send it, so a consumer integration receives timings for the code that was
    heard.  Two consequences are worth knowing:

    - The timings are our encoding of the code, not a measurement of the air.
    - A protocol this project has no encoder for is not published at all
      (telldusd drops what it cannot decode before we ever see it).

    Nothing in this project uses the receiver yet, and it has not been tried
    against a real consumer integration.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "rf_receiver"

    def __init__(self, entry: ConfigEntry) -> None:
        """Initialise the receiver for one config entry."""
        super().__init__()
        self._entry_id = entry.entry_id
        self._backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)
        self._attr_unique_id = f"{entry.entry_id}_rf_receiver"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry.entry_id}_hub")},
            name=entry.title,
        )

    @property
    def supported_frequency_ranges(self) -> list[tuple[int, int]]:
        """Return the RF band this TellStick can receive on."""
        return SUPPORTED_FREQUENCY_RANGES

    async def async_added_to_hass(self) -> None:
        """Subscribe to this entry's decoded events."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_EVENT.format(self._entry_id),
                self._handle_event,
            )
        )

    @callback
    def _handle_event(self, event: Any) -> None:
        """Turn one decoded event into a received-signal notification."""
        if not isinstance(event, RawDeviceEvent):
            return
        params = event.params
        timings = event_to_timings(
            params.get("protocol", ""),
            params.get("model", ""),
            params.get("house", params.get("code", "")),
            params.get("unit", ""),
            params.get("method", ""),
            params.get("level") or params.get("dimlevel"),
        )
        if not timings:
            _LOGGER.debug(
                "RF receiver %s: no timings for event %s",
                self.entity_id, params,
            )
            return
        self._handle_received_signal(
            RadioFrequencyReceivedSignal(
                timings=timings,
                frequency=RF_TRANSMITTER_FREQUENCY,
                modulation=ModulationType.OOK,
            )
        )
        _LOGGER.debug(
            "RF receiver %s: %s %s house=%s unit=%s %s -> %d timings",
            self.entity_id,
            params.get("protocol"),
            params.get("model"),
            params.get("house", params.get("code")),
            params.get("unit"),
            params.get("method"),
            len(timings),
        )
