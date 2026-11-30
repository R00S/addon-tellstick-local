"""Constants for TellStick Local integration."""
from __future__ import annotations
from typing import Any

import base64
import json as _json
import pathlib as _pathlib
import re
import urllib.parse

DOMAIN = "tellstick_local"

# Read the integration version directly from manifest.json at import time.
# This value is frozen once the module is imported (Python caches modules),
# so it represents the version of the code currently running in memory.
#
# If the TellStick Local app later overwrites manifest.json with a newer
# version while HA is running, INTEGRATION_VERSION still holds the old
# value → _check_version_mismatch() detects the difference and fires the
# repair issue.  On HA restart the module is re-imported, reading the new
# version → versions match → repair issue cleared automatically.
#
# VERSION BUMP RULES — ALWAYS run `git branch --show-current` first:
#   A.B.C.D
#   A, B → USER-MANAGED ONLY.  Agents NEVER change A or B.
#   C    → bump when the git branch name changes; reset D to 0.
#   D    → bump whenever making code changes on the current branch.
#
#   BUMP BOTH manifest.json files (no longer need to touch const.py):
#     1. custom_components/tellstick_local/manifest.json
#     2. tellsticklive/rootfs/usr/share/tellstick_local/manifest.json
INTEGRATION_VERSION: str = _json.loads(
    (_pathlib.Path(__file__).parent / "manifest.json").read_text(encoding="utf-8")
)["version"]

# Repair issue IDs — defined here so repairs.py can import them without
# creating a circular dependency on __init__.py.
ISSUE_RESTART = "restart_required"
ISSUE_DEV_CHANNEL = "dev_channel"


# Backend type stored in config entry data
CONF_BACKEND = "backend"
BACKEND_DUO = "duo"   # TellStick Duo — TCP via socat bridges to telldusd
BACKEND_NET = "net"   # TellStick Net / ZNet — UDP protocol direct to device
# Any radio_frequency transmitter Home Assistant knows about (ESPHome CC1101,
# Broadlink RM4 Pro, a third-party proxy, or one written later).  This backend
# sends our protocols *through* that transmitter instead of owning hardware.
BACKEND_RF = "rf"
CONF_RF_TRANSMITTER = "rf_transmitter"
# Receivers this entry should listen to, chosen from Home Assistant's
# radio_frequency platform.  Empty means the entry only transmits.
CONF_RF_RECEIVERS = "rf_receivers"

# Transmitters are filtered by these two capabilities: the encoders produce OOK
# pulse trains and every protocol in the device catalogue is 433.92 MHz.
RF_TRANSMITTER_FREQUENCY = 433_920_000
# Default repeat count when the encoder does not ask for a specific one
# (telldus-core's ProtocolNexa repeats a frame ten times).
RF_TRANSMITTER_REPEATS = 10

# Net/ZNet UDP ports
NET_DISCOVERY_PORT = 30303    # broadcast "D" → device replies with IP/MAC/firmware
NET_COMMAND_PORT = 42314      # "reglistener" + "send" commands; Net/ZNet pushes events here
NET_REGISTRATION_INTERVAL_MINUTES = 10  # re-send "reglistener" every 10 minutes
# A TellStick Net v1 "S" payload is one byte per pulse, capped at 199 bytes.
NET_V1_MAX_PULSES = 199

# Config keys (CONF_HOST from homeassistant.const is used for host)
CONF_COMMAND_PORT = "command_port"
CONF_EVENT_PORT = "event_port"
CONF_AUTOMATIC_ADD = "automatic_add"
CONF_DETECT_SARTANO = "detect_sartano"
# Mirror / range extender: stored in the mirror entry's data dict.
# Value is the entry_id of the primary TellStick that this entry mirrors.
CONF_MIRROR_OF = "mirror_of"
# Device storage keys (in entry.options["devices"])
CONF_DEVICES = "devices"
CONF_DEVICE_PROTOCOL = "protocol"
CONF_DEVICE_MODEL = "model"
CONF_DEVICE_HOUSE = "house"
CONF_DEVICE_UNIT = "unit"
CONF_DEVICE_NAME = "name"
CONF_DEVICE_ENCODING = "encoding"
ENCODING_RAW = "raw"
ENCODING_NATIVE = "native"
ENCODING_NATIVE_NOFIX = "native_nofix"
CONF_IGNORED_UIDS = "ignored_uids"

# Defaults
DEFAULT_HOST = ""  # empty by design — actual hostname is shown in the app log ("use host: …")
DEFAULT_COMMAND_PORT = 50800
DEFAULT_EVENT_PORT = 50801
DEFAULT_AUTOMATIC_ADD = True
DEFAULT_DETECT_SARTANO = False

# telldusd event types
TELLDUSD_DEVICE_EVENT = 1
TELLDUSD_DEVICE_CHANGE = 2
TELLDUSD_RAW_DEVICE_EVENT = 3
TELLDUSD_SENSOR_EVENT = 4

# TellStick device methods (from telldus-core constants)
TELLSTICK_TURNON = 1
TELLSTICK_TURNOFF = 2
TELLSTICK_BELL = 4
TELLSTICK_DIM = 16
TELLSTICK_UP = 128
TELLSTICK_DOWN = 256
TELLSTICK_STOP = 512

# Sensor data types
TELLSTICK_TEMPERATURE = 1
TELLSTICK_HUMIDITY = 2
TELLSTICK_RAINRATE = 4
TELLSTICK_RAINTOTAL = 8
TELLSTICK_WINDDIRECTION = 16
TELLSTICK_WINDAVERAGE = 32
TELLSTICK_WINDGUST = 64

# Human-readable names for the sensor data types above
SENSOR_TYPE_NAMES: dict[int, str] = {
    TELLSTICK_TEMPERATURE: "temperature",
    TELLSTICK_HUMIDITY: "humidity",
    TELLSTICK_RAINRATE: "rain_rate",
    TELLSTICK_RAINTOTAL: "rain_total",
    TELLSTICK_WINDDIRECTION: "wind_direction",
    TELLSTICK_WINDAVERAGE: "wind_speed",
    TELLSTICK_WINDGUST: "wind_gust",
}

# HA platforms
# ``radio_frequency`` (HA 2026.5+) exposes raw-capable sticks as generic RF
# transmitters; the platform itself decides whether an entry qualifies.
#
# Every name here must be a real Home Assistant entity domain.  HA resolves a
# config-entry platform name as an integration (``async_prepare_setup_platform``
# calls ``async_get_integration(hass, platform_name)``), so a private platform
# name such as "rf_protocol" never loads: it fails with
# "Setup failed for 'rf_protocol': Integration not found."
PLATFORMS = [
    "button",
    "cover",
    "switch",
    "light",
    "sensor",
    "radio_frequency",
]

# Entry data keys
ENTRY_TELLSTICK_CONTROLLER = "controller"
ENTRY_DEVICE_ID_MAP = "device_id_map"
# Runtime list of mirror controllers (populated by mirror entries at setup)
ENTRY_MIRRORS = "_mirrors"
ENTRY_RECEIVER_LISTENER = "receiver_listener"

# Signal for new device discovery
SIGNAL_NEW_DEVICE = DOMAIN + "_new_device_{}"
SIGNAL_EVENT = DOMAIN + "_event_{}"

# ---------------------------------------------------------------------------
# RTL-433 MQTT integration
# ---------------------------------------------------------------------------

# Config option: listen for rtl_433 sensors via MQTT
CONF_RTL433_SENSORS = "rtl433_sensors"
DEFAULT_RTL433_SENSORS = False

# Config option: monitor rtl_433 add-on logs for unknown signals
CONF_RTL433_LOG_MONITOR = "rtl433_log_monitor"
DEFAULT_RTL433_LOG_MONITOR = False

# RTL-433 add-on slug (pbkhrv/rtl_433-hass-addons)
RTL433_ADDON_SLUG = "rtl_433"

# MQTT topic for rtl_433 events
RTL433_MQTT_TOPIC = "rtl_433/#"

# Signal fired when a new RTL-433 sensor reading arrives (per entry_id)
SIGNAL_RTL433_READING = DOMAIN + "_rtl433_{}"

# Signal fired when an unknown signal is detected in logs (per entry_id)
SIGNAL_RTL433_UNKNOWN = DOMAIN + "_rtl433_unknown_{}"

# RTL-433 protocol field → (device_class_string, unit, entity_suffix)
# device_class_string maps to homeassistant.components.sensor.SensorDeviceClass
RTL433_SENSOR_FIELDS: dict[str, tuple[str, str, str]] = {
    "temperature_C": ("temperature", "°C", "temperature"),
    "temperature_F": ("temperature", "°F", "temperature_f"),
    "humidity": ("humidity", "%", "humidity"),
    "rain_mm": ("precipitation", "mm", "rain_total"),
    "rain_rate_mm_h": ("precipitation_intensity", "mm/h", "rain_rate"),
    "wind_speed_km_h": ("wind_speed", "km/h", "wind_speed"),
    "wind_dir_deg": (None, "°", "wind_dir"),
    "pressure_hPa": ("atmospheric_pressure", "hPa", "pressure"),
    "moisture": ("moisture", "%", "moisture"),
    "battery_ok": ("battery", "%", "battery"),
    "battery_V": ("voltage", "V", "battery_voltage"),
}

# ---------------------------------------------------------------------------
# Generic RF record & replay
# ---------------------------------------------------------------------------

# Protocol name for Generic RF devices (record & replay via raw OOK pulses)
PROTOCOL_GENERIC_RF = "generic_rf"

# Generic RF device types
GENERIC_RF_TYPE_SWITCH = "switch"
GENERIC_RF_TYPE_LIGHT = "light"
GENERIC_RF_TYPE_COVER = "cover"

# Config key for storing device type
CONF_DEVICE_TYPE = "device_type"

# TX-capable protocols (can send commands and teach self-learning devices)
# Source: telldus-core Protocol.cpp::getProtocolInstance() — only protocols
# listed there can be instantiated to send RF commands.
# NOTE: "mandolyn" is intentionally absent — it is RX-only (temperature/
# humidity sensors).  ProtocolMandolyn has no methods() or getStringForMethod()
# and is not registered in getProtocolInstance().
# NOTE: "fineoffset" and "oregon" are also RX-only sensor protocols.
TX_PROTOCOLS = [
    "arctech",
    "brateck",
    "comen",
    "everflourish",
    "fuhaote",
    "hasta",
    "ikea",
    "kangtai",
    "risingsun",
    "sartano",
    "silvanchip",
    "upm",
    "waveman",
    "x10",
    "yidong",
]

# Default model for each protocol when teaching a new device
PROTOCOL_DEFAULT_MODELS: dict[str, str] = {
    "arctech": "selflearning-switch",
    "brateck": "",
    "comen": "",
    "everflourish": "selflearning",
    "fuhaote": "",
    "hasta": "",
    "ikea": "",
    "kangtai": "selflearning-switch",
    "risingsun": "",
    "sartano": "",
    "silvanchip": "",
    "upm": "",
    "waveman": "",
    "x10": "",
    "yidong": "",
}

# ---------------------------------------------------------------------------
# Luxorparts pair lists — one list per device path
# ---------------------------------------------------------------------------
# Every Luxorparts device is ONE on/off pair from ONE list: the beta list holds
# what has been at a receiver, the experimental list everything else.  A single
# slider picks the number; the pair behind it is stored as house = recorded LPD
# number and unit = channel (1 = the recording), which is what the send paths
# and the device UID already use.
#
# The 24 recorded pairs describe 19 distinct receivers: five recordings are the
# same receiver as an earlier one (identical address pair, bit 2 of the channel
# field flipped and the ON/OFF roles swapped), so they repeat codes already on
# the list.  They are not offered again, and devices already stored with those
# LPD numbers keep working through LX_GROUND_TRUTH_CODES.
# See docs/LUXORPARTS_PROTOCOL_ANALYSIS.md §10.
LX_GEN_ALIASES: dict[int, tuple[int, ...]] = {
    4: (9,),
    8: (10,),
    13: (18,),
    14: (19,),
    15: (17,),
}

#: The 19 canonical LPD numbers, one per distinct receiver.
LX_GEN_FAMILIES: tuple[int, ...] = (
    1, 2, 3, 4, 5, 6, 7, 8, 11, 12, 13, 14, 15, 16, 20, 21, 22, 23, 24,
)

#: Duplicate recording -> canonical LPD number (same receiver, same codes).
LX_GEN_CANONICAL: dict[int, int] = {
    alias: base for base, aliases in LX_GEN_ALIASES.items() for alias in aliases
}

#: The 16 channel field values a device family can carry (bits 3-7, odd only).
LX_GEN_FIELDS: tuple[int, ...] = tuple(range(1, 32, 2))

#: Number of distinct device codes the generator can produce.
LX_GEN_CODE_COUNT = len(LX_GEN_FAMILIES) * len(LX_GEN_FIELDS)

#: Beta path — model (also the timing variant) and its pair list.
LX_BETA_MODEL = "selflearning-switch:lx_live"

#: Experimental path — its own model, so beta and experimental devices of the
#: same pair never share a UID, and its own timing variant name.
LX_EXPERIMENTAL_MODEL = "selflearning-switch:lx_exp"

#: Beta list: the 19 distinct recorded pairs (channel 1 = the recording, in
#: LX_GEN_FAMILIES order) followed by the five generated pairs confirmed at a
#: receiver on 2026-11-19.
LX_BETA_PAIRS: tuple[tuple[int, int], ...] = (
    tuple((lpd, 1) for lpd in LX_GEN_FAMILIES)
    + ((7, 7), (7, 8), (5, 4), (13, 12), (6, 16))
)

#: Experimental list: every generated pair the beta list does not carry.
LX_EXPERIMENTAL_PAIRS: tuple[tuple[int, int], ...] = tuple(
    (lpd, channel)
    for lpd in LX_GEN_FAMILIES
    for channel in range(1, len(LX_GEN_FIELDS) + 1)
    if (lpd, channel) not in LX_BETA_PAIRS
)


def luxorparts_picker_pairs(model: str) -> tuple[tuple[int, int], ...]:
    """Return the pair list behind a Luxorparts device type.

    >>> len(luxorparts_picker_pairs(LX_BETA_MODEL))
    24
    >>> len(luxorparts_picker_pairs(LX_EXPERIMENTAL_MODEL))
    280
    >>> len(luxorparts_picker_pairs("selflearning-switch:hasta"))
    0
    """
    variant = model.split(":", 1)[1] if ":" in model else ""
    if variant == "lx_exp":
        return LX_EXPERIMENTAL_PAIRS
    if variant == "lx_live":
        return LX_BETA_PAIRS
    return ()

