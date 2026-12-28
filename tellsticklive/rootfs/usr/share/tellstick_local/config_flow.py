"""Config flow for TellStick Local integration."""
from __future__ import annotations

import asyncio
import logging
import os
import secrets
import time
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback

try:
    from homeassistant.config_entries import (
        ConfigSubentryFlow,
        SubentryFlowResult,
    )
except ImportError:
    ConfigSubentryFlow = None  # type: ignore[assignment,misc]
    SubentryFlowResult = dict  # type: ignore[assignment,misc]
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    selector,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send
if TYPE_CHECKING:
    from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo
from homeassistant.helpers.service_info.hassio import HassioServiceInfo
from homeassistant.const import CONF_HOST
from homeassistant.data_entry_flow import FlowResult

from .client import RawDeviceEvent, SensorEvent, TellStickController
from .tuya_curtain import BRAND_CATALOG_LABEL, PROTOCOL_CATALOG_LABEL
from .const import (
    BACKEND_DUO,
    BACKEND_NET,
    BACKEND_RF,
    CONF_AUTOMATIC_ADD,
    CONF_BACKEND,
    CONF_COMMAND_PORT,
    CONF_DETECT_SARTANO,
    CONF_DEVICE_ENCODING,
    CONF_DEVICE_HOUSE,
    CONF_DEVICE_MODEL,
    CONF_DEVICE_NAME,
    CONF_DEVICE_PROTOCOL,
    CONF_DEVICE_TYPE,
    CONF_DEVICE_UNIT,
    CONF_DEVICES,
    CONF_EVENT_PORT,
    CONF_IGNORED_UIDS,
    CONF_LX_LEARNED,
    CONF_MIRROR_OF,
    CONF_RF_RECEIVERS,
    CONF_RF_TRANSMITTER,
    DEFAULT_AUTOMATIC_ADD,
    DEFAULT_COMMAND_PORT,
    DEFAULT_DETECT_SARTANO,
    DEFAULT_EVENT_PORT,
    DEFAULT_HOST,
    DEVICE_CATALOG_LABELS,
    DEVICE_CATALOG_MAP,
    DOMAIN,
    ENCODING_NATIVE,
    ENCODING_NATIVE_NOFIX,
    ENCODING_RAW,
    ENTRY_DEVICE_ID_MAP,
    ENTRY_MIRRORS,
    ENTRY_RECEIVER_LISTENER,
    ENTRY_TELLSTICK_CONTROLLER,
    GENERIC_RF_TYPE_COVER,
    GENERIC_RF_TYPE_LIGHT,
    GENERIC_RF_TYPE_SWITCH,
    LX_LEARN_LABEL,
    LX_LEARNED_MODEL,
    PROTOCOL_GENERIC_RF,
    PROTOCOL_MODEL_LABELS,
    PROTOCOL_MODEL_MAP,
    PROTOCOL_NATIVE_LABELS,
    PROTOCOL_NATIVE_MAP,
    PROTOCOL_RAW_LABELS,
    PROTOCOL_RAW_MAP,
    SENSOR_TYPE_NAMES,
    SIGNAL_LX_CODES_UPDATED,
    SIGNAL_NEW_DEVICE,
    WIDGET_PARAMS,
    build_device_uid,
    convert_flex_decoder_params,
    decode_triq_url,
    luxorparts_build_raw_command,
    parse_rtl433_pulse_analysis,
    luxorparts_generate_codes,
    luxorparts_learned_uid,
    luxorparts_picker_pairs,
    normalize_rf_model,
)
from .rf_codes import parse_raw_timings
from .rf_protocols_devices import (
    PROTOCOL_SPECS,
    RF_PROTOCOL_DEVICE,
    RF_PROTOCOL_UID_PREFIX,
    clean_params,
    default_params,
    validate_device,
)
from .rf_transport import (
    async_list_receivers,
    async_list_transmitters,
    transmitter_config_entry,
)
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    TextSelector,
    TextSelectorConfig,
)

SUBENTRY_TYPE_DEVICE = "device"

# Menu labels for the two RF entries that are not in the protocol catalogue.
GENERIC_RF_IMPORT_LABEL = "Generic RF — import a .sub / RAW code (no recording)"
RF_PROTOCOLS_LABEL = (
    "RF protocol device — EV1527, PT2262, Hörmann, Marantec, Pilota Casa"
)


def _rf_code_selector() -> TextSelector:
    """Return the multiline field used to paste a code file."""
    return TextSelector(TextSelectorConfig(multiline=True))

_LOGGER = logging.getLogger(__name__)

# Prefix used in the discovery dropdown to distinguish "Add to device"
# selections from "Replace device" selections.
_GROUP_PREFIX = "group_"

# Seconds a Luxorparts code captured on a receiver stays available to the
# learn form.  Long enough to press and walk back, short enough that last
# week's press cannot be turned into a device by accident.
_LX_LEARN_WINDOW = 300.0


def _normalize_mac(mac: str) -> str:
    """Return MAC address as uppercase hex without colons (e.g. 'ACCA5401E27A').

    Accepts both 'AC:CA:54:01:E2:7A' (DHCP) and 'ACCA5401E27A' (UDP discovery).
    """
    return mac.replace(":", "").upper()

STEP_USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST, default=DEFAULT_HOST): str,
        vol.Required(CONF_COMMAND_PORT, default=DEFAULT_COMMAND_PORT): vol.All(
            int, vol.Range(min=1, max=65535)
        ),
        vol.Required(CONF_EVENT_PORT, default=DEFAULT_EVENT_PORT): vol.All(
            int, vol.Range(min=1, max=65535)
        ),
    }
)


def _rf_identity(protocol: str, house: Any, unit: Any) -> tuple[str, str, str]:
    """Return the RF identity that decides which device a signal triggers."""
    return (
        str(protocol).strip().lower(),
        str(house).strip().upper(),
        str(unit).strip(),
    )


def _used_rf_identities(
    existing_devices: dict[str, Any], protocol: str
) -> set[tuple[str, str]]:
    """Return ``(house, unit)`` pairs already used by stored devices of *protocol*."""
    wanted = _rf_identity(protocol, "", "")[0]
    used: set[tuple[str, str]] = set()
    for cfg in existing_devices.values():
        if "sensor_id" in cfg:
            continue  # sensors have no house/unit
        if str(cfg.get(CONF_DEVICE_PROTOCOL, "")).strip().lower() != wanted:
            continue
        used.add(
            _rf_identity("", cfg.get(CONF_DEVICE_HOUSE, ""), cfg.get(CONF_DEVICE_UNIT, ""))[1:]
        )
    return used


def _conflicting_devices(
    existing_devices: dict[str, Any], protocol: str, house: Any, unit: Any
) -> list[tuple[str, str]]:
    """Return stored devices that the same RF signal would trigger.

    Two devices share a signal when they speak the same protocol and use the
    same house/unit (the vendor suffix after ``:`` does not change the code).
    """
    wanted = _rf_identity(protocol, house, unit)
    hits: list[tuple[str, str]] = []
    for uid, cfg in existing_devices.items():
        if "sensor_id" in cfg:
            continue
        if (
            _rf_identity(
                cfg.get(CONF_DEVICE_PROTOCOL, ""),
                cfg.get(CONF_DEVICE_HOUSE, ""),
                cfg.get(CONF_DEVICE_UNIT, ""),
            )
            == wanted
        ):
            hits.append((uid, str(cfg.get(CONF_DEVICE_NAME, uid))))
    return hits


def _unique_device_uid(
    base_uid: str,
    existing_devices: dict[str, Any],
    ignore: str | None = None,
) -> str:
    """Return *base_uid*, or the first free ``_2`` / ``_3``… variant of it.

    The stored device key is protocol + model + house + unit, so a second
    device on the same RF code (the "Add it anyway" choice) would reuse the
    first device's key and overwrite it.  Suffixing keeps both devices; the
    house/unit stored on each one — and therefore the signal sent — stays the
    same.  *ignore* is the device being edited, which may keep its own key.
    """

    def _free(candidate: str) -> bool:
        return candidate not in existing_devices or candidate == ignore

    if _free(base_uid):
        return base_uid
    index = 2
    while not _free(f"{base_uid}_{index}"):
        index += 1
    return f"{base_uid}_{index}"


def _next_free_params(
    fields: list[dict], existing_devices: dict[str, Any], protocol: str
) -> dict[str, Any]:
    """Return the first house/unit combination not used by an existing device.

    The first numeric field is the address (house/system/code) and the second
    one, when present, is the unit.  Values are taken from the stored devices,
    so a newly added device starts on a code that cannot trigger an old one.
    """
    used = _used_rf_identities(existing_devices, protocol)
    address_specs = [s for s in fields if s["type"] in ("int", "letter")]
    if not address_specs:
        # Sartano/brateck codes are short digit strings, not numbers, but they
        # can still start on the next code no stored device uses.
        code_spec = next(
            (s for s in fields if s["name"] == "code" and s["type"] == "str"),
            None,
        )
        result: dict[str, Any] = {}
        default_code = str(code_spec.get("default", "")) if code_spec else ""
        if default_code.isdigit():
            taken = {pair[0] for pair in used}
            width = len(default_code)
            base = int(default_code)
            for step in range(len(taken) + 1):
                candidate = str((base + step) % (10**width)).zfill(width)
                if candidate not in taken:
                    result["code"] = candidate
                    break
        return result
    address = address_specs[0]
    unit = next(
        (s for s in address_specs if s["name"] in ("unit", "units")), None
    )
    # Walk the address space lazily.  Widget 8 (arctech selflearning) spans
    # 1..67 108 863, and materialising that as a list cost ~2.6 GB and ~5 s on
    # the event loop every time the parameter form was built — enough for the
    # Supervisor to see an unresponsive Core and SIGKILL it (issue #131).  At
    # most ``len(used) + 1`` houses can be taken, so the loop below finds the
    # first free combination after a handful of steps.
    if address["type"] == "letter":
        addresses: Any = (
            chr(c) for c in range(ord(address["min"]), ord(address["max"]) + 1)
        )
    else:
        addresses = range(address["min"], address["max"] + 1)
    # The unit axis gets the same treatment: a ``range`` can be walked again
    # for every house candidate, so no widget spec — however wide — can put a
    # list of codes in memory here (the widest unit span today is 126).
    units: Any = (
        range(unit["min"], unit["max"] + 1) if unit is not None else [None]
    )

    for house in addresses:
        house_key = str(house).strip().upper()
        for unit_value in units:
            if unit_value is None:
                if not any(pair[0] == house_key for pair in used):
                    return {address["name"]: house}
            elif (house_key, str(unit_value).strip()) not in used:
                return {address["name"]: house, unit["name"]: unit_value}
    return {address["name"]: address.get("default", address["min"])}


HOUSE_FIELD_MIN = 1
HOUSE_FIELD_MAX = 999999999


def _house_spec(widget: int) -> dict | None:
    """Return the house field spec for a widget, or None if it has none."""
    for spec in WIDGET_PARAMS.get(widget, []):
        if spec["name"] == "house":
            return spec
    return None


def _house_range_text(widget: int) -> str:
    """Return the house range helper text for a widget, or an empty string."""
    spec = _house_spec(widget)
    if spec is None or spec.get("type") not in ("int", "letter"):
        return ""
    return f"{spec['min']} to {spec['max']}"


def _validate_house_code(protocol: str, widget: int, value: Any) -> list[str]:
    """Return plain error keys for a house code outside the widget range.

    The real min/max comes from WIDGET_PARAMS. The generic message comes
    first, then a protocol hint for comen or arctech self-learning.
    """
    spec = _house_spec(widget)
    if spec is None or spec.get("type") != "int":
        return []
    try:
        house = int(float(value))
    except (TypeError, ValueError):
        return ["house_out_of_range"]
    if spec["min"] <= house <= spec["max"]:
        return []
    errors = ["house_out_of_range"]
    if house > spec["max"]:
        if protocol == "comen":
            errors.append("comen_too_large")
        elif protocol == "arctech" and widget == 8:
            errors.append("arctech_too_large")
    return errors


def _build_params_schema(
    widget: int,
    existing_devices: dict[str, Any] | None = None,
    protocol: str = "",
    model: str = "",
    prefill: dict[str, Any] | None = None,
) -> vol.Schema:
    """Build the parameter form for a widget.

    The house code is a number box with a wide range; the handler checks the
    real per-protocol range from WIDGET_PARAMS. Other numeric fields are
    sliders. Address and unit fields start at the first combination no stored
    device of the same protocol uses, so adding a device never collides by
    accident. *prefill* keeps the values the user just submitted when they go
    back to change a code after the duplicate warning.
    """
    fields = WIDGET_PARAMS[widget]
    devices = existing_devices or {}
    submitted = prefill or {}
    defaults = _next_free_params(fields, devices, protocol)

    def _submitted_int(spec: dict) -> int | None:
        if spec["name"] not in submitted:
            return None
        try:
            return int(float(submitted[spec["name"]]))
        except (TypeError, ValueError):
            return None

    schema_dict: dict[Any, Any] = {}
    for spec in fields:
        name = spec["name"]
        ptype = spec["type"]
        default = defaults.get(name, spec.get("default"))

        if ptype == "int":
            value = _submitted_int(spec)
            default = value if value is not None else int(default)
            if name == "house":
                schema_dict[vol.Required(name, default=default)] = (
                    selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=HOUSE_FIELD_MIN,
                            max=HOUSE_FIELD_MAX,
                            step=1,
                            mode=selector.NumberSelectorMode.BOX,
                        )
                    )
                )
            else:
                schema_dict[vol.Required(name, default=default)] = (
                    selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=spec["min"],
                            max=spec["max"],
                            step=1,
                            mode=selector.NumberSelectorMode.SLIDER,
                        )
                    )
                )
        elif ptype == "letter":
            # A–P is a choice, not a quantity: a number slider here showed
            # "1..16" where the device expects "A..P", which is how codes got
            # submitted on the wrong house.  Keep the letters themselves.
            letters = [
                chr(c) for c in range(ord(spec["min"]), ord(spec["max"]) + 1)
            ]
            if name in submitted:
                value = _letter_param(spec, submitted[name])
            else:
                value = str(default).strip().upper()
            if value not in letters:
                value = letters[0]
            schema_dict[vol.Required(name, default=value)] = (
                selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=letters,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                )
            )
        elif ptype == "slider":
            value = _submitted_int(spec)
            if value is None:
                # First pair on this path that no stored device uses yet.
                used = _used_rf_identities(devices, protocol)
                value = int(spec.get("default", spec["min"]))
                for index, (lpd, channel) in enumerate(
                    luxorparts_picker_pairs(model), 1
                ):
                    if (str(lpd), str(channel)) not in used:
                        value = index
                        break
            schema_dict[vol.Required(name, default=value)] = (
                selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=spec["min"],
                        max=spec["max"],
                        step=1,
                        mode=selector.NumberSelectorMode.SLIDER,
                    )
                )
            )
        elif ptype == "str":
            default = submitted.get(name, default)
            schema_dict[vol.Required(name, default=default)] = str
        elif ptype == "bool":
            default = submitted.get(name, default)
            schema_dict[vol.Required(name, default=default)] = bool

    return vol.Schema(schema_dict)


def _letter_param(spec: dict, raw: Any) -> str:
    """Return the letter behind a letter field's submitted value.

    The form offers the letters themselves (A–P for arctech code switch), but
    older builds and API clients sent the 1-based number the slider used, so
    that still maps to the same letter.
    """
    letters = [
        chr(c) for c in range(ord(spec["min"]), ord(spec["max"]) + 1)
    ]
    text = str(raw).strip().upper()
    if text in letters:
        return text
    try:
        index = int(float(text))
    except (TypeError, ValueError):
        return ""
    index = max(1, min(len(letters), index))
    return letters[index - 1]


def _luxorparts_params(
    model: str, params: dict[str, str]
) -> dict[str, str] | None:
    """Turn a Luxorparts path's slider value into house/unit parameters.

    Each path is one list of on/off pairs and the slider value is the 1-based
    entry in that list.  The pair behind it is stored as house = recorded LPD
    number and unit = channel, which is what ``luxorparts_generate_codes()``,
    the device UID and the send paths expect.  Returns ``None`` when the value
    is not on the list.
    """
    pairs = luxorparts_picker_pairs(model)
    try:
        index = int(float(params.get("pair", "")))
    except (TypeError, ValueError):
        return None
    if not 1 <= index <= len(pairs):
        return None
    lpd, channel = pairs[index - 1]
    return {"pair": str(index), "house": str(lpd), "unit": str(channel)}


def _extract_sensor_suffix(uid: str) -> str:
    """Extract the data-type suffix from a sensor UID.

    Sensor UIDs have format ``sensor_{sensor_id}_{suffix}`` where suffix
    is ``temperature`` or ``humidity``.  Returns ``"sensor"`` as fallback
    for unexpected formats.
    """
    parts = uid.split("_")
    suffix = parts[2] if len(parts) >= 3 else "sensor"
    return suffix if suffix in ("temperature", "humidity") else "sensor"


def _strip_sensor_suffix(name: str) -> str:
    """Strip a trailing type suffix from a sensor name.

    ``"Vinkällare temperature"`` → ``"Vinkällare"``.
    Returns the name unchanged if no known suffix is found.
    """
    for s in ("temperature", "humidity"):
        if name.lower().endswith(f" {s}"):
            return name[: -(len(s) + 1)]
    return name


def _build_device_label(
    uid: str, cfg: dict[str, Any], *, sensor_grouped: bool = False
) -> str:
    """Build a human-readable label for a device dropdown entry.

    When *sensor_grouped* is True, the label omits the data_type suffix
    because the dropdown shows one entry per physical sensor_id.
    """
    name = cfg.get(CONF_DEVICE_NAME, uid)
    protocol = cfg.get(CONF_DEVICE_PROTOCOL, "")
    model = cfg.get(CONF_DEVICE_MODEL, "")
    if uid.startswith("sensor_"):
        sensor_id = cfg.get("sensor_id", "")
        data_type = cfg.get("data_type")
        type_str = (
            SENSOR_TYPE_NAMES.get(data_type, "")
            if data_type is not None
            else ""
        )
        if sensor_grouped:
            # Strip type suffix from name for grouped display
            name = _strip_sensor_suffix(name)
            detail = f"sensor {sensor_id}" if sensor_id else f"{protocol}/{model}"
        elif sensor_id and type_str:
            detail = f"sensor {sensor_id} {type_str}"
        elif sensor_id:
            detail = f"sensor {sensor_id}"
        else:
            detail = f"{protocol}/{model}"
    else:
        house = cfg.get(CONF_DEVICE_HOUSE, "")
        unit = cfg.get(CONF_DEVICE_UNIT, "")
        detail = f"{protocol}/{model}" if model else protocol
        if house:
            detail += f" house:{house}"
        if unit:
            detail += f" unit:{unit}"
    return f"{name} ({detail})" if detail else name


@callback
def _migrate_device_uid(
    hass: HomeAssistant,
    entry: ConfigEntry,
    old_uid: str,
    new_uid: str,
    new_cfg: dict[str, Any],
) -> dict[str, Any]:
    """Migrate a device from old_uid to new_uid, preserving entity/history.

    Updates entity registry, device registry, and runtime maps.
    Returns the updated options dict (caller must save it).
    """
    entry_id = entry.entry_id

    # Update entity registry unique_id
    ent_reg = er.async_get(hass)
    for entity_entry in er.async_entries_for_config_entry(ent_reg, entry_id):
        if entity_entry.unique_id == f"{entry_id}_{old_uid}":
            ent_reg.async_update_entity(
                entity_entry.entity_id,
                new_unique_id=f"{entry_id}_{new_uid}",
            )

    # Update device registry identifiers.
    # Sensors use a shared device identifier: sensor_{sensor_id} (no type
    # suffix).  Temperature + humidity entities share one HA device.
    dev_reg = dr.async_get(hass)
    if old_uid.startswith("sensor_"):
        old_parts = old_uid.split("_")
        new_parts = new_uid.split("_")
        old_dev_key = f"sensor_{old_parts[1]}" if len(old_parts) >= 2 else old_uid
        new_dev_key = f"sensor_{new_parts[1]}" if len(new_parts) >= 2 else new_uid
    else:
        old_dev_key = old_uid
        new_dev_key = new_uid

    device_entry = dev_reg.async_get_device(
        identifiers={(DOMAIN, f"{entry_id}_{old_dev_key}")}
    )
    if device_entry:
        dev_reg.async_update_device(
            device_entry.id,
            new_identifiers={(DOMAIN, f"{entry_id}_{new_dev_key}")},
        )

    # Update runtime maps
    entry_data = hass.data.get(DOMAIN, {}).get(entry_id, {})
    device_id_map: dict[str, int] = entry_data.get(ENTRY_DEVICE_ID_MAP, {})
    if old_uid in device_id_map:
        device_id_map[new_uid] = device_id_map.pop(old_uid)
    discovered: set[str] = entry_data.get("_discovered_uids", set())
    discovered.discard(old_uid)
    discovered.add(new_uid)

    # Build updated options
    devices = dict(entry.options.get(CONF_DEVICES, {}))
    devices.pop(old_uid, None)
    devices[new_uid] = new_cfg
    new_options = dict(entry.options)
    new_options[CONF_DEVICES] = devices
    return new_options


