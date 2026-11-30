"""Switch entities for ``rf-protocols`` devices.

These devices exist for protocols that have **no** Home Assistant
``radio_frequency`` consumer integration (see
:mod:`custom_components.tellstick_local.rf_protocols_devices` for the list and
why).  They can only be created on an ``rf`` backend, because their sync
spaces are far longer than a TellStick raw frame can carry.

The entities are created by the **switch** platform (:mod:`switch`), which
calls :func:`async_setup_rf_protocol_entities` from its own setup.  They cannot
live in a platform of their own: Home Assistant resolves a config-entry platform
name as an integration domain, so a module called ``rf_protocol`` never loads
and fails with ``Integration not found``.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import CONF_DEVICE_NAME, CONF_DEVICES, DOMAIN, ENTRY_TELLSTICK_CONTROLLER, SIGNAL_NEW_DEVICE
from .rf_protocols_devices import (
    PROTOCOL_SPECS,
    RF_PROTOCOL_DEVICE,
    RF_PROTOCOL_UID_PREFIX,
    build_command,
    protocol_label,
)

_LOGGER = logging.getLogger(__name__)


async def async_setup_rf_protocol_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Create one switch per stored rf-protocol device.

    Called from the ``switch`` platform, never forwarded to as a platform of
    its own (see the module docstring).
    """
    known: set[str] = set()

    @callback
    def _add_new(*_args: Any) -> None:
        controller = hass.data[DOMAIN][entry.entry_id].get(ENTRY_TELLSTICK_CONTROLLER)
        entities: list[RfProtocolSwitch] = []
        for uid, cfg in entry.options.get(CONF_DEVICES, {}).items():
            if not uid.startswith(RF_PROTOCOL_UID_PREFIX) or uid in known:
                continue
            if not cfg.get("rf_protocol_key"):
                continue
            known.add(uid)
            entities.append(RfProtocolSwitch(entry.entry_id, uid, cfg, controller))
        if entities:
            async_add_entities(entities)

    _add_new()
    entry.async_on_unload(
        async_dispatcher_connect(
            hass, SIGNAL_NEW_DEVICE.format(entry.entry_id), _add_new
        )
    )


class RfProtocolSwitch(RestoreEntity, SwitchEntity):
    """An optimistic switch backed by one ``rf_protocols`` encoder."""

    _attr_should_poll = False
    _attr_assumed_state = True
    _attr_icon = "mdi:remote"

    def __init__(
        self,
        entry_id: str,
        device_uid: str,
        cfg: dict[str, Any],
        controller: Any,
    ) -> None:
        """Initialise from the stored device options."""
        self._entry_id = entry_id
        self._device_uid = device_uid
        self._cfg = cfg
        self._controller = controller
        self._attr_is_on = False
        key = str(cfg.get("rf_protocol_key", ""))
        self._attr_unique_id = f"{entry_id}_{device_uid}"
        self._attr_name = cfg.get(CONF_DEVICE_NAME, f"RF {key}")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"{entry_id}_{device_uid}")},
            name=self._attr_name,
            manufacturer="rf-protocols",
            model=protocol_label(key) if key in PROTOCOL_SPECS else key,
        )

    async def async_added_to_hass(self) -> None:
        """Restore the assumed state after a restart."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self._attr_is_on = last.state == "on"

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Send the ON frame."""
        await self._send(turn_on=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Send the OFF frame.

        An impulse remote (garage/gate) has a single frame, so OFF sends the
        same frame and only the assumed state differs.
        """
        await self._send(turn_on=False)

    async def _send(self, *, turn_on: bool) -> None:
        key = str(self._cfg.get("rf_protocol_key", ""))
        on = dict(self._cfg.get("rf_protocol_on") or {})
        off = self._cfg.get("rf_protocol_off") or None
        spec = PROTOCOL_SPECS.get(key)
        if spec is None:
            _LOGGER.warning("RF protocol device %s: unknown protocol %s", self._device_uid, key)
            return
        if not turn_on and not spec.impulse and not off:
            _LOGGER.warning(
                "RF protocol device %s has no OFF code configured; press ON to send",
                self._device_uid,
            )
            return
        try:
            command = build_command(key, on, off, turn_on=turn_on)
        except ValueError as err:
            _LOGGER.error(
                "RF protocol device %s: %s could not be encoded: %s",
                self._device_uid, key, err,
            )
            return

        if self._controller is None:
            _LOGGER.warning("RF protocol device %s: no controller", self._device_uid)
            return
        # repeat_count is additional sends; our transports take total frames.
        await self._controller.send_timings(
            command.get_raw_timings(),
            command.repeat_count + 1,
            command.frequency,
        )
        self._attr_is_on = turn_on
        self.async_write_ha_state()