# ---------------------------------------------------------------------------
# Widget parameter definitions — from TelldusCenter 2.1.2
# (telldus-gui-2.1.2/TelldusGui/editdevicedialog.cpp)
#
# Each widget ID maps to a list of field specs.  A field spec is a dict:
#   name     – telldusd parameter name (e.g. "house", "unit", "code")
#   type     – "int", "letter", "str", "bool", or "slider"
#   default  – default value
#   min/max  – for "int": numeric bounds; for "letter": start/end character
#   (a "slider" field is one number, min..max, shown as an HA slider)
#   random   – True if the field should get a random default
# ---------------------------------------------------------------------------
WIDGET_PARAMS: dict[int, list[dict]] = {
    # 1: DeviceSettingNexa – arctech codeswitch, waveman, x10, byebye, elro-ab600
    1: [
        {"name": "house", "type": "letter", "default": "A", "min": "A", "max": "P"},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 16},
    ],
    # 2: DeviceSettingSartano – sartano, fuhaote
    2: [
        {"name": "code", "type": "str", "default": "0000000000"},
    ],
    # 3: DeviceSettingIkea
    3: [
        {"name": "system", "type": "int", "default": 1, "min": 1, "max": 16},
        {"name": "units", "type": "str", "default": "1"},
        {"name": "fade", "type": "bool", "default": False},
    ],
    # 4: DeviceSettingNexaBell – arctech bell (house only, no unit)
    4: [
        {"name": "house", "type": "letter", "default": "A", "min": "A", "max": "P"},
    ],
    # 5: DeviceSettingRisingSun – risingsun codeswitch (Kjell & Company)
    5: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 4},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 4},
    ],
    # 6: DeviceSettingBrateck – brateck (8-char string of 0/-/1)
    6: [
        {"name": "house", "type": "str", "default": "00000000"},
    ],
    # 8: DeviceSettingArctechSelflearning – default (26-bit house)
    8: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 67108863, "random": True},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 16},
    ],
    # 9: ArctechSelflearning – UPM (house 0-4095, unit 1-4)
    9: [
        {"name": "house", "type": "int", "default": 0, "min": 0, "max": 4095},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 4},
    ],
    # 10: DeviceSettingGAO – risingsun codeswitch:gao (4 houses × 3 units)
    10: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 4},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 3},
    ],
    # 11: ArctechSelflearning – everflourish (house 0-16383, unit 1-4)
    11: [
        {"name": "house", "type": "int", "default": 0, "min": 0, "max": 16383, "random": True},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 4},
    ],
    # 12: ArctechSelflearning – risingsun selflearning (Conrad, Otio)
    12: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 33554432, "random": True},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 16},
    ],
    # 13: DeviceSettingUnitcode – yidong (Goobay) – unit only
    13: [
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 4},
    ],
    # 14: ArctechSelflearning – silvanchip ecosavers
    14: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 1048575, "random": True},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 4},
    ],
    # 15: DeviceSettingSelflearning – silvanchip KP100 (house only)
    15: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 1048575, "random": True},
    ],
    # 16: ArctechSelflearning – hasta blinds
    16: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 65536, "random": True},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 15},
    ],
    # 17: ArctechSelflearning – comen (Anslut/Jula)
    17: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 16777215, "random": True},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 16},
    ],
    # 18: kangtai on/off (Clas Ohlson 36-8836) — Net/ZNet only
    18: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 65535, "random": True},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 30},
    ],
    # 19: kangtai dimmer — Net/ZNet only
    19: [
        {"name": "house", "type": "int", "default": 1, "min": 1, "max": 65535, "random": True},
        {"name": "unit", "type": "int", "default": 1, "min": 1, "max": 126},
    ],
    # 20: Luxorparts beta — one slider over the 24 pairs that have been at a
    #     receiver (19 recordings + the 5 confirmed generated pairs).  There is
    #     no house/unit form: the slider number IS the pair.
    20: [
        {"name": "pair", "type": "slider", "default": 1, "min": 1, "max": len(LX_BETA_PAIRS)},
    ],
    # 21: Luxorparts experimental — one slider over the 280 generated pairs
    #     that have never been at a receiver.
    21: [
        {"name": "pair", "type": "slider", "default": 1, "min": 1, "max": len(LX_EXPERIMENTAL_PAIRS)},
    ],
}

# ---------------------------------------------------------------------------
# Device catalog — user-friendly brand/device picker → (protocol, model, widget)
# Extracted from TelldusCenter 2.1.2 (TelldusGui/data/telldus/devices.xml).
# Each entry: (label, protocol, model, widget).  The model includes the vendor
# suffix after ":" exactly as TelldusCenter sends it to telldusd.
# The widget number selects the parameter form (ranges/defaults) from
# WIDGET_PARAMS above.
# Popular Nordic brands (Nexa, Proove, KlikAanKlikUit) are listed first.
# ---------------------------------------------------------------------------
DEVICE_CATALOG: list[tuple[str, str, str, int]] = [
    ("Anslut — Self-learning on/off", "comen", "selflearning-switch:jula", 17),
    ("Brennenstuhl — Code switch", "sartano", "codeswitch:brennenstuhl", 2),
    ("Bye Bye Standby — Code switch", "arctech", "codeswitch:byebyestandby", 1),
    ("Chacon — Bell", "arctech", "bell:chacon", 4),
    ("Chacon — Code switch", "arctech", "codeswitch:chacon", 1),
    ("Chacon — Self-learning dimmer", "arctech", "selflearning-dimmer:chacon", 8),
    ("Chacon — Self-learning on/off", "arctech", "selflearning-switch:chacon", 8),
    # Clas Ohlson 36-8836 uses kangtai protocol (Net/ZNet only)
    ("Clas Ohlson — Self-learning on/off (36-8836)", "kangtai", "selflearning-switch:clasohlson", 18),
    ("Clas Ohlson — Self-learning dimmer (36-8836)", "kangtai", "selflearning-dimmer:clasohlson", 19),
    ("CoCo Technologies — Bell", "arctech", "bell:coco", 4),
    ("CoCo Technologies — Code switch", "arctech", "codeswitch:coco", 1),
    ("CoCo Technologies — Self-learning dimmer", "arctech", "selflearning-dimmer:coco", 8),
    ("CoCo Technologies — Self-learning on/off", "arctech", "selflearning-switch:coco", 8),
    ("Conrad — Self-learning", "risingsun", "selflearning:conrad", 12),
    ("Ecosavers — Self-learning", "silvanchip", "ecosavers:ecosavers", 14),
    ("Elro — Code switch", "sartano", "codeswitch:elro", 2),
    ("Elro — Code switch (AB600)", "arctech", "codeswitch:elro-ab600", 1),
    ("GAO — Code switch", "risingsun", "codeswitch:gao", 10),
    ("GAO — Self-learning on/off", "everflourish", "selflearning-switch:gao", 11),
    ("Goobay — Code switch", "yidong", "goobay:goobay", 13),
    ("Hasta — Blinds", "hasta", "selflearning:hasta", 16),
    ("Hasta — Blinds (v2)", "hasta", "selflearningv2:hasta", 16),
    ("HomeEasy — Code switch", "arctech", "codeswitch:homeeasy", 1),
    ("HomeEasy — Self-learning dimmer", "arctech", "selflearning-dimmer:homeeasy", 8),
    ("HomeEasy — Self-learning on/off", "arctech", "selflearning-switch:homeeasy", 8),
    ("HQ — Code switch", "fuhaote", "codeswitch:fuhaote", 2),
    ("IKEA — Koppla dimmer", "ikea", "selflearning:ikea", 3),
    ("IKEA — Koppla on/off", "ikea", "selflearning-switch:ikea", 3),
    ("Intertechno — Bell", "arctech", "bell:intertechno", 4),
    ("Intertechno — Code switch", "arctech", "codeswitch:intertechno", 1),
    ("Intertechno — Self-learning dimmer", "arctech", "selflearning-dimmer:intertechno", 8),
    ("Intertechno — Self-learning on/off", "arctech", "selflearning-switch:intertechno", 8),
    ("Kappa — Bell", "arctech", "bell:kappa", 4),
    ("Kappa — Code switch", "arctech", "codeswitch:kappa", 1),
    ("Kappa — Self-learning dimmer", "arctech", "selflearning-dimmer:kappa", 8),
    ("Kappa — Self-learning on/off", "arctech", "selflearning-switch:kappa", 8),
    ("KingPin — KP100", "silvanchip", "kp100:kingpin", 15),
    ("Kjell & Company — Code switch", "risingsun", "codeswitch:kjelloco", 5),
    ("KlikAanKlikUit — Bell", "arctech", "bell:klikaanklikuit", 4),
    ("KlikAanKlikUit — Code switch", "arctech", "codeswitch:klikaanklikuit", 1),
    ("KlikAanKlikUit — Self-learning dimmer", "arctech", "selflearning-dimmer:klikaanklikuit", 8),
    ("KlikAanKlikUit — Self-learning on/off", "arctech", "selflearning-switch:klikaanklikuit", 8),
    # Lidl/Silvercrest 433 MHz sockets use arctech selflearning protocol
    ("Lidl (Silvercrest) — Self-learning on/off", "arctech", "selflearning-switch:silvercrest", 8),
    # NOTE: Luxorparts/Cleverio 50969, 50970, 50972 — BETA and EXPERIMENTAL
    # (Duo + Net v1).  Raw RF pulse encoding, no telldusd protocol.  Each path
    # is ONE list of on/off pairs behind ONE slider: the beta list holds the 19
    # recorded pairs plus the 5 confirmed generated ones, the experimental list
    # the 280 generated pairs that have never been at a receiver.
    # See docs/LUXORPARTS_PROTOCOL_ANALYSIS.md §10 and docs/LUXORPARTS_PAIRS.md.
    ("Luxorparts — Recorded + confirmed pairs, one slider (beta, Duo + Net v1)", "luxorparts", LX_BETA_MODEL, 20),
    ("Luxorparts — Generated pairs, untested, one slider (experimental, Duo + Net v1)", "luxorparts", LX_EXPERIMENTAL_MODEL, 21),
    ("Nexa — Bell", "arctech", "bell:nexa", 4),
    ("Nexa — Code switch", "arctech", "codeswitch:nexa", 1),
    ("Nexa — Self-learning dimmer", "arctech", "selflearning-dimmer:nexa", 8),
    ("Nexa — Self-learning on/off", "arctech", "selflearning-switch:nexa", 8),
    ("Otio — Self-learning", "risingsun", "selflearning:otio", 12),
    # Profile is a Nordic/Norwegian brand using arctech selflearning
    ("Profile — Self-learning on/off", "arctech", "selflearning-switch:profile", 8),
    ("Proove — Bell", "arctech", "bell:proove", 4),
    ("Proove — Code switch", "arctech", "codeswitch:proove", 1),
    ("Proove — Self-learning dimmer", "arctech", "selflearning-dimmer:proove", 8),
    ("Proove — Self-learning on/off", "arctech", "selflearning-switch:proove", 8),
    ("Rollertrol — Blinds", "hasta", "selflearningv2:rollertrol", 16),
    ("Roxcore — Projector screen", "brateck", "codeswitch:roxcore", 6),
    ("Rusta — Code switch", "sartano", "codeswitch:rusta", 2),
    ("Rusta — Self-learning dimmer", "arctech", "selflearning-dimmer:rusta", 8),
    ("Rusta — Self-learning on/off", "arctech", "selflearning-switch:rusta", 8),
    ("Sartano — Code switch", "sartano", "codeswitch:sartano", 2),
    # Telldus own-branded devices use arctech selflearning protocol
    ("Telldus — Self-learning dimmer", "arctech", "selflearning-dimmer:telldus", 8),
    ("Telldus — Self-learning on/off", "arctech", "selflearning-switch:telldus", 8),
    # Trust Smart Home (Netherlands) uses arctech selflearning
    ("Trust Smart Home — Self-learning dimmer", "arctech", "selflearning-dimmer:trust", 8),
    ("Trust Smart Home — Self-learning on/off", "arctech", "selflearning-switch:trust", 8),
    ("UPM — Self-learning", "upm", "selflearning:upm", 9),
    ("Waveman — Code switch", "waveman", "codeswitch:waveman", 1),
    ("X10 — Code switch", "x10", "codeswitch:x10", 1),
]

# Build a lookup dict: label → (protocol, model, widget)
DEVICE_CATALOG_MAP: dict[str, tuple[str, str, int]] = {
    label: (proto, model, widget)
    for label, proto, model, widget in DEVICE_CATALOG
}

# Ordered list of labels for the dropdown
DEVICE_CATALOG_LABELS: list[str] = [label for label, _, _, _ in DEVICE_CATALOG]

# ---------------------------------------------------------------------------
# Protocol catalog — same structure as DEVICE_CATALOG but organised by
# protocol name rather than brand name.  One entry per distinct
# (protocol, model) combination; the vendor suffix is omitted so the model
# field matches what telldusd receives after stripping.
# Users who know their RF protocol can use this list instead of searching
# through dozens of brand names.
# ---------------------------------------------------------------------------
PROTOCOL_MODEL_CATALOG: list[tuple[str, str, str, int]] = [
    # arctech — most common EU/Nordic 433 MHz protocol (TX+RX)
    ("arctech — Bell", "arctech", "bell", 4),
    ("arctech — Code switch", "arctech", "codeswitch", 1),
    ("arctech — Self-learning dimmer", "arctech", "selflearning-dimmer", 8),
    ("arctech — Self-learning on/off", "arctech", "selflearning-switch", 8),
    # brateck — projector screens / blinds (TX only)
    ("brateck — Blinds / projector screen", "brateck", "codeswitch", 6),
    # comen — Anslut / Jula brand (TX only)
    ("comen — Self-learning on/off", "comen", "selflearning-switch", 17),
    # everflourish — GAO selflearning (TX+RX)
    ("everflourish — Self-learning on/off", "everflourish", "selflearning-switch", 11),
    # fuhaote — HQ brand code switch (TX only)
    ("fuhaote — Code switch", "fuhaote", "codeswitch", 2),
    # hasta — motorised blinds / Rollertrol (TX+RX)
    ("hasta — Blinds (v1 / older motors)", "hasta", "selflearning", 16),
    ("hasta — Blinds (v2 / newer motors, Rollertrol)", "hasta", "selflearningv2", 16),
    # ikea — Koppla 433 MHz (TX only)
    ("ikea — Koppla dimmer", "ikea", "selflearning", 3),
    ("ikea — Koppla on/off", "ikea", "selflearning-switch", 3),
    # kangtai — Clas Ohlson 36-8836 (Net/ZNet only, TX only)
    ("kangtai — Self-learning on/off", "kangtai", "selflearning-switch", 18),
    ("kangtai — Self-learning dimmer", "kangtai", "selflearning-dimmer", 19),
    # risingsun — Kjell & Company, Conrad, Otio (TX+RX)
    ("risingsun — Code switch", "risingsun", "codeswitch", 5),
    ("risingsun — Self-learning on/off", "risingsun", "selflearning", 12),
    # sartano — Brennenstuhl, Elro, Rusta code switch (TX+RX)
    ("sartano — Code switch", "sartano", "codeswitch", 2),
    # silvanchip — Ecosavers, KingPin KP100 (TX only)
    ("silvanchip — Ecosavers", "silvanchip", "ecosavers", 14),
    ("silvanchip — KP100", "silvanchip", "kp100", 15),
    # upm — UPM selflearning (TX only)
    ("upm — Self-learning on/off", "upm", "selflearning", 9),
    # waveman — old arctech family (TX+RX)
    ("waveman — Code switch", "waveman", "codeswitch", 1),
    # x10 — X10 protocol (TX+RX)
    ("x10 — Code switch", "x10", "codeswitch", 1),
    # yidong — Goobay remotes (TX only)
    ("yidong — Code switch", "yidong", "goobay", 13),
]

