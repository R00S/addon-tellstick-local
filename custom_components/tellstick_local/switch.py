"""Switch platform for TellStick Local integration."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers import entity_registry as er
from homeassistant.util import slugify

from .client import DeviceEvent, RawDeviceEvent, TellStickController
from .const import (
    BACKEND_DUO,
    CONF_BACKEND,
    CONF_DEVICE_HOUSE,
    CONF_DEVICE_MODEL,
    CONF_DEVICE_NAME,
    CONF_DEVICE_PROTOCOL,
    CONF_DEVICE_TYPE,
    CONF_DEVICE_UNIT,
    CONF_DEVICES,
    DOMAIN,
    ENTRY_DEVICE_ID_MAP,
    ENTRY_TELLSTICK_CONTROLLER,
    GENERIC_RF_TYPE_SWITCH,
    PROTOCOL_GENERIC_RF,
    SIGNAL_EVENT,
    SIGNAL_LX_CODES_UPDATED,
    SIGNAL_NEW_DEVICE,
    TELLSTICK_TURNON,
    generic_rf_build_raw_command,
    luxorparts_build_raw_command,
    luxorparts_generate_codes,
)
from .entity import TellStickEntity
from .rf_protocol import async_setup_rf_protocol_entities

_LOGGER = logging.getLogger(__name__)

# Exact model names that map to a switch entity (not a dimmer/light).
# Uses exact set membership – "selflearning-dimmer" must NOT match here.
_SWITCH_MODELS = {
    "codeswitch",
    "selflearning-switch",
    "selflearning",  # raw RF event model for auto-discovered arctech devices
    "bell",
    "kp100",
    "ecosavers",
}

# Protocols that use UP/DOWN/STOP (not ON/OFF) — handled by cover.py instead.
# Source: ProtocolHasta.cpp and ProtocolBrateck.cpp — methods() returns
# TELLSTICK_UP | TELLSTICK_DOWN | TELLSTICK_STOP, not TELLSTICK_TURNON.
_COVER_PROTOCOLS = {"hasta", "brateck"}


def _is_switch(protocol: str, model: str, device_cfg: dict | None = None) -> bool:
    """Check if a device should be a switch entity."""
    if protocol.lower() in _COVER_PROTOCOLS:
        return False
    if protocol.lower() == PROTOCOL_GENERIC_RF:
        # For Generic RF devices, check device_type
        # Default to switch for backward compatibility with existing devices
        if device_cfg:
            device_type = device_cfg.get(CONF_DEVICE_TYPE, GENERIC_RF_TYPE_SWITCH)
            return device_type == GENERIC_RF_TYPE_SWITCH
        return True  # Backward compat: assume switch if no device_cfg
    base = model.split(":")[0].lower() if ":" in model else model.lower()
    return base in _SWITCH_MODELS


def _is_dimmer_model(model: str) -> bool:
    """Return True if *model* is a dimmer model (light, not switch)."""
    base = model.split(":")[0].lower() if ":" in model else model.lower()
    return base == "selflearning-dimmer"


def _remove_stale_switch(
    ent_reg: er.EntityRegistry, entry_id: str, device_uid: str
) -> None:
    """Remove a stale switch entity for a device that is now a dimmer/light.

    When a device is (re-)added as a dimmer, any previously auto-discovered
    switch entity for the same UID must be removed from the entity registry.
    Without this cleanup the old switch persists alongside the new light,
    leaving the user with a broken switch entity and no dimmer controls.
    """
    unique_id = f"{entry_id}_{device_uid}"
    entity_id = ent_reg.async_get_entity_id("switch", DOMAIN, unique_id)
    if entity_id is not None:
        _LOGGER.info(
            "Removing stale switch entity %s for dimmer device %s",
            entity_id,
            device_uid,
        )
        ent_reg.async_remove(entity_id)


def _claim_entity_enabled(
    ent_reg: er.EntityRegistry,
    entry: ConfigEntry,
    device_uid: str,
    name: str,
) -> None:
    """Register this device's switch as enabled before it is added.

    Home Assistant registers an entity of a config entry whose
    ``pref_disable_new_entities`` is set as ``disabled_by=integration``.  Such
    an entity never enters the state machine, so a device added while that
    preference is on would silently never appear.  Claiming the registry entry
    with ``disabled_by=None`` keeps it enabled, and an entry left disabled by
    an earlier build is switched back on.
    """
    unique_id = f"{entry.entry_id}_{device_uid}"
    entity_id = ent_reg.async_get_entity_id("switch", DOMAIN, unique_id)
    if entity_id is None:
        ent_reg.async_get_or_create(
            "switch",
            DOMAIN,
            unique_id,
            config_entry=entry,
            disabled_by=None,
            suggested_object_id=slugify(name),
        )
        return
    registry_entry = ent_reg.async_get(entity_id)
    if (
        registry_entry is not None
        and registry_entry.disabled_by is er.RegistryEntryDisabler.INTEGRATION
    ):
        _LOGGER.info("Re-enabling disabled switch %s", entity_id)
        ent_reg.async_update_entity(entity_id, disabled_by=None)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up TellStick switch entities."""
    entry_data = hass.data[DOMAIN][entry.entry_id]
    controller: TellStickController = entry_data[ENTRY_TELLSTICK_CONTROLLER]
    device_id_map: dict[str, Any] = entry_data.get(ENTRY_DEVICE_ID_MAP, {})
    new_device_signal = SIGNAL_NEW_DEVICE.format(entry.entry_id)
    backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)
    manufacturer = "TellStick Net/ZNet" if backend != BACKEND_DUO else "TellStick Duo"

    known: set[str] = set()

    # Pre-create entities for stored (manually-added) switch devices
    ent_reg = er.async_get(hass)
    stored_entities: list[TellStickSwitch] = []
    for device_uid, device_cfg in entry.options.get(CONF_DEVICES, {}).items():
        protocol = device_cfg.get(CONF_DEVICE_PROTOCOL, "")
        model = device_cfg.get(CONF_DEVICE_MODEL, "")
        if not _is_switch(protocol, model, device_cfg):
            # If the stored model is a dimmer, clean up any stale switch
            # entity from before the model was changed.
            if _is_dimmer_model(model):
                _remove_stale_switch(ent_reg, entry.entry_id, device_uid)
            continue
        known.add(device_uid)
        _claim_entity_enabled(
            ent_reg,
            entry,
            device_uid,
            device_cfg.get(CONF_DEVICE_NAME, f"TellStick {device_uid}"),
        )
        stored_entities.append(
            TellStickSwitch(
                entry_id=entry.entry_id,
                device_uid=device_uid,
                name=device_cfg.get(CONF_DEVICE_NAME, f"TellStick {device_uid}"),
                protocol=protocol,
                model=model,
                controller=controller,
                device_id=device_id_map.get(device_uid),
                house=device_cfg.get(CONF_DEVICE_HOUSE, ""),
                unit=device_cfg.get(CONF_DEVICE_UNIT, ""),
                manufacturer=manufacturer,
                group_uid=device_cfg.get("group_uid") or None,
                timings_on=device_cfg.get("timings_on"),
                timings_off=device_cfg.get("timings_off"),
                repeat_count=device_cfg.get("repeat_count", 10),
                codes=device_cfg.get("codes"),
            )
        )
    if stored_entities:
        async_add_entities(stored_entities)

    @callback
    def _async_new_device(event: Any) -> None:
        if not isinstance(event, RawDeviceEvent):
            return
        params = event.params
        protocol = params.get("protocol", "")
        model = params.get("model", "")
        uid = event.device_id
        if not uid:
            return
        if uid in known:
            # Guard: if the entity was deleted in this session without a
            # reload (delete + re-add same session), `uid` stays in `known`
            # but the entity is gone from the registry.  Check and allow
            # re-creation.  Issue #33.
            unique_id = f"{entry.entry_id}_{uid}"
            if er.async_get(hass).async_get_entity_id("switch", DOMAIN, unique_id) is not None:
                return  # entity still active — skip duplicate
            known.discard(uid)  # entity was deleted — fall through to create
        # Determine the catalog model for the type check.  Three sources,
        # in priority order:
        #   1. _catalog_model from the synthetic event (set by "Add device"
        #      flow — always correct and independent of entry.options timing)
        #   2. Stored catalog model from entry.options (correct after restart)
        #   3. RF event model (fallback — loses -dimmer/-switch distinction)
        stored = entry.options.get(CONF_DEVICES, {}).get(uid, {})
        check_model = (
            params.get("_catalog_model", "")
            or stored.get(CONF_DEVICE_MODEL, "")
            or model
        )
        if not _is_switch(protocol, check_model, stored):
            # Catalog/stored model says dimmer — clean up any stale switch.
            if _is_dimmer_model(check_model):
                _remove_stale_switch(ent_reg, entry.entry_id, uid)
            return
        known.add(uid)
        name = stored.get(CONF_DEVICE_NAME) or f"TellStick {uid}"
        _claim_entity_enabled(ent_reg, entry, uid, name)
        entity = TellStickSwitch(
            entry_id=entry.entry_id,
            device_uid=uid,
            name=name,
            protocol=protocol,
            model=model,
            controller=controller,
            device_id=device_id_map.get(uid),
            house=params.get("house", ""),
            unit=params.get("unit", params.get("code", "")),
            manufacturer=manufacturer,
            group_uid=stored.get("group_uid") or None,
            timings_on=stored.get("timings_on"),
            timings_off=stored.get("timings_off"),
            repeat_count=stored.get("repeat_count", 10),
            codes=stored.get("codes"),
        )
        async_add_entities([entity])

    # Always listen for new device signals — manually added devices (via the
    # "Add device" button) dispatch this signal immediately, while auto-detected
    # devices are gated by automatic_add in __init__._handle_raw_event.
    entry.async_on_unload(
        async_dispatcher_connect(hass, new_device_signal, _async_new_device)
    )

    # RF-protocol devices (EV1527, PT2262, Hörmann, Marantec, Pilota Casa) are
    # switches too, but they cannot be a platform of their own: Home Assistant
    # resolves a config-entry platform name as an integration domain, so the
    # old "rf_protocol" platform failed with "Integration not found" and no
    # such entity was ever created.  They are created here instead.
    await async_setup_rf_protocol_entities(hass, entry, async_add_entities)