@callback
def _migrate_sensor_companion(
    hass: HomeAssistant,
    entry: ConfigEntry,
    old_sensor_id: str,
    new_sensor_id: str,
    primary_suffix: str,
    new_options: dict[str, Any],
) -> dict[str, Any]:
    """Migrate the companion sensor entity (temp↔hum) for a sensor pair.

    When a temperature sensor is migrated, this also migrates the
    corresponding humidity entity (and vice versa), so both entities
    move atomically to the new sensor_id.

    ``new_options`` must already contain the primary migration's changes
    (from ``_migrate_device_uid``).  Returns the further-updated options.
    """
    entry_id = entry.entry_id
    devices = new_options.get(CONF_DEVICES, {})

    # Find companion suffixes that have stored entries
    companions = [
        s for s in ("temperature", "humidity")
        if s != primary_suffix and f"sensor_{old_sensor_id}_{s}" in devices
    ]
    if not companions:
        return new_options

    ent_reg = er.async_get(hass)
    entry_data = hass.data.get(DOMAIN, {}).get(entry_id, {})
    discovered: set[str] = entry_data.get("_discovered_uids", set())

    for comp_suffix in companions:
        comp_old_uid = f"sensor_{old_sensor_id}_{comp_suffix}"
        comp_new_uid = f"sensor_{new_sensor_id}_{comp_suffix}"

        # Update companion entity unique_id in the entity registry.
        # If the update fails (e.g. new unique_id already exists),
        # remove the orphaned old entity to prevent "unavailable" ghosts.
        for ent in er.async_entries_for_config_entry(ent_reg, entry_id):
            if ent.unique_id == f"{entry_id}_{comp_old_uid}":
                try:
                    ent_reg.async_update_entity(
                        ent.entity_id,
                        new_unique_id=f"{entry_id}_{comp_new_uid}",
                    )
                except ValueError:
                    _LOGGER.warning(
                        "Companion entity %s: unique_id conflict, removing orphan",
                        ent.entity_id,
                    )
                    ent_reg.async_remove(ent.entity_id)
                break
        else:
            _LOGGER.debug(
                "Companion entity for %s not found in entity registry",
                comp_old_uid,
            )

        # Update companion in options (read from current new_options each time)
        cur_devices = new_options.get(CONF_DEVICES, {})
        comp_cfg = dict(cur_devices[comp_old_uid])
        comp_cfg["sensor_id"] = int(new_sensor_id)
        devs = dict(cur_devices)
        devs.pop(comp_old_uid, None)
        devs[comp_new_uid] = comp_cfg
        new_options = dict(new_options)
        new_options[CONF_DEVICES] = devs

        # Update discovered set — mark both old and new as handled so
        # pending discovery flows for the companion are suppressed.
        discovered.discard(comp_old_uid)
        discovered.add(comp_new_uid)
        # Also mark the sensor_id-level dedup key
        discovered.add(f"sensor_{new_sensor_id}")

    return new_options


async def _validate_connection(host: str, command_port: int, event_port: int) -> None:
    """Raise if we cannot reach the telldusd sockets."""
    ctrl = TellStickController(
        host=host, command_port=command_port, event_port=event_port
    )
    try:
        await asyncio.wait_for(ctrl.connect(), timeout=5)
    finally:
        await ctrl.disconnect()


def _is_hub_entry(entry: ConfigEntry) -> bool:
    """Return True only for a real TellStick hub entry (Duo or Net/ZNet).

    Home Assistant creates extra config entries in this domain that are not
    hubs: ignoring a discovered 433 MHz device leaves an entry with
    ``source=SOURCE_IGNORE`` and ``unique_id="rf_<device_uid>"``, and those
    carry no host.  Every hub entry stores ``CONF_HOST`` (``__init__`` reads it
    as a required key), so that is the discriminator.  Without this filter the
    "add as mirror" picker and the "move device" target list offered the
    user's devices as if they were TellSticks.
    """
    if entry.data.get(CONF_BACKEND) == BACKEND_RF:
        # An RF entry has no host; the transmitter entity is its hardware.
        return bool(entry.data.get(CONF_RF_TRANSMITTER))
    return bool(entry.data.get(CONF_HOST))


class TellStickLocalConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for TellStick Local."""

    VERSION = 1

    def __init__(self) -> None:
        """Init config flow."""
        self._host: str = DEFAULT_HOST
        self._command_port: int = DEFAULT_COMMAND_PORT
        self._event_port: int = DEFAULT_EVENT_PORT
        self._hassio_discovery: bool = False
        self._rf_discovery: dict[str, Any] = {}
        # Net/ZNet specific state
        self._net_mac: str = ""
        self._net_product: str = ""
        self._net_discovered: list[tuple[str, str, str]] = []  # (ip, mac, raw)
        # Pending entry data for mirror step (set before showing mirror_setup)
        self._pending_backend: str = ""
        self._pending_title: str = ""
        self._pending_data: dict[str, Any] = {}
        self._pending_options: dict[str, Any] = {}

    def _get_existing_primary_entries(self) -> list[ConfigEntry]:
        """Return existing non-mirror TellStick hub entries (any backend type)."""
        return [
            e
            for e in self._async_current_entries()
            if _is_hub_entry(e) and not e.data.get(CONF_MIRROR_OF)
        ]

    async def _async_create_or_mirror(
        self,
        title: str,
        data: dict[str, Any],
        options: dict[str, Any],
    ) -> FlowResult:
        """Create the entry directly or show the mirror step if primaries exist.

        When there are existing non-mirror TellStick entries, the user gets the
        option to set this new TellStick up as a mirror/range extender for one
        of them.  The primary and mirror can be different backend types (e.g.
        a Net/ZNet can mirror a Duo and vice versa).
        """
        primaries = self._get_existing_primary_entries()
        if not primaries:
            # No existing entries — create as standalone (no mirror option)
            return self.async_create_entry(
                title=title, data=data, options=options,
            )

        # Save pending entry data so mirror_setup can create the entry
        self._pending_title = title
        self._pending_data = data
        self._pending_options = options
        return await self.async_step_mirror_setup()

    async def async_step_mirror_setup(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask if this TellStick should be a mirror/range extender."""
        if user_input is not None:
            mirror_of = user_input.get(CONF_MIRROR_OF, "")
            if mirror_of and self._mirror_would_loop(mirror_of):
                return self._async_show_mirror_form(
                    errors={"mirror_of": "self_provided_transmitter"}
                )
            if mirror_of:
                # Set up as mirror — store mirror_of in entry data
                self._pending_data[CONF_MIRROR_OF] = mirror_of
                primary = self.hass.config_entries.async_get_entry(mirror_of)
                primary_title = primary.title if primary else mirror_of
                return self.async_create_entry(
                    title=f"{self._pending_title} (mirror of {primary_title})",
                    data=self._pending_data,
                    options={},  # mirrors don't store devices
                )
            # Standalone — create without mirror_of
            return self.async_create_entry(
                title=self._pending_title,
                data=self._pending_data,
                options=self._pending_options,
            )

        return self._async_show_mirror_form()

    def _mirror_would_loop(self, mirror_of: str) -> bool:
        """True when this RF entry would send through the entry it mirrors.

        The radio_frequency provider transmits and mirrors every frame, so a
        mirror on the primary's own transmitter would keep feeding itself.
        """
        if self._pending_data.get(CONF_BACKEND) != BACKEND_RF:
            return False
        transmitter = self._pending_data.get(CONF_RF_TRANSMITTER, "")
        return transmitter_config_entry(self.hass, transmitter) == mirror_of

    def _async_show_mirror_form(
        self, errors: dict[str, str] | None = None
    ) -> FlowResult:
        """Render the mirror picker, optionally with an error."""
        primaries = self._get_existing_primary_entries()
        mirror_options: dict[str, str] = {"": "— No, set up as standalone —"}
        for entry in primaries:
            mirror_options[entry.entry_id] = entry.title
        return self.async_show_form(
            step_id="mirror_setup",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_MIRROR_OF, default=""): vol.In(
                        mirror_options
                    ),
                }
            ),
            errors=errors,
        )

    async def async_step_hassio(
        self, discovery_info: HassioServiceInfo
    ) -> FlowResult:
        """Handle discovery by the Supervisor (app installed → HA auto-offers setup)."""
        # discovery_info.slug is the HAOS Supervisor internal hostname
        # (e.g. "e9305338-tellsticklive" for custom-repo apps).
        slug = discovery_info.slug

        # Use a stable slug:port unique_id rather than discovery_info.uuid.
        # The Supervisor UUID can change when the add-on is reinstalled or
        # updated, which previously caused a *new* Duo entry to be created
        # alongside the existing (possibly disabled) one — the old entry with
        # all stored devices became orphaned and effectively disappeared.
        await self.async_set_unique_id(f"{slug}:{DEFAULT_COMMAND_PORT}")
        self._abort_if_unique_id_configured()

        # Fallback: also check by host for entries created before this change
        # (those used discovery_info.uuid as unique_id, so the set_unique_id
        # check above won't find them).  Abort if any Duo entry for this slug
        # already exists regardless of its state (loaded, disabled, error…).
        for existing in self._async_current_entries():
            if (
                existing.data.get(CONF_BACKEND, BACKEND_DUO) == BACKEND_DUO
                and existing.data.get(CONF_HOST) == slug
            ):
                return self.async_abort(reason="already_configured")

        self._host = slug
        self._command_port = DEFAULT_COMMAND_PORT
        self._event_port = DEFAULT_EVENT_PORT
        self._hassio_discovery = True

        return await self.async_step_hassio_confirm()

    async def async_step_hassio_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm the Supervisor-discovered setup."""
        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                await _validate_connection(
                    self._host, self._command_port, self._event_port
                )
            except (asyncio.TimeoutError, OSError):
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error during connection validation")
                errors["base"] = "unknown"
            else:
                return await self._async_create_or_mirror(
                    title="TellStick Duo",
                    data={
                        CONF_BACKEND: BACKEND_DUO,
                        CONF_HOST: self._host,
                        CONF_COMMAND_PORT: self._command_port,
                        CONF_EVENT_PORT: self._event_port,
                    },
                    options={CONF_DEVICES: {}},
                )

        return self.async_show_form(
            step_id="hassio_confirm",
            description_placeholders={
                "addon": "TellStick Local",
                "host": self._host,
                "command_port": str(self._command_port),
                "event_port": str(self._event_port),
            },
            errors=errors,
        )

    # -----------------------------------------------------------------
    # Network discovery: DHCP and active UDP scan
    # -----------------------------------------------------------------

    async def async_step_dhcp(self, discovery_info: DhcpServiceInfo) -> FlowResult:
        """Handle DHCP discovery of a TellStick Net / ZNet device.

        Triggered automatically by HA when it sees a DHCP lease matching
        the hostname pattern 'telldus-tellstick-net*' or the Telldus MAC
        OUI (AC:CA:54).  Pre-fills the IP and MAC and routes to
        async_step_net_confirm so the user just clicks Submit.
        """
        ip = discovery_info.ip
        mac = _normalize_mac(discovery_info.macaddress)

        # Deduplicate at the flow level (prevents two simultaneous flows for
        # the same device, e.g. one from hostname match + one from MAC match).
        await self.async_set_unique_id(f"net_{ip}_{mac or ip}")
        self._abort_if_unique_id_configured()

        # Also abort if an entry created before DHCP support has the same IP
        # but a different unique_id format (e.g. no MAC stored).
        for existing in self._async_current_entries():
            if (
                existing.data.get(CONF_BACKEND) == BACKEND_NET
                and existing.data.get(CONF_HOST) == ip
            ):
                return self.async_abort(reason="already_configured")

        self._host = ip
        self._net_mac = mac
        self._net_product = discovery_info.hostname or "TellStick Net/ZNet"
        self.context["title_placeholders"] = {
            "name": f"{self._net_product} ({ip})"
        }
        return await self.async_step_net_confirm()

    async def async_step_net_hardware_discovery(
        self, discovery_info: dict[str, Any]
    ) -> FlowResult:
        """Handle active UDP scan discovery of a TellStick Net / ZNet device.

        Called from async_step_integration_discovery when
        ``discovery_info["type"] == "net_hardware"``.  Pre-fills IP/MAC
        and routes to async_step_net_confirm.
        """
        ip: str = discovery_info["ip"]
        mac: str = _normalize_mac(discovery_info.get("mac", ""))
        product: str = discovery_info.get("product", "TellStick Net/ZNet")

        await self.async_set_unique_id(f"net_{ip}_{mac or ip}")
        self._abort_if_unique_id_configured()

        for existing in self._async_current_entries():
            if (
                existing.data.get(CONF_BACKEND) == BACKEND_NET
                and existing.data.get(CONF_HOST) == ip
            ):
                return self.async_abort(reason="already_configured")

        self._host = ip
        self._net_mac = mac
        self._net_product = product
        self.context["title_placeholders"] = {"name": f"{product} ({ip})"}
        return await self.async_step_net_confirm()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Show backend type selection (TellStick Duo vs Net/ZNet)."""
        return self.async_show_menu(
            step_id="user",
            menu_options=["duo", "net", "rf"],
        )

    async def async_step_rf(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Set up a hub that is a Home Assistant radio_frequency device.

        A radio_frequency provider may transmit, receive, or both: an SDR only
        hears, a Broadlink only sends, an ESPHome CC1101 does both.  So either
        half is enough to add the hub, and a hub that only receives is a hub
        like any other — it decodes what it hears into devices.

        Both lists come from Home Assistant's radio_frequency platform, so any
        provider works, including one written later.  Nothing here names a
        provider.
        """
        errors: dict[str, str] = {}
        transmitters = await async_list_transmitters(self.hass)
        receivers = await async_list_receivers(self.hass)
        if not transmitters and not receivers:
            return self.async_abort(reason="no_transmitters")

        if user_input is not None:
            transmitter = user_input.get(CONF_RF_TRANSMITTER) or ""
            chosen = [r for r in user_input.get(CONF_RF_RECEIVERS) or [] if r]
            if not transmitter and not chosen:
                # A hub with neither half has nothing to do.
                errors["base"] = "no_transmitter_or_receiver"
            else:
                if transmitter:
                    await self.async_set_unique_id(f"rf:{transmitter}")
                else:
                    await self.async_set_unique_id(
                        "rf:rx:" + ",".join(sorted(chosen))
                    )
                self._abort_if_unique_id_configured()
                label = (
                    transmitter.split(".", 1)[-1].replace("_", " ")
                    if transmitter
                    else ", ".join(
                        receiver.split(".", 1)[-1].replace("_", " ")
                        for receiver in chosen
                    )
                )
                return await self._async_create_or_mirror(
                    title=f"TellStick RF ({label})",
                    data={
                        CONF_BACKEND: BACKEND_RF,
                        CONF_RF_TRANSMITTER: transmitter,
                        CONF_RF_RECEIVERS: chosen,
                    },
                    options={CONF_DEVICES: {}},
                )

        schema: dict[Any, Any] = {}
        if transmitters:
            schema[vol.Optional(CONF_RF_TRANSMITTER)] = EntitySelector(
                EntitySelectorConfig(include_entities=transmitters)
            )
        if receivers:
            schema[vol.Optional(CONF_RF_RECEIVERS, default=[])] = EntitySelector(
                EntitySelectorConfig(
                    multiple=True,
                    include_entities=receivers,
                )
            )

        return self.async_show_form(
            step_id="rf",
            data_schema=vol.Schema(schema),
            errors=errors,
        )

    async def async_step_duo(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle manual setup for TellStick Duo (TCP via telldusd socat bridges)."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST]
            cmd_port = user_input[CONF_COMMAND_PORT]
            evt_port = user_input[CONF_EVENT_PORT]

            # Prevent duplicate entries for the same host:port
            await self.async_set_unique_id(f"{host}:{cmd_port}")
            self._abort_if_unique_id_configured()

            try:
                await _validate_connection(host, cmd_port, evt_port)
            except asyncio.TimeoutError:
                errors["base"] = "cannot_connect"
            except OSError:
                errors["base"] = "cannot_connect"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error during connection validation")
                errors["base"] = "unknown"
            else:
                return await self._async_create_or_mirror(
                    title=f"TellStick Duo ({host})",
                    data={
                        CONF_BACKEND: BACKEND_DUO,
                        CONF_HOST: host,
                        CONF_COMMAND_PORT: cmd_port,
                        CONF_EVENT_PORT: evt_port,
                    },
                    options={CONF_DEVICES: {}},
                )

        return self.async_show_form(
            step_id="duo",
            data_schema=STEP_USER_SCHEMA,
            errors=errors,
        )

    async def async_step_net(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Start TellStick Net/ZNet setup — run UDP discovery first."""
        return await self.async_step_net_discovery()

    async def async_step_net_discovery(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Discover TellStick Net/ZNet devices via UDP broadcast or manual IP entry.

        If the UDP discovery finds devices, shows a dropdown to pick one or
        enter an IP manually.  If no devices are found, shows the manual IP
        entry form directly.
        """
        errors: dict[str, str] = {}

        if user_input is not None:
            # User may have selected a discovered IP or typed one manually.
            # "discovered_ip" comes from the found-devices dropdown; "" means manual.
            host = user_input.get("discovered_ip", "").strip()
            if not host:
                host = user_input.get(CONF_HOST, "").strip()

            if not host:
                errors[CONF_HOST] = "required"
            else:
                # Find the MAC for the selected discovered IP (if any)
                mac = ""
                for disc_ip, disc_mac, _raw in self._net_discovered:
                    if disc_ip == host:
                        mac = disc_mac
                        break
                self._host = host
                self._net_mac = mac
                return await self.async_step_net_confirm()

        # Try UDP discovery; time-box to 2 s (non-blocking)
        self._net_discovered = []
        try:
            from .net_client import discover  # noqa: PLC0415

            async for ip, mac, product in discover(timeout=2.0):
                self._net_discovered.append((ip, mac, product))
        except Exception as err:  # noqa: BLE001
            _LOGGER.debug("Net discovery error (non-fatal): %s", err)

        # Build schema — add a dropdown when devices were found
        if self._net_discovered:
            device_options: dict[str, str] = {}
            for ip, mac, product in self._net_discovered:
                label = f"{product} — {ip}" + (f" [{mac}]" if mac else "")
                device_options[ip] = label
            device_options[""] = "— Enter IP address manually —"
            schema = vol.Schema(
                {
                    vol.Optional("discovered_ip", default=""): vol.In(device_options),
                    vol.Optional(CONF_HOST, default=""): str,
                }
            )
        else:
            schema = vol.Schema(
                {
                    vol.Required(CONF_HOST, default=""): str,
                }
            )

        return self.async_show_form(
            step_id="net_discovery",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "found_count": str(len(self._net_discovered)),
            },
        )

    async def async_step_net_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm the selected TellStick Net/ZNet device and create the entry."""
        errors: dict[str, str] = {}

        if user_input is not None:
            # Re-read host from form if the user typed it manually in discovery step
            host = user_input.get(CONF_HOST, self._host).strip() or self._host
            if not host:
                errors[CONF_HOST] = "required"
            else:
                self._host = host
                self._net_mac = user_input.get("mac", self._net_mac).strip()

                # Validate: try sending a reglistener packet
                from .net_client import TellStickNetController  # noqa: PLC0415

                test_ctrl = TellStickNetController(
                    host=self._host, mac=self._net_mac
                )
                try:
                    await asyncio.wait_for(test_ctrl.connect(), timeout=5)
                    reachable = await test_ctrl.ping()
                except (asyncio.TimeoutError, OSError):
                    reachable = False
                finally:
                    await test_ctrl.disconnect()

                if not reachable:
                    errors["base"] = "cannot_connect"
                else:
                    await self.async_set_unique_id(
                        f"net_{self._host}_{self._net_mac or self._host}"
                    )
                    self._abort_if_unique_id_configured()

                    return await self._async_create_or_mirror(
                        title=f"TellStick Net/ZNet ({self._host})",
                        data={
                            CONF_BACKEND: BACKEND_NET,
                            CONF_HOST: self._host,
                            "mac": self._net_mac,
                            # Product decides the TX encoding on this firmware
                            # family (TellStick Net v1 vs v2/ZNet), see #130.
                            "product": self._net_product,
                        },
                        options={CONF_DEVICES: {}},
                    )

        return self.async_show_form(
            step_id="net_confirm",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default=self._host): str,
                    vol.Optional("mac", default=self._net_mac): str,
                }
            ),
            description_placeholders={
                "host": self._host or "?",
                "mac": self._net_mac or "?",
            },
            errors=errors,
        )

    # -----------------------------------------------------------------
    # RF device discovery (BLE-like UX)
    # -----------------------------------------------------------------

    async def async_step_integration_discovery(
        self, discovery_info: dict[str, Any]
    ) -> FlowResult:
        """Handle discovery — Net/ZNet hardware found, or new 433 MHz RF device.

        - ``type == "net_hardware"``: fired by the startup UDP scan in
          async_setup when an unconfigured TellStick Net/ZNet is found.
          Routes to async_step_net_hardware_discovery → net_confirm.
        - Any other type: fired by __init__._handle_raw_event /
          _handle_sensor_event when an unknown 433 MHz device sends an RF
          signal.  Shows in the 'Discovered' section just like BLE devices.
        """
        if discovery_info.get("type") == "net_hardware":
            return await self.async_step_net_hardware_discovery(discovery_info)

        self._rf_discovery = discovery_info
        device_uid = discovery_info["device_uid"]

        # Deduplicate: async_set_unique_id aborts if another flow with the
        # same unique_id is already in progress, and _abort_if_unique_id_configured
        # aborts if a config entry (including "ignored" entries) already has it.
        await self.async_set_unique_id(f"rf_{device_uid}")
        self._abort_if_unique_id_configured()

        # Abort if the device was already added while this flow was pending
        for existing_entry in self._async_current_entries():
            if device_uid in existing_entry.options.get(CONF_DEVICES, {}):
                return self.async_abort(reason="already_added")

        # Set title for the "Discovered" card in the UI
        protocol = discovery_info.get("protocol", "")
        model = discovery_info.get("model", "")
        dev_type = discovery_info.get("type", "device")
        if dev_type == "sensor":
            title = f"Sensor {discovery_info.get('sensor_id', '')} ({protocol}/{model})"
        elif protocol == "luxorparts":
            # No house/unit: the code a remote sent is the whole identity.
            title = f"Luxorparts code {discovery_info.get('code', '')}"
        else:
            house = discovery_info.get("house", "")
            unit = discovery_info.get("unit", "")
            title = f"{protocol}/{model} (house: {house}, unit: {unit})"
        self.context["title_placeholders"] = {"name": title}

        return await self.async_step_add_rf_device()

    async def async_step_add_rf_device(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Show form to name and add a discovered 433 MHz device."""
        info = self._rf_discovery
        dev_type = info.get("type", "device")

        if dev_type == "sensor":
            sensor_id = info.get("sensor_id", "")
            suffix = {1: "temperature", 2: "humidity"}.get(
                info.get("data_type", 0), "sensor"
            )
            default_name = f"TellStick sensor {sensor_id} {suffix}"
        elif info.get("protocol") == "luxorparts":
            default_name = f"Luxorparts {info.get('code', '')}"
        else:
            default_name = f"TellStick {info['device_uid']}"

        if user_input is not None:
            # Find the existing config entry to add the device to
            entry_id = info["entry_id"]
            entry = self.hass.config_entries.async_get_entry(entry_id)
            if entry is None:
                return self.async_abort(reason="entry_not_found")

            device_uid = info["device_uid"]

            # Re-check: if the device was already stored (e.g. companion
            # migration added it while this flow was pending), abort.
            if device_uid in entry.options.get(CONF_DEVICES, {}):
                return self.async_abort(reason="already_added")

            # Handle ignore checkbox
            if user_input.get("ignore", False):
                ignored = dict(entry.options.get(CONF_IGNORED_UIDS, {}))
                ignored[device_uid] = (
                    f"{info.get('protocol', '')}/{info.get('model', '')} "
                    f"{device_uid}"
                )
                new_options = dict(entry.options)
                new_options[CONF_IGNORED_UIDS] = ignored
                self.hass.config_entries.async_update_entry(
                    entry, options=new_options
                )
                return self.async_abort(reason="device_ignored")
            name = user_input.get("name", default_name)

            if info.get("protocol") == "luxorparts":
                # The code itself is what gets stored and replayed; which
                # button it is comes from the user, because the frame does not
                # say whether a code turns the device on or off.
                try:
                    code = int(info.get("code") or 0)
                except (TypeError, ValueError):
                    return self.async_abort(reason="not_found")
                action = "on" if user_input.get("button", "on") == "on" else "off"
                target = (user_input.get("target") or "").strip()
                learned_uid, is_new = self._async_store_luxorparts(
                    entry, code=code, action=action, name=name, target=target
                )
                if learned_uid is None:
                    return self.async_abort(reason="already_added")
                # A brand-new device only knows one button so far; ask for the
                # other one straight away instead of leaving a switch that can
                # only ever send in one direction.
                self._lx_off_uid = learned_uid if (is_new and action == "on") else ""
                if self._lx_off_uid:
                    return await self.async_step_luxorparts_off()
                return self.async_abort(reason="device_added")

            replace_uid = user_input.get("replace_device", "")

            if replace_uid.startswith(_GROUP_PREFIX):
                # ── Add to existing device (group) ──────────────────
                # The user wants this sensor to appear as an entity
                # within an existing sensor device (e.g. indoor + outdoor
                # probes of the same weather station).
                target_uid = replace_uid[len(_GROUP_PREFIX):]
                target_cfg = entry.options.get(CONF_DEVICES, {}).get(
                    target_uid, {}
                )
                target_sensor_id = target_cfg.get("sensor_id")

                existing_devices = dict(
                    entry.options.get(CONF_DEVICES, {})
                )
                existing_devices[device_uid] = {
                    CONF_DEVICE_NAME: name,
                    CONF_DEVICE_PROTOCOL: info.get("protocol", ""),
                    CONF_DEVICE_MODEL: info.get("model", ""),
                    "sensor_id": info.get("sensor_id"),
                    "data_type": info.get("data_type"),
                    "group_sensor_id": target_sensor_id,
                }
                new_options = dict(entry.options)
                new_options[CONF_DEVICES] = existing_devices
                self.hass.config_entries.async_update_entry(
                    entry, options=new_options
                )

                # Fire SIGNAL_NEW_DEVICE so the entity is created now
                synthetic = SensorEvent(
                    protocol=info.get("protocol", ""),
                    model=info.get("model", ""),
                    sensor_id=info.get("sensor_id", 0),
                    data_type=info.get("data_type", 0),
                    value="",
                )
                async_dispatcher_send(
                    self.hass,
                    SIGNAL_NEW_DEVICE.format(entry.entry_id),
                    synthetic,
                )

                return self.async_abort(reason="device_added")

            if replace_uid:
                # Replace existing device — migrate UID + preserve history
                replace_cfg = dict(
                    entry.options.get(CONF_DEVICES, {}).get(replace_uid, {})
                )

                if dev_type == "sensor":
                    # Sensor replacement: the replace dropdown groups by
                    # sensor_id, so replace_uid may point to ANY data_type
                    # entry (temperature or humidity).  We must match old
                    # entries by data type to avoid cross-wiring entities.
                    # Issue #33.
                    old_sid = str(replace_cfg.get("sensor_id", ""))
                    new_sid = str(info.get("sensor_id", ""))
                    disc_suffix = _extract_sensor_suffix(device_uid)

                    # Find the old entry that matches the discovery data type
                    all_devices = entry.options.get(CONF_DEVICES, {})
                    correct_old_uid = (
                        f"sensor_{old_sid}_{disc_suffix}"
                        if old_sid and disc_suffix
                        else replace_uid
                    )
                    if correct_old_uid in all_devices:
                        matched_cfg = dict(all_devices[correct_old_uid])
                        matched_name = matched_cfg.get(
                            CONF_DEVICE_NAME, correct_old_uid
                        )
                    else:
                        correct_old_uid = replace_uid
                        matched_name = replace_cfg.get(
                            CONF_DEVICE_NAME, replace_uid
                        )

                    if name == default_name:
                        name = matched_name

                    new_cfg = {
                        CONF_DEVICE_NAME: name,
                        CONF_DEVICE_PROTOCOL: info.get("protocol", ""),
                        CONF_DEVICE_MODEL: info.get("model", ""),
                        "sensor_id": info.get("sensor_id"),
                        "data_type": info.get("data_type"),
                    }

                    new_options = _migrate_device_uid(
                        self.hass, entry, correct_old_uid, device_uid,
                        new_cfg,
                    )

                    # No ignored-list entry for sensors — the old sensor_id
                    # is gone after battery replacement and won't re-appear.

                    # Migrate companion (temp↔hum) so the user doesn't have
                    # to merge twice.
                    if old_sid and new_sid and old_sid != new_sid:
                        new_options = _migrate_sensor_companion(
                            self.hass, entry,
                            old_sid, new_sid,
                            disc_suffix, new_options,
                        )
                else:
                    old_name = replace_cfg.get(
                        CONF_DEVICE_NAME, replace_uid
                    )
                    if name == default_name:
                        name = old_name

                    new_cfg = {
                        CONF_DEVICE_NAME: name,
                        CONF_DEVICE_PROTOCOL: info.get("protocol", ""),
                        CONF_DEVICE_MODEL: info.get("model", ""),
                        CONF_DEVICE_HOUSE: info.get("house", ""),
                        CONF_DEVICE_UNIT: info.get("unit", ""),
                    }

                    new_options = _migrate_device_uid(
                        self.hass, entry, replace_uid, device_uid, new_cfg
                    )
                    # Ignore old UID to prevent re-detection
                    ignored = dict(
                        new_options.get(CONF_IGNORED_UIDS, {})
                    )
                    ignored[replace_uid] = old_name
                    new_options[CONF_IGNORED_UIDS] = ignored

                self.hass.config_entries.async_update_entry(
                    entry, options=new_options
                )
                # Reload so running entities are recreated with the new ID.
                self.hass.async_create_task(
                    self.hass.config_entries.async_reload(entry.entry_id)
                )

                # Register with telldusd / Net controller if needed
                entry_data = self.hass.data.get(DOMAIN, {}).get(entry_id, {})
                controller: Any = entry_data.get(
                    ENTRY_TELLSTICK_CONTROLLER
                )
                device_id_map: dict[str, Any] = entry_data.get(
                    ENTRY_DEVICE_ID_MAP, {}
                )
                if controller and dev_type != "sensor":
                    backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)
                    if backend == BACKEND_NET:
                        device_id_map[device_uid] = {
                            CONF_DEVICE_PROTOCOL: info.get("protocol", ""),
                            CONF_DEVICE_MODEL: info.get("model", ""),
                            CONF_DEVICE_HOUSE: info.get("house", ""),
                            CONF_DEVICE_UNIT: info.get("unit", ""),
                        }
                    else:
                        try:
                            telldusd_id = await controller.find_or_add_device(
                                name,
                                info.get("protocol", ""),
                                info.get("model", ""),
                                info.get("house", ""),
                                info.get("unit", ""),
                            )
                            device_id_map[device_uid] = telldusd_id
                        except Exception:  # noqa: BLE001
                            _LOGGER.warning(
                                "Could not register replaced device %s", device_uid
                            )

                return self.async_abort(reason="device_replaced")

            # Standard add-as-new flow (unchanged)
            entry_data = self.hass.data.get(DOMAIN, {}).get(entry_id, {})
            controller = entry_data.get(ENTRY_TELLSTICK_CONTROLLER)
            device_id_map = entry_data.get(ENTRY_DEVICE_ID_MAP, {})

            # Store the device in entry.options
            existing_devices = dict(entry.options.get(CONF_DEVICES, {}))
            if dev_type == "sensor":
                existing_devices[device_uid] = {
                    CONF_DEVICE_NAME: name,
                    CONF_DEVICE_PROTOCOL: info.get("protocol", ""),
                    CONF_DEVICE_MODEL: info.get("model", ""),
                    "sensor_id": info.get("sensor_id"),
                    "data_type": info.get("data_type"),
                }
            else:
                existing_devices[device_uid] = {
                    CONF_DEVICE_NAME: name,
                    CONF_DEVICE_PROTOCOL: info.get("protocol", ""),
                    CONF_DEVICE_MODEL: info.get("model", ""),
                    CONF_DEVICE_HOUSE: info.get("house", ""),
                    CONF_DEVICE_UNIT: info.get("unit", ""),
                }
                # Register with telldusd or Net controller so commands work immediately
                if controller:
                    backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)
                    if backend == BACKEND_NET:
                        device_id_map[device_uid] = {
                            CONF_DEVICE_PROTOCOL: info.get("protocol", ""),
                            CONF_DEVICE_MODEL: info.get("model", ""),
                            CONF_DEVICE_HOUSE: info.get("house", ""),
                            CONF_DEVICE_UNIT: info.get("unit", ""),
                        }
                    else:
                        try:
                            protocol = info.get("protocol", "")
                            model_str = info.get("model", "")
                            house_str = info.get("house", "")
                            unit_str = info.get("unit", "")
                            telldusd_id = await controller.find_or_add_device(
                                name, protocol, model_str, house_str, unit_str,
                            )
                            device_id_map[device_uid] = telldusd_id
                        except Exception:  # noqa: BLE001
                            _LOGGER.warning(
                                "Could not register discovered device %s with telldusd",
                                device_uid,
                            )
                    # Register on all mirror controllers too
                    from . import _register_device_on_mirror  # noqa: PLC0415

                    for mirror in entry_data.get(ENTRY_MIRRORS, []):
                        await _register_device_on_mirror(
                            mirror,
                            device_uid,
                            name,
                            info.get("protocol", ""),
                            info.get("model", ""),
                            info.get("house", ""),
                            info.get("unit", ""),
                        )
            new_options = dict(entry.options)
            new_options[CONF_DEVICES] = existing_devices
            self.hass.config_entries.async_update_entry(
                entry, options=new_options
            )

            # Fire SIGNAL_NEW_DEVICE so platforms create the entity immediately
            if dev_type == "sensor":
                synthetic = SensorEvent(
                    protocol=info.get("protocol", ""),
                    model=info.get("model", ""),
                    sensor_id=info.get("sensor_id", 0),
                    data_type=info.get("data_type", 0),
                    value="",
                )
            else:
                protocol = info.get("protocol", "")
                model_str = info.get("model", "")
                house_str = info.get("house", "")
                unit_str = info.get("unit", "")
                synthetic = RawDeviceEvent(
                    raw=(
                        f"class:command;protocol:{protocol};model:{model_str};"
                        f"house:{house_str};unit:{unit_str};method:turnon;"
                    ),
                    controller_id=0,
                )
            async_dispatcher_send(
                self.hass,
                SIGNAL_NEW_DEVICE.format(entry.entry_id),
                synthetic,
            )

            return self.async_abort(reason="device_added")

        # Build form schema
        schema_dict: dict[Any, Any] = {
            vol.Required("name", default=default_name): str,
        }

        # Add "replace existing device" dropdown if compatible devices exist
        entry_id = info.get("entry_id")
        entry = (
            self.hass.config_entries.async_get_entry(entry_id)
            if entry_id
            else None
        )
        if entry:
            devices = entry.options.get(CONF_DEVICES, {})
            is_sensor = dev_type == "sensor"
            if is_sensor:
                # Group sensors by sensor_id for the replace dropdown.
                # Temp+hum entities share one physical sensor; show one
                # entry per sensor_id so the user picks once and the
                # companion migration handles both.  Issue #33.
                seen_ids: set[int] = set()
                compatible: dict[str, dict[str, Any]] = {}
                for uid, cfg in devices.items():
                    if not uid.startswith("sensor_"):
                        continue
                    sid = cfg.get("sensor_id")
                    if sid is None or sid in seen_ids:
                        continue
                    seen_ids.add(sid)
                    compatible[uid] = cfg
            else:
                compatible = {
                    uid: cfg
                    for uid, cfg in devices.items()
                    if not uid.startswith("sensor_")
                }
            if compatible:
                replace_options = {"": "— Add as new device —"}
                for uid, cfg in compatible.items():
                    label = _build_device_label(
                        uid, cfg, sensor_grouped=is_sensor
                    )
                    if is_sensor:
                        replace_options[f"{_GROUP_PREFIX}{uid}"] = (
                            f"Add to: {label}"
                        )
                    replace_options[uid] = f"Replace: {label}"
                schema_dict[
                    vol.Optional("replace_device", default="")
                ] = vol.In(replace_options)

        # A Luxorparts code is stored by the button it came from, so the form
        # has to ask which one was pressed.
        if info.get("protocol") == "luxorparts":
            schema_dict[vol.Required("button", default="on")] = vol.In(
                {"on": "The button that turns it ON", "off": "The button that turns it OFF"}
            )
            target_entry = self.hass.config_entries.async_get_entry(
                info.get("entry_id", "")
            )
            targets: dict[str, str] = {"": "— Add as a new device —"}
            for uid, pair in (
                target_entry.options.get(CONF_LX_LEARNED, {}) if target_entry else {}
            ).items():
                if pair.get("on") is None or pair.get("off") is None:
                    targets[uid] = f"Add to: {pair.get('name', uid)}"
            schema_dict[vol.Optional("target", default="")] = vol.In(targets)

        # Ignore checkbox — at the bottom so add is the primary action
        schema_dict[vol.Optional("ignore", default=False)] = bool

        return self.async_show_form(
            step_id="add_rf_device",
            data_schema=vol.Schema(schema_dict),
            description_placeholders={
                "protocol": info.get("protocol", ""),
                "model": info.get("model", ""),
                "house": info.get("house", ""),
                "unit": info.get("unit", ""),
                "device_uid": info["device_uid"],
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Allow changing the connection settings of an existing entry.

        Shown as "Reconfigure" in the config entry gear menu.  Lets users
        update the hostname (or IP address) and ports without losing stored
        device configuration — for example when switching between the stable
        and dev channel add-ons, which have different Supervisor hostnames.
        """
        entry = self._get_reconfigure_entry()
        backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)
        errors: dict[str, str] = {}

        if user_input is not None:
            new_host = user_input[CONF_HOST].strip()
            new_data = dict(entry.data)
            new_data[CONF_HOST] = new_host
            if backend == BACKEND_DUO:
                new_data[CONF_COMMAND_PORT] = user_input[CONF_COMMAND_PORT]
                new_data[CONF_EVENT_PORT] = user_input[CONF_EVENT_PORT]
                try:
                    await _validate_connection(
                        new_host,
                        user_input[CONF_COMMAND_PORT],
                        user_input[CONF_EVENT_PORT],
                    )
                except (asyncio.TimeoutError, OSError):
                    errors["base"] = "cannot_connect"
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Unexpected error during reconfigure validation")
                    errors["base"] = "unknown"
            if not errors:
                # Update the unique_id to match the new host if it was
                # host-based (set by async_step_hassio / async_step_duo).
                old_host = entry.data.get(CONF_HOST, "")
                old_cmd = entry.data.get(CONF_COMMAND_PORT, DEFAULT_COMMAND_PORT)
                new_unique_id = entry.unique_id
                if entry.unique_id == f"{old_host}:{old_cmd}":
                    new_cmd = new_data.get(CONF_COMMAND_PORT, DEFAULT_COMMAND_PORT)
                    new_unique_id = f"{new_host}:{new_cmd}"
                    existing = (
                        self.hass.config_entries.async_entry_for_domain_unique_id(
                            self.handler, new_unique_id
                        )
                    )
                    if existing is not None and existing.entry_id != entry.entry_id:
                        return self.async_abort(reason="already_configured")
                # Update the entry and reload it explicitly. The entry has an
                # update listener for options that do not need a reload, so
                # async_update_reload_and_abort would log a deprecation warning.
                self.hass.config_entries.async_update_entry(
                    entry, data=new_data, unique_id=new_unique_id
                )
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_abort(reason="reconfigure_successful")

        current_host = entry.data.get(CONF_HOST, "")
        if backend == BACKEND_DUO:
            schema = vol.Schema(
                {
                    vol.Required(CONF_HOST, default=current_host): str,
                    vol.Required(
                        CONF_COMMAND_PORT,
                        default=entry.data.get(
                            CONF_COMMAND_PORT, DEFAULT_COMMAND_PORT
                        ),
                    ): vol.All(int, vol.Range(min=1, max=65535)),
                    vol.Required(
                        CONF_EVENT_PORT,
                        default=entry.data.get(
                            CONF_EVENT_PORT, DEFAULT_EVENT_PORT
                        ),
                    ): vol.All(int, vol.Range(min=1, max=65535)),
                }
            )
        else:
            schema = vol.Schema({vol.Required(CONF_HOST, default=current_host): str})

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=schema,
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow handler."""
        return TellStickLocalOptionsFlow()

    if ConfigSubentryFlow is not None:

        @classmethod  # type: ignore[misc]
        @callback
        def async_get_supported_subentry_types(
            cls, config_entry: ConfigEntry
        ) -> dict[str, type[ConfigSubentryFlow]]:
            """Return subentries supported by this handler.

            Always return the flow — even for mirror entries — so that HA
            can run it and show the graceful mirror_is_secondary abort
            message.  Returning {} causes HA to emit "Invalid handler
            specified" before the flow even starts.
            """
            return {SUBENTRY_TYPE_DEVICE: TellStickLocalAddDeviceFlow}


class TellStickLocalOptionsFlow(config_entries.OptionsFlow):
    """Handle options for TellStick Local."""

    _edit_uid: str = ""
    _move_target_entry_id: str = ""

    def _get_other_primary_entries(self) -> list[ConfigEntry]:
        """Return primary TellStick entries other than this one."""
        return [
            e
            for e in self.hass.config_entries.async_entries(DOMAIN)
            if e.entry_id != self.config_entry.entry_id
            and _is_hub_entry(e)
            and not e.data.get(CONF_MIRROR_OF)
        ]

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Show options menu."""
        # Mirror entries inherit all settings from their primary — they have no
        # devices and no settings of their own.  Direct the user to configure
        # the primary entry instead.
        if self.config_entry.data.get(CONF_MIRROR_OF):
            return self.async_abort(reason="mirror_no_settings")

        devices = self.config_entry.options.get(CONF_DEVICES, {})
        ignored = self.config_entry.options.get(CONF_IGNORED_UIDS, {})
        menu_options = ["settings"]
        if devices:
            menu_options.append("manage_device")
            menu_options.append("remove_devices")
        if ignored:
            menu_options.append("manage_ignored")
            menu_options.append("clear_ignored")
        if self.config_entry.data.get(CONF_BACKEND) == BACKEND_RF:
            menu_options.append("rf_receivers")
        return self.async_show_menu(step_id="init", menu_options=menu_options)

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Configure integration settings."""
        if user_input is not None:
            new_options = dict(self.config_entry.options)
            new_options[CONF_AUTOMATIC_ADD] = user_input[CONF_AUTOMATIC_ADD]
            new_options[CONF_DETECT_SARTANO] = user_input[CONF_DETECT_SARTANO]
            return self.async_create_entry(title="", data=new_options)

        current_auto = self.config_entry.options.get(
            CONF_AUTOMATIC_ADD, DEFAULT_AUTOMATIC_ADD
        )
        current_sartano = self.config_entry.options.get(
            CONF_DETECT_SARTANO, DEFAULT_DETECT_SARTANO
        )
        return self.async_show_form(
            step_id="settings",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_AUTOMATIC_ADD, default=current_auto): bool,
                    vol.Required(CONF_DETECT_SARTANO, default=current_sartano): bool,
                }
            ),
        )

    async def async_step_rf_receivers(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Pick the radio_frequency receivers this entry should hear through."""
        current = self.config_entry.options.get(CONF_RF_RECEIVERS)
        if current is None:
            current = self.config_entry.data.get(CONF_RF_RECEIVERS, [])

        if user_input is not None:
            new_options = dict(self.config_entry.options)
            new_options[CONF_RF_RECEIVERS] = user_input.get(CONF_RF_RECEIVERS, [])
            result = self.async_create_entry(title="", data=new_options)
            # Receivers are wired up during setup, so a change needs a reload.
            self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)
            return result

        receivers = await async_list_receivers(self.hass)
        # Keep a receiver that is configured but not listed right now (provider
        # not loaded yet) selectable, so saving cannot silently drop it.
        for entity_id in current:
            if entity_id not in receivers:
                receivers.append(entity_id)

        if not receivers:
            return self.async_abort(reason="no_receivers")

        return self.async_show_form(
            step_id="rf_receivers",
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_RF_RECEIVERS, default=list(current)): EntitySelector(
                        EntitySelectorConfig(
                            multiple=True,
                            include_entities=sorted(receivers),
                        )
                    ),
                }
            ),
        )

    # -----------------------------------------------------------------
    # Manage a device (picker → action sub-menu → edit/teach/delete)
    # -----------------------------------------------------------------

    async def async_step_manage_device(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select a device to manage."""
        devices = self.config_entry.options.get(CONF_DEVICES, {})
        if not devices:
            return self.async_abort(reason="no_devices")

        if user_input is not None:
            self._edit_uid = user_input["device"]
            return await self.async_step_device_actions()

        # Group sensors by sensor_id so one physical sensor shows once.
        labels: dict[str, str] = {}
        seen_sensor_ids: set[int] = set()
        for uid, cfg in devices.items():
            if uid.startswith("sensor_"):
                sid = cfg.get("sensor_id")
                if sid is not None and sid in seen_sensor_ids:
                    continue
                if sid is not None:
                    seen_sensor_ids.add(sid)
                labels[uid] = _build_device_label(
                    uid, cfg, sensor_grouped=True
                )
            else:
                labels[uid] = _build_device_label(uid, cfg)

        return self.async_show_form(
            step_id="manage_device",
            data_schema=vol.Schema(
                {
                    vol.Required("device"): vol.In(labels),
                }
            ),
        )

    async def async_step_device_actions(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Show device action sub-menu."""
        uid = self._edit_uid
        devices = self.config_entry.options.get(CONF_DEVICES, {})
        cfg = devices.get(uid, {})
        name = cfg.get(CONF_DEVICE_NAME, uid)

        # Show base name for grouped sensors
        if uid.startswith("sensor_"):
            name = _strip_sensor_suffix(name)

        menu_options = ["device_detail"]
        # Allow moving to another instance when other primary entries exist
        if self._get_other_primary_entries():
            menu_options.append("move_device")
        # Allow grouping for non-sensor devices
        if not uid.startswith("sensor_"):
            menu_options.append("group_device")
        menu_options.append("delete_device")

        return self.async_show_menu(
            step_id="device_actions",
            menu_options=menu_options,
            description_placeholders={"name": name},
        )

    async def async_step_device_detail(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """View and edit device parameters (name, house/unit, or sensor_id)."""
        uid = self._edit_uid
        devices = dict(self.config_entry.options.get(CONF_DEVICES, {}))
        cfg = dict(devices.get(uid, {}))

        if user_input is not None:
            if uid.startswith("sensor_"):
                base_name = user_input["name"]
                old_sensor_id = cfg.get("sensor_id", 0)
                new_sensor_id = user_input.get("sensor_id", old_sensor_id)
                try:
                    old_id_int = int(old_sensor_id)
                    new_id_int = int(new_sensor_id)
                except (ValueError, TypeError):
                    old_id_int = 0
                    new_id_int = 0

                # Update name for ALL entries of this sensor_id.
                # base_name is the device name without type suffix; each
                # entry gets "base_name temperature" / "base_name humidity".
                for e_uid, e_cfg in list(devices.items()):
                    if not e_uid.startswith("sensor_"):
                        continue
                    if e_cfg.get("sensor_id") != old_id_int:
                        continue
                    e_suffix = _extract_sensor_suffix(e_uid)
                    e_cfg = dict(e_cfg)
                    e_cfg[CONF_DEVICE_NAME] = f"{base_name} {e_suffix}"
                    devices[e_uid] = e_cfg

                # Re-read cfg after name update
                cfg = dict(devices.get(uid, cfg))

                if new_id_int != old_id_int:
                    cfg["sensor_id"] = new_id_int
                    suffix = _extract_sensor_suffix(uid)
                    new_uid = f"sensor_{new_id_int}_{suffix}"
                    # Write name-updated devices back before migration
                    temp_options = dict(self.config_entry.options)
                    temp_options[CONF_DEVICES] = devices
                    self.hass.config_entries.async_update_entry(
                        self.config_entry, options=temp_options
                    )
                    new_options = _migrate_device_uid(
                        self.hass, self.config_entry, uid, new_uid, cfg
                    )
                    # Also migrate companion entity (temp↔hum) so both
                    # entities move atomically (issue #33).
                    new_options = _migrate_sensor_companion(
                        self.hass, self.config_entry,
                        str(old_id_int), str(new_id_int),
                        suffix, new_options,
                    )
                    # Reload so the running entity picks up the new sensor_id.
                    self.hass.async_create_task(
                        self.hass.config_entries.async_reload(
                            self.config_entry.entry_id
                        )
                    )
                    return self.async_create_entry(title="", data=new_options)
            else:
                cfg[CONF_DEVICE_NAME] = user_input["name"]
                # Device: check if house/unit changed → UID migration
                if "house" in user_input:
                    cfg[CONF_DEVICE_HOUSE] = str(user_input["house"])
                if "unit" in user_input:
                    cfg[CONF_DEVICE_UNIT] = str(user_input["unit"])
                # Update params dict if present
                if "params" in cfg:
                    params = dict(cfg["params"])
                    if "house" in user_input:
                        params["house"] = str(user_input["house"])
                    if "unit" in user_input:
                        params["unit"] = str(user_input["unit"])
                    cfg["params"] = params
                new_uid = _unique_device_uid(
                    build_device_uid(
                        cfg.get(CONF_DEVICE_PROTOCOL, ""),
                        cfg.get(CONF_DEVICE_MODEL, ""),
                        cfg.get(CONF_DEVICE_HOUSE, ""),
                        cfg.get(CONF_DEVICE_UNIT, ""),
                    ),
                    devices,
                    ignore=uid,
                )
                if new_uid != uid:
                    new_options = _migrate_device_uid(
                        self.hass, self.config_entry, uid, new_uid, cfg
                    )
                    # Reload so the running entity picks up the new house/unit.
                    self.hass.async_create_task(
                        self.hass.config_entries.async_reload(
                            self.config_entry.entry_id
                        )
                    )
                    return self.async_create_entry(title="", data=new_options)

            # No UID change — just update in place
            devices[uid] = cfg
            new_options = dict(self.config_entry.options)
            new_options[CONF_DEVICES] = devices

            # Immediately reflect the new name in HA's device registry so
            # the Devices & Services list updates without requiring a reload.
            # We set name_by_user (user-controlled override) because this
            # rename is an explicit user action.  Issue #33.
            dev_reg_local = dr.async_get(self.hass)
            if uid.startswith("sensor_"):
                sensor_id_val = cfg.get("sensor_id", 0)
                dev_key_local = f"sensor_{sensor_id_val}"
                # For sensors, user_input["name"] is the base name (without
                # the temperature/humidity suffix).
                display_name = user_input["name"]
            else:
                dev_key_local = uid
                display_name = cfg.get(CONF_DEVICE_NAME, uid)
            dev_entry_local = dev_reg_local.async_get_device(
                identifiers={
                    (DOMAIN, f"{self.config_entry.entry_id}_{dev_key_local}")
                }
            )
            if dev_entry_local:
                dev_reg_local.async_update_device(
                    dev_entry_local.id, name_by_user=display_name
                )

            return self.async_create_entry(title="", data=new_options)

        name = cfg.get(CONF_DEVICE_NAME, uid)
        protocol = cfg.get(CONF_DEVICE_PROTOCOL, "")
        model = cfg.get(CONF_DEVICE_MODEL, "")

        if uid.startswith("sensor_"):
            # Show base name (without type suffix) for grouped display
            name = _strip_sensor_suffix(name)
            sensor_id = cfg.get("sensor_id", 0)
            schema_dict: dict[Any, Any] = {
                vol.Required("name", default=name): str,
                vol.Required("sensor_id", default=sensor_id): int,
            }
        else:
            house = cfg.get(CONF_DEVICE_HOUSE, "")
            unit = cfg.get(CONF_DEVICE_UNIT, "")
            schema_dict = {
                vol.Required("name", default=name): str,
                vol.Optional("house", default=house): str,
                vol.Optional("unit", default=unit): str,
            }

        return self.async_show_form(
            step_id="device_detail",
            data_schema=vol.Schema(schema_dict),
            description_placeholders={
                "device_uid": uid,
                "protocol": protocol,
                "model": model,
            },
        )

    # -----------------------------------------------------------------
    # Move device to another TellStick instance
    # -----------------------------------------------------------------

    async def async_step_move_device(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Select the target TellStick instance to move this device to."""
        uid = self._edit_uid
        devices = self.config_entry.options.get(CONF_DEVICES, {})
        cfg = devices.get(uid, {})
        name = cfg.get(CONF_DEVICE_NAME, uid)
        if uid.startswith("sensor_"):
            name = _strip_sensor_suffix(name)

        if user_input is not None:
            self._move_target_entry_id = user_input["target_entry"]
            return await self.async_step_move_device_confirm()

        primaries = self._get_other_primary_entries()
        options: dict[str, str] = {e.entry_id: e.title for e in primaries}

        return self.async_show_form(
            step_id="move_device",
            data_schema=vol.Schema(
                {vol.Required("target_entry"): vol.In(options)}
            ),
            description_placeholders={"name": name},
        )

    async def async_step_move_device_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Confirm moving the device to the selected instance."""
        uid = self._edit_uid
        src_entry = self.config_entry
        dst_entry_id = self._move_target_entry_id
        dst_entry = self.hass.config_entries.async_get_entry(dst_entry_id)

        src_devices = dict(src_entry.options.get(CONF_DEVICES, {}))
        cfg = dict(src_devices.get(uid, {}))
        name = cfg.get(CONF_DEVICE_NAME, uid)
        if uid.startswith("sensor_"):
            name = _strip_sensor_suffix(name)

        if user_input is not None and dst_entry is not None:
            dst_devices = dict(dst_entry.options.get(CONF_DEVICES, {}))

            # Collect all UIDs to move (sensors: include companion entries)
            uids_to_move = [uid]
            if uid.startswith("sensor_"):
                sensor_id = src_devices.get(uid, {}).get("sensor_id")
                if sensor_id is not None:
                    for o_uid, o_cfg in src_devices.items():
                        if (
                            o_uid != uid
                            and o_uid.startswith("sensor_")
                            and o_cfg.get("sensor_id") == sensor_id
                        ):
                            uids_to_move.append(o_uid)

            # Copy device configs to destination and remove from source
            for move_uid in uids_to_move:
                dst_devices[move_uid] = src_devices.pop(move_uid, {})

            # Update entity registry — change unique_id and config_entry_id
            # so the entity keeps its entity_id and state history.
            ent_reg = er.async_get(self.hass)
            for ent in list(
                er.async_entries_for_config_entry(ent_reg, src_entry.entry_id)
            ):
                for move_uid in uids_to_move:
                    if ent.unique_id == f"{src_entry.entry_id}_{move_uid}":
                        new_unique_id = f"{dst_entry_id}_{move_uid}"
                        try:
                            ent_reg.async_update_entity(
                                ent.entity_id,
                                new_unique_id=new_unique_id,
                                config_entry_id=dst_entry_id,
                            )
                        except Exception:  # noqa: BLE001
                            _LOGGER.warning(
                                "Could not update entity registry for %s during move",
                                ent.entity_id,
                            )

            # Persist updated options on both entries
            new_src_opts = dict(src_entry.options)
            new_src_opts[CONF_DEVICES] = src_devices
            self.hass.config_entries.async_update_entry(
                src_entry, options=new_src_opts
            )
            new_dst_opts = dict(dst_entry.options)
            new_dst_opts[CONF_DEVICES] = dst_devices
            self.hass.config_entries.async_update_entry(
                dst_entry, options=new_dst_opts
            )

            # Reload both entries so entities are correctly placed
            self.hass.async_create_task(
                self.hass.config_entries.async_reload(src_entry.entry_id)
            )
            self.hass.async_create_task(
                self.hass.config_entries.async_reload(dst_entry_id)
            )
            return self.async_abort(reason="device_moved")

        dst_title = dst_entry.title if dst_entry else dst_entry_id
        return self.async_show_form(
            step_id="move_device_confirm",
            description_placeholders={
                "name": name,
                "src": src_entry.title,
                "dst": dst_title,
            },
        )

    # -----------------------------------------------------------------
    # Group device under a shared HA device
    # -----------------------------------------------------------------

    async def async_step_group_device(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Set or clear a device group for this device."""
        uid = self._edit_uid
        devices = dict(self.config_entry.options.get(CONF_DEVICES, {}))
        cfg = dict(devices.get(uid, {}))
        name = cfg.get(CONF_DEVICE_NAME, uid)

        if user_input is not None:
            group_uid = user_input.get("group_uid", "").strip()
            if group_uid:
                cfg["group_uid"] = group_uid
            else:
                cfg.pop("group_uid", None)
            devices[uid] = cfg
            new_options = dict(self.config_entry.options)
            new_options[CONF_DEVICES] = devices
            # Reload so the entity picks up the updated device_info grouping
            self.hass.async_create_task(
                self.hass.config_entries.async_reload(
                    self.config_entry.entry_id
                )
            )
            return self.async_create_entry(title="", data=new_options)

        # Suggest existing group names from all devices for convenience
        current_group = cfg.get("group_uid", "")
        existing_groups: list[str] = sorted(
            {
                d_cfg["group_uid"]
                for d_cfg in devices.values()
                if d_cfg.get("group_uid")
            }
        )

        return self.async_show_form(
            step_id="group_device",
            data_schema=vol.Schema(
                {
                    vol.Optional("group_uid", default=current_group): str,
                }
            ),
            description_placeholders={
                "name": name,
                "existing_groups": ", ".join(existing_groups) or "—",
            },
        )

    async def async_step_teach_device(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Send a learn/teach signal for a self-learning device."""
        uid = self._edit_uid
        devices = self.config_entry.options.get(CONF_DEVICES, {})
        cfg = devices.get(uid, {})
        errors: dict[str, str] = {}

        if user_input is not None:
            entry_data = self.hass.data.get(DOMAIN, {}).get(
                self.config_entry.entry_id, {}
            )
            controller: Any = entry_data.get(
                ENTRY_TELLSTICK_CONTROLLER
            )
            device_id_map: dict[str, Any] = entry_data.get(
                ENTRY_DEVICE_ID_MAP, {}
            )
            device_or_id = device_id_map.get(uid)

            if controller and device_or_id is not None:
                try:
                    await controller.learn(device_or_id)
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("Failed to send learn signal for %s", uid)
                    errors["base"] = "teach_failed"
                else:
                    return self.async_abort(reason="teach_sent")
            else:
                errors["base"] = "teach_failed"

        return self.async_show_form(
            step_id="teach_device",
            description_placeholders={
                "name": cfg.get(CONF_DEVICE_NAME, uid),
                "protocol": cfg.get(CONF_DEVICE_PROTOCOL, ""),
                "model": cfg.get(CONF_DEVICE_MODEL, ""),
            },
            errors=errors,
        )

    async def async_step_delete_device(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Delete a device with optional ignore."""
        uid = self._edit_uid
        devices = self.config_entry.options.get(CONF_DEVICES, {})
        cfg = devices.get(uid, {})

        if user_input is not None:
            ignore = user_input.get("ignore", True)

            entry_data = self.hass.data.get(DOMAIN, {}).get(
                self.config_entry.entry_id, {}
            )
            controller: Any = entry_data.get(
                ENTRY_TELLSTICK_CONTROLLER
            )
            device_id_map: dict[str, Any] = entry_data.get(
                ENTRY_DEVICE_ID_MAP, {}
            )
            discovered: set[str] = entry_data.get("_discovered_uids", set())
            dev_reg = dr.async_get(self.hass)
            ent_reg = er.async_get(self.hass)
            entry_id = self.config_entry.entry_id

            # For sensors: collect all entries for the same sensor_id
            # (temp + hum share one physical device).
            uids_to_remove = [uid]
            if uid.startswith("sensor_"):
                sensor_id = cfg.get("sensor_id")
                if sensor_id is not None:
                    for other_uid, other_cfg in devices.items():
                        if (
                            other_uid != uid
                            and other_uid.startswith("sensor_")
                            and other_cfg.get("sensor_id") == sensor_id
                        ):
                            uids_to_remove.append(other_uid)

            new_devices = dict(devices)
            ignored = dict(
                self.config_entry.options.get(CONF_IGNORED_UIDS, {})
            )

            for remove_uid in uids_to_remove:
                remove_cfg = new_devices.pop(remove_uid, {})

                # Remove from telldusd
                if controller and remove_uid in device_id_map:
                    try:
                        await controller.remove_device(
                            device_id_map[remove_uid]
                        )
                    except Exception:  # noqa: BLE001
                        _LOGGER.warning(
                            "Could not remove %s from telldusd", remove_uid
                        )
                    device_id_map.pop(remove_uid, None)

                if ignore:
                    ignored[remove_uid] = remove_cfg.get(
                        CONF_DEVICE_NAME, remove_uid
                    )

                discovered.discard(remove_uid)

            # Remove entity registry entries so that if the same device is
            # later re-added with a new name it gets fresh entity_ids instead
            # of inheriting the old ones.  Single pass for all removed UIDs.
            # Issue #33.
            remove_unique_ids = {
                f"{entry_id}_{r}" for r in uids_to_remove
            }
            for ent in list(
                er.async_entries_for_config_entry(ent_reg, entry_id)
            ):
                if ent.unique_id in remove_unique_ids:
                    try:
                        ent_reg.async_remove(ent.entity_id)
                        # Clear the DeletedRegistryEntry tombstone so that if
                        # the same device is re-added later, HA creates a fresh
                        # entity_id instead of restoring the old one.  Issue #33.
                        ent_reg.deleted_entities.pop(
                            (ent.domain, ent.platform, ent.unique_id), None
                        )
                    except Exception:  # noqa: BLE001
                        _LOGGER.warning(
                            "Could not remove entity %s from registry",
                            ent.entity_id,
                        )

            # Remove from device registry.  Sensors use a shared device
            # identifier: sensor_{sensor_id} (no type suffix).
            if uid.startswith("sensor_"):
                sensor_id = cfg.get("sensor_id")
                dev_key = f"sensor_{sensor_id}" if sensor_id else uid
            else:
                dev_key = uid
            device_entry = dev_reg.async_get_device(
                identifiers={
                    (DOMAIN, f"{self.config_entry.entry_id}_{dev_key}")
                }
            )
            if device_entry:
                dev_id = device_entry.id
                # Clear what HA copies into the device tombstone so the old
                # area, labels, and name are not resurrected on re-add.
                # Issue #33.
                dev_reg.async_update_device(
                    dev_id, area_id=None, labels=set(), name_by_user=None
                )
                dev_reg.async_remove_device(dev_id)

            new_options = dict(self.config_entry.options)
            new_options[CONF_DEVICES] = new_devices
            if ignore:
                new_options[CONF_IGNORED_UIDS] = ignored

            return self.async_create_entry(title="", data=new_options)

        # Show base name for grouped sensors
        name = cfg.get(CONF_DEVICE_NAME, uid)
        if uid.startswith("sensor_"):
            name = _strip_sensor_suffix(name)

        return self.async_show_form(
            step_id="delete_device",
            data_schema=vol.Schema(
                {
                    vol.Required("ignore", default=True): bool,
                }
            ),
            description_placeholders={
                "name": name,
            },
        )

    # -----------------------------------------------------------------
    # Remove multiple devices
    # -----------------------------------------------------------------

    async def async_step_remove_devices(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Multi-select removal of devices."""
        devices = self.config_entry.options.get(CONF_DEVICES, {})
        if not devices:
            return self.async_abort(reason="no_devices")

        if user_input is not None:
            selected = user_input.get("devices", [])
            ignore = user_input.get("ignore", True)

            if not selected:
                return self.async_create_entry(
                    title="", data=dict(self.config_entry.options)
                )

            entry_data = self.hass.data.get(DOMAIN, {}).get(
                self.config_entry.entry_id, {}
            )
            controller: Any = entry_data.get(
                ENTRY_TELLSTICK_CONTROLLER
            )
            device_id_map: dict[str, Any] = entry_data.get(
                ENTRY_DEVICE_ID_MAP, {}
            )
            dev_reg = dr.async_get(self.hass)
            ent_reg = er.async_get(self.hass)
            entry_id = self.config_entry.entry_id
            discovered: set[str] = entry_data.get("_discovered_uids", set())

            new_devices = dict(devices)
            ignored = dict(
                self.config_entry.options.get(CONF_IGNORED_UIDS, {})
            )

            # Expand selection to include companion sensor entries
            all_uids: list[str] = []
            for uid in selected:
                all_uids.append(uid)
                if uid.startswith("sensor_"):
                    sel_cfg = new_devices.get(uid, {})
                    sid = sel_cfg.get("sensor_id")
                    if sid is not None:
                        for o_uid, o_cfg in new_devices.items():
                            if (
                                o_uid != uid
                                and o_uid.startswith("sensor_")
                                and o_cfg.get("sensor_id") == sid
                                and o_uid not in all_uids
                            ):
                                all_uids.append(o_uid)

            for uid in all_uids:
                cfg = new_devices.pop(uid, {})

                # Remove from telldusd
                if controller and uid in device_id_map:
                    try:
                        await controller.remove_device(device_id_map[uid])
                    except Exception:  # noqa: BLE001
                        pass
                    device_id_map.pop(uid, None)

                # Remove from device registry.  Sensors use shared device
                # identifier: sensor_{sensor_id} (no type suffix).
                if uid.startswith("sensor_"):
                    sensor_id = cfg.get("sensor_id")
                    dev_key = f"sensor_{sensor_id}" if sensor_id else uid
                else:
                    dev_key = uid
                device_entry = dev_reg.async_get_device(
                    identifiers={
                        (DOMAIN, f"{self.config_entry.entry_id}_{dev_key}")
                    }
                )
                if device_entry:
                    dev_id = device_entry.id
                    # Clear what HA copies into the device tombstone so the
                    # old area, labels, and name are not resurrected on
                    # re-add.  Issue #33.
                    dev_reg.async_update_device(
                        dev_id, area_id=None, labels=set(), name_by_user=None
                    )
                    dev_reg.async_remove_device(dev_id)

                if ignore:
                    ignored[uid] = cfg.get(CONF_DEVICE_NAME, uid)

                discovered.discard(uid)
                # Also clear the per-sensor-id dedup key so re-discovery fires
                # on the next event.  The discovery flow (automatic_add=False)
                # adds "sensor_{id}" to _discovered_uids; only discarding the
                # specific "sensor_{id}_{suffix}" leaves that key blocking
                # future discovery.  UID format: sensor_{sensor_id}_{suffix}.
                if uid.startswith("sensor_"):
                    parts = uid.split("_", 2)
                    if len(parts) >= 2:
                        discovered.discard(f"sensor_{parts[1]}")

            # Remove entity registry entries so that if the same device is
            # later re-added with a new name it gets fresh entity_ids instead
            # of inheriting the old ones.  Single pass for all removed UIDs.
            # Issue #33.
            remove_unique_ids = {f"{entry_id}_{u}" for u in all_uids}
            for ent in list(
                er.async_entries_for_config_entry(ent_reg, entry_id)
            ):
                if ent.unique_id in remove_unique_ids:
                    try:
                        ent_reg.async_remove(ent.entity_id)
                        # Clear the DeletedRegistryEntry tombstone so that if
                        # the same device is re-added later, HA creates a fresh
                        # entity_id instead of restoring the old one.  Issue #33.
                        ent_reg.deleted_entities.pop(
                            (ent.domain, ent.platform, ent.unique_id), None
                        )
                    except Exception:  # noqa: BLE001
                        _LOGGER.warning(
                            "Could not remove entity %s from registry",
                            ent.entity_id,
                        )

            new_options = dict(self.config_entry.options)
            new_options[CONF_DEVICES] = new_devices
            if ignore:
                new_options[CONF_IGNORED_UIDS] = ignored
            return self.async_create_entry(title="", data=new_options)

        # Group sensors by sensor_id in the multi-select
        labels: dict[str, str] = {}
        seen_sensor_ids: set[int] = set()
        for uid, cfg in devices.items():
            if uid.startswith("sensor_"):
                sid = cfg.get("sensor_id")
                if sid is not None and sid in seen_sensor_ids:
                    continue
                if sid is not None:
                    seen_sensor_ids.add(sid)
                labels[uid] = _build_device_label(
                    uid, cfg, sensor_grouped=True
                )
            else:
                labels[uid] = _build_device_label(uid, cfg)

        return self.async_show_form(
            step_id="remove_devices",
            data_schema=vol.Schema(
                {
                    vol.Required("devices"): cv.multi_select(labels),
                    vol.Required("ignore", default=True): bool,
                }
            ),
        )

    # -----------------------------------------------------------------
    # Manage ignored devices (un-ignore)
    # -----------------------------------------------------------------

    async def async_step_manage_ignored(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Un-ignore previously ignored devices so they can be re-detected."""
        ignored = dict(self.config_entry.options.get(CONF_IGNORED_UIDS, {}))
        if not ignored:
            return self.async_abort(reason="no_ignored")

        if user_input is not None:
            to_unignore = user_input.get("devices", [])
            for uid in to_unignore:
                ignored.pop(uid, None)

            new_options = dict(self.config_entry.options)
            new_options[CONF_IGNORED_UIDS] = ignored

            # Allow re-discovery for un-ignored UIDs
            entry_data = self.hass.data.get(DOMAIN, {}).get(
                self.config_entry.entry_id, {}
            )
            discovered: set[str] = entry_data.get("_discovered_uids", set())
            seen_proto_models: dict[str, float] = entry_data.get(
                "_discovered_protocol_models", {}
            )
            for uid in to_unignore:
                discovered.discard(uid)
                if uid.startswith("sensor_"):
                    # Also clear the per-sensor-id dedup key so re-discovery
                    # fires when automatic_add is off.  The discovery flow adds
                    # "sensor_{id}" (no suffix) to _discovered_uids; discarding
                    # only the specific "sensor_{id}_{suffix}" UID leaves that
                    # key in place and silently blocks the next event.
                    # UID format: sensor_{sensor_id}_{suffix}.
                    parts = uid.split("_", 2)
                    if len(parts) >= 2:
                        discovered.discard(f"sensor_{parts[1]}")
                else:
                    # Clear protocol+model deduplication so re-discovery can fire.
                    # UID format: "{protocol}_{model}_{house}_{unit}".
                    # proto_model_key used in _fire_device_discovery is "{protocol}_{model}".
                    parts = uid.split("_", 2)
                    if len(parts) >= 2:
                        seen_proto_models.pop(f"{parts[0]}_{parts[1]}", None)

            return self.async_create_entry(title="", data=new_options)

        labels: dict[str, str] = {uid: name for uid, name in ignored.items()}

        return self.async_show_form(
            step_id="manage_ignored",
            data_schema=vol.Schema(
                {
                    vol.Required("devices"): cv.multi_select(labels),
                }
            ),
        )

    async def async_step_clear_ignored(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Forget every ignored device, in one click.

        Both remove screens tick "also ignore" by default, so clearing a hub
        leaves every removed UID in ``ignored_uids`` and every receive path
        skips it for good.  That makes "remove everything and see what this
        receiver hears" impossible to test: nothing can be detected again.
        This drops the whole list, and the runtime dedup state that would
        otherwise still swallow the first signal, so the next transmission is
        treated like one on a fresh hub.
        """
        ignored = dict(self.config_entry.options.get(CONF_IGNORED_UIDS, {}))
        if not ignored:
            return self.async_abort(reason="no_ignored")

        new_options = dict(self.config_entry.options)
        new_options[CONF_IGNORED_UIDS] = {}

        # The ignore list is not the only memory of these UIDs: the running
        # entry also remembers what it has already reported this session and
        # how recently it saw each protocol+model.  Clear both, exactly like
        # un-ignoring a single device does.
        entry_data = self.hass.data.get(DOMAIN, {}).get(
            self.config_entry.entry_id
        )
        if entry_data is not None:
            discovered: set[str] = entry_data.get("_discovered_uids", set())
            seen_proto_models: dict[str, float] = entry_data.get(
                "_discovered_protocol_models", {}
            )
            for uid in ignored:
                discovered.discard(uid)
                parts = uid.split("_", 2)
                if uid.startswith("sensor_"):
                    # The discovery flow dedups sensors by sensor_{id}.
                    if len(parts) >= 2:
                        discovered.discard(f"sensor_{parts[1]}")
                elif len(parts) >= 2:
                    seen_proto_models.pop(f"{parts[0]}_{parts[1]}", None)
            entry_data["_last_discovery_fire_time"] = 0.0

        _LOGGER.info(
            "Cleared %d ignored device(s) on %s — they can be detected again",
            len(ignored),
            self.config_entry.title,
        )
        self.hass.config_entries.async_update_entry(
            self.config_entry, options=new_options
        )
        return self.async_abort(reason="ignored_cleared")


_SubentryBase = ConfigSubentryFlow if ConfigSubentryFlow is not None else config_entries.OptionsFlow

class TellStickLocalAddDeviceFlow(_SubentryBase):  # type: ignore[misc]
    """Handle adding a 433 MHz device via the 'Add device' button."""

    _device_type: str = ""
    _new_device: dict[str, Any] = {}
    _widget_id: int = 8  # populated by by_brand / by_protocol step
    # Values the user submitted when the duplicate warning was shown, so the
    # "change the code" option reopens the form on those values instead of
    # jumping back to the next free defaults.
    _params_prefill: dict[str, Any] | None = None
    # Devices the chosen house/unit would also trigger (set with the warning).
    _duplicate_conflicts: list[tuple[str, str]] | None = None
    # Curtain motor: built by the Add form, persisted after the pairing screen
    _curtain_device_data: dict[str, Any] | None = None
    _curtain_uid_suffix: str = ""
    # Learned Luxorparts device waiting for its OFF button.
    _lx_off_uid: str = ""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step 0: Choose how to find the device — by brand or by protocol.

        For Net/ZNet backends the protocol list is split into two:
        - "raw pulse" = protocols with raw pulse-train encoders (reliable)
        - "TellStick native" = firmware handles encoding (unit+1 bug compensated,
          but only house/unit passed — protocols needing code/system/fade may fail)
        For Duo backend all protocols work natively via telldusd.
        """
        entry = self._get_entry()
        if entry.data.get(CONF_MIRROR_OF):
            return self.async_abort(reason="mirror_is_secondary")
        backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)
        if backend == BACKEND_NET:
            return self.async_show_menu(
                step_id="user",
                menu_options=[
                    "by_brand",
                    "by_protocol_native",
                    "by_protocol_native_nofix",
                ],
            )
        return self.async_show_menu(
            step_id="user",
            menu_options=["by_brand", "by_protocol"],
        )

    # -----------------------------------------------------------------
    # Luxorparts: learned from its own remote
    # -----------------------------------------------------------------

    def _luxorparts_frames(self, entry: ConfigEntry) -> list[dict[str, Any]]:
        """Luxorparts frames heard by this hub or by a hub that mirrors it.

        A mirror entry owns the receivers while its devices live on the
        primary entry (and the other way round), so learning on either of them
        has to look at both listeners: the remote is heard on one, the switch
        being created belongs to the other.
        """
        related = {entry.entry_id}
        mirror_of = entry.data.get(CONF_MIRROR_OF)
        if mirror_of:
            related.add(mirror_of)
        for other in self.hass.config_entries.async_entries(DOMAIN):
            if other.data.get(CONF_MIRROR_OF) == entry.entry_id:
                related.add(other.entry_id)

        frames: list[dict[str, Any]] = []
        for entry_id in related:
            entry_data = self.hass.data.get(DOMAIN, {}).get(entry_id) or {}
            listener = entry_data.get(ENTRY_RECEIVER_LISTENER)
            frames.extend(getattr(listener, "luxorparts", []) or [])
        return sorted(frames, key=lambda frame: float(frame.get("at") or 0))

    def _luxorparts_capture(self, entry: ConfigEntry) -> dict[str, Any] | None:
        """Newest Luxorparts frame heard inside the learn window."""
        for frame in reversed(self._luxorparts_frames(entry)):
            if time.time() - float(frame.get("at") or 0) > _LX_LEARN_WINDOW:
                continue
            return frame
        return None

    def _async_store_luxorparts(
        self,
        entry: ConfigEntry,
        *,
        code: int,
        action: str,
        name: str = "",
        target: str = "",
    ) -> tuple[str | None, bool]:
        """Store one heard code on a learned Luxorparts device.

        Returns ``(uid, is_new)``; ``uid`` is None when the code already
        belongs to another learned device.  Storing a second button reloads
        the entry, because the switch entity is built from the codes the entry
        had when its platform set up.
        """
        learned = dict(entry.options.get(CONF_LX_LEARNED, {}))
        devices = dict(entry.options.get(CONF_DEVICES, {}))
        # A pair whose device was deleted must not keep its code reserved: the
        # store outlives the device, and a stale entry would refuse the very
        # code the user is trying to learn again.
        is_new = not (target and target in learned and target in devices)

        if is_new:
            used = {
                value
                for uid_, item in learned.items()
                if uid_ in devices
                for value in (item.get("on"), item.get("off"))
                if value is not None
            }
            if code in used:
                return None, False
            pair: dict[str, Any] = {
                "name": name or f"Luxorparts {code:x}",
                "on": None,
                "off": None,
                "added": time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            # The UID is seeded from the code, so it has to be in the pair
            # before it is derived — otherwise every device is "..._0".
            pair[action] = code
            uid = luxorparts_learned_uid(pair)
        else:
            uid = target
            pair = dict(learned[uid])

        pair[action] = code
        learned[uid] = pair

        codes = {key: pair[key] for key in ("on", "off") if pair.get(key) is not None}
        devices[uid] = {
            CONF_DEVICE_NAME: pair.get("name", uid),
            CONF_DEVICE_PROTOCOL: "luxorparts",
            CONF_DEVICE_MODEL: LX_LEARNED_MODEL,
            CONF_DEVICE_HOUSE: pair.get("house", ""),
            CONF_DEVICE_UNIT: pair.get("unit", ""),
            CONF_DEVICE_ENCODING: "",
            "codes": codes,
            "params": {},
        }
        new_options = dict(entry.options)
        new_options[CONF_DEVICES] = devices
        new_options[CONF_LX_LEARNED] = learned
        self.hass.config_entries.async_update_entry(entry, options=new_options)
        entry_data = self.hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
        (entry_data or {}).setdefault("_discovered_uids", set()).add(uid)

        if is_new:
            async_dispatcher_send(
                self.hass,
                SIGNAL_NEW_DEVICE.format(entry.entry_id),
                RawDeviceEvent(
                    raw=(
                        "class:command;protocol:luxorparts;"
                        f"model:{normalize_rf_model(LX_LEARNED_MODEL)};"
                        f"house:{pair.get('house', '')};unit:{pair.get('unit', '')};"
                        f"method:turn{action};"
                        f"_catalog_model:{LX_LEARNED_MODEL};"
                        f"_device_uid:{uid};"
                    ),
                    controller_id=0,
                ),
            )
        else:
            # The switch already exists, so hand it the new pair.  Reloading
            # here would mark its entities "disabled by integration".
            async_dispatcher_send(
                self.hass,
                SIGNAL_LX_CODES_UPDATED,
                {"uid": uid, "codes": codes, "name": pair.get("name", uid)},
            )
        return uid, is_new

    async def async_step_luxorparts_capture(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Learn a Luxorparts device by hearing its own remote.

        Luxorparts receivers learn a code by hearing it, and the remote is the
        only source of truth for what a given button sends.  Storing the
        captured code and replaying it verbatim means a device learned this
        way never depends on a generated pair or on guessing house/unit.
        """
        entry = self._get_entry()
        learned = dict(entry.options.get(CONF_LX_LEARNED, {}))
        errors: dict[str, str] = {}

        if user_input is not None:
            target = (user_input.get("target") or "").strip()
            captured = self._luxorparts_capture(entry)
            if captured is None:
                errors["base"] = "nothing_heard"
            else:
                code = int(captured["bits"]) << 3
                # A device missing a button is completed with the button the
                # user pressed; a new device always starts with its ON code.
                action = "on"
                if target in learned and learned[target].get("on") is not None:
                    action = "off"
                uid, is_new = self._async_store_luxorparts(
                    entry,
                    code=code,
                    action=action,
                    name=(user_input.get("name") or "").strip(),
                    target=target,
                )
                if uid is None:
                    errors["base"] = "already_added"
                else:
                    self._lx_off_uid = uid if (is_new and action == "on") else ""
                    if self._lx_off_uid:
                        return await self.async_step_luxorparts_off()
                    return self.async_abort(reason="device_added")

        present = set(entry.options.get(CONF_DEVICES, {}))
        target_options: dict[str, str] = {"": "— Add as a new device —"}
        for uid, pair in learned.items():
            if uid not in present:
                continue
            missing = (
                "on"
                if pair.get("on") is None
                else ("off" if pair.get("off") is None else "")
            )
            label = pair.get("name", uid)
            if missing:
                label = f"Add the {missing.upper()} button to: {label}"
            target_options[uid] = label

        return self.async_show_form(
            step_id="luxorparts_capture",
            data_schema=vol.Schema(
                {
                    vol.Optional(
                        "name", default=self._new_device.get(CONF_DEVICE_NAME, "")
                    ): str,
                    vol.Optional("target", default=""): vol.In(target_options),
                }
            ),
            errors=errors,
            description_placeholders={"seconds": str(int(_LX_LEARN_WINDOW))},
        )

    async def async_step_luxorparts_off(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Second half of the learn path: the OFF button of the same remote."""
        entry = self._get_entry()
        uid = getattr(self, "_lx_off_uid", "") or ""
        learned = dict(entry.options.get(CONF_LX_LEARNED, {}))
        pair = learned.get(uid) or {}
        errors: dict[str, str] = {}

        if user_input is not None:
            if not uid or user_input.get("skip_off", False):
                return self.async_abort(reason="device_added")
            captured = self._luxorparts_capture(entry)
            if captured is None:
                errors["base"] = "nothing_heard"
            else:
                code = int(captured["bits"]) << 3
                if pair.get("on") == code:
                    errors["base"] = "same_code"
                else:
                    self._async_store_luxorparts(
                        entry, code=code, action="off", target=uid
                    )
                    return self.async_abort(reason="device_added")

        return self.async_show_form(
            step_id="luxorparts_off",
            data_schema=vol.Schema(
                {vol.Optional("skip_off", default=False): bool}
            ),
            errors=errors,
            description_placeholders={
                "name": pair.get("name", ""),
                "seconds": str(int(_LX_LEARN_WINDOW)),
            },
        )

    async def async_step_by_brand(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Search by brand name (existing catalog).

        The Kjell / Tuya curtain motor appears here like any other brand, even
        though it has its own flow — it speaks no telldusd protocol, so it is
        not in the catalog map.
        """
        if user_input is not None:
            self._device_type = user_input["device_type"]
            if self._device_type == LX_LEARN_LABEL:
                # No codes to type in: this device is learned from its remote.
                self._new_device = {CONF_DEVICE_NAME: user_input["name"]}
                return await self.async_step_luxorparts_capture()
            if self._device_type == GENERIC_RF_IMPORT_LABEL:
                self._generic_rf_name = user_input["name"]
                return await self.async_step_generic_rf_import()
            if self._device_type == RF_PROTOCOLS_LABEL:
                self._rf_protocol_name = user_input["name"]
                return await self.async_step_rf_protocol_pick()
            if self._device_type == BRAND_CATALOG_LABEL:
                self._new_device = {CONF_DEVICE_NAME: user_input["name"]}
                return await self.async_step_tuya_curtain()
            protocol, model, widget = DEVICE_CATALOG_MAP[self._device_type]
            self._widget_id = widget
            self._params_prefill = None
            self._duplicate_conflicts = None
            self._new_device = {
                CONF_DEVICE_NAME: user_input["name"],
                CONF_DEVICE_PROTOCOL: protocol,
                CONF_DEVICE_MODEL: model,
            }
            return await self.async_step_params()

        return self.async_show_form(
            step_id="by_brand",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): str,
                    vol.Required(
                        "device_type",
                        default=DEVICE_CATALOG_LABELS[0],
                    ): vol.In(
                        [
                            *DEVICE_CATALOG_LABELS,
                            GENERIC_RF_IMPORT_LABEL,
                            LX_LEARN_LABEL,
                            BRAND_CATALOG_LABEL,
                            *(
                                [RF_PROTOCOLS_LABEL]
                                if self._get_entry().data.get(CONF_BACKEND) == BACKEND_RF
                                else []
                            ),
                        ]
                    ),
                }
            ),
        )

    async def async_step_by_protocol(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Search by protocol name (Duo backend — all protocols work)."""
        if user_input is not None:
            self._device_type = user_input["device_type"]
            if self._device_type == LX_LEARN_LABEL:
                self._new_device = {CONF_DEVICE_NAME: user_input["name"]}
                return await self.async_step_luxorparts_capture()
            if self._device_type == GENERIC_RF_IMPORT_LABEL:
                self._generic_rf_name = user_input["name"]
                return await self.async_step_generic_rf_import()
            if self._device_type == RF_PROTOCOLS_LABEL:
                self._rf_protocol_name = user_input["name"]
                return await self.async_step_rf_protocol_pick()
            if self._device_type == PROTOCOL_CATALOG_LABEL:
                self._new_device = {CONF_DEVICE_NAME: user_input["name"]}
                return await self.async_step_tuya_curtain()
            protocol, model, widget = PROTOCOL_MODEL_MAP[self._device_type]
            self._widget_id = widget
            self._params_prefill = None
            self._duplicate_conflicts = None
            self._new_device = {
                CONF_DEVICE_NAME: user_input["name"],
                CONF_DEVICE_PROTOCOL: protocol,
                CONF_DEVICE_MODEL: model,
            }
            return await self.async_step_params()

        return self.async_show_form(
            step_id="by_protocol",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): str,
                    vol.Required(
                        "device_type",
                        default=PROTOCOL_MODEL_LABELS[0],
                    ): vol.In(
                        [
                            *PROTOCOL_MODEL_LABELS,
                            GENERIC_RF_IMPORT_LABEL,
                            LX_LEARN_LABEL,
                            PROTOCOL_CATALOG_LABEL,
                            *(
                                [RF_PROTOCOLS_LABEL]
                                if self._get_entry().data.get(CONF_BACKEND) == BACKEND_RF
                                else []
                            ),
                        ]
                    ),
                }
            ),
        )

    async def async_step_by_protocol_raw(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Net/ZNet: add by protocol using raw pulse-train encoding.

        Protocols with dedicated raw pulse-train encoders (arctech,
        everflourish) use them to bypass all ZNet firmware bugs.  Other
        protocols fall through to the native firmware path at send time.
        """
        if user_input is not None:
            self._device_type = user_input["device_type"]
            if self._device_type == LX_LEARN_LABEL:
                self._new_device = {CONF_DEVICE_NAME: user_input["name"]}
                return await self.async_step_luxorparts_capture()
            protocol, model, widget = PROTOCOL_RAW_MAP[self._device_type]
            self._widget_id = widget
            self._params_prefill = None
            self._duplicate_conflicts = None
            self._new_device = {
                CONF_DEVICE_NAME: user_input["name"],
                CONF_DEVICE_PROTOCOL: protocol,
                CONF_DEVICE_MODEL: model,
                CONF_DEVICE_ENCODING: ENCODING_RAW,
            }
            return await self.async_step_params()

        return self.async_show_form(
            step_id="by_protocol_raw",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): str,
                    vol.Required(
                        "device_type",
                        default=PROTOCOL_RAW_LABELS[0],
                    ): vol.In([*PROTOCOL_RAW_LABELS, LX_LEARN_LABEL]),
                }
            ),
        )

    async def async_step_by_protocol_native(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Net/ZNet: add by protocol using TellStick native encoding.

        All protocols are handled by the ZNet firmware's built-in Python
        protocol stack.  The firmware's unit+1 bug is compensated for, but
        only house/unit parameters are passed — protocols needing code,
        system, or fade may not work correctly.
        """
        if user_input is not None:
            self._device_type = user_input["device_type"]
            if self._device_type == LX_LEARN_LABEL:
                self._new_device = {CONF_DEVICE_NAME: user_input["name"]}
                return await self.async_step_luxorparts_capture()
            protocol, model, widget = PROTOCOL_NATIVE_MAP[self._device_type]
            self._widget_id = widget
            self._params_prefill = None
            self._duplicate_conflicts = None
            self._new_device = {
                CONF_DEVICE_NAME: user_input["name"],
                CONF_DEVICE_PROTOCOL: protocol,
                CONF_DEVICE_MODEL: model,
                CONF_DEVICE_ENCODING: ENCODING_NATIVE,
            }
            return await self.async_step_params()

        return self.async_show_form(
            step_id="by_protocol_native",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): str,
                    vol.Required(
                        "device_type",
                        default=PROTOCOL_NATIVE_LABELS[0],
                    ): vol.In([*PROTOCOL_NATIVE_LABELS, LX_LEARN_LABEL]),
                }
            ),
        )

    async def async_step_by_protocol_native_nofix(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Net/ZNet: add by protocol using native encoding WITHOUT unit-1 fix.

        Same as native but does NOT compensate for the ZNet firmware's
        unit+1 bug.  Useful for testing whether the bug actually applies
        to a given protocol.
        """
        if user_input is not None:
            self._device_type = user_input["device_type"]
            if self._device_type == LX_LEARN_LABEL:
                self._new_device = {CONF_DEVICE_NAME: user_input["name"]}
                return await self.async_step_luxorparts_capture()
            protocol, model, widget = PROTOCOL_NATIVE_MAP[self._device_type]
            self._widget_id = widget
            self._params_prefill = None
            self._duplicate_conflicts = None
            self._new_device = {
                CONF_DEVICE_NAME: user_input["name"],
                CONF_DEVICE_PROTOCOL: protocol,
                CONF_DEVICE_MODEL: model,
                CONF_DEVICE_ENCODING: ENCODING_NATIVE_NOFIX,
            }
            return await self.async_step_params()

        return self.async_show_form(
            step_id="by_protocol_native_nofix",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): str,
                    vol.Required(
                        "device_type",
                        default=PROTOCOL_NATIVE_LABELS[0],
                    ): vol.In(PROTOCOL_NATIVE_LABELS),
                }
            ),
        )

    async def async_step_params(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step 2: pick device-specific parameters.

        The house code is a number box checked here against the selected
        protocol's range. Other numeric fields render as sliders that start
        on the first combination no stored device of the same protocol uses.
        A combination that would also trigger an existing device goes through
        ``async_step_duplicate_warning`` before pairing.
        """
        errors: dict[str, str] = {}
        widget = self._widget_id
        protocol = self._new_device.get(CONF_DEVICE_PROTOCOL, "")
        model = self._new_device.get(CONF_DEVICE_MODEL, "")
        entry = self._get_entry()
        existing_devices: dict[str, Any] = entry.options.get(CONF_DEVICES, {})

        if user_input is not None:
            # Validate non-empty string fields
            fields = WIDGET_PARAMS[widget]
            valid = True
            for spec in fields:
                name = spec["name"]
                if spec["type"] == "str" and not str(user_input.get(name, "")).strip():
                    valid = False
            if not valid:
                errors["base"] = "invalid_code"
            else:
                # Store the telldusd parameter values.  Letter houses (Nexa
                # codeswitch A-P) come back from their slider as 1..N, so map
                # the number back to the letter the protocol expects.
                params: dict[str, str] = {}
                for spec in fields:
                    name = spec["name"]
                    raw = user_input[name]
                    if spec["type"] == "letter":
                        params[name] = _letter_param(spec, raw)
                    elif spec["type"] in ("int", "slider"):
                        params[name] = str(int(float(raw)))
                    else:
                        params[name] = str(raw)

                # Luxorparts: the slider picks an entry from that path's list
                # of on/off pairs.  Store the pair's house/unit so the send
                # paths, the UID and the learn button stay unchanged.
                if protocol == "luxorparts":
                    resolved = _luxorparts_params(model, params)
                    if resolved is None:
                        errors["base"] = "invalid_pair"
                    else:
                        params = resolved

            if not errors:
                house_errors = _validate_house_code(
                    protocol,
                    widget,
                    params.get("house", ""),
                )
                if house_errors:
                    # Generic message under the house field first; the
                    # protocol hint follows at the bottom of the form.
                    errors["house"] = house_errors[0]
                    if len(house_errors) > 1:
                        errors["base"] = house_errors[1]
                else:
                    house = params.get(
                        "house", params.get("code", params.get("system", ""))
                    )
                    unit = params.get("unit", params.get("units", ""))
                    conflicts = _conflicting_devices(
                        existing_devices, protocol, house, unit
                    )
                    if conflicts:
                        self._params_prefill = dict(params)
                        self._duplicate_conflicts = conflicts
                        return await self.async_step_duplicate_warning()
                    return await self._accept_params(params)

        schema = _build_params_schema(
            widget,
            existing_devices=existing_devices,
            protocol=protocol,
            model=model,
            prefill=self._params_prefill if user_input is None else user_input,
        )
        house_spec = _house_spec(widget) or {}
        house_range = _house_range_text(widget)
        house_range_note = (
            f" **House code range: {house_range}.**" if house_range else ""
        )
        house_box_note = (
            " The house code is a number box, other numeric fields are sliders, "
            "and letter house codes are picked from a list. They start on the "
            "**first free code** — the first house/unit combination no device "
            "on this protocol uses yet."
            if house_range
            else ""
        )
        return self.async_show_form(
            step_id="params",
            data_schema=schema,
            description_placeholders={
                "device_type": self._device_type,
                "house_box_note": house_box_note,
                "house_range_note": house_range_note,
                "protocol": protocol,
                "min": str(house_spec.get("min", "")),
                "max": str(house_spec.get("max", "")),
            },
            errors=errors,
        )

    async def _accept_params(
        self, params: dict[str, str]
    ) -> SubentryFlowResult:
        """Store the chosen parameters on the pending device and pair it."""
        self._new_device[CONF_DEVICE_HOUSE] = params.get(
            "house", params.get("code", params.get("system", ""))
        )
        self._new_device[CONF_DEVICE_UNIT] = params.get(
            "unit", params.get("units", "")
        )
        self._new_device["params"] = params
        self._params_prefill = None
        self._duplicate_conflicts = None
        return await self.async_step_confirm()

    async def async_step_duplicate_warning(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Warn that the chosen code also triggers an existing device.

        The user can go back and change the parameters or add the device
        anyway.  Shown for every manual add path, because they all share
        ``async_step_params``.
        """
        conflicts = self._duplicate_conflicts or []
        names = "\n".join(f"- **{name}** (`{uid}`)" for uid, name in conflicts)
        params = self._params_prefill or {}
        return self.async_show_menu(
            step_id="duplicate_warning",
            menu_options=["duplicate_change", "duplicate_proceed"],
            description_placeholders={
                "name": self._new_device.get(CONF_DEVICE_NAME, ""),
                "house": str(
                    params.get(
                        "house", params.get("code", params.get("system", ""))
                    )
                ),
                "unit": str(params.get("unit", params.get("units", ""))),
                "devices": names,
            },
        )

    async def async_step_duplicate_change(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Go back to the parameter form with the submitted values."""
        return await self.async_step_params()

    async def async_step_duplicate_proceed(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add the device on the colliding code anyway."""
        return await self._accept_params(dict(self._params_prefill or {}))

    async def async_step_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Send the RF teach/pairing signal after user puts device in learn mode.

        Works for both backends:
        - **Duo**: registers the device with telldusd (``add_device`` → int ID),
          sends a LEARN signal via that ID, stores the int in ``device_id_map``.
        - **Net/ZNet**: no telldusd registry; builds a device dict from the
          stored parameters and sends a LEARN RF command directly via UDP.
          Stores the device dict in ``device_id_map`` so all subsequent
          turn_on / turn_off / dim calls work.
        """
        errors: dict[str, str] = {}

        if user_input is not None:
            entry = self._get_entry()
            backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)
            try:
                entry_data = self.hass.data[DOMAIN].get(entry.entry_id, {})
                controller: Any = entry_data.get(
                    ENTRY_TELLSTICK_CONTROLLER
                )
                if controller is None:
                    raise RuntimeError("Controller not available")

                if self._new_device.get(CONF_DEVICE_PROTOCOL) == "luxorparts":
                    # Luxorparts has no protocol stack anywhere: telldusd does
                    # not know it and the encoders have no frame for it, so it
                    # must be handled before the backend split.  Its receivers
                    # learn from the ON code itself, so that burst is the teach
                    # signal.  This has to run on every backend, otherwise an
                    # RF/Net entry asks its transport for a learn frame that
                    # does not exist and nothing is transmitted.
                    lx_dict: dict[str, Any] = {
                        CONF_DEVICE_PROTOCOL: "luxorparts",
                        CONF_DEVICE_MODEL: self._new_device.get(CONF_DEVICE_MODEL, ""),
                        CONF_DEVICE_HOUSE: self._new_device.get(CONF_DEVICE_HOUSE, ""),
                        CONF_DEVICE_UNIT: self._new_device.get(CONF_DEVICE_UNIT, ""),
                        CONF_DEVICE_ENCODING: "",
                    }
                    # Send ON command with normal repeats as "learn" signal
                    try:
                        house_int = int(self._new_device.get(CONF_DEVICE_HOUSE, 0))
                        unit_int = int(self._new_device.get(CONF_DEVICE_UNIT, 1))
                        model = self._new_device.get(CONF_DEVICE_MODEL, "")
                        codes = luxorparts_generate_codes(house_int, unit_int)
                        on_code = codes["on"]
                        variant = model.split(":", 1)[1] if ":" in model else ""
                        raw_cmd = luxorparts_build_raw_command(on_code, variant)
                        await controller.send_raw_command(raw_cmd)
                    except Exception:  # noqa: BLE001
                        _LOGGER.warning("LX learn-via-on failed, device still added")
                    device_id_map_entry = lx_dict
                elif backend in (BACKEND_NET, BACKEND_RF):
                    # Net/ZNet and radio-frequency backends have no device
                    # registry: the parameter dict is what every later command
                    # is encoded from, so it is also what goes in the device
                    # map.  Build it and send the learn/teach frame directly.
                    device_dict: dict[str, Any] = {
                        CONF_DEVICE_PROTOCOL: self._new_device[CONF_DEVICE_PROTOCOL],
                        CONF_DEVICE_MODEL: self._new_device.get(CONF_DEVICE_MODEL, ""),
                        CONF_DEVICE_HOUSE: self._new_device.get(CONF_DEVICE_HOUSE, ""),
                        CONF_DEVICE_UNIT: self._new_device.get(CONF_DEVICE_UNIT, ""),
                        CONF_DEVICE_ENCODING: self._new_device.get(CONF_DEVICE_ENCODING, ""),
                    }
                    await controller.learn(device_dict)
                    device_id_map_entry: Any = device_dict
                else:
                    # Duo backend: register with telldusd, then send LEARN.
                    params = dict(self._new_device.get("params", {}))
                    if not params:
                        if house := self._new_device.get(CONF_DEVICE_HOUSE):
                            params["house"] = house
                        if unit := self._new_device.get(CONF_DEVICE_UNIT):
                            params["unit"] = unit

                    telldusd_id = await controller.add_device(
                        self._new_device[CONF_DEVICE_NAME],
                        self._new_device[CONF_DEVICE_PROTOCOL],
                        self._new_device.get(CONF_DEVICE_MODEL, ""),
                        params,
                    )
                    # Send the RF teach signal – receiver must already be in learn mode
                    await controller.learn(telldusd_id)
                    device_id_map_entry = telldusd_id

            except Exception:  # noqa: BLE001
                _LOGGER.exception("Failed to teach device")
                errors["base"] = "teach_failed"
            else:
                # Keys are protocol + model + house + unit, so a device added on
                # a code another device already uses ("Add it anyway") needs a
                # unique key — otherwise it overwrites that device instead of
                # becoming a second one.  The RF codes stay identical.
                existing_devices = dict(entry.options.get(CONF_DEVICES, {}))
                device_uid = _unique_device_uid(
                    build_device_uid(
                        self._new_device[CONF_DEVICE_PROTOCOL],
                        self._new_device.get(CONF_DEVICE_MODEL, ""),
                        self._new_device.get(CONF_DEVICE_HOUSE, ""),
                        self._new_device.get(CONF_DEVICE_UNIT, ""),
                    ),
                    existing_devices,
                )

                # Store device ID / dict in runtime map so the entity can
                # send commands immediately (without a restart).
                device_id_map: dict[str, Any] = entry_data.get(
                    ENTRY_DEVICE_ID_MAP, {}
                )
                device_id_map[device_uid] = device_id_map_entry

                # Register on all mirror controllers too
                from . import _register_device_on_mirror  # noqa: PLC0415

                for mirror in entry_data.get(ENTRY_MIRRORS, []):
                    await _register_device_on_mirror(
                        mirror,
                        device_uid,
                        self._new_device[CONF_DEVICE_NAME],
                        self._new_device[CONF_DEVICE_PROTOCOL],
                        self._new_device.get(CONF_DEVICE_MODEL, ""),
                        self._new_device.get(CONF_DEVICE_HOUSE, ""),
                        self._new_device.get(CONF_DEVICE_UNIT, ""),
                        self._new_device.get(CONF_DEVICE_ENCODING, ""),
                    )

                # Persist in entry.options[CONF_DEVICES]
                existing_devices[device_uid] = {
                    CONF_DEVICE_NAME: self._new_device[CONF_DEVICE_NAME],
                    CONF_DEVICE_PROTOCOL: self._new_device[CONF_DEVICE_PROTOCOL],
                    CONF_DEVICE_MODEL: self._new_device.get(CONF_DEVICE_MODEL, ""),
                    CONF_DEVICE_HOUSE: self._new_device.get(CONF_DEVICE_HOUSE, ""),
                    CONF_DEVICE_UNIT: self._new_device.get(CONF_DEVICE_UNIT, ""),
                    CONF_DEVICE_ENCODING: self._new_device.get(CONF_DEVICE_ENCODING, ""),
                    "params": self._new_device.get("params", {}),
                }
                new_options = dict(entry.options)
                new_options[CONF_DEVICES] = existing_devices
                self.hass.config_entries.async_update_entry(
                    entry, options=new_options
                )

                # Mark device as discovered so that any pending deferred RF
                # echo events (from the TellStick Duo receiving its own learn
                # signal back) are skipped by _process_unknown_event instead
                # of running _auto_add_device and issuing a redundant
                # async_update_entry that can disable the entities in HA 2026.3+.
                entry_data.setdefault("_discovered_uids", set()).add(device_uid)

                # Dispatch a synthetic RawDeviceEvent so platforms create the
                # entity immediately.  Use the RF-normalized model name so
                # the UID built from the event matches the one in device_id_map.
                # Include the full catalog model as _catalog_model so light.py
                # and switch.py can determine the entity type without relying
                # on the entry.options lookup (which may not be visible yet
                # if async_update_entry hasn't propagated to MappingProxyType).
                protocol = self._new_device[CONF_DEVICE_PROTOCOL]
                catalog_model = self._new_device.get(CONF_DEVICE_MODEL, "")
                rf_model = normalize_rf_model(catalog_model)
                house_str = self._new_device.get(CONF_DEVICE_HOUSE, "")
                unit_str = self._new_device.get(CONF_DEVICE_UNIT, "")
                synthetic = RawDeviceEvent(
                    raw=(
                        f"class:command;protocol:{protocol};model:{rf_model};"
                        f"house:{house_str};unit:{unit_str};method:turnon;"
                        f"_catalog_model:{catalog_model};"
                        # The stored key may carry a ``_2`` suffix when the code
                        # is shared, so hand the entity its exact key.
                        f"_device_uid:{device_uid};"
                    ),
                    controller_id=0,
                )
                async_dispatcher_send(
                    self.hass,
                    SIGNAL_NEW_DEVICE.format(entry.entry_id),
                    synthetic,
                )

                # Don't create a subentry record
                return self.async_abort(reason="device_added")

        return self.async_show_form(
            step_id="confirm",
            description_placeholders={
                "name": self._new_device.get(CONF_DEVICE_NAME, ""),
                "protocol": self._new_device.get(CONF_DEVICE_PROTOCOL, ""),
                "model": self._new_device.get(CONF_DEVICE_MODEL, ""),
                "house": self._new_device.get(CONF_DEVICE_HOUSE, ""),
                "unit": self._new_device.get(CONF_DEVICE_UNIT, ""),
            },
            errors=errors,
        )

    # ------------------------------------------------------------------
    # Generic RF record & replay flow
    # ------------------------------------------------------------------

    # Instance state for the generic RF recording flow
    _generic_rf_name: str = ""
    _generic_rf_device_type: str = GENERIC_RF_TYPE_SWITCH
    _generic_rf_timings_on: list[int] | None = None
    _generic_rf_timings_off: list[int] | None = None
    _generic_rf_timings_up: list[int] | None = None
    _generic_rf_timings_down: list[int] | None = None
    _generic_rf_timings_stop: list[int] | None = None
    _generic_rf_timings_dim_levels: dict[int, list[int]] = {}
    _generic_rf_listen_unsub: Any = None
    _generic_rf_captured: dict | None = None
    _generic_rf_repeat_count: int = 10
    _generic_rf_log_position: int = 0
    _generic_rf_listen_started: float = 0.0
    _rf_protocol_name: str = ""
    _rf_protocol_key: str = ""
    _rtl433_addon_slug_cache: str | None = None

    async def async_step_generic_rf(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: enter a name for the Generic RF device, device type, and repeat count."""
        entry = self._get_entry()
        backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)

        if user_input is not None:
            self._generic_rf_name = user_input["name"]
            self._generic_rf_device_type = user_input.get("device_type", GENERIC_RF_TYPE_SWITCH)
            self._generic_rf_repeat_count = int(user_input.get("repeat_count", 10))
            # Reset timings for new recording
            self._generic_rf_timings_on = None
            self._generic_rf_timings_off = None
            self._generic_rf_timings_up = None
            self._generic_rf_timings_down = None
            self._generic_rf_timings_stop = None
            self._generic_rf_timings_dim_levels = {}
            
            # Route to appropriate capture flow based on device type
            if self._generic_rf_device_type == GENERIC_RF_TYPE_SWITCH:
                return await self.async_step_generic_rf_listen_on()
            elif self._generic_rf_device_type == GENERIC_RF_TYPE_LIGHT:
                return await self.async_step_generic_rf_listen_on()
            elif self._generic_rf_device_type == GENERIC_RF_TYPE_COVER:
                return await self.async_step_generic_rf_listen_up()
            return await self.async_step_generic_rf_listen_on()

        description = ""
        if backend != BACKEND_DUO:
            description = "warning_not_duo"

        return self.async_show_form(
            step_id="generic_rf",
            data_schema=vol.Schema(
                {
                    vol.Required("name"): str,
                    vol.Required("device_type", default=GENERIC_RF_TYPE_SWITCH): vol.In(
                        {
                            GENERIC_RF_TYPE_SWITCH: "Switch (ON/OFF)",
                            GENERIC_RF_TYPE_LIGHT: "Dimmer/Light (ON/OFF/DIM)",
                            GENERIC_RF_TYPE_COVER: "Cover/Blind (UP/DOWN/STOP)",
                        }
                    ),
                    vol.Optional("repeat_count", default=10): vol.All(
                        int, vol.Range(min=1, max=50)
                    ),
                }
            ),
            description_placeholders={"note": description},
        )

    async def async_step_generic_rf_listen_on(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: listen for the ON signal from the remote.

        Starts an MQTT subscription to rtl_433/# when first entered.
        Also monitors rtl_433 add-on logs for unknown signals.
        User presses their remote, then clicks "Check signal" to proceed.
        """
        # Start a fresh capture session whenever this listen step is entered.
        if user_input is None:
            await self._restart_generic_rf_listen()

        if user_input is not None:
            # User clicked submit — check if a signal was captured via MQTT
            if self._generic_rf_captured is not None:
                self._generic_rf_timings_on = self._generic_rf_captured.get("timings")
                return await self.async_step_generic_rf_confirm_on()
            
            # No MQTT signal yet — check logs for unknown signals
            log_signal = await self._check_rtl433_logs_for_signal()
            if log_signal is not None:
                self._generic_rf_captured = log_signal
                self._generic_rf_timings_on = log_signal.get("timings")
                return await self.async_step_generic_rf_confirm_on()
            
            # No signal yet (neither MQTT nor logs) — re-show with error and debug info
            last_log_line = await self._get_rtl433_last_log_line()
            return self.async_show_form(
                step_id="generic_rf_listen_on",
                errors={"base": "no_signal"},
                data_schema=vol.Schema({}),
                description_placeholders={
                    "name": self._generic_rf_name,
                    "debug_info": f"**Debug:** Last rtl_433 log line: `{last_log_line}`",
                },
            )

        return self.async_show_form(
            step_id="generic_rf_listen_on",
            data_schema=vol.Schema({}),
            description_placeholders={
                "name": self._generic_rf_name,
                "debug_info": "",
            },
        )

    async def _start_generic_rf_listen(self) -> None:
        """Subscribe to rtl_433/# MQTT and monitor logs to capture the next RF signal."""
        # Store the initial log position before starting capture
        self._generic_rf_log_position = await self._get_rtl433_log_position()
        
        try:
            from homeassistant.components import mqtt  # noqa: PLC0415

            if not await mqtt.async_wait_for_mqtt_client(self.hass):
                _LOGGER.warning("Generic RF listen: MQTT not available")
                return

            @callback
            def _capture_callback(msg: Any) -> None:
                """Capture the first RF signal received."""
                if self._generic_rf_captured is not None:
                    return  # already captured
                try:
                    import json as _json  # noqa: PLC0415
                    payload = _json.loads(msg.payload)
                except Exception:  # noqa: BLE001
                    return
                if not isinstance(payload, dict):
                    return
                # Look for the codes field (raw pulse timings)
                codes_str = payload.get("codes", "")
                if codes_str:
                    timings = _parse_rtl433_codes(codes_str)
                    if timings:
                        self._generic_rf_captured = {
                            "timings": timings,
                            "model": payload.get("model", "unknown"),
                            "raw": str(codes_str)[:200],
                            "source": "mqtt",
                        }
                        return
                # Also accept any decoded signal — store as empty timings
                # (user can confirm the device was detected even if we
                # can't replay it via raw pulse, for documentation purposes)
                model = payload.get("model", "")
                if model and model != "unknown":
                    self._generic_rf_captured = {
                        "timings": [],
                        "model": model,
                        "raw": "",
                        "source": "mqtt",
                    }

            self._generic_rf_listen_unsub = await mqtt.async_subscribe(
                self.hass, "rtl_433/#", _capture_callback
            )
        except ImportError:
            _LOGGER.warning("Generic RF listen: MQTT integration not available")
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Generic RF listen: failed to subscribe to MQTT", exc_info=True)

    async def _restart_generic_rf_listen(self) -> None:
        """Start a fresh Generic RF capture session for a new listen step."""
        if self._generic_rf_listen_unsub is not None:
            try:
                self._generic_rf_listen_unsub()
            except Exception:  # noqa: BLE001
                _LOGGER.debug(
                    "Error unsubscribing from previous rtl_433 MQTT listener (non-fatal)",
                    exc_info=True,
                )
            self._generic_rf_listen_unsub = None

        self._generic_rf_captured = None
        self._generic_rf_listen_started = time.time()
        await self._start_generic_rf_listen()
    
    def _supervisor_headers(self) -> dict[str, str]:
        """Return HTTP headers for Supervisor API requests."""
        token = os.environ.get("SUPERVISOR_TOKEN", "")
        return {"Authorization": f"Bearer {token}"}

    async def _discover_rtl433_addon_slug(self) -> str | None:
        """Discover the actual RTL_433 addon slug.
        
        The slug may have a prefix when installed from custom repositories
        (e.g., 'e9305338-rtl_433' instead of 'rtl_433').
        
        Returns the discovered slug or None if addon is not found/installed.
        """
        # Return cached value if already discovered
        if self._rtl433_addon_slug_cache is not None:
            return self._rtl433_addon_slug_cache
        
        try:
            session = async_get_clientsession(self.hass)
            # Query supervisor for list of installed addons using absolute URL + auth token
            url = "http://supervisor/addons"
            async with session.get(url, headers=self._supervisor_headers()) as resp:
                if resp.status != 200:
                    _LOGGER.warning("Failed to query addon list: HTTP %s", resp.status)
                    return None
                
                result = await resp.json()
                addons = result.get("data", {}).get("addons", [])
                
                # Log all installed addons for debugging
                addon_list = [(a.get("slug", ""), a.get("name", "")) for a in addons]
                _LOGGER.debug(f"Installed addons: {addon_list}")
                
                # Search for rtl_433 addon by name or slug
                for addon in addons:
                    slug = addon.get("slug", "")
                    name = addon.get("name", "").lower()
                    
                    _LOGGER.debug(f"Checking addon: slug={slug}, name={name}")
                    
                    # Match if slug ends with 'rtl_433' (handles prefix) or name contains 'rtl'
                    if slug.endswith("rtl_433") or "rtl" in name:
                        _LOGGER.info(f"Discovered RTL_433 addon with slug: {slug}, name: {addon.get('name')}")
                        self._rtl433_addon_slug_cache = slug
                        return slug
                
                _LOGGER.warning(f"RTL_433 addon not found in {len(addons)} installed addons. Installed addons: {addon_list}")
                return None
        except Exception:  # noqa: BLE001
            _LOGGER.warning("Failed to discover RTL_433 addon slug", exc_info=True)
            return None
    
    async def _get_rtl433_log_position(self) -> int:
        """Get the current position in rtl_433 logs."""
        try:
            # Discover the actual addon slug (may have prefix from custom repo)
            slug = await self._discover_rtl433_addon_slug()
            if slug is None:
                _LOGGER.debug("RTL_433 addon not found, cannot get log position")
                return 0
            
            session = async_get_clientsession(self.hass)
            # Supervisor logs endpoint returns plain text, not JSON
            url = f"http://supervisor/addons/{slug}/logs"
            async with session.get(url, headers=self._supervisor_headers()) as resp:
                if resp.status == 200:
                    logs = await resp.text()
                    return len(logs)
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Failed to get rtl_433 log position (non-fatal)", exc_info=True)
        return 0
    
    async def _get_rtl433_last_log_line(self) -> str:
        """Get the last non-empty line from rtl_433 logs for debug purposes."""
        try:
            # Discover the actual addon slug (may have prefix from custom repo)
            slug = await self._discover_rtl433_addon_slug()
            if slug is None:
                return "RTL_433 addon not found - check Home Assistant logs"
            
            session = async_get_clientsession(self.hass)
            # Supervisor logs endpoint returns plain text, not JSON
            url = f"http://supervisor/addons/{slug}/logs"
            async with session.get(url, headers=self._supervisor_headers()) as resp:
                if resp.status == 200:
                    logs = await resp.text()
                    # Get the last non-empty line
                    lines = [line.strip() for line in logs.strip().split('\n') if line.strip()]
                    if lines:
                        return lines[-1]
                    return "No logs available"
                return f"Failed to fetch logs (HTTP {resp.status})"
        except Exception as e:  # noqa: BLE001
            _LOGGER.warning("Failed to get rtl_433 last log line", exc_info=True)
            return f"Error: {str(e)}"
    
    async def _check_rtl433_logs_for_signal(self) -> dict[str, Any] | None:
        """Look for a capture in rtl_433, then in this hub's RF receivers.

        The rtl_433 paths decode a pulse train out of an add-on's log.  Since
        2026.5 a receiver (SDR, ESPHome CC1101) can deliver the same train
        directly, and its listener already keeps the last one, so a Generic RF
        recording works with those radios instead of requiring an rtl_433
        add-on.
        """
        signal = await self._check_rtl433_logs_only()
        if signal is not None:
            return signal
        return self._check_rf_receiver_for_signal()

    def _check_rf_receiver_for_signal(self) -> dict[str, Any] | None:
        """Return the hub receiver's last signal if it arrived this session."""
        try:
            entry = self._get_entry()
            data = self.hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
            listener = data.get(ENTRY_RECEIVER_LISTENER)
            captured = getattr(listener, "last_signal", None)
            if not captured or not captured.get("timings"):
                return None
            started = float(getattr(self, "_generic_rf_listen_started", 0) or 0)
            arrived = float(captured.get("at") or 0)
            if started and arrived and arrived < started - 1:
                return None
            return {
                "timings": list(captured["timings"]),
                "model": "rf_receiver",
                "raw": "",
                "source": "rf_receiver",
            }
        except Exception:  # noqa: BLE001 - a capture hint must not break the flow
            _LOGGER.debug("RF receiver capture check failed", exc_info=True)
            return None

    async def _check_rtl433_logs_only(self) -> dict[str, Any] | None:
        """Check rtl_433 logs for new unknown signals since capture started."""
        import re  # noqa: PLC0415
        
        try:
            # Discover the actual addon slug (may have prefix from custom repo)
            slug = await self._discover_rtl433_addon_slug()
            if slug is None:
                _LOGGER.debug("RTL_433 addon not found, cannot check logs")
                return None
            
            session = async_get_clientsession(self.hass)
            # Supervisor logs endpoint returns plain text, not JSON
            url = f"http://supervisor/addons/{slug}/logs"
            async with session.get(url, headers=self._supervisor_headers()) as resp:
                if resp.status != 200:
                    return None
                
                logs = await resp.text()
                
                # Only check new log content
                start_pos = getattr(self, "_generic_rf_log_position", 0)
                if len(logs) <= start_pos:
                    return None
                
                new_logs = logs[start_pos:]
                
                # Log what we're examining for debugging
                sample = new_logs[:500] if len(new_logs) > 500 else new_logs
                _LOGGER.debug(f"New rtl_433 log sample: {sample}")
                last_row = new_logs.strip().split('\n')[-1] if new_logs.strip() else ""
                _LOGGER.debug(f"Last row of rtl_433 logs: {last_row}")
                
                # Parse for decoder suggestions or pulse data
                pattern_decoder = re.compile(r"Use a flex decoder with -X '([^']+)'")
                pattern_view_url = re.compile(r"view at (https://triq\.org/pdv/#[^\s]+)")
                
                # Look for decoder suggestion (most useful)
                match_decoder = pattern_decoder.search(new_logs)
                if match_decoder:
                    decoder_cmd = match_decoder.group(1)
                    _LOGGER.debug(f"Found flex decoder suggestion in rtl_433 logs: {decoder_cmd}")
                    # Extract pulse parameters from decoder suggestion
                    # Example: n=name,m=OOK_PWM,s=376,l=776,r=1520,g=0,t=0,y=1472
                    params = {}
                    for param in decoder_cmd.split(","):
                        if "=" in param:
                            key, val = param.split("=", 1)
                            params[key] = val
                    
                    # Convert flex decoder params to timings
                    timings = convert_flex_decoder_params(decoder_cmd) or []
                    _LOGGER.debug(f"Converted flex decoder to {len(timings)} timings")
                    
                    return {
                        "timings": timings,
                        "model": params.get("n", "unknown"),
                        "decoder": decoder_cmd,
                        "raw": decoder_cmd,
                        "source": "log_decoder",
                    }
                
                # Look for visualization URL
                match_view = pattern_view_url.search(new_logs)
                if match_view:
                    url = match_view.group(1)
                    _LOGGER.debug("Found triq.org visualization URL in rtl_433 logs")
                    # Decode triq.org URL to extract timings
                    timings = decode_triq_url(url) or []
                    _LOGGER.debug(f"Decoded triq.org URL to {len(timings)} timings")
                    
                    return {
                        "timings": timings,
                        "model": "unknown",
                        "raw": url,
                        "source": "log_view_url",
                    }
                
                # Look for pulse analysis data
                timings = parse_rtl433_pulse_analysis(new_logs)
                if timings:
                    _LOGGER.debug(f"Parsed pulse/gap distribution from rtl_433 logs: {len(timings)} timings")
                    return {
                        "timings": timings,
                        "model": "unknown",
                        "raw": "pulse_analysis",
                        "source": "log_pulse_analysis",
                    }
                else:
                    _LOGGER.debug("No pulse/gap width distribution found in rtl_433 logs")
        
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Failed to check rtl_433 logs (non-fatal)", exc_info=True)
        
        _LOGGER.debug("No RF signal found in rtl_433 logs (no decoder suggestions, URLs, or pulse distributions)")
        return None

    async def async_step_generic_rf_confirm_on(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: confirm the captured ON signal and optionally record OFF or DIM levels."""
        if self._generic_rf_listen_unsub is not None:
            try:
                self._generic_rf_listen_unsub()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Error unsubscribing from rtl_433 MQTT (non-fatal)", exc_info=True)
            self._generic_rf_listen_unsub = None

        if user_input is not None:
            # User confirms — next step depends on device type
            if self._generic_rf_device_type == GENERIC_RF_TYPE_LIGHT:
                # For lights, ask about OFF and DIM levels
                if user_input.get("record_off"):
                    self._generic_rf_captured = None
                    return await self.async_step_generic_rf_listen_off()
                # Skip to dim level capture
                return await self.async_step_generic_rf_dim_choice()
            else:
                # For switches, just ask about OFF
                if user_input.get("record_off"):
                    self._generic_rf_captured = None
                    return await self.async_step_generic_rf_listen_off()
                return await self._async_save_generic_rf_device()

        captured = self._generic_rf_captured or {}
        timings_count = len(self._generic_rf_timings_on or [])
        
        # Different prompts based on device type
        if self._generic_rf_device_type == GENERIC_RF_TYPE_LIGHT:
            description_key = "generic_rf_confirm_on_light"
        else:
            description_key = "generic_rf_confirm_on"
            
        return self.async_show_form(
            step_id=description_key,
            data_schema=vol.Schema(
                {vol.Optional("record_off", default=False): bool}
            ),
            description_placeholders={
                "name": self._generic_rf_name,
                "model": captured.get("model", "unknown"),
                "timings_count": str(timings_count),
            },
        )

    async def async_step_generic_rf_listen_off(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: listen for the OFF signal from the remote."""
        if user_input is None:
            await self._restart_generic_rf_listen()

        if user_input is not None:
            if self._generic_rf_captured is not None:
                self._generic_rf_timings_off = self._generic_rf_captured.get("timings")
                # For lights, continue to dim level capture
                if self._generic_rf_device_type == GENERIC_RF_TYPE_LIGHT:
                    return await self.async_step_generic_rf_dim_choice()
                # For switches, save now
                return await self._async_save_generic_rf_device()
            # No MQTT signal — check logs for unknown signals (same fallback as ON)
            log_signal = await self._check_rtl433_logs_for_signal()
            if log_signal is not None:
                self._generic_rf_captured = log_signal
                self._generic_rf_timings_off = log_signal.get("timings")
                if self._generic_rf_device_type == GENERIC_RF_TYPE_LIGHT:
                    return await self.async_step_generic_rf_dim_choice()
                return await self._async_save_generic_rf_device()
            last_log_line = await self._get_rtl433_last_log_line()
            return self.async_show_form(
                step_id="generic_rf_listen_off",
                errors={"base": "no_signal"},
                data_schema=vol.Schema({}),
                description_placeholders={
                    "name": self._generic_rf_name,
                    "debug_info": f"**Debug:** Last rtl_433 log line: `{last_log_line}`",
                },
            )

        return self.async_show_form(
            step_id="generic_rf_listen_off",
            data_schema=vol.Schema({}),
            description_placeholders={
                "name": self._generic_rf_name,
                "debug_info": "",
            },
        )

    async def async_step_generic_rf_dim_choice(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: ask if user wants to record dim levels for a light."""
        if user_input is not None:
            if user_input.get("record_dim"):
                # Ask which dim level to record
                return await self.async_step_generic_rf_dim_level_select()
            # Skip dim levels - save device
            return await self._async_save_generic_rf_device()

        return self.async_show_form(
            step_id="generic_rf_dim_choice",
            data_schema=vol.Schema(
                {vol.Optional("record_dim", default=False): bool}
            ),
            description_placeholders={"name": self._generic_rf_name},
        )

    async def async_step_generic_rf_dim_level_select(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: select which dim level to record (e.g., 25%, 50%, 75%)."""
        if user_input is not None:
            dim_level = int(user_input["dim_level"])
            self._generic_rf_current_dim_level = dim_level
            self._generic_rf_captured = None
            return await self.async_step_generic_rf_listen_dim()

        # Offer common dim levels that haven't been recorded yet
        available_levels = [25, 50, 75, 100]
        recorded_levels = list(self._generic_rf_timings_dim_levels.keys())
        remaining_levels = [lvl for lvl in available_levels if lvl not in recorded_levels]
        
        if not remaining_levels:
            # All common levels recorded, allow saving
            return await self._async_save_generic_rf_device()

        return self.async_show_form(
            step_id="generic_rf_dim_level_select",
            data_schema=vol.Schema(
                {
                    vol.Required("dim_level"): vol.In(
                        {lvl: f"{lvl}%" for lvl in remaining_levels}
                    )
                }
            ),
            description_placeholders={
                "name": self._generic_rf_name,
                "recorded": ", ".join(f"{lvl}%" for lvl in recorded_levels) if recorded_levels else "none",
            },
        )

    async def async_step_generic_rf_listen_dim(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: listen for a DIM level signal from the remote."""
        if user_input is None:
            await self._restart_generic_rf_listen()

        if user_input is not None:
            if self._generic_rf_captured is not None:
                timings = self._generic_rf_captured.get("timings")
                if timings:
                    # Store this dim level
                    dim_level = getattr(self, "_generic_rf_current_dim_level", 50)
                    self._generic_rf_timings_dim_levels[dim_level] = timings

                # Ask if they want to record another level
                return await self.async_step_generic_rf_dim_choice()

            # No MQTT signal — check logs for unknown signals
            log_signal = await self._check_rtl433_logs_for_signal()
            if log_signal is not None:
                self._generic_rf_captured = log_signal
                timings = log_signal.get("timings")
                if timings:
                    dim_level = getattr(self, "_generic_rf_current_dim_level", 50)
                    self._generic_rf_timings_dim_levels[dim_level] = timings
                return await self.async_step_generic_rf_dim_choice()

            last_log_line = await self._get_rtl433_last_log_line()
            return self.async_show_form(
                step_id="generic_rf_listen_dim",
                errors={"base": "no_signal"},
                data_schema=vol.Schema({}),
                description_placeholders={
                    "name": self._generic_rf_name,
                    "dim_level": str(getattr(self, "_generic_rf_current_dim_level", 50)),
                    "debug_info": f"**Debug:** Last rtl_433 log line: `{last_log_line}`",
                },
            )

        return self.async_show_form(
            step_id="generic_rf_listen_dim",
            data_schema=vol.Schema({}),
            description_placeholders={
                "name": self._generic_rf_name,
                "dim_level": str(getattr(self, "_generic_rf_current_dim_level", 50)),
                "debug_info": "",
            },
        )

    async def async_step_generic_rf_listen_up(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: listen for the UP signal from a cover/blind remote."""
        if user_input is None:
            await self._restart_generic_rf_listen()

        if user_input is not None:
            if self._generic_rf_captured is not None:
                self._generic_rf_timings_up = self._generic_rf_captured.get("timings")
                return await self.async_step_generic_rf_confirm_up()
            # No MQTT signal — check logs for unknown signals
            log_signal = await self._check_rtl433_logs_for_signal()
            if log_signal is not None:
                self._generic_rf_captured = log_signal
                self._generic_rf_timings_up = log_signal.get("timings")
                return await self.async_step_generic_rf_confirm_up()
            last_log_line = await self._get_rtl433_last_log_line()
            return self.async_show_form(
                step_id="generic_rf_listen_up",
                errors={"base": "no_signal"},
                data_schema=vol.Schema({}),
                description_placeholders={
                    "name": self._generic_rf_name,
                    "debug_info": f"**Debug:** Last rtl_433 log line: `{last_log_line}`",
                },
            )

        return self.async_show_form(
            step_id="generic_rf_listen_up",
            data_schema=vol.Schema({}),
            description_placeholders={
                "name": self._generic_rf_name,
                "debug_info": "",
            },
        )

    async def async_step_generic_rf_confirm_up(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: confirm UP signal and ask about DOWN."""
        if self._generic_rf_listen_unsub is not None:
            try:
                self._generic_rf_listen_unsub()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Error unsubscribing from rtl_433 MQTT (non-fatal)", exc_info=True)
            self._generic_rf_listen_unsub = None

        if user_input is not None:
            # Always record DOWN for covers
            self._generic_rf_captured = None
            return await self.async_step_generic_rf_listen_down()

        captured = self._generic_rf_captured or {}
        timings_count = len(self._generic_rf_timings_up or [])
        return self.async_show_form(
            step_id="generic_rf_confirm_up",
            data_schema=vol.Schema({}),
            description_placeholders={
                "name": self._generic_rf_name,
                "model": captured.get("model", "unknown"),
                "timings_count": str(timings_count),
            },
        )

    async def async_step_generic_rf_listen_down(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: listen for the DOWN signal from a cover/blind remote."""
        if user_input is None:
            await self._restart_generic_rf_listen()

        if user_input is not None:
            if self._generic_rf_captured is not None:
                self._generic_rf_timings_down = self._generic_rf_captured.get("timings")
                return await self.async_step_generic_rf_confirm_down()
            # No MQTT signal — check logs for unknown signals
            log_signal = await self._check_rtl433_logs_for_signal()
            if log_signal is not None:
                self._generic_rf_captured = log_signal
                self._generic_rf_timings_down = log_signal.get("timings")
                return await self.async_step_generic_rf_confirm_down()
            last_log_line = await self._get_rtl433_last_log_line()
            return self.async_show_form(
                step_id="generic_rf_listen_down",
                errors={"base": "no_signal"},
                data_schema=vol.Schema({}),
                description_placeholders={
                    "name": self._generic_rf_name,
                    "debug_info": f"**Debug:** Last rtl_433 log line: `{last_log_line}`",
                },
            )

        return self.async_show_form(
            step_id="generic_rf_listen_down",
            data_schema=vol.Schema({}),
            description_placeholders={
                "name": self._generic_rf_name,
                "debug_info": "",
            },
        )

    async def async_step_generic_rf_confirm_down(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: confirm DOWN signal and ask about STOP."""
        if self._generic_rf_listen_unsub is not None:
            try:
                self._generic_rf_listen_unsub()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Error unsubscribing from rtl_433 MQTT (non-fatal)", exc_info=True)
            self._generic_rf_listen_unsub = None

        if user_input is not None:
            if user_input.get("record_stop"):
                self._generic_rf_captured = None
                return await self.async_step_generic_rf_listen_stop()
            # Skip STOP - save device
            return await self._async_save_generic_rf_device()

        captured = self._generic_rf_captured or {}
        timings_count = len(self._generic_rf_timings_down or [])
        return self.async_show_form(
            step_id="generic_rf_confirm_down",
            data_schema=vol.Schema(
                {vol.Optional("record_stop", default=False): bool}
            ),
            description_placeholders={
                "name": self._generic_rf_name,
                "model": captured.get("model", "unknown"),
                "timings_count": str(timings_count),
            },
        )

    async def async_step_generic_rf_listen_stop(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Step: listen for the STOP signal from a cover/blind remote."""
        if user_input is None:
            await self._restart_generic_rf_listen()

        if user_input is not None:
            if self._generic_rf_captured is not None:
                self._generic_rf_timings_stop = self._generic_rf_captured.get("timings")
                return await self._async_save_generic_rf_device()
            # No MQTT signal — check logs for unknown signals
            log_signal = await self._check_rtl433_logs_for_signal()
            if log_signal is not None:
                self._generic_rf_captured = log_signal
                self._generic_rf_timings_stop = log_signal.get("timings")
                return await self._async_save_generic_rf_device()
            last_log_line = await self._get_rtl433_last_log_line()
            return self.async_show_form(
                step_id="generic_rf_listen_stop",
                errors={"base": "no_signal"},
                data_schema=vol.Schema({}),
                description_placeholders={
                    "name": self._generic_rf_name,
                    "debug_info": f"**Debug:** Last rtl_433 log line: `{last_log_line}`",
                },
            )

        return self.async_show_form(
            step_id="generic_rf_listen_stop",
            data_schema=vol.Schema({}),
            description_placeholders={
                "name": self._generic_rf_name,
                "debug_info": "",
            },
        )

    async def _async_save_generic_rf_device(self) -> SubentryFlowResult:
        """Save the Generic RF device to entry options and dispatch signal."""
        if self._generic_rf_listen_unsub is not None:
            try:
                self._generic_rf_listen_unsub()
            except Exception:  # noqa: BLE001
                _LOGGER.debug("Error unsubscribing from rtl_433 MQTT (non-fatal)", exc_info=True)
            self._generic_rf_listen_unsub = None

        import secrets as _secrets  # noqa: PLC0415

        # The device UID is built from protocol+model+house+unit by
        # RawDeviceEvent.device_id.  For Generic RF devices, there are
        # no meaningful house/unit codes, so we use a random token as the
        # "house" field to create a unique UID: generic_rf_<token>.
        uid_suffix = _secrets.token_hex(4)

        device_data = {
            CONF_DEVICE_NAME: self._generic_rf_name,
            CONF_DEVICE_PROTOCOL: PROTOCOL_GENERIC_RF,
            CONF_DEVICE_MODEL: "",
            CONF_DEVICE_HOUSE: uid_suffix,   # used as the UID discriminator
            CONF_DEVICE_UNIT: "",
            CONF_DEVICE_TYPE: self._generic_rf_device_type,
            "repeat_count": self._generic_rf_repeat_count,
        }
        
        # Store timings based on device type
        if self._generic_rf_device_type == GENERIC_RF_TYPE_SWITCH:
            device_data["timings_on"] = self._generic_rf_timings_on or []
            device_data["timings_off"] = self._generic_rf_timings_off
        elif self._generic_rf_device_type == GENERIC_RF_TYPE_LIGHT:
            device_data["timings_on"] = self._generic_rf_timings_on or []
            device_data["timings_off"] = self._generic_rf_timings_off
            device_data["timings_dim_levels"] = self._generic_rf_timings_dim_levels
        elif self._generic_rf_device_type == GENERIC_RF_TYPE_COVER:
            device_data["timings_up"] = self._generic_rf_timings_up or []
            device_data["timings_down"] = self._generic_rf_timings_down or []
            device_data["timings_stop"] = self._generic_rf_timings_stop

        return await self._async_persist_generic_rf_device(device_data, uid_suffix)

    async def async_step_tuya_curtain(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Add a Tuya-MOES / Kjell curtain motor as a self-learning cover.

        Reached from "Add by brand" and "Add by protocol": the motor speaks no
        telldusd protocol, so it shares the normal picker instead of having a
        menu entry of its own.  The burst is fixed at what the captures show
        (five frames, 17 ms apart) — there is nothing to tune.

        The motor is self-learning: in pairing mode it stores whichever 40-bit
        code arrives as a five-frame burst, so this flow mints a remote
        identity of its own and the user pairs the motor afterwards.  A code
        captured from the real remote can be supplied instead, which reuses
        that remote's identity.
        """
        from .tuya_curtain import (  # noqa: PLC0415
            BURST_FRAMES,
            BURST_GAP_MS,
            DEFAULT_DEVICE_NAME,
            DEFAULT_VARIANT,
            mint_identity,
            parse_base_code,
            payloads_for_identity,
            timings_for_identity,
        )

        entry = self._get_entry()
        backend = entry.data.get(CONF_BACKEND, BACKEND_DUO)
        # Raw pulse TX needs a Duo, or an original TellStick Net (v1): its C
        # firmware replays S packets, which is exactly what the curtain frames
        # are.  ZNet / Net v2 drop them, so they still abort.
        net_v1 = (
            backend == BACKEND_NET
            and entry.data.get("product", "") == "TellStickNet"
        )
        if backend != BACKEND_DUO and not net_v1:
            return self.async_abort(reason="poc_requires_duo")

        errors: dict[str, str] = {}
        if user_input is not None:
            name = (user_input.get("name") or "").strip() or DEFAULT_DEVICE_NAME
            base_code = (user_input.get("base_code") or "").strip()
            identity = ""
            try:
                identity = parse_base_code(base_code) if base_code else mint_identity()
            except ValueError:
                errors["base_code"] = "invalid_base_code"

            if not errors:
                timings = timings_for_identity(identity, DEFAULT_VARIANT)
                payloads = payloads_for_identity(identity)
                uid_suffix = secrets.token_hex(4)
                self._curtain_uid_suffix = uid_suffix
                self._curtain_device_data = {
                    CONF_DEVICE_NAME: name,
                    CONF_DEVICE_PROTOCOL: PROTOCOL_GENERIC_RF,
                    CONF_DEVICE_MODEL: "",
                    CONF_DEVICE_HOUSE: uid_suffix,  # UID discriminator, see below
                    CONF_DEVICE_UNIT: "",
                    CONF_DEVICE_TYPE: GENERIC_RF_TYPE_COVER,
                    "repeat_count": BURST_FRAMES,
                    "pause_ms": BURST_GAP_MS,
                    "timings_up": timings["up"],
                    "timings_down": timings["down"],
                    "timings_stop": timings["stop"],
                    "curtain_identity": identity,
                    "curtain_variant": DEFAULT_VARIANT,
                }
                _LOGGER.info(
                    "Adding curtain cover %s (identity %s, %d frames, %d ms gap, "
                    "codes up=%s stop=%s down=%s)",
                    name,
                    identity,
                    BURST_FRAMES,
                    BURST_GAP_MS,
                    payloads["up"],
                    payloads["stop"],
                    payloads["down"],
                )
                # Pairing happens with the motor's own button and the new
                # cover, so it gets a screen of its own instead of the flow's
                # "device added" completion message pretending it is paired.
                return self.async_show_form(
                    step_id="tuya_curtain_pair",
                    data_schema=vol.Schema({}),
                    description_placeholders={"name": name},
                )

        default_name = self._new_device.get(CONF_DEVICE_NAME) or DEFAULT_DEVICE_NAME
        return self.async_show_form(
            step_id="tuya_curtain",
            data_schema=vol.Schema(
                {
                    vol.Required("name", default=default_name): str,
                    vol.Optional("base_code", default=""): str,
                }
            ),
            errors=errors,
            description_placeholders={"example_identity": mint_identity()},
        )

    async def async_step_tuya_curtain_pair(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Explain how to pair the motor, then finish adding the cover.

        Nothing here can pair it: the motor only accepts the new identity once
        its own Stop button has put it in pairing mode and it hears an up
        frame, which is the Open button on the cover created below.
        """
        if user_input is not None and self._curtain_device_data is not None:
            return await self._async_persist_generic_rf_device(
                self._curtain_device_data, self._curtain_uid_suffix
            )
        name = ""
        if self._curtain_device_data:
            name = self._curtain_device_data.get(CONF_DEVICE_NAME, "")
        return self.async_show_form(
            step_id="tuya_curtain_pair",
            data_schema=vol.Schema({}),
            description_placeholders={"name": name},
        )

    async def async_step_generic_rf_import(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Import timings from a Flipper ``.sub`` or a bare RAW code list.

        ``rf-protocols`` ships a ``codes/`` directory of Flipper files
        (Honeywell string lights, Novy, Harbor Breeze, Somfy RTS, …).  A RAW
        file is just timings, so it needs no decoder: paste it, pick which
        button it is, and the Generic RF replay path sends it.

        On an ``rf`` backend the timings are transmitted exactly; on a TellStick
        they are quantised to 10 µs and gaps over 2550 µs are split, so codes
        with long sync spaces may not work there.
        """
        errors: dict[str, str] = {}
        if user_input is not None:
            kind = user_input.get("device_type", GENERIC_RF_TYPE_SWITCH)
            parsed: dict[str, list[int]] = {}
            for action in ("on", "off", "up", "down", "stop"):
                text = str(user_input.get(f"{action}_code") or "").strip()
                if not text:
                    continue
                try:
                    parsed[action] = parse_raw_timings(text)
                except ValueError:
                    errors[f"{action}_code"] = "invalid_code"

            required = ("up", "down") if kind == GENERIC_RF_TYPE_COVER else ("on",)
            for action in required:
                if action not in parsed and f"{action}_code" not in errors:
                    errors[f"{action}_code"] = "invalid_code"

            if not errors:
                self._generic_rf_device_type = kind
                self._generic_rf_repeat_count = int(user_input.get("repeat_count", 10))
                self._generic_rf_timings_on = parsed.get("on")
                self._generic_rf_timings_off = parsed.get("off")
                self._generic_rf_timings_up = parsed.get("up")
                self._generic_rf_timings_down = parsed.get("down")
                self._generic_rf_timings_stop = parsed.get("stop")
                self._generic_rf_timings_dim_levels = {}
                return await self._async_save_generic_rf_device()

        schema: dict[Any, Any] = {
            vol.Required("device_type", default=GENERIC_RF_TYPE_SWITCH): vol.In(
                {
                    GENERIC_RF_TYPE_SWITCH: "Switch (ON/OFF)",
                    GENERIC_RF_TYPE_LIGHT: "Dimmer/Light (ON/OFF)",
                    GENERIC_RF_TYPE_COVER: "Cover/Blind (UP/DOWN/STOP)",
                }
            ),
            vol.Optional("repeat_count", default=10): vol.All(
                int, vol.Range(min=1, max=50)
            ),
        }
        for action in ("on", "off", "up", "down", "stop"):
            schema[vol.Optional(f"{action}_code", default="")] = _rf_code_selector()

        return self.async_show_form(
            step_id="generic_rf_import",
            data_schema=vol.Schema(schema),
            errors=errors,
            description_placeholders={"name": self._generic_rf_name},
        )

    async def async_step_rf_protocol_pick(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Pick one of the protocols that has no HA RF integration."""
        if user_input is not None:
            self._rf_protocol_key = user_input["protocol"]
            return await self.async_step_rf_protocol_setup()

        return self.async_show_form(
            step_id="rf_protocol_pick",
            data_schema=vol.Schema(
                {
                    vol.Required("protocol", default=next(iter(PROTOCOL_SPECS))): vol.In(
                        {key: spec.label for key, spec in PROTOCOL_SPECS.items()}
                    )
                }
            ),
            description_placeholders={"name": self._rf_protocol_name},
        )

    async def async_step_rf_protocol_setup(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        """Enter the protocol parameters and store the device."""
        key = getattr(self, "_rf_protocol_key", "")
        spec = PROTOCOL_SPECS.get(key)
        if spec is None:
            return self.async_abort(reason="device_added")
        errors: dict[str, str] = {}
        on_defaults, off_defaults = default_params(spec)

        if user_input is not None:
            on_input = {f"on_{f.key}": user_input.get(f"on_{f.key}") for f in spec.on_fields}
            off_input = {
                f.key: user_input.get(f"off_{f.key}") for f in spec.off_fields
            } if spec.off_fields else None
            on_input = {k.removeprefix("on_"): v for k, v in on_input.items()}
            try:
                on, off = clean_params(key, on_input, off_input)
                validate_device(key, on, off)
            except ValueError as err:
                _LOGGER.warning("RF protocol parameters rejected: %s", err)
                errors["base"] = "invalid_code"
            else:
                return await self._async_persist_rf_protocol_device(key, on, off)

        def _field(field, *, prefix: str, default: Any) -> tuple[Any, Any]:
            name = f"{prefix}{field.key}"
            if field.kind == "int":
                return (
                    vol.Required(name, default=default),
                    vol.All(
                        vol.Coerce(int), vol.Range(min=field.minimum, max=field.maximum)
                    ),
                )
            if field.kind == "choice":
                return (vol.Required(name, default=str(default)), vol.In(field.choices))
            return (vol.Required(name, default=default), str)

        schema: dict[Any, Any] = {}
        for field in spec.on_fields:
            validator, definition = _field(field, prefix="on_", default=on_defaults.get(field.key))
            schema[validator] = definition
        for field in spec.off_fields:
            validator, definition = _field(field, prefix="off_", default=off_defaults.get(field.key))
            schema[validator] = definition

        return self.async_show_form(
            step_id="rf_protocol_setup",
            data_schema=vol.Schema(schema),
            errors=errors,
            description_placeholders={
                "name": self._rf_protocol_name,
                "protocol": spec.label,
                "description": spec.description,
            },
        )

    async def _async_persist_rf_protocol_device(
        self, key: str, on: dict[str, Any], off: dict[str, Any] | None
    ) -> SubentryFlowResult:
        """Store an rf-protocols device and let its platform create the switch."""
        entry = self._get_entry()
        suffix = secrets.token_hex(4)
        device_uid = f"{RF_PROTOCOL_UID_PREFIX}{suffix}"
        existing_devices = dict(entry.options.get(CONF_DEVICES, {}))
        existing_devices[device_uid] = {
            CONF_DEVICE_NAME: self._rf_protocol_name,
            CONF_DEVICE_PROTOCOL: RF_PROTOCOL_DEVICE,
            CONF_DEVICE_MODEL: key,
            CONF_DEVICE_HOUSE: suffix,
            CONF_DEVICE_UNIT: "",
            "rf_protocol_key": key,
            "rf_protocol_on": on,
            "rf_protocol_off": off,
        }
        new_options = dict(entry.options)
        new_options[CONF_DEVICES] = existing_devices
        self.hass.config_entries.async_update_entry(entry, options=new_options)

        entry_data = self.hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
        entry_data.setdefault("_discovered_uids", set()).add(device_uid)
        synthetic = RawDeviceEvent(
            raw=(
                f"class:command;protocol:{RF_PROTOCOL_DEVICE};model:;"
                f"house:{suffix};unit:;method:turnon;"
            ),
            controller_id=0,
        )
        async_dispatcher_send(
            self.hass, SIGNAL_NEW_DEVICE.format(entry.entry_id), synthetic
        )
        return self.async_abort(reason="device_added")

    async def _async_persist_generic_rf_device(
        self, device_data: dict[str, Any], uid_suffix: str
    ) -> SubentryFlowResult:
        """Store a Generic RF device and let its platform create the entity."""
        entry = self._get_entry()
        device_uid = f"generic_rf_{uid_suffix}"

        # Persist in entry.options[CONF_DEVICES]
        existing_devices = dict(entry.options.get(CONF_DEVICES, {}))
        existing_devices[device_uid] = device_data
        new_options = dict(entry.options)
        new_options[CONF_DEVICES] = existing_devices
        self.hass.config_entries.async_update_entry(entry, options=new_options)

        # Also update device_id_map so the entity can send commands immediately
        entry_data = self.hass.data.get(DOMAIN, {}).get(entry.entry_id, {})
        device_id_map: dict = entry_data.get(ENTRY_DEVICE_ID_MAP, {})
        device_id_map[device_uid] = {
            CONF_DEVICE_PROTOCOL: PROTOCOL_GENERIC_RF,
            CONF_DEVICE_MODEL: "",
            CONF_DEVICE_HOUSE: uid_suffix,
            CONF_DEVICE_UNIT: "",
        }

        # Mark as discovered to avoid double-processing phantom events
        entry_data.setdefault("_discovered_uids", set()).add(device_uid)

        # Dispatch a synthetic RawDeviceEvent so the platform for this device
        # type creates the entity immediately.  uid_suffix is encoded as
        # "house" so device_id resolves to "generic_rf_<uid_suffix>".
        synthetic = RawDeviceEvent(
            raw=(
                f"class:command;protocol:{PROTOCOL_GENERIC_RF};model:;"
                f"house:{uid_suffix};unit:;method:turnon;"
            ),
            controller_id=0,
        )
        async_dispatcher_send(
            self.hass,
            SIGNAL_NEW_DEVICE.format(entry.entry_id),
            synthetic,
        )

        return self.async_abort(reason="device_added")


def _parse_rtl433_codes(codes_str: str) -> list[int]:
    """Parse an rtl_433 codes field into a list of µs timings.

    The codes field looks like: ``{392,-1108,392,-352,...}`` or
    ``392,-1108,392,-352,...``  (alternating pulse/space in µs).

    Returns an empty list if parsing fails.
    """
    try:
        # Strip braces if present
        codes_str = codes_str.strip().strip("{}")
        if not codes_str:
            return []
        return [int(x.strip()) for x in codes_str.split(",") if x.strip()]
    except (ValueError, AttributeError):
        return []