# Build a lookup dict: label → (protocol, model, widget)
PROTOCOL_MODEL_MAP: dict[str, tuple[str, str, int]] = {
    label: (proto, model, widget)
    for label, proto, model, widget in PROTOCOL_MODEL_CATALOG
}

# Ordered list of labels for the protocol dropdown
PROTOCOL_MODEL_LABELS: list[str] = [label for label, _, _, _ in PROTOCOL_MODEL_CATALOG]

# ---------------------------------------------------------------------------
# Net/ZNet protocol split — native vs raw pulse
#
# The Net/ZNet firmware's handleSend() routes UDP "send" commands through its
# built-in Python protocol stack.  This works for ALL protocols, but has
# bugs (unit+1 offset, missing parameters, no R/P prefixes).  We compensate
# for the unit+1 bug in _encode_generic_command(), but protocols that need
# extra parameters (code, system, fade) or custom R/P values will NOT work
# via the native path.
#
# Protocols with raw pulse-train encoders bypass all firmware bugs and work
# on every hardware version (v1, v2, ZNet).
#
# See docs/ZNET_PROTOCOL_PORTING_GUIDE.md for full details.
# ---------------------------------------------------------------------------

# Protocols with a raw pulse-train encoder in net_client.py.  On TellStick Net
# v1 (product "TellStickNet") they are preferred for every command; on v2/ZNet
# only arctech dim and everflourish actually take the raw path.
NET_RAW_PROTOCOLS: set[str] = {
    "arctech",
    "brateck",
    "comen",
    "everflourish",
    "fuhaote",
    "hasta",
    "ikea",
    "risingsun",
    "sartano",
    "silvanchip",
    "upm",
    "waveman",
    "x10",
    "yidong",
}

# Split PROTOCOL_MODEL_CATALOG for Net/ZNet backends:
# - "raw" = our code encodes the pulse train (reliable on all hardware;
#   protocols with a dedicated encoder use it, others fall back to native)
# - "native" = firmware handles encoding (unit+1 bug compensated, but only
#   house/unit params passed — protocols needing code/system/fade may fail)
#
# BOTH catalogs contain ALL protocols so users can test either path for
# every device.  The encoding preference ("raw" or "native") is stored
# per device in CONF_DEVICE_ENCODING and checked at send time.

PROTOCOL_RAW_CATALOG: list[tuple[str, str, str, int]] = list(
    PROTOCOL_MODEL_CATALOG
)

# ---------------------------------------------------------------------------
# Everflourish encoding variants for Net/ZNet hardware testing.
#
# Split into TWO test devices:
#   1. RAW variants (ef_r01..ef_r140) — S-only pulse-train bytes that bypass
#      firmware protocol handling.  These make the Net/ZNet LED blink.
#   2. NATIVE variants (ef_n01..ef_n123) — firmware protocol dicts that go
#      through the Net/ZNet's handleSend() Python stack.  Currently do NOT make
#      the Net/ZNet LED blink — exhaustive testing of the native path.
#
# The old ef_v1..ef_v20 are kept for backward compat (dispatched in
# _encode_everflourish_variant).
#
# See docs/EVERFLOURISH_RESEARCH.md for background.
# ---------------------------------------------------------------------------

# ---- RAW (S-only) test variants ------------------------------------------
# Group RS: Standard timing sweep with different R (repeat) values
# Group RT: Timing sweep — varying pulse widths
# Group RP: Preamble length sweep
# Group RD: Double/triple signal copies
# Group RF: Frame/terminator combinations
# Group RI: Inverted bit encoding
# Group RB: Bit order variations
# Group RX: Cross timing (short from one group, long from another)
_EF_TEST_RAW_VARIANTS: list[tuple[str, str, str, int]] = [
    # --- Group RS: Standard timing (60/114), varying repeat count ---
    ("EF raw r01 — S std R=1", "everflourish", "selflearning-switch:ef_r01", 11),
    ("EF raw r02 — S std R=2", "everflourish", "selflearning-switch:ef_r02", 11),
    ("EF raw r03 — S std R=3", "everflourish", "selflearning-switch:ef_r03", 11),
    ("EF raw r04 — S std R=4", "everflourish", "selflearning-switch:ef_r04", 11),
    ("EF raw r05 — S std R=5", "everflourish", "selflearning-switch:ef_r05", 11),
    ("EF raw r06 — S std R=6", "everflourish", "selflearning-switch:ef_r06", 11),
    ("EF raw r07 — S std R=7", "everflourish", "selflearning-switch:ef_r07", 11),
    ("EF raw r08 — S std R=8", "everflourish", "selflearning-switch:ef_r08", 11),
    ("EF raw r09 — S std R=9", "everflourish", "selflearning-switch:ef_r09", 11),
    ("EF raw r10 — S std R=10", "everflourish", "selflearning-switch:ef_r10", 11),
    ("EF raw r11 — S std R=15", "everflourish", "selflearning-switch:ef_r11", 11),
    ("EF raw r12 — S std R=20", "everflourish", "selflearning-switch:ef_r12", 11),
    # --- Group RT: Timing sweep — short/long pulse widths (all R=5) ---
    ("EF raw r13 — S short=30 long=57 R=5", "everflourish", "selflearning-switch:ef_r13", 11),
    ("EF raw r14 — S short=40 long=76 R=5", "everflourish", "selflearning-switch:ef_r14", 11),
    ("EF raw r15 — S short=50 long=95 R=5", "everflourish", "selflearning-switch:ef_r15", 11),
    ("EF raw r16 — S short=70 long=133 R=5", "everflourish", "selflearning-switch:ef_r16", 11),
    ("EF raw r17 — S short=80 long=152 R=5", "everflourish", "selflearning-switch:ef_r17", 11),
    ("EF raw r18 — S short=90 long=171 R=5", "everflourish", "selflearning-switch:ef_r18", 11),
    # --- Group RP: Preamble length sweep (all R=5) ---
    ("EF raw r19 — S preamble=0 R=5", "everflourish", "selflearning-switch:ef_r19", 11),
    ("EF raw r20 — S preamble=2 R=5", "everflourish", "selflearning-switch:ef_r20", 11),
    ("EF raw r21 — S preamble=4 R=5", "everflourish", "selflearning-switch:ef_r21", 11),
    ("EF raw r22 — S preamble=6 R=5", "everflourish", "selflearning-switch:ef_r22", 11),
    ("EF raw r23 — S preamble=10 R=5", "everflourish", "selflearning-switch:ef_r23", 11),
    ("EF raw r24 — S preamble=12 R=5", "everflourish", "selflearning-switch:ef_r24", 11),
    ("EF raw r25 — S preamble=16 R=5", "everflourish", "selflearning-switch:ef_r25", 11),
    # --- Group RD: Double/triple signal copies ---
    ("EF raw r26 — S×2 R=1", "everflourish", "selflearning-switch:ef_r26", 11),
    ("EF raw r27 — S×2 R=3", "everflourish", "selflearning-switch:ef_r27", 11),
    ("EF raw r28 — S×2 R=5", "everflourish", "selflearning-switch:ef_r28", 11),
    ("EF raw r29 — S×3 R=1", "everflourish", "selflearning-switch:ef_r29", 11),
    ("EF raw r30 — S×3 R=3", "everflourish", "selflearning-switch:ef_r30", 11),
    ("EF raw r31 — S×3 R=5", "everflourish", "selflearning-switch:ef_r31", 11),
    # --- Group RF: Frame/terminator combos ---
    ("EF raw r32 — S R=1 no+", "everflourish", "selflearning-switch:ef_r32", 11),
    ("EF raw r33 — S R=1 +term", "everflourish", "selflearning-switch:ef_r33", 11),
    ("EF raw r34 — S R=3 no+ P=0", "everflourish", "selflearning-switch:ef_r34", 11),
    ("EF raw r35 — S R=3 +term P=0", "everflourish", "selflearning-switch:ef_r35", 11),
    ("EF raw r36 — S R=3 +term P=5", "everflourish", "selflearning-switch:ef_r36", 11),
    ("EF raw r37 — S R=5 no+ P=0", "everflourish", "selflearning-switch:ef_r37", 11),
    ("EF raw r38 — S R=5 +term P=5", "everflourish", "selflearning-switch:ef_r38", 11),
    ("EF raw r39 — S R=5 +term P=37", "everflourish", "selflearning-switch:ef_r39", 11),
    ("EF raw r40 — S R=5 no+ P=37", "everflourish", "selflearning-switch:ef_r40", 11),
    # --- Group RI: Inverted bit encoding ---
    ("EF raw r41 — S inverted R=1", "everflourish", "selflearning-switch:ef_r41", 11),
    ("EF raw r42 — S inverted R=3", "everflourish", "selflearning-switch:ef_r42", 11),
    ("EF raw r43 — S inverted R=5", "everflourish", "selflearning-switch:ef_r43", 11),
    # --- Group RB: Bit order variations ---
    ("EF raw r44 — S MSB std R=5", "everflourish", "selflearning-switch:ef_r44", 11),
    ("EF raw r45 — S LSB reversed R=5", "everflourish", "selflearning-switch:ef_r45", 11),
    ("EF raw r46 — S LSB+inverted R=5", "everflourish", "selflearning-switch:ef_r46", 11),
    # --- Group RX: Cross timing combos ---
    ("EF raw r47 — S short=30 long=114 R=5", "everflourish", "selflearning-switch:ef_r47", 11),
    ("EF raw r48 — S short=60 long=57 R=5", "everflourish", "selflearning-switch:ef_r48", 11),
    ("EF raw r49 — S short=50 long=114 R=5", "everflourish", "selflearning-switch:ef_r49", 11),
    ("EF raw r50 — S short=60 long=95 R=5", "everflourish", "selflearning-switch:ef_r50", 11),
    ("EF raw r51 — S short=40 long=133 R=5", "everflourish", "selflearning-switch:ef_r51", 11),
    ("EF raw r52 — S short=80 long=114 R=5", "everflourish", "selflearning-switch:ef_r52", 11),
    # --- Group RRC: RCSwitch protocol timing emulation ---
    # From RCSwitch.cpp: 12 built-in protocols with pulse_length × ratio
    ("EF raw r53 — RCSw P1 350µs 1:3/3:1", "everflourish", "selflearning-switch:ef_r53", 11),
    ("EF raw r54 — RCSw P2 650µs 1:2/2:1", "everflourish", "selflearning-switch:ef_r54", 11),
    ("EF raw r55 — RCSw P3 100µs 4:11/9:6", "everflourish", "selflearning-switch:ef_r55", 11),
    ("EF raw r56 — RCSw P4 380µs 1:3/3:1", "everflourish", "selflearning-switch:ef_r56", 11),
    ("EF raw r57 — RCSw P5 500µs 1:2/2:1", "everflourish", "selflearning-switch:ef_r57", 11),
    ("EF raw r58 — RCSw P6 450µs inv", "everflourish", "selflearning-switch:ef_r58", 11),
    ("EF raw r59 — RCSw P7 150µs 1:6/6:1", "everflourish", "selflearning-switch:ef_r59", 11),
    ("EF raw r60 — RCSw P10 365µs inv", "everflourish", "selflearning-switch:ef_r60", 11),
    ("EF raw r61 — RCSw P11 270µs inv", "everflourish", "selflearning-switch:ef_r61", 11),
    ("EF raw r62 — RCSw P12 320µs inv", "everflourish", "selflearning-switch:ef_r62", 11),
    ("EF raw r63 — RCSw P1 inv 350µs", "everflourish", "selflearning-switch:ef_r63", 11),
    ("EF raw r64 — RCSw P4 inv 380µs", "everflourish", "selflearning-switch:ef_r64", 11),
    # --- Group RCP: Castoplug PIC18F2550 firmware timing ---
    # From castoplug.c: bit0 HIGH=400µs LOW=940µs, bit1 HIGH=1005µs LOW=340µs
    ("EF raw r65 — Castoplug 400/1010µs", "everflourish", "selflearning-switch:ef_r65", 11),
    ("EF raw r66 — Castoplug 400/940µs", "everflourish", "selflearning-switch:ef_r66", 11),
    ("EF raw r67 — Castoplug inv", "everflourish", "selflearning-switch:ef_r67", 11),
    ("EF raw r68 — Castoplug 340/1010µs", "everflourish", "selflearning-switch:ef_r68", 11),
    # --- Group RFM: rfcmd forum timing ---
    # From Telldus forum t=599: short=230µs, long=690µs (ratio 3.0)
    ("EF raw r69 — rfcmd 230/690µs R=5", "everflourish", "selflearning-switch:ef_r69", 11),
    ("EF raw r70 — rfcmd 230/690µs R=3", "everflourish", "selflearning-switch:ef_r70", 11),
    ("EF raw r71 — rfcmd 230/690µs R=10", "everflourish", "selflearning-switch:ef_r71", 11),
    ("EF raw r72 — rfcmd 230/690µs inv", "everflourish", "selflearning-switch:ef_r72", 11),
    # --- Group RRL: rtl_433 receiver window timing ---
    ("EF raw r73 — rtl_433 1000/2000µs R=5", "everflourish", "selflearning-switch:ef_r73", 11),
    ("EF raw r74 — rtl_433 1000/2000µs R=3", "everflourish", "selflearning-switch:ef_r74", 11),
    ("EF raw r75 — rtl_433 half 500/1000µs R=5", "everflourish", "selflearning-switch:ef_r75", 11),
    ("EF raw r76 — rtl_433 mid 750/1500µs R=5", "everflourish", "selflearning-switch:ef_r76", 11),
    # --- Group RDT: Duo format (T-table + sync byte prefix) ---
    ("EF raw r77 — Duo format R=5", "everflourish", "selflearning-switch:ef_r77", 11),
    ("EF raw r78 — Duo format R=3", "everflourish", "selflearning-switch:ef_r78", 11),
    ("EF raw r79 — Duo format R=10", "everflourish", "selflearning-switch:ef_r79", 11),
    ("EF raw r80 — Duo+rfcmd timing R=5", "everflourish", "selflearning-switch:ef_r80", 11),
    ("EF raw r81 — Duo+RCSw P1 timing R=5", "everflourish", "selflearning-switch:ef_r81", 11),
    ("EF raw r82 — Duo+castoplug timing R=5", "everflourish", "selflearning-switch:ef_r82", 11),
    # --- Group RRT: Ratio sweep (short=60, vary long) ---
    ("EF raw r83 — ratio 1.5× 600/900µs", "everflourish", "selflearning-switch:ef_r83", 11),
    ("EF raw r84 — ratio 2.0× 600/1200µs", "everflourish", "selflearning-switch:ef_r84", 11),
    ("EF raw r85 — ratio 2.5× 600/1500µs", "everflourish", "selflearning-switch:ef_r85", 11),
    ("EF raw r86 — ratio 3.0× 600/1800µs", "everflourish", "selflearning-switch:ef_r86", 11),
    ("EF raw r87 — ratio 1.5× inv", "everflourish", "selflearning-switch:ef_r87", 11),
    ("EF raw r88 — ratio 2.0× inv", "everflourish", "selflearning-switch:ef_r88", 11),
    ("EF raw r89 — ratio 2.5× inv", "everflourish", "selflearning-switch:ef_r89", 11),
    ("EF raw r90 — ratio 3.0× inv", "everflourish", "selflearning-switch:ef_r90", 11),
    # --- Group RAL: Absolute level sweep (ratio≈1.9) ---
    ("EF raw r91 — 200/380µs", "everflourish", "selflearning-switch:ef_r91", 11),
    ("EF raw r92 — 250/480µs", "everflourish", "selflearning-switch:ef_r92", 11),
    ("EF raw r93 — 350/670µs (RCSw territory)", "everflourish", "selflearning-switch:ef_r93", 11),
    ("EF raw r94 — 450/860µs", "everflourish", "selflearning-switch:ef_r94", 11),
    ("EF raw r95 — 1000/1900µs", "everflourish", "selflearning-switch:ef_r95", 11),
    ("EF raw r96 — 1200/2280µs", "everflourish", "selflearning-switch:ef_r96", 11),
    ("EF raw r97 — 1500/2550µs (max byte)", "everflourish", "selflearning-switch:ef_r97", 11),
    ("EF raw r98 — 750/1430µs", "everflourish", "selflearning-switch:ef_r98", 11),
    # --- Group RSY: Sync pulse prefix ---
    ("EF raw r99 — sync 2550µs + std", "everflourish", "selflearning-switch:ef_r99", 11),
    ("EF raw r100 — sync 2000µs + std", "everflourish", "selflearning-switch:ef_r100", 11),
    ("EF raw r101 — sync 1270µs + std", "everflourish", "selflearning-switch:ef_r101", 11),
    ("EF raw r102 — sync 2000µs + preamble=4", "everflourish", "selflearning-switch:ef_r102", 11),
    ("EF raw r103 — sync 2000µs + no preamble", "everflourish", "selflearning-switch:ef_r103", 11),
    # --- Group RPP: Pause sweep (std timing, R=5) ---
    ("EF raw r104 — P=0 no gap", "everflourish", "selflearning-switch:ef_r104", 11),
    ("EF raw r105 — P=10 100ms", "everflourish", "selflearning-switch:ef_r105", 11),
    ("EF raw r106 — P=20 200ms", "everflourish", "selflearning-switch:ef_r106", 11),
    ("EF raw r107 — P=37 370ms (Duo default)", "everflourish", "selflearning-switch:ef_r107", 11),
    ("EF raw r108 — P=50 500ms", "everflourish", "selflearning-switch:ef_r108", 11),
    ("EF raw r109 — P=75 750ms", "everflourish", "selflearning-switch:ef_r109", 11),
    ("EF raw r110 — P=100 1000ms", "everflourish", "selflearning-switch:ef_r110", 11),
    # --- Group RFZ: Flipper Zero / Princeton measured timing ---
    # TE=324µs from actual Flipper Zero capture of Everflourish 3_ON.sub
    ("EF raw r111 — Flipper 324/972µs R=5", "everflourish", "selflearning-switch:ef_r111", 11),
    ("EF raw r112 — Flipper 324/972µs R=3", "everflourish", "selflearning-switch:ef_r112", 11),
    ("EF raw r113 — Flipper 324/972µs R=10", "everflourish", "selflearning-switch:ef_r113", 11),
    ("EF raw r114 — Flipper 324/972µs inv R=5", "everflourish", "selflearning-switch:ef_r114", 11),
    ("EF raw r115 — Flipper 324/972µs +term R=5", "everflourish", "selflearning-switch:ef_r115", 11),
    ("EF raw r116 — Flipper 324/972µs ×2 R=5", "everflourish", "selflearning-switch:ef_r116", 11),
    # --- Group RGR: GNU Radio measured timing (alexbirkett) ---
    # Long=975µs carrier, short=344µs from USRP N210 capture
    ("EF raw r117 — GNURadio 344/975µs R=5", "everflourish", "selflearning-switch:ef_r117", 11),
    ("EF raw r118 — GNURadio 344/975µs R=3", "everflourish", "selflearning-switch:ef_r118", 11),
    ("EF raw r119 — GNURadio 344/975µs inv R=5", "everflourish", "selflearning-switch:ef_r119", 11),
    ("EF raw r120 — GNURadio 344/975µs +term R=5", "everflourish", "selflearning-switch:ef_r120", 11),
    # --- Group RES: ESPHome community observed timing ---
    # Short≈350-400µs, long≈1800µs (4.5-5× ratio)
    ("EF raw r121 — ESPHome 350/1800µs R=5", "everflourish", "selflearning-switch:ef_r121", 11),
    ("EF raw r122 — ESPHome 400/1800µs R=5", "everflourish", "selflearning-switch:ef_r122", 11),
    ("EF raw r123 — ESPHome 350/1800µs R=3", "everflourish", "selflearning-switch:ef_r123", 11),
    ("EF raw r124 — ESPHome 350/1800µs inv R=5", "everflourish", "selflearning-switch:ef_r124", 11),
    # --- Group RCA: Castoplug asymmetric OOK timing ---
    # Actual castoplug.c: bit0=HIGH 400µs LOW 940µs, bit1=HIGH 1005µs LOW 340µs
    ("EF raw r125 — CastoAsym 400/940/1005/340 R=5", "everflourish", "selflearning-switch:ef_r125", 11),
    ("EF raw r126 — CastoAsym 400/940/1005/340 R=3", "everflourish", "selflearning-switch:ef_r126", 11),
    ("EF raw r127 — CastoAsym 400/940/1005/340 R=10", "everflourish", "selflearning-switch:ef_r127", 11),
    # --- Group RPR: Princeton protocol sweep (TE base timing) ---
    # Flipper uses Princeton — test various TE values
    ("EF raw r128 — Princeton TE=250 R=5", "everflourish", "selflearning-switch:ef_r128", 11),
    ("EF raw r129 — Princeton TE=300 R=5", "everflourish", "selflearning-switch:ef_r129", 11),
    ("EF raw r130 — Princeton TE=350 R=5", "everflourish", "selflearning-switch:ef_r130", 11),
    ("EF raw r131 — Princeton TE=400 R=5", "everflourish", "selflearning-switch:ef_r131", 11),
    ("EF raw r132 — Princeton TE=450 R=5", "everflourish", "selflearning-switch:ef_r132", 11),
    ("EF raw r133 — Princeton TE=500 R=5", "everflourish", "selflearning-switch:ef_r133", 11),
    # --- Group RCO: Cross-source combos ---
    # Mix timings from different sources to find receiver acceptance window
    ("EF raw r134 — Flipper 324µs + Duo repeat R=5 P=37", "everflourish", "selflearning-switch:ef_r134", 11),
    ("EF raw r135 — GNURadio 344µs + no preamble R=5", "everflourish", "selflearning-switch:ef_r135", 11),
    ("EF raw r136 — rfcmd 230µs + Flipper ratio 3× R=5", "everflourish", "selflearning-switch:ef_r136", 11),
    ("EF raw r137 — Flipper 324µs + Duo T-prefix R=5", "everflourish", "selflearning-switch:ef_r137", 11),
    ("EF raw r138 — GNURadio timing ×2 copies R=3", "everflourish", "selflearning-switch:ef_r138", 11),
    ("EF raw r139 — ESPHome 350µs + sync prefix R=5", "everflourish", "selflearning-switch:ef_r139", 11),
    ("EF raw r140 — Castoplug timing + preamble=4 R=5", "everflourish", "selflearning-switch:ef_r140", 11),
]