class TellStickSwitch(TellStickEntity, SwitchEntity):
    """Representation of a TellStick switch."""

    def __init__(
        self,
        entry_id: str,
        device_uid: str,
        name: str,
        protocol: str,
        model: str,
        controller: TellStickController,
        device_id: Any = None,
        house: str = "",
        unit: str = "",
        manufacturer: str = "",
        group_uid: str | None = None,
        timings_on: list[int] | None = None,
        timings_off: list[int] | None = None,
        repeat_count: int = 10,
        codes: dict[str, Any] | None = None,
    ) -> None:
        """Initialize a TellStick switch."""
        super().__init__(
            entry_id=entry_id,
            device_uid=device_uid,
            name=name,
            protocol=protocol,
            model=model,
            house=house,
            unit=unit,
            manufacturer=manufacturer,
            group_uid=group_uid,
        )
        self._controller = controller
        self._telldusd_device_id = device_id
        self._attr_is_on = False
        # Generic RF: stored pulse timings and repeat count
        self._timings_on: list[int] | None = timings_on
        self._timings_off: list[int] | None = timings_off
        self._repeat_count: int = repeat_count
        # A Luxorparts code learned from a remote: the exact code to replay,
        # because a learned device has no house/unit to generate one from.
        self._lx_codes: dict[str, Any] = dict(codes or {})
        # Generic RF switches have no state feedback — assumed state
        if protocol == PROTOCOL_GENERIC_RF:
            self._attr_assumed_state = True

    async def async_added_to_hass(self) -> None:
        """Restore state and subscribe to events."""
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) is not None:
            self._attr_is_on = last.state == "on"

        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_EVENT.format(self._entry_id),
                self._handle_event,
            )
        )
        if self._protocol == "luxorparts":
            self.async_on_remove(
                async_dispatcher_connect(
                    self.hass, SIGNAL_LX_CODES_UPDATED, self._handle_lx_codes
                )
            )

    @callback
    def _handle_lx_codes(self, payload: dict[str, Any]) -> None:
        """Take on a newly learned button without rebuilding the entry."""
        if payload.get("uid") != self._device_uid:
            return
        self._lx_codes = dict(payload.get("codes") or {})
        _LOGGER.info(
            "LX codes: %s now has %s", self._device_uid, sorted(self._lx_codes)
        )

    @callback
    def _handle_event(self, event: Any) -> None:
        """Update state from incoming event."""
        if isinstance(event, DeviceEvent) and self._telldusd_device_id is not None:
            if event.device_id != self._telldusd_device_id:
                return
            self._attr_is_on = event.method == TELLSTICK_TURNON
            self.async_write_ha_state()
            return

        if isinstance(event, RawDeviceEvent):
            if event.device_id != self._device_uid:
                return
            method = event.params.get("method", "")
            self._attr_is_on = method == "turnon"
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the switch on."""
        _LOGGER.debug(
            "turn_on: uid=%s controller=%s device_id=%r",
            self._device_uid, type(self._controller).__name__, self._telldusd_device_id,
        )
        raw_sent = False
        if self._protocol == PROTOCOL_GENERIC_RF and hasattr(self._controller, "send_raw_command"):
            await self._send_generic_rf_raw("on")
            raw_sent = True
        elif self._protocol == "luxorparts" and hasattr(self._controller, "send_raw_command"):
            await self._send_luxorparts_raw("on")
            raw_sent = True
        elif self._telldusd_device_id is not None:
            await self._controller.turn_on(self._telldusd_device_id)
        else:
            _LOGGER.warning(
                "Cannot send on command for %s: no telldusd device ID (UID mismatch?)",
                self._device_uid,
            )
        self._attr_is_on = True
        self.async_write_ha_state()
        # A raw protocol already mirrored itself (the pulse train is the whole
        # command); the per-device dispatch cannot carry those frames.
        if not raw_sent:
            await self._async_mirror_command("turn_on")

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the switch off."""
        _LOGGER.debug(
            "turn_off: uid=%s controller=%s device_id=%r",
            self._device_uid, type(self._controller).__name__, self._telldusd_device_id,
        )
        raw_sent = False
        if self._protocol == PROTOCOL_GENERIC_RF and hasattr(self._controller, "send_raw_command"):
            await self._send_generic_rf_raw("off")
            raw_sent = True
        elif self._protocol == "luxorparts" and hasattr(self._controller, "send_raw_command"):
            await self._send_luxorparts_raw("off")
            raw_sent = True
        elif self._telldusd_device_id is not None:
            await self._controller.turn_off(self._telldusd_device_id)
        else:
            _LOGGER.warning(
                "Cannot send off command for %s: no telldusd device ID (UID mismatch?)",
                self._device_uid,
            )
        self._attr_is_on = False
        self.async_write_ha_state()
        if not raw_sent:
            await self._async_mirror_command("turn_off")

    async def _send_luxorparts_raw(self, action: str) -> None:
        """Send raw Luxorparts pulse data via tdSendRawCommand (Duo path).

        Bypasses telldusd protocol registration entirely — sends the raw
        OOK-PWM pulse train directly to the TellStick hardware.
        """
        # Extract variant suffix (e.g. "selflearning-switch:lx_live" → "lx_live")
        variant = self._model.split(":", 1)[1] if ":" in self._model else ""
        codes = dict(self._lx_codes)
        if not codes:
            try:
                house_int = int(self._house) if self._house else 0
                unit_int = int(self._unit) if self._unit else 0
            except (TypeError, ValueError):
                _LOGGER.warning(
                    "LX raw TX: invalid house=%r unit=%r", self._house, self._unit,
                )
                return
            codes = luxorparts_generate_codes(house_int, unit_int)

        code = codes.get(action)
        if code is None:
            _LOGGER.warning("LX raw TX: no code for action=%s", action)
            return

        raw_cmd = luxorparts_build_raw_command(code, variant)
        _LOGGER.info(
            "LX raw TX: uid=%s variant=%s action=%s code=0x%x bytes=%d",
            self._device_uid, variant, action, code, len(raw_cmd),
        )
        try:
            result = await self._controller.send_raw_command(raw_cmd)
        except HomeAssistantError as err:
            # A hub that only receives has no transmitter to send through; the
            # entity still follows what it hears, so a send that cannot happen
            # must not turn a state change into a service error.
            _LOGGER.warning(
                "LX raw TX: %s could not be sent (%s)", self._device_uid, err
            )
            return
        # telldusd waits only ~25 ms for firmware ACK, but RF transmission
        # takes ~400+ ms.  Result -5 (TELLSTICK_ERROR_COMMUNICATION) means
        # the ACK timed out — the hardware still transmits successfully.
        if result == -5:
            _LOGGER.info(
                "LX raw TX: ACK timeout (expected for long TX), hardware should still transmit"
            )
        elif result != 0:
            _LOGGER.warning("LX raw TX failed: result=%d", result)
        else:
            _LOGGER.info("LX raw TX success: result=%d", result)

        await self._async_mirror_raw(raw_cmd)

    async def _send_generic_rf_raw(self, action: str) -> None:
        """Send a Generic RF raw OOK pulse command via tdSendRawCommand (Duo path).

        Converts stored µs timings → TellStick firmware tick bytes and sends
        the raw command using the same ``P\\x02 R<n> S<data>+`` format as Luxorparts.

        If no OFF timings are stored, the ON timings are used for both actions
        (common for remotes with a single toggle button).
        """
        if action == "off" and self._timings_off:
            timings = self._timings_off
        elif self._timings_on:
            timings = self._timings_on
        else:
            _LOGGER.warning(
                "Generic RF raw TX: no timings stored for %s action=%s",
                self._device_uid, action,
            )
            return

        raw_cmd = generic_rf_build_raw_command(timings, self._repeat_count)
        _LOGGER.info(
            "Generic RF raw TX: uid=%s action=%s timings=%d bytes=%d",
            self._device_uid, action, len(timings), len(raw_cmd),
        )
        # An RF transmitter takes true µs timings, so a long gap in a recorded
        # or imported code survives instead of being clamped to 2550 µs.
        if getattr(self._controller, "supports_raw_timings", False):
            result = await self._controller.send_timings(timings, self._repeat_count)
        else:
            result = await self._controller.send_raw_command(raw_cmd)
        if result == -5:
            _LOGGER.info(
                "Generic RF raw TX: ACK timeout (expected for long TX), hardware should still transmit"
            )
        elif result != 0:
            _LOGGER.warning("Generic RF raw TX failed: result=%d uid=%s", result, self._device_uid)
        else:
            _LOGGER.info("Generic RF raw TX success: result=%d uid=%s", result, self._device_uid)

        await self._async_mirror_raw(raw_cmd)