# ---- NATIVE (firmware protocol dict) test variants -----------------------
# Group NM: Model name variations
# Group NU: Unit offset variations (selflearning-switch)
# Group NU2: Unit offset variations (selflearning)
# Group NH: House offset variations
# Group NS: Native + S bytes hybrid
# Group NR: Native + R/P repeat values
# Group NC: Combo (native + S + R)
# Group NX: Extra / edge cases
_EF_TEST_NATIVE_VARIANTS: list[tuple[str, str, str, int]] = [
    # --- Group NM: Model name variations (unit offset 0) ---
    ("EF native n01 — model=selflearning-switch", "everflourish", "selflearning-switch:ef_n01", 11),
    ("EF native n02 — model=selflearning", "everflourish", "selflearning-switch:ef_n02", 11),
    ("EF native n03 — model=selflearning-dimmer", "everflourish", "selflearning-switch:ef_n03", 11),
    ("EF native n04 — model=switch", "everflourish", "selflearning-switch:ef_n04", 11),
    ("EF native n05 — model=everflourish", "everflourish", "selflearning-switch:ef_n05", 11),
    ("EF native n06 — model=codeswitch", "everflourish", "selflearning-switch:ef_n06", 11),
    ("EF native n07 — model=bell", "everflourish", "selflearning-switch:ef_n07", 11),
    # --- Group NU: Unit offsets (model=selflearning-switch) ---
    ("EF native n08 — sl-sw unit-3", "everflourish", "selflearning-switch:ef_n08", 11),
    ("EF native n09 — sl-sw unit-2", "everflourish", "selflearning-switch:ef_n09", 11),
    ("EF native n10 — sl-sw unit-1", "everflourish", "selflearning-switch:ef_n10", 11),
    ("EF native n11 — sl-sw unit+0", "everflourish", "selflearning-switch:ef_n11", 11),
    ("EF native n12 — sl-sw unit+1", "everflourish", "selflearning-switch:ef_n12", 11),
    ("EF native n13 — sl-sw unit+2", "everflourish", "selflearning-switch:ef_n13", 11),
    ("EF native n14 — sl-sw unit+3", "everflourish", "selflearning-switch:ef_n14", 11),
    # --- Group NU2: Unit offsets (model=selflearning) ---
    ("EF native n15 — sl unit-3", "everflourish", "selflearning-switch:ef_n15", 11),
    ("EF native n16 — sl unit-2", "everflourish", "selflearning-switch:ef_n16", 11),
    ("EF native n17 — sl unit-1", "everflourish", "selflearning-switch:ef_n17", 11),
    ("EF native n18 — sl unit+0", "everflourish", "selflearning-switch:ef_n18", 11),
    ("EF native n19 — sl unit+1", "everflourish", "selflearning-switch:ef_n19", 11),
    ("EF native n20 — sl unit+2", "everflourish", "selflearning-switch:ef_n20", 11),
    ("EF native n21 — sl unit+3", "everflourish", "selflearning-switch:ef_n21", 11),
    # --- Group NH: House offsets (model=selflearning-switch, unit+0) ---
    ("EF native n22 — house-2", "everflourish", "selflearning-switch:ef_n22", 11),
    ("EF native n23 — house-1", "everflourish", "selflearning-switch:ef_n23", 11),
    ("EF native n24 — house+0", "everflourish", "selflearning-switch:ef_n24", 11),
    ("EF native n25 — house+1", "everflourish", "selflearning-switch:ef_n25", 11),
    ("EF native n26 — house+2", "everflourish", "selflearning-switch:ef_n26", 11),
    # --- Group NS: Native + S bytes hybrid ---
    ("EF native n27 — sl-sw+S unit+0", "everflourish", "selflearning-switch:ef_n27", 11),
    ("EF native n28 — sl-sw+S unit-1", "everflourish", "selflearning-switch:ef_n28", 11),
    ("EF native n29 — sl+S unit+0", "everflourish", "selflearning-switch:ef_n29", 11),
    ("EF native n30 — sl+S unit-1", "everflourish", "selflearning-switch:ef_n30", 11),
    ("EF native n31 — sl-dimmer+S unit+0", "everflourish", "selflearning-switch:ef_n31", 11),
    ("EF native n32 — sl-dimmer+S unit-1", "everflourish", "selflearning-switch:ef_n32", 11),
    ("EF native n33 — switch+S unit+0", "everflourish", "selflearning-switch:ef_n33", 11),
    ("EF native n34 — codeswitch+S unit+0", "everflourish", "selflearning-switch:ef_n34", 11),
    # --- Group NR: Native + R/P repeat values ---
    ("EF native n35 — sl-sw R=1", "everflourish", "selflearning-switch:ef_n35", 11),
    ("EF native n36 — sl-sw R=3", "everflourish", "selflearning-switch:ef_n36", 11),
    ("EF native n37 — sl-sw R=5", "everflourish", "selflearning-switch:ef_n37", 11),
    ("EF native n38 — sl-sw R=10", "everflourish", "selflearning-switch:ef_n38", 11),
    ("EF native n39 — sl-sw R=1 P=5", "everflourish", "selflearning-switch:ef_n39", 11),
    ("EF native n40 — sl-sw R=3 P=5", "everflourish", "selflearning-switch:ef_n40", 11),
    ("EF native n41 — sl-sw R=5 P=5", "everflourish", "selflearning-switch:ef_n41", 11),
    ("EF native n42 — sl-sw R=10 P=5", "everflourish", "selflearning-switch:ef_n42", 11),
    # --- Group NC: Combo (native + S + R) ---
    ("EF native n43 — sl-sw+S+R=3 unit+0", "everflourish", "selflearning-switch:ef_n43", 11),
    ("EF native n44 — sl-sw+S+R=5 unit-1", "everflourish", "selflearning-switch:ef_n44", 11),
    ("EF native n45 — sl+S+R=5 unit+0", "everflourish", "selflearning-switch:ef_n45", 11),
    ("EF native n46 — sl+S+R=5 unit-1", "everflourish", "selflearning-switch:ef_n46", 11),
    ("EF native n47 — sl-dimmer+S+R=5 unit+0", "everflourish", "selflearning-switch:ef_n47", 11),
    ("EF native n48 — switch+S+R=3 unit+0", "everflourish", "selflearning-switch:ef_n48", 11),
    # --- Group NX: Edge cases ---
    ("EF native n49 — method as str 'turnon'", "everflourish", "selflearning-switch:ef_n49", 11),
    ("EF native n50 — method=1 (TURNON)", "everflourish", "selflearning-switch:ef_n50", 11),
    ("EF native n51 — method=2 (TURNOFF)", "everflourish", "selflearning-switch:ef_n51", 11),
    ("EF native n52 — method=16 (LEARN)", "everflourish", "selflearning-switch:ef_n52", 11),
    ("EF native n53 — method=0x80+int", "everflourish", "selflearning-switch:ef_n53", 11),
    # --- Group NRP: Native + RCSwitch/alt timing S bytes ---
    ("EF native n54 — native+S RCSw P1 350/1050µs", "everflourish", "selflearning-switch:ef_n54", 11),
    ("EF native n55 — native+S RCSw P2 650/1300µs", "everflourish", "selflearning-switch:ef_n55", 11),
    ("EF native n56 — native+S RCSw P4 380/1140µs", "everflourish", "selflearning-switch:ef_n56", 11),
    ("EF native n57 — native+S RCSw P5 500/1000µs", "everflourish", "selflearning-switch:ef_n57", 11),
    ("EF native n58 — native+S RCSw P1 sl u-1", "everflourish", "selflearning-switch:ef_n58", 11),
    ("EF native n59 — native+S RCSw P2 sl u-1", "everflourish", "selflearning-switch:ef_n59", 11),
    ("EF native n60 — native+S RCSw P4 sl u-1", "everflourish", "selflearning-switch:ef_n60", 11),
    ("EF native n61 — native+S RCSw P5 sl u-1", "everflourish", "selflearning-switch:ef_n61", 11),
    ("EF native n62 — native+S castoplug 400/1010µs", "everflourish", "selflearning-switch:ef_n62", 11),
    ("EF native n63 — native+S rfcmd 230/690µs", "everflourish", "selflearning-switch:ef_n63", 11),
    ("EF native n64 — native+S rtl_433 1000/2000µs", "everflourish", "selflearning-switch:ef_n64", 11),
    ("EF native n65 — native+S ratio 2.0×", "everflourish", "selflearning-switch:ef_n65", 11),
    # --- Group NPC: Protocol name/case variations ---
    ("EF native n66 — proto=Everflourish cap", "everflourish", "selflearning-switch:ef_n66", 11),
    ("EF native n67 — proto=EVERFLOURISH upper", "everflourish", "selflearning-switch:ef_n67", 11),
    ("EF native n68 — model=empty string", "everflourish", "selflearning-switch:ef_n68", 11),
    ("EF native n69 — extra key code=0", "everflourish", "selflearning-switch:ef_n69", 11),
    ("EF native n70 — extra key system=0", "everflourish", "selflearning-switch:ef_n70", 11),
    ("EF native n71 — extra key fade=0", "everflourish", "selflearning-switch:ef_n71", 11),
    # --- Group NUE: Extended unit offsets ---
    ("EF native n72 — sl-sw unit-5", "everflourish", "selflearning-switch:ef_n72", 11),
    ("EF native n73 — sl-sw unit-4", "everflourish", "selflearning-switch:ef_n73", 11),
    ("EF native n74 — sl-sw unit+4", "everflourish", "selflearning-switch:ef_n74", 11),
    ("EF native n75 — sl-sw unit+5", "everflourish", "selflearning-switch:ef_n75", 11),
    ("EF native n76 — sl-sw unit=0 literal", "everflourish", "selflearning-switch:ef_n76", 11),
    ("EF native n77 — sl-sw unit=255", "everflourish", "selflearning-switch:ef_n77", 11),
    ("EF native n78 — sl unit=0 literal", "everflourish", "selflearning-switch:ef_n78", 11),
    ("EF native n79 — sl unit=255", "everflourish", "selflearning-switch:ef_n79", 11),
    # --- Group NHE: Extended house offsets ---
    ("EF native n80 — house-5", "everflourish", "selflearning-switch:ef_n80", 11),
    ("EF native n81 — house-3", "everflourish", "selflearning-switch:ef_n81", 11),
    ("EF native n82 — house+3", "everflourish", "selflearning-switch:ef_n82", 11),
    ("EF native n83 — house+5", "everflourish", "selflearning-switch:ef_n83", 11),
    ("EF native n84 — house=0 literal", "everflourish", "selflearning-switch:ef_n84", 11),
    ("EF native n85 — house=16383 max", "everflourish", "selflearning-switch:ef_n85", 11),
    # --- Group NSR: Native + S + varying R/P ---
    ("EF native n86 — sl-sw+S R=1", "everflourish", "selflearning-switch:ef_n86", 11),
    ("EF native n87 — sl-sw+S R=3 P=5", "everflourish", "selflearning-switch:ef_n87", 11),
    ("EF native n88 — sl-sw+S R=5 P=37", "everflourish", "selflearning-switch:ef_n88", 11),
    ("EF native n89 — sl-sw+S R=10 P=50", "everflourish", "selflearning-switch:ef_n89", 11),
    ("EF native n90 — sl-sw+S R=15", "everflourish", "selflearning-switch:ef_n90", 11),
    ("EF native n91 — sl-sw+S R=20", "everflourish", "selflearning-switch:ef_n91", 11),
    ("EF native n92 — sl+S R=5 P=100", "everflourish", "selflearning-switch:ef_n92", 11),
    ("EF native n93 — sl+S R=10 P=150", "everflourish", "selflearning-switch:ef_n93", 11),
    # --- Group NDU: Native + Duo format S bytes ---
    ("EF native n94 — native+Duo S", "everflourish", "selflearning-switch:ef_n94", 11),
    ("EF native n95 — native+Duo S R=5", "everflourish", "selflearning-switch:ef_n95", 11),
    ("EF native n96 — native u-1+Duo S", "everflourish", "selflearning-switch:ef_n96", 11),
    ("EF native n97 — native sl+Duo S", "everflourish", "selflearning-switch:ef_n97", 11),
    # --- Group NMC: Method + model combos ---
    ("EF native n98 — method=15 (ON action)", "everflourish", "selflearning-switch:ef_n98", 11),
    ("EF native n99 — method=0 (OFF action)", "everflourish", "selflearning-switch:ef_n99", 11),
    ("EF native n100 — method=10 (LEARN action)", "everflourish", "selflearning-switch:ef_n100", 11),
    ("EF native n101 — method str 'on'", "everflourish", "selflearning-switch:ef_n101", 11),
    ("EF native n102 — method str 'off'", "everflourish", "selflearning-switch:ef_n102", 11),
    ("EF native n103 — method str 'learn'", "everflourish", "selflearning-switch:ef_n103", 11),
    # --- Group NDD: Dict ordering/type variations ---
    ("EF native n104 — regular dict (not OrderedDict)", "everflourish", "selflearning-switch:ef_n104", 11),
    ("EF native n105 — S key first in dict", "everflourish", "selflearning-switch:ef_n105", 11),
    ("EF native n106 — house as string", "everflourish", "selflearning-switch:ef_n106", 11),
    ("EF native n107 — unit as string", "everflourish", "selflearning-switch:ef_n107", 11),
    ("EF native n108 — house+unit as strings sl", "everflourish", "selflearning-switch:ef_n108", 11),
    # --- Group NFZ: Native + Flipper Zero (Princeton TE=324) S bytes ---
    ("EF native n109 — native+S Flipper 324/972µs", "everflourish", "selflearning-switch:ef_n109", 11),
    ("EF native n110 — native+S Flipper u-1", "everflourish", "selflearning-switch:ef_n110", 11),
    ("EF native n111 — native sl+S Flipper", "everflourish", "selflearning-switch:ef_n111", 11),
    ("EF native n112 — native+S Flipper R=5", "everflourish", "selflearning-switch:ef_n112", 11),
    # --- Group NGR: Native + GNU Radio (344/975) S bytes ---
    ("EF native n113 — native+S GNURadio 344/975µs", "everflourish", "selflearning-switch:ef_n113", 11),
    ("EF native n114 — native+S GNURadio u-1", "everflourish", "selflearning-switch:ef_n114", 11),
    ("EF native n115 — native+S GNURadio R=5", "everflourish", "selflearning-switch:ef_n115", 11),
    # --- Group NES: Native + ESPHome (350/1800) S bytes ---
    ("EF native n116 — native+S ESPHome 350/1800µs", "everflourish", "selflearning-switch:ef_n116", 11),
    ("EF native n117 — native+S ESPHome u-1", "everflourish", "selflearning-switch:ef_n117", 11),
    # --- Group NCA: Native + Castoplug asymmetric S bytes ---
    ("EF native n118 — native+S CastoAsym", "everflourish", "selflearning-switch:ef_n118", 11),
    ("EF native n119 — native+S CastoAsym R=5", "everflourish", "selflearning-switch:ef_n119", 11),
    # --- Group NPT: Native + Princeton TE sweep S bytes ---
    ("EF native n120 — native+S Princeton TE=250", "everflourish", "selflearning-switch:ef_n120", 11),
    ("EF native n121 — native+S Princeton TE=350", "everflourish", "selflearning-switch:ef_n121", 11),
    ("EF native n122 — native+S Princeton TE=450", "everflourish", "selflearning-switch:ef_n122", 11),
    ("EF native n123 — native+S Princeton TE=500", "everflourish", "selflearning-switch:ef_n123", 11),
]

# Legacy alias (old 20 variants) — kept so existing devices still work
_EF_RAW_VARIANTS: list[tuple[str, str, str, int]] = [
    ("EF raw v1 — S-only bytes", "everflourish", "selflearning-switch:ef_v1", 11),
    ("EF raw v2 — S + R=4", "everflourish", "selflearning-switch:ef_v2", 11),
    ("EF raw v3 — S + R=10 P=5", "everflourish", "selflearning-switch:ef_v3", 11),
    ("EF raw v4 — S doubled", "everflourish", "selflearning-switch:ef_v4", 11),
    ("EF raw v5 — native nofix", "everflourish", "selflearning-switch:ef_v5", 11),
    ("EF raw v6 — native unit-1 fix", "everflourish", "selflearning-switch:ef_v6", 11),
    ("EF raw v7 — native model=selflearning nofix", "everflourish", "selflearning-switch:ef_v7", 11),
    ("EF raw v8 — native model=selflearning fix", "everflourish", "selflearning-switch:ef_v8", 11),
    ("EF raw v9 — native+S nofix", "everflourish", "selflearning-switch:ef_v9", 11),
    ("EF raw v10 — native+S fix", "everflourish", "selflearning-switch:ef_v10", 11),
    ("EF raw v11 — native+S+R+P nofix", "everflourish", "selflearning-switch:ef_v11", 11),
    ("EF raw v12 — native unit-2 fix", "everflourish", "selflearning-switch:ef_v12", 11),
    ("EF raw v13 — S half timing (300/570µs)", "everflourish", "selflearning-switch:ef_v13", 11),
    ("EF raw v14 — S double timing (1200/2280µs)", "everflourish", "selflearning-switch:ef_v14", 11),
    ("EF raw v15 — S inverted bits", "everflourish", "selflearning-switch:ef_v15", 11),
    ("EF raw v16 — S Duo sync prefix", "everflourish", "selflearning-switch:ef_v16", 11),
    ("EF raw v17 — S + R=5 (Duo repeat)", "everflourish", "selflearning-switch:ef_v17", 11),
    ("EF raw v18 — S + '+' terminator", "everflourish", "selflearning-switch:ef_v18", 11),
    ("EF raw v19 — S + R=5 P=37 '+' (full Duo)", "everflourish", "selflearning-switch:ef_v19", 11),
    ("EF raw v20 — native+S+R=5 fix", "everflourish", "selflearning-switch:ef_v20", 11),
]
PROTOCOL_RAW_CATALOG.extend(_EF_RAW_VARIANTS)
PROTOCOL_RAW_CATALOG.extend(_EF_TEST_RAW_VARIANTS)
PROTOCOL_RAW_CATALOG.extend(_EF_TEST_NATIVE_VARIANTS)

# ---------------------------------------------------------------------------
# EF test device — two separate test device flows:
#   1. RAW: 140 S-only pulse-train variants + 1 sequence button
#   2. NATIVE: 123 firmware dict variants + 1 sequence button
# ---------------------------------------------------------------------------

EF_TEST_RAW_VARIANTS: list[tuple[str, str]] = [
    (entry[2].split(":", 1)[1], entry[0])
    for entry in _EF_TEST_RAW_VARIANTS
]
EF_TEST_NATIVE_VARIANTS: list[tuple[str, str]] = [
    (entry[2].split(":", 1)[1], entry[0])
    for entry in _EF_TEST_NATIVE_VARIANTS
]
# Union of both for backward compat (button.py, tests, etc.)
EF_TEST_VARIANTS: list[tuple[str, str]] = (
    EF_TEST_RAW_VARIANTS + EF_TEST_NATIVE_VARIANTS
)
# Group UID prefix used to group all EF test entities under one HA device card.
EF_TEST_GROUP_UID = "ef_test"
# Default test house/unit (can be overridden in the flow).
EF_TEST_HOUSE = "100"
EF_TEST_UNIT = "1"

# ---------------------------------------------------------------------------
# Luxorparts / Cleverio raw pulse encoder
#
# Luxorparts 50969/50970/50972 433 MHz receivers use a proprietary
# OOK-PWM protocol (NOT arctech selflearning).  The protocol was decoded
# from a Homey se.luxorparts-1 driver and verified against real RTL-433
# captures of Telldus Live transmissions.
#
# Physical layer (OOK-PWM — Pulse Width Modulation):
#   - Carrier: 433.92 MHz
#   - Bit encoding (verified by RTL-433 capture of Telldus Live):
#       bit 1: SHORT pulse ≈ 392 µs + LONG gap ≈ 1108 µs  (total ≈ 1500 µs)
#       bit 0: LONG pulse  ≈ 1148 µs + SHORT gap ≈ 352 µs (total ≈ 1500 µs)
#     Constant period (~1500 µs).  Bit value is encoded in PULSE WIDTH.
#   - Inter-packet gap: ≈ 2248 µs (replaces last data gap)
#   - Frame: 25 data bits (25 pulse-gap pairs = 50 bytes)
#   - Repetitions: 10 for normal TX, 48 for learn/pairing
#
# Data format (25 bits, MSB first):
#   Fixed preamble (bits 0–3): always 0101
#   Variable payload (bits 4–23): 20 bits encoding house + unit + command
#   Fixed suffix (bit 24): always 1
#
# Ground-truth codes are stored as 28-bit hex integers.  The real 25-bit
# code occupies the TOP 25 bits; the bottom 3 bits are zero padding.
# The encoder right-shifts by 3 to extract the correct 25 bits.
#
# TellStick firmware pulse byte resolution:
# Each byte value × ~10 µs = real microseconds.
#
# The long pulse width is derived from the constant-period property:
#   pulse_long = pulse_short + gap_long - gap_short
# This ensures pulse_long + gap_short = pulse_short + gap_long = period.
# ---------------------------------------------------------------------------

LX_PULSE_SHORT = 39  # short pulse:  39 × 10 µs = 390 µs  (≈392)
LX_PULSE_LONG = 115  # long pulse:  115 × 10 µs = 1150 µs (≈1148)
LX_GAP_SHORT = 35    # short gap:    35 × 10 µs = 350 µs  (≈352)
LX_GAP_LONG = 111    # long gap:    111 × 10 µs = 1110 µs (≈1108)
LX_GAP_INTER = 225   # inter-packet: 225 × 10 µs = 2250 µs (≈2248)

# Backward compatibility alias
LX_PULSE = LX_PULSE_SHORT

# Firmware pause between R-prefix repeats (in ms, raw byte value).
# 2 ms is close to the natural inter-packet gap (~2.25 ms) and avoids
# null bytes (0x00) which truncate the IPC chain.
# See docs/LUXORPARTS_TIMELINE.md for the full regression history.
LX_PAUSE_MS = 2

# Duo R-prefix path only (not used by Net/ZNet — they use LX_GAP_INTER).
# The firmware P-prefix pause is ADDITIVE to the data-level gap_inter.
# Total inter-packet silence =
#   gap_inter × 10 µs  +  LX_PAUSE_MS × 1000 µs
# To match Telldus Live's 2248 µs:  25 × 10 + 2 × 1000 = 2250 µs.
LX_GAP_INTER_DUO = 25

# ---------------------------------------------------------------------------
# LPD (Luxorparts Device) codes — all known ON/OFF pairs, numbered 1-24.
#
# All pairs are verified via RTL-433 captures of Telldus Live signals.
# Remote-sniffed pairs (from physical remotes) have been removed because
# they do not work reliably with TellStick hardware.
#
# LPD numbers are the ONLY identifier users see.  No house/unit in GUI.
# Internally, lpd_number is stored as the house code (unit=1) so that
# luxorparts_generate_codes(lpd, 1) returns the exact verified codes.
#
# Columns: (lpd_num, on_code, off_code, source_label, original_id)
# ---------------------------------------------------------------------------

LX_LPD_LIST: list[tuple[int, int, int, str, str]] = [
    # --- Telldus Live — Labeled pairs (verified via RTL-433) ---
    (1,  0x5E14538, 0x5A59738, "Live", "H14466/U1"),
    (2,  0x559DBA8, 0x5CCC0A8, "Live", "H14468/U2"),
    (3,  0x5BD4B88, 0x51B1088, "Live", "H14268/U4"),
    (4,  0x340EBF8, 0x39785F8, "Live", "H21900/U1"),
    (5,  0x6BD1C38, 0x6DB7638, "Live", "H166/U3"),
    (6,  0x32128B8, 0x3E2CDB8, "Live", "H2190/U2"),
    (7,  0x2450C38, 0x2633638, "Live", "H16634/U3"),
    (8,  0x3757C38, 0x3B81638, "Live", "H21900/U3"),
    (9,  0x39785D8, 0x340EBD8, "Live", "H21900/U4"),
    (10, 0x3B81618, 0x3757C18, "Live", "H21900/U5"),
    (11, 0x35A0BF8, 0x339A5F8, "Live", "H21901/U1"),
    (12, 0x3034BF8, 0x3C4D5F8, "Live", "H29102/U1"),
    (13, 0x53F5EB8, 0x5C548B8, "Live", "H12639/U5"),
    (14, 0x57231E8, 0x5AC13E8, "Live", "H12639/U6"),
    (15, 0x5E8E608, 0x5BBFF08, "Live", "H12639/U7"),
    (16, 0x51DA248, 0x5467C48, "Live", "H12639/U8"),
    (17, 0x5BBFF28, 0x5E8E628, "Live", "H12639/U9"),
    (18, 0x5C54898, 0x53F5E98, "Live", "H12639/U10"),
    (19, 0x5AC13C8, 0x57231C8, "Live", "H12639/U11"),
    # --- Telldus Live — Unlabeled pairs (verified via RTL-433) ---
    (20, 0x23CEC38, 0x292B638, "Live", "unknown"),
    (21, 0x21A7C38, 0x25F1638, "Live", "unknown"),
    (22, 0x206CC38, 0x289D638, "Live", "unknown"),
    (23, 0x2709C38, 0x224A638, "Live", "unknown"),
    (24, 0x2A86C38, 0x2FE8638, "Live", "maybe H12639/U4"),
]

# Ground-truth ON/OFF codes — keyed by (lpd_number, 1).
# Format: { (house, unit): {"on": hex_code, "off": hex_code} }
# Each hex_code is a 28-bit integer (MSB first).  The actual 25-bit code
# occupies the top 25 bits; the bottom 3 bits are zero padding.
# The encoder right-shifts by 3 to extract the correct 25 bits.
#
# Keyed by (lpd_number, 1) — the LPD number IS the house code.
# Users never see house/unit; they only see "LPD 1", "LPD 2", etc.
# luxorparts_generate_codes(lpd, 1) returns the exact verified codes.
LX_GROUND_TRUTH_CODES: dict[tuple[int, int], dict[str, int]] = {
    (lpd, 1): {"on": on_code, "off": off_code}
    for lpd, on_code, off_code, _, _ in LX_LPD_LIST
}


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Luxorparts encryption — ported from Homey ``se.luxorparts-1`` app
#
# Source: TheHomeyAppBackupRepositories/se.luxorparts-1  lib/PayloadEncryption.js
# License: proprietary Homey app (encryption tables reverse-engineered from
# the published backup).  Tables are mathematical constants (not copyrightable).
#
# ⚠️ IMPORTANT: This algorithm does NOT match Telldus Live's encryption.
# Exhaustive testing against 13 verified RTL-433 pairs (all count values 0–3,
# unit offsets -2 to +2, state swap, address transforms) yielded 0 matches.
# The Homey app uses its OWN proprietary encryption that differs from Telldus
# Live's cipher.  For known (house, unit) pairs, the ground-truth table above
# is used instead.  For unknown pairs, this algorithm generates valid but
# non-Live-compatible codes.  Since receivers learn ANY code during learn mode,
# these codes still work — the receiver just can't distinguish them from codes
# generated by Telldus Live.
#
# Payload structure (plaintext, 3 bytes = 24 bits):
#   byte 0: address >> 8   (high byte of 16-bit address)
#   byte 1: address & 0xFF (low byte of 16-bit address)
#   byte 2: (count << 6) | (state << 5) | (unit & 0x1F)
#     count: 2-bit counter (0–3), typically 1
#     state: 1 = ON, 0 = OFF
#     unit:  5-bit unit number (0–31)
#
# The encrypted 24-bit payload becomes the 25-bit RF code as:
#   [0 (start bit)] [24-bit encrypted payload]
# Which we store as 28-bit hex: encrypted_24 << 3
# ---------------------------------------------------------------------------
_LX_ENC_TABLE = (
    (10, 0, 4, 12, 2, 14, 7, 5, 1, 15, 11, 13, 9, 6, 3, 8),
    (2, 12, 5, 14, 7, 4, 1, 15, 11, 13, 6, 3, 8, 9, 10, 0),
)


def _lx_encrypt_payload(payload: tuple[int, int, int]) -> int:
    """Encrypt a 3-byte Luxorparts plaintext → 24-bit ciphertext integer.

    Implements the nibble substitution + XOR chain cipher from the Homey
    Luxorparts app (``lib/PayloadEncryption.js``).
    """
    table = _LX_ENC_TABLE[(payload[0] >> 5) & 1]
    nibbles = []
    for byte_val in payload:
        nibbles.append((byte_val >> 4) & 0xF)
        nibbles.append(byte_val & 0xF)

    # Encrypt: start from nibble 5 (LSB), chain XOR backwards
    enc = [0] * 6
    enc[0] = table[nibbles[5]]
    xor_count = 0
    for i in range(4, 0, -1):
        enc[4 - i + 1] = table[(nibbles[i] ^ enc[xor_count]) & 0xF]
        xor_count += 1
    enc[5] = nibbles[0] ^ 9
    # Reverse — last added nibble is actually the MSB
    enc.reverse()

    return (enc[0] << 20) | (enc[1] << 16) | (enc[2] << 12) | (enc[3] << 8) | (enc[4] << 4) | enc[5]


def _lx_decrypt_payload(cipher24: int) -> tuple[int, int, int]:
    """Decrypt a 24-bit Luxorparts ciphertext back to its 3-byte plaintext.

    The cipher picks its table from the plaintext's own high byte, so the table
    that round-trips is the plaintext's table; the other candidate is rejected.

    >>> _lx_decrypt_payload(0x48A187)
    (213, 16, 134)
    >>> _lx_decrypt_payload(0x4C66C7)
    (213, 177, 70)
    """
    nib = [(cipher24 >> (4 * i)) & 0xF for i in range(5, -1, -1)]
    for table in _LX_ENC_TABLE:
        inv = [0] * 16
        for index, value in enumerate(table):
            inv[value] = index
        n5 = inv[nib[5]]
        n4 = inv[nib[4]] ^ nib[5]
        n3 = inv[nib[3]] ^ nib[4]
        n2 = inv[nib[2]] ^ nib[3]
        n1 = inv[nib[1]] ^ nib[2]
        first = nib[0] ^ 9
        plain = (
            (first << 4) | n1,
            (n2 << 4) | n3,
            (n4 << 4) | n5,
        )
        if _lx_encrypt_payload(plain) == cipher24:
            return plain
    raise ValueError(f"not a Luxorparts ciphertext: 0x{cipher24:06X}")


# ---------------------------------------------------------------------------
# Generated pairs — every recorded receiver address with another channel field
# ---------------------------------------------------------------------------
# A generated pair is one recorded pair with the payload's low five bits (the
# "channel field", bits 3-7 of the 28-bit code) retuned; both halves move
# together.  Channel bit 2 (field value 0x04) decides which half the receiver
# treats as ON, so when the new channel's bit 2 differs from the recording's
# the two halves swap roles.  See docs/LUXORPARTS_PROTOCOL_ANALYSIS.md §8.
#
# Confirmed on hardware (2026-11-19, 5/5): the five v5 test pairs were built
# with exactly this rule and every one of them worked.
#
# The two device paths split these pairs between them: LX_BETA_PAIRS holds the
# 19 recordings and the 5 confirmed pairs, LX_EXPERIMENTAL_PAIRS the remaining
# 280 generated ones.  The send paths call luxorparts_generate_codes(house,
# unit) for both — only the pair list behind the slider differs.

#: Clears the channel field (bits 3-7) of a stored 28-bit code.
LX_GEN_CHANNEL_MASK = 0x7FFFFF07


def luxorparts_channel_fields(lpd: int) -> tuple[int, ...]:
    """Return a family's 16 channel field values, the recorded one first.

    ``lpd`` is a recorded pair's number (1-24); duplicate recordings resolve
    to their canonical receiver.

    >>> luxorparts_channel_fields(7)[:4]
    (7, 1, 3, 5)
    >>> luxorparts_channel_fields(4)[:4]
    (31, 1, 3, 5)
    >>> len(luxorparts_channel_fields(9))  # alias of LPD 4
    16
    """
    base_lpd = LX_GEN_CANONICAL.get(int(lpd), int(lpd))
    recorded = LX_GROUND_TRUTH_CODES[(base_lpd, 1)]["on"]
    recorded_field = (recorded >> 3) & 0x1F
    return (recorded_field,) + tuple(
        field for field in LX_GEN_FIELDS if field != recorded_field
    )


def luxorparts_channel_codes(lpd: int, channel: int) -> dict[str, int]:
    """Return the ON/OFF pair of one channel of a recorded device family.

    ``channel`` is 1-based: channel 1 is always the pair recorded for that LPD
    (the beta device, unchanged), channels 2-16 are its other 15 field values
    in ascending order.

    >>> c = luxorparts_channel_codes(7, 1)  # LPD 7's own recorded pair
    >>> hex(c['on']), hex(c['off'])
    ('0x2450c38', '0x2633638')
    >>> c = luxorparts_channel_codes(7, 2)  # field 0x01: bit 2 differs -> swap
    >>> hex(c['on']), hex(c['off'])
    ('0x2633608', '0x2450c08')
    >>> c = luxorparts_channel_codes(7, 4)  # field 0x05: bit 2 held, no swap
    >>> hex(c['on']), hex(c['off'])
    ('0x2450c28', '0x2633628')
    >>> c = luxorparts_channel_codes(7, 7)  # v5 B1 — worked on hardware
    >>> hex(c['on']), hex(c['off'])
    ('0x2450c68', '0x2633668')
    >>> c = luxorparts_channel_codes(7, 8)  # v5 B2
    >>> hex(c['on']), hex(c['off'])
    ('0x2450c78', '0x2633678')
    >>> c = luxorparts_channel_codes(5, 4)  # v5 B3
    >>> hex(c['on']), hex(c['off'])
    ('0x6bd1c28', '0x6db7628')
    >>> c = luxorparts_channel_codes(13, 12)  # v5 B4
    >>> hex(c['on']), hex(c['off'])
    ('0x53f5ea8', '0x5c548a8')
    >>> c = luxorparts_channel_codes(6, 16)  # v5 B5
    >>> hex(c['on']), hex(c['off'])
    ('0x32128f8', '0x3e2cdf8')
    >>> len({tuple(codes.values()) for lpd in LX_GEN_FAMILIES
    ...       for codes in (luxorparts_channel_codes(lpd, ch)
    ...                     for ch in range(1, 17))})
    304
    """
    base_lpd = LX_GEN_CANONICAL.get(int(lpd), int(lpd))
    recorded = LX_GROUND_TRUTH_CODES.get((base_lpd, 1))
    if recorded is None:
        raise KeyError(f"no recorded pair for LPD {lpd}")
    fields = luxorparts_channel_fields(base_lpd)
    index = int(channel) - 1
    if not 0 <= index < len(fields):
        raise IndexError(f"channel {channel} out of range 1-{len(fields)}")
    field = fields[index]
    on_code = (recorded["on"] & LX_GEN_CHANNEL_MASK) | (field << 3)
    off_code = (recorded["off"] & LX_GEN_CHANNEL_MASK) | (field << 3)
    if (field ^ fields[0]) & 0x04:
        on_code, off_code = off_code, on_code
    return {"on": on_code, "off": off_code}


def luxorparts_generate_codes(house: int, unit: int) -> dict[str, int]:
    """Generate ON/OFF codes for a Luxorparts (house, unit) pair.

    Uses the Luxorparts nibble-substitution cipher (ported from the Homey
    ``se.luxorparts-1`` app).  The receiver firmware contains the matching
    decryption tables, so it can extract the state bit and distinguish
    ON from OFF.

    The ``house`` value (1–65535) is used directly as the 16-bit address.
    The ``unit`` value (1–8 in the UI) is mapped to 0–7 internally.
    The ``count`` field is set to 1 (matches Telldus Live captures).

    If the (house, unit) pair exists in ``LX_GROUND_TRUTH_CODES`` (captured
    from Telldus Live via RTL-433), those verified codes are returned instead.
    A recorded LPD house with ``unit`` 1-16 is a channel of that receiver's
    family — see ``luxorparts_channel_codes()``.

    Returns 28-bit hex integers (24-bit cipher << 3 with start bit 0).

    >>> codes = luxorparts_generate_codes(100, 1)
    >>> codes['on'] != codes['off']
    True
    >>> luxorparts_generate_codes(7, 4) == luxorparts_channel_codes(7, 4)
    True
    """
    # Return ground-truth codes when available (verified on hardware)
    gt = LX_GROUND_TRUTH_CODES.get((house, unit))
    if gt is not None:
        return dict(gt)

    # A recorded receiver: unit selects one of its 16 channels.
    if 1 <= unit <= len(LX_GEN_FIELDS) and (house, 1) in LX_GROUND_TRUTH_CODES:
        return luxorparts_channel_codes(house, unit)

    # Map UI unit (1-based) to protocol unit (0-based, 5-bit, 0–31)
    proto_unit = max(0, unit - 1) & 0x1F
    address = house & 0xFFFF
    count = 1  # matches typical Telldus Live captures

    on_plain = (address >> 8, address & 0xFF, (count << 6) | (1 << 5) | proto_unit)
    off_plain = (address >> 8, address & 0xFF, (count << 6) | (0 << 5) | proto_unit)

    on_cipher = _lx_encrypt_payload(on_plain)
    off_cipher = _lx_encrypt_payload(off_plain)

    # 28-bit format: cipher_24 << 3  (start bit 0 is implicit — top bit is 0)
    return {"on": on_cipher << 3, "off": off_cipher << 3}


def luxorparts_bits_to_pulse_bytes(
    code: int,
    *,
    n_bits: int = 25,
    t_pulse: int = LX_PULSE_SHORT,
    t_gap_short: int = LX_GAP_SHORT,
    t_gap_long: int = LX_GAP_LONG,
    gap_inter: int = LX_GAP_INTER,
) -> bytes:
    """Convert a Luxorparts code integer to raw pulse-train bytes.

    OOK-PWM encoding (Pulse Width Modulation, constant period):
      bit 1 → [t_pulse, t_gap_long]        (short pulse, long gap)
      bit 0 → [t_pulse_long, t_gap_short]  (long pulse, short gap)

    ``t_pulse_long`` is derived from the constant-period property:
      t_pulse_long = t_pulse + t_gap_long - t_gap_short

    The inter-packet gap replaces the last data gap (no trailing pulse).
    Result: 25 pulse-gap pairs = 50 bytes per packet.

    Ground-truth codes are stored as 28-bit hex integers.  The real 25-bit
    code occupies the top 25 bits; the bottom 3 bits are zero padding.
    This function right-shifts by 3 to extract the correct 25 bits.

    >>> len(luxorparts_bits_to_pulse_bytes(0x5e14538))
    50
    >>> luxorparts_bits_to_pulse_bytes(0x5e14538)[0]  # bit24=0 → long pulse
    115
    """
    # Right-shift to extract top 25 bits from 28-bit padded hex codes
    code = code >> 3
    # Derive long pulse from constant-period property
    t_pulse_long = t_pulse + t_gap_long - t_gap_short
    out = bytearray()
    for i in range(n_bits - 1, -1, -1):
        bit = (code >> i) & 1
        if bit:
            out.append(t_pulse)        # bit 1: short pulse
            out.append(t_gap_long)     # bit 1: long gap
        else:
            out.append(t_pulse_long)   # bit 0: long pulse
            out.append(t_gap_short)    # bit 0: short gap
    # Replace the last data gap with inter-packet gap
    out[-1] = gap_inter
    return bytes(out)


def luxorparts_build_packet(
    code: int,
    *,
    repeats: int = 10,
    t_pulse: int = LX_PULSE_SHORT,
    t_gap_short: int = LX_GAP_SHORT,
    t_gap_long: int = LX_GAP_LONG,
    gap_inter: int = LX_GAP_INTER,
) -> bytes:
    """Build a complete multi-repeat Luxorparts raw S packet.

    Returns concatenated pulse bytes for *repeats* copies of the code.

    >>> len(luxorparts_build_packet(0x5e14538, repeats=1))
    50
    >>> len(luxorparts_build_packet(0x5e14538, repeats=10))
    500
    """
    single = luxorparts_bits_to_pulse_bytes(
        code, t_pulse=t_pulse, t_gap_short=t_gap_short,
        t_gap_long=t_gap_long, gap_inter=gap_inter,
    )
    return single * repeats


# Variant → (repeats, t_pulse, t_gap_short, t_gap_long, gap_inter) mapping.
# Used by both Duo (switch.py) and Net (net_client.py) paths.
# The encoder derives t_pulse_long from: t_pulse + t_gap_long - t_gap_short
# (constant-period property).
_LX_VARIANT_PARAMS: dict[str, tuple[int, int, int, int, int]] = {
    # Live reference: exact Telldus Live timing (verified by RTL-433).
    # gap_inter=LX_GAP_INTER for Net path; Duo path overrides with
    # LX_GAP_INTER_DUO to compensate for additive P-prefix pause.
    "lx_live": (10, LX_PULSE_SHORT, LX_GAP_SHORT, LX_GAP_LONG, LX_GAP_INTER),
    # Experimental pairs use the same timing as the recordings — only the pair
    # list differs.  Separate name so a log line names the path it came from.
    "lx_exp": (10, LX_PULSE_SHORT, LX_GAP_SHORT, LX_GAP_LONG, LX_GAP_INTER),
}

# Default parameters when variant is not found
_LX_DEFAULT_PARAMS = (10, LX_PULSE, LX_GAP_SHORT, LX_GAP_LONG, LX_GAP_INTER)


def luxorparts_variant_params(
    variant: str,
) -> tuple[int, int, int, int, int]:
    """Return (repeats, t_pulse, t_gap_short, t_gap_long, gap_inter) for a variant."""
    return _LX_VARIANT_PARAMS.get(variant, _LX_DEFAULT_PARAMS)


def luxorparts_build_raw_command(
    code: int,
    variant: str = "",
) -> bytes:
    """Build a complete TellStick raw command for a Luxorparts code.

    Uses **R-prefix** with **P-prefix** (2 ms pause, no null bytes):
      ``P\\x02 R<n> S<single_packet> +``

    The R-prefix is the ONLY command format confirmed to make the TellStick
    Duo flash and transmit (versions 3.1.8.4 and 3.1.8.8).  Inline S repeats
    have never worked.  ``P\\x00`` (null byte) also broke transmission.
    ``P\\x02`` (2 ms) avoids null bytes and is close to the natural
    inter-packet gap (~2.25 ms from Telldus Live captures).

    OOK-PWM encoding: 25 bits × 2 bytes = 50 bytes per packet.
    Total command: ``P`` + 1 + ``R`` + 1 + ``S`` + 50 + ``+`` = 56 bytes.
    Well within the firmware's 512-byte USART receive buffer.

    See ``docs/LUXORPARTS_TIMELINE.md`` for the full regression history.

    Returns bytes ready for ``TellStickController.send_raw_command()``.
    """
    repeats, t_p, t_gs, t_gl, _gap_i = luxorparts_variant_params(variant)
    # Duo path: compensate for additive P-prefix pause.
    # Total inter-packet = LX_GAP_INTER_DUO*10µs + LX_PAUSE_MS*1000µs ≈ 2250µs
    single = luxorparts_bits_to_pulse_bytes(
        code,
        t_pulse=t_p, t_gap_short=t_gs, t_gap_long=t_gl, gap_inter=LX_GAP_INTER_DUO,
    )
    # P\x02 = 2 ms pause between repeats (no null bytes!)
    # R<n>  = firmware repeat count (raw byte value)
    # S<data>+ = single packet pulse data
    return bytes([ord("P"), LX_PAUSE_MS, ord("R"), repeats]) + b"S" + single + b"+"


def luxorparts_learn_commands(
    code: int,
    total_repeats: int = 48,
    variant: str = "",
) -> list[bytes]:
    """Build a list of raw commands for Luxorparts learn/pairing.

    Learn requires many repeats (typically 48).  With R-prefix the entire
    burst fits in a single 56-byte command (well under 512-byte buffer).

    The firmware repeat count byte supports values 1–255 (0 = no repeats).
    For ``total_repeats`` ≤ 255, returns a single command.
    For higher counts (unlikely), splits into multiple commands.

    Returns a list of bytes, each ready for ``send_raw_command()``.
    """
    _, t_p, t_gs, t_gl, _gap_i = luxorparts_variant_params(variant)
    # Duo path: compensate for additive P-prefix pause.
    single = luxorparts_bits_to_pulse_bytes(
        code, t_pulse=t_p, t_gap_short=t_gs, t_gap_long=t_gl, gap_inter=LX_GAP_INTER_DUO,
    )
    commands: list[bytes] = []
    remaining = total_repeats
    while remaining > 0:
        burst = min(remaining, 255)  # firmware byte: max 255
        cmd = bytes([ord("P"), LX_PAUSE_MS, ord("R"), burst]) + b"S" + single + b"+"
        commands.append(cmd)
        remaining -= burst
    return commands


# ---------------------------------------------------------------------------
# Luxorparts LPD test device — one entity per LPD code
#
# Each LPD pair gets its own test entity.  The LPD number is stored as
# the house code internally; users never see it — only "LPD 1", "LPD 2",
# etc. in the entity name.  All entities use lx_live timing parameters.
# ---------------------------------------------------------------------------

PROTOCOL_NATIVE_CATALOG: list[tuple[str, str, str, int]] = list(
    PROTOCOL_MODEL_CATALOG
)

PROTOCOL_RAW_MAP: dict[str, tuple[str, str, int]] = {
    label: (proto, model, widget)
    for label, proto, model, widget in PROTOCOL_RAW_CATALOG
}
PROTOCOL_RAW_LABELS: list[str] = [label for label, _, _, _ in PROTOCOL_RAW_CATALOG]

PROTOCOL_NATIVE_MAP: dict[str, tuple[str, str, int]] = {
    label: (proto, model, widget)
    for label, proto, model, widget in PROTOCOL_NATIVE_CATALOG
}
PROTOCOL_NATIVE_LABELS: list[str] = [label for label, _, _, _ in PROTOCOL_NATIVE_CATALOG]

# Model normalization: arctech selflearning devices always report "selflearning" in
# raw RF events regardless of whether they were configured as -switch or -dimmer.
# Stored UIDs must use this normalized form so they match auto-discovered event UIDs.
_UID_MODEL_NORMALIZE: dict[str, str] = {
    "selflearning-switch": "selflearning",
    "selflearning-dimmer": "selflearning",
}


def build_device_uid(protocol: str, model: str, house: str, unit: str) -> str:
    """Build a stable device UID normalized to match raw RF event model strings.

    The model field from the device catalog may include a vendor suffix after ":"
    (e.g. ``selflearning-switch:nexa``).  Raw RF events report only the base model
    (e.g. ``selflearning``), so we:
    1. Strip the vendor suffix: ``selflearning-switch:nexa`` → ``selflearning-switch``
    2. Normalize: ``selflearning-switch`` → ``selflearning`` (to match RF events)
    """
    # Strip vendor suffix (e.g. "selflearning-switch:nexa" → "selflearning-switch")
    base_model = normalize_rf_model(model)
    return "_".join(filter(None, [protocol, base_model, house, unit]))


def normalize_rf_model(model: str) -> str:
    """Normalize a catalog model name to match what telldusd RF events report.

    Strips vendor suffix (``selflearning-switch:luxorparts`` →
    ``selflearning-switch``) then normalizes (``selflearning-switch`` →
    ``selflearning``) so UIDs match raw RF events.
    """
    base = model.split(":")[0] if ":" in model else model
    return _UID_MODEL_NORMALIZE.get(base, base)


# ---------------------------------------------------------------------------
# Generic RF record & replay — timing helpers
# ---------------------------------------------------------------------------

def timings_to_tellstick_bytes(timings: list[int]) -> bytes:
    """Convert alternating µs pulse/space timings to TellStick firmware tick bytes.

    The TellStick firmware uses ~10 µs per tick.  Each timing value is converted:
      tick = min(255, max(1, round(abs(µs) / 10)))

    The sign (positive=pulse, negative=space) is discarded because the
    firmware infers polarity from the byte position within the S command
    (alternating high/low starting with high=pulse).

    Args:
        timings: List of alternating µs values; positive=pulse, negative=space.

    Returns:
        bytes of firmware tick values, one byte per timing element.
    """
    out = bytearray()
    for us in timings:
        tick = min(255, max(1, round(abs(us) / 10)))
        out.append(tick)
    return bytes(out)


# TellStick timing bytes are in 10 µs ticks and saturate at 255 (2550 µs).
_RF_TICK_US = 10
_RF_MAX_TICK = 255


def _timing_ticks(us: int) -> list[int]:
    """Convert one µs duration to tick bytes, splitting anything too long.

    A single timing byte cannot exceed 255 ticks (2550 µs), so a longer pulse
    or gap is emitted as several chunks separated by a one-tick seam.  This is
    the same construct already used for the ~4.9 ms start mark of a replayed
    blind remote (``2550 + 10 + 2340``); the 10 µs seam is far below the
    slicer resolution of a 433 MHz OOK receiver.

    Polarity is inferred from the byte position (alternating high/low starting
    with a pulse), so splitting keeps the alternation intact without needing
    the sign.  That is why the sign is discarded here, exactly as in
    :func:`timings_to_tellstick_bytes`.
    """
    ticks = max(1, round(abs(us) / _RF_TICK_US))
    if ticks <= _RF_MAX_TICK:
        return [ticks]
    chunks: list[int] = []
    remaining = ticks
    while remaining > _RF_MAX_TICK:
        chunks.extend((_RF_MAX_TICK, 1))
        remaining -= _RF_MAX_TICK
    chunks.append(max(1, remaining))
    return chunks


def timings_to_raw_frame(
    timings: list[int],
    repeat_count: int = 1,
    *,
    pause_ms: int = 2,
    max_pulses: int | None = None,
) -> bytes:
    """Build a ``P<pause> R<repeats> S<pulses>+`` frame from µs timings.

    Unlike :func:`timings_to_tellstick_bytes` this is for *foreign* commands
    (a ``radio_frequency`` consumer asking us to transmit), so durations that
    do not fit one firmware timing byte are split instead of clamped.

    Args:
        timings: Signed alternating µs values (positive = pulse/mark).  The
            list must alternate, which every ``rf_protocols`` command does.
        repeat_count: Firmware repeats (1-255).
        pause_ms: Pause between repeats in ms (1-255).
                    max_pulses: Optional payload limit (TellStick Net v1 = 199).  The
            frame carries one packet and a repeat *byte*, so repeats cost no
            payload; only a packet that does not fit raises ``ValueError``.

    Raises:
        ValueError: no timings, or the frame cannot fit ``max_pulses``.
    """
    if not timings:
        raise ValueError("no timings")

    data = bytearray()
    for us in timings:
        data.extend(_timing_ticks(us))

    repeat = min(255, max(1, int(repeat_count or 1)))
    if max_pulses is not None:
        if len(data) > max_pulses:
            raise ValueError(
                f"frame of {len(data)} pulses exceeds the {max_pulses} allowed"
            )
        # Repeats are a firmware byte, not payload, so they are never trimmed.

    # 0 would truncate the IPC chain, so the pause floor is 1 ms.
    pause = min(255, max(1, int(pause_ms)))
    return bytes([ord("P"), pause, ord("R"), repeat]) + b"S" + bytes(data) + b"+"


def total_frames_to_additional_repeats(repeats: int) -> int:
    """Convert a total frame count to ``rf-protocols`` additional repeats.

    ``rf-protocols`` means *additional* sends: ``repeat_count=0`` transmits the
    frame once, and every provider adds one (ESPHome does
    ``repeat_count + 1``, Broadlink ``frames=repeat_count + 1``).  This project
    counts total frames everywhere (the firmware ``R`` byte, the user-facing
    repeat count, ``get_raw_timings``), so the conversion is one less.
    """
    return max(0, min(254, int(repeats or 1) - 1))


def generic_rf_build_raw_command(
    timings: list[int], repeat_count: int = 10, pause_ms: int = 2
) -> bytes:
    """Build a complete TellStick raw command from OOK pulse timings.

    Uses the same ``P\\x02 R<n> S<data>+`` format as Luxorparts:
      - ``P\\x02``: 2 ms pause between firmware repeats (avoids null bytes)
      - ``R<n>``: firmware repeat count byte (1–255)
      - ``S<tick_bytes>+``: pulse/space timing data

    Args:
        timings: Alternating µs pulse/space values (positive=pulse, negative=space)
        repeat_count: Number of times the firmware transmits the signal (1–255)
        pause_ms: Millisecond pause between those repeats (1–255).  The default
            of 2 ms suits dense packets; a sparse press (e.g. five frames of a
            curtain remote ~17 ms apart) needs a larger value.

    Returns:
        bytes ready for ``TellStickController.send_raw_command()``.
    """
    tick_bytes = timings_to_tellstick_bytes(timings)
    repeat = min(255, max(1, repeat_count))
    # 0 would truncate the IPC chain, so the pause floor is 1 ms.
    pause = min(255, max(1, int(pause_ms)))
    return bytes([ord("P"), pause, ord("R"), repeat]) + b"S" + tick_bytes + b"+"


def parse_rtl433_pulse_analysis(log_text: str) -> list[int] | None:
    """Parse RTL-433 verbose pulse and gap analysis from log output.

    Extracts pulse/gap values from TWO SEPARATE sections in rtl_433 output.
    Actual rtl_433 verbose output format (analyze_pulses=true, verbose=2):
        [rtl_433] Pulse width distribution:
        [rtl_433]  [ 0] count:  140,  width:  392 us [384;412]   (  98 S)
        [rtl_433]  [ 1] count:  110,  width: 1148 us [1144;1156] ( 287 S)
        [rtl_433] Gap width distribution:
        [rtl_433]  [ 0] count:   10,  width: 2244 us [2240;2252] ( 561 S)
        [rtl_433]  [ 1] count:  129,  width: 1108 us [1104;1124] ( 277 S)

    Note: Sections are separate - pulses first, then gaps. We combine them alternating.

    Args:
        log_text: Raw log text from RTL-433 verbose output (analyze_pulses true, verbose 2).

    Returns:
        List of alternating µs pulse/gap values (positive=pulse, negative=gap),
        or None if no valid pulse data found.
    """
    pulses = []
    gaps = []
    
    # Find both "Pulse width distribution:" and "Gap width distribution:" sections
    lines = log_text.split('\n')
    section = None
    
    for line in lines:
        # Check section headers
        if 'Pulse width distribution:' in line:
            section = 'pulses'
            continue
        elif 'Gap width distribution:' in line:
            section = 'gaps'
            continue
        
        # Exit section when we hit a new section or non-rtl_433 line
        if section:
            # Stop at next major section or when line doesn't match expected format
            if line.strip() and not line.strip().startswith('[rtl_433]'):
                # Only break if it's not just whitespace and not an rtl_433 line
                if 'distribution:' not in line and 'Level estimates' not in line:
                    section = None
                continue
            if 'Level estimates' in line or 'RSSI:' in line:
                section = None
                continue
                
            # Parse width lines: [ N] count: X, width: YYY us [range] (samples)
            # Pattern: [ 0] count:  140,  width:  392 us [384;412]   (  98 S)
            match = re.search(r'\[\s*\d+\]\s+count:\s+\d+,\s+width:\s+(\d+)\s+us', line)
            if match:
                width = int(match.group(1))
                if section == 'pulses':
                    pulses.append(width)
                elif section == 'gaps':
                    gaps.append(width)
    
    # Must have at least one pulse and one gap
    if not pulses or not gaps:
        return None
    
    # Combine pulses and gaps alternating: pulse, gap, pulse, gap, ...
    # Use the most common gap (first in distribution = highest count)
    timings = []
    common_gap = gaps[0]  # Most common gap is listed first
    
    for pulse in pulses:
        timings.append(pulse)  # Pulse (positive)
        timings.append(-common_gap)  # Gap (negative)
    
    return timings if timings else None


def convert_flex_decoder_params(decoder_params: str) -> list[int] | None:
    """Convert RTL-433 flex decoder parameters to pulse/space timings.

    Converts parameters like 's=376,l=776,r=1520,y=1472' into the alternating
    pulse/space format expected by generic_rf_build_raw_command().

    Flex decoder parameters (OOK_PWM encoding):
        s = short pulse width (µs)
        l = long pulse width (µs)
        r = reset/sync pulse width (µs)
        g = gap width (µs) - defaults to long gap if not specified
        y = sync/preamble pulse width (µs)
        t = tolerance (not used for timing generation)

    Args:
        decoder_params: Flex decoder parameter string (e.g., 
                       's=376,l=776,r=1520,g=0,t=0,y=1472' or
                       'n=name,m=OOK_PWM,s=376,l=776,r=1520,y=1472')

    Returns:
        List of alternating µs pulse/space values representing a typical signal
        pattern (preamble + data bits), or None if required parameters missing.
    """
    params = {}
    for param in decoder_params.split(','):
        if '=' in param:
            key, val = param.split('=', 1)
            params[key.strip()] = val.strip()
    
    # Extract timing parameters
    try:
        s = int(params.get('s', 0))  # short pulse
        l = int(params.get('l', 0))  # long pulse
        r = int(params.get('r', 0))  # reset/sync
        # Gap: default to long if not specified OR if specified as 0
        # rtl_433 uses g=0 to mean "auto-detect gap", which we treat as "use long pulse"
        g_raw = params.get('g', None)
        if g_raw is None or g_raw == '0':
            g = l
        else:
            g = int(g_raw)
        y = int(params.get('y', 0))  # preamble/sync pulse
    except (ValueError, TypeError):
        return None
    
    # Need at least short and long pulse widths
    if not s or not l:
        return None
    
    timings = []
    
    # Add preamble/sync if present
    if y > 0:
        timings.extend([y, -g])  # preamble pulse + gap
    
    # Add reset/sync pulse if present
    if r > 0:
        timings.extend([r, -g])  # reset pulse + gap
    
    # Generate a typical data pattern (alternating short/long for demonstration)
    # In OOK_PWM: bit 0 = short pulse + long gap, bit 1 = long pulse + short gap
    # Generate an 8-bit pattern: 10101010
    for i in range(8):
        if i % 2 == 0:  # bit 1
            timings.extend([l, -s])  # long pulse, short gap
        else:  # bit 0
            timings.extend([s, -l])  # short pulse, long gap
    
    # Add final reset if present
    if r > 0:
        timings.append(r)
    
    return timings if timings else None


def decode_triq_url(url: str) -> list[int] | None:
    """Decode triq.org pulse data viewer URL to extract pulse timings.

    Parses URLs in the format:
        https://triq.org/pdv/#<base64-encoded-pulse-data>
        https://triq.org/pdv/?pulses=<base64-encoded-pulse-data>

    The base64-encoded data decodes to comma-separated integers representing
    alternating pulse/space values in microseconds.

    Args:
        url: triq.org pulse data viewer URL.

    Returns:
        List of alternating µs pulse/space values (positive=pulse, negative=space),
        or None if URL cannot be parsed or decoded.
    """
    try:
        # Extract the base64 part from URL
        base64_data = None
        
        # Try fragment format: https://triq.org/pdv/#<base64>
        if '#' in url:
            base64_data = url.split('#', 1)[1]
        # Try query parameter format: https://triq.org/pdv/?pulses=<base64>
        elif '?pulses=' in url:
            parsed = urllib.parse.urlparse(url)
            params = urllib.parse.parse_qs(parsed.query)
            if 'pulses' in params:
                base64_data = params['pulses'][0]
        
        if not base64_data:
            return None
        
        # Decode base64
        decoded = base64.b64decode(base64_data).decode('utf-8')
        
        # Parse comma-separated integers
        values = [int(v.strip()) for v in decoded.split(',') if v.strip()]
        
        if not values:
            return None
        
        # Convert to alternating positive (pulse) / negative (space) format
        timings = []
        for i, val in enumerate(values):
            if i % 2 == 0:  # even index = pulse (positive)
                timings.append(abs(val))
            else:  # odd index = space (negative)
                timings.append(-abs(val))
        
        return timings
        
    except (ValueError, TypeError, base64.binascii.Error):
        return None



# ---------------------------------------------------------------------------
# Luxorparts codes learned from a remote
# ---------------------------------------------------------------------------
#: Codes captured by pressing a physical Luxorparts remote.  Stored per entry
#: because a remote only exists in the home that pressed it.  Shape:
#: ``{uid: {"name": str, "on": int | None, "off": int | None, "added": str}}``
#: with the codes as the 28-bit values the send paths already speak
#: (``25-bit frame << 3``).
# Shown as a device type inside "Add by brand" and "Add by protocol": a
# Luxorparts device has no house/unit to type in, it is learned from its own
# remote, so it belongs in those lists rather than in a menu of its own.
LX_LEARN_LABEL = "Luxorparts / Cleverio — learn from a remote"

# A learned Luxorparts device gains its second button after its switch entity
# already exists.  Reloading the entry for that marks the new entities
# "disabled by integration" on HA 2026.3+, so the code pair is handed to the
# entity over the dispatcher instead.
SIGNAL_LX_CODES_UPDATED = f"{DOMAIN}_luxorparts_codes_updated"

CONF_LX_LEARNED = "luxorparts_learned"

#: Model of a device created from a learned Luxorparts code.
LX_LEARNED_MODEL = "selflearning-switch:learned"


def luxorparts_learned_uid(codes: dict[str, Any]) -> str:
    """Return the stable UID of a learned Luxorparts code pair.

    The code itself is the identity: two presses of the same remote button
    always land on the same device, and a pair that only has one button so far
    keeps the UID when the other button is learned later via the ON code.

    >>> luxorparts_learned_uid({"on": 0x5e14538})
    'luxorparts_learned_5e14538'
    >>> luxorparts_learned_uid({"off": 0x5e14538}) == luxorparts_learned_uid({"on": 0x5e14538})
    True
    """
    seed = codes.get("on")
    if seed is None:
        seed = codes.get("off")
    return f"luxorparts_learned_{int(seed or 0):x}"
