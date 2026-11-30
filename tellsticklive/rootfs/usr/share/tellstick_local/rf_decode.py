"""Turn received OOK timings back into telldus-style events.

A ``radio_frequency`` receiver hands us signed microsecond timings.  Our
devices, event pipeline and automations speak the decoded telldus form
(``protocol``/``model``/``house``/``unit``/``method``), so this module turns
timings into that form.

Two strategies, in the order the caller uses them:

``match_devices``
    The store already says which protocol, model, house and unit each device
    uses, and the encoders know exactly what that code looks like on air.  So a
    received train is compared against the train we would *send* for every
    command of every configured device.  That works for every protocol with an
    encoder (not just arctech), and it can never disagree with the transmit
    path, because both use the same encoder.

``decode_candidates``
    A train that matches nothing we know is parsed structurally, so a remote
    that was never added still gets a name.  arctech self-learning and code
    switch are decoded inline below; every other protocol this project can
    encode has its own pulse-level decoder in :mod:`rf_protocols`.  The result
    feeds device discovery; a receiver hears plenty this project cannot name
    (other manufacturers' remotes), which simply returns an empty list.

``decode_sensors``
    Sensor protocols have no house/unit and are not controllable at all, so a
    reading becomes the sensor event a TellStick's own radio would produce.
    Today that is fineoffset (the Telldus/Nexa temperature-humidity sensor).

No Home Assistant imports live in this module on purpose: it must be importable
(and testable) with plain Python.
"""
from __future__ import annotations

from typing import Any

try:  # package import (Home Assistant)
    from .const import luxorparts_generate_codes
    from .protocol_encoders import encode_command
    from .protocol_encoders import raw_frame_to_timings
    from .rf_protocols import decode_frames as decode_pulse_frames
    from .rf_protocols import decode_luxorparts as decode_luxorparts_frame
    from .rf_protocols import decode_sensor_frames
except ImportError:  # pragma: no cover - plain-Python test context
    from const import luxorparts_generate_codes  # type: ignore
    from protocol_encoders import encode_command  # type: ignore
    from protocol_encoders import raw_frame_to_timings  # type: ignore
    from rf_protocols import decode_frames as decode_pulse_frames  # type: ignore
    from rf_protocols import decode_luxorparts as decode_luxorparts_frame  # type: ignore
    from rf_protocols import decode_sensor_frames  # type: ignore

TICK_US = 10

# Absolute tolerance in ticks (100 us).  Wide enough for a receiver's
# quantisation and a remote's component spread, far below the gap between the
# short (240 us) and long (1270 us) symbols.
TOLERANCE = 10

# arctech self-learning preamble: one short mark, then the long sync gap.
_PREAMBLE = (24, 255)

# arctech self-learning symbol blocks (mark, space, mark, space).
_ONE = (24, 127, 24, 24)
_ZERO = (24, 24, 24, 127)
# A dim frame replaces the on/off block with four short marks.
_DIM = (24, 24, 24, 24)

# Methods worth trying when matching a received train against stored devices.
_CANDIDATE_METHODS = ("turnon", "turnoff", "bell", "up", "down", "stop")

# Devices whose model says dimmer also match any of the 16 dim levels.
_DIM_STEP = 16


def timings_to_ticks(timings: list[int]) -> list[int]:
    """Convert signed microsecond timings to a tick train.

    A receiver may start with a space (a capture that began mid-frame); that
    leading space is dropped, because every train this module matches starts
    with a mark.  Zero-length entries are clamped to one tick so the train stays
    alternating.
    """
    out: list[int] = []
    for index, value in enumerate(timings or []):
        if index == 0 and value < 0:
            continue
        ticks = int(round(abs(value) / TICK_US))
        out.append(max(1, min(255, ticks)))
    return out


def _close(received: int, expected: int) -> bool:
    """Return True when two tick values are close enough to be the same symbol."""
    return abs(received - expected) <= max(TOLERANCE, expected // 4)


def _matches(ticks: list[int], start: int, pattern: tuple[int, ...]) -> bool:
    """Return True when *pattern* matches *ticks* at *start*."""
    if start < 0 or start + len(pattern) > len(ticks):
        return False
    return all(_close(ticks[start + i], value) for i, value in enumerate(pattern))


def _window(ticks: list[int], pattern: tuple[int, ...]) -> bool:
    """Return True when *pattern* occurs anywhere in *ticks*."""
    if not pattern or len(pattern) > len(ticks):
        return False
    return any(
        _matches(ticks, start, pattern)
        for start in range(len(ticks) - len(pattern) + 1)
    )


def _read_bit(ticks: list[int], start: int) -> int | None:
    """Decode one four-tick arctech block: long second tick means 1."""
    if start + 4 > len(ticks):
        return None
    block = ticks[start : start + 4]
    if not (_close(block[0], 24) and _close(block[2], 24)):
        return None
    if _close(block[1], 24) and _close(block[3], 127):
        return 0
    if _close(block[1], 127) and _close(block[3], 24):
        return 1
    return None


def _bits_to_int(bits: list[int]) -> int:
    """Return the integer value of a most-significant-bit-first bit list."""
    value = 0
    for bit in bits:
        value = (value << 1) | bit
    return value


def _read_bits(ticks: list[int], position: int, count: int) -> tuple[list[int], int] | None:
    """Read *count* arctech bits starting at *position*."""
    bits: list[int] = []
    for _ in range(count):
        bit = _read_bit(ticks, position)
        if bit is None:
            return None
        bits.append(bit)
        position += 4
    return bits, position


def _decode_selflearning_at(
    ticks: list[int], start: int
) -> dict[str, Any] | None:
    """Decode one arctech self-learning frame that starts at *start*."""
    position = start + 2
    house_result = _read_bits(ticks, position, 26)
    if house_result is None:
        return None
    house_bits, position = house_result
    if _read_bit(ticks, position) != 0:  # group bit must be 0 for a direct code
        return None
    position += 4

    level = 0
    if _matches(ticks, position, _DIM):
        method = "dim"
        position += 4
        unit_result = _read_bits(ticks, position, 4)
        if unit_result is None:
            return None
        unit_bits, position = unit_result
        level_result = _read_bits(ticks, position, 4)
        if level_result is None:
            return None
        level_bits, position = level_result
        level = _bits_to_int(level_bits) * _DIM_STEP
        model = "selflearning-dimmer"
    else:
        bit = _read_bit(ticks, position)
        if bit is None:
            return None
        method = "turnon" if bit else "turnoff"
        model = "selflearning-switch"
        position += 4
        unit_result = _read_bits(ticks, position, 4)
        if unit_result is None:
            return None
        unit_bits, position = unit_result

    # Terminator: one short mark.
    if position >= len(ticks) or not _close(ticks[position], 24):
        return None

    return {
        "protocol": "arctech",
        "model": model,
        "house": str(_bits_to_int(house_bits)),
        "unit": str(_bits_to_int(unit_bits) + 1),
        "method": method,
        "level": level,
    }


def decode_arctech_selflearning(ticks: list[int]) -> dict[str, Any] | None:
    """Decode an arctech self-learning train, or return None.

    The scan tries every preamble position, so a capture that starts mid-frame
    or contains several repeats still decodes.
    """
    for start in range(len(ticks) - 2):
        if not _matches(ticks, start, _PREAMBLE):
            continue
        decoded = _decode_selflearning_at(ticks, start)
        if decoded is not None:
            return decoded
    return None


def decode_candidates(timings: list[int]) -> list[dict[str, Any]]:
    """Decode received timings structurally, best guess first.

    Returns an empty list when the train is too short or uses a protocol this
    project cannot describe without knowing the device.
    """
    ticks = timings_to_ticks(timings)
    if len(ticks) < 8:
        return []
    decoded = decode_arctech_selflearning(ticks)
    if decoded is not None:
        candidates = [decoded]
        # comen sends the same frame with its house shifted and the low two
        # bits set to 2, so one received frame is legitimately both codes.
        house = int(decoded["house"])
        if house >= 2 and house & 3 == 2:
            candidates.append(
                {
                    **decoded,
                    "protocol": "comen",
                    "model": "selflearning",
                    "house": str(house >> 2),
                }
            )
        return candidates
    # Every other protocol this project can encode, code switch and doorbell
    # included.  Ordered best first: a frame that two protocols describe
    # identically (arctech code switch and waveman send the same ON code)
    # keeps the first name.
    return decode_pulse_frames(timings)


def decode_sensors(timings: list[int]) -> list[dict[str, Any]]:
    """Decode sensor readings from a received train.

    Each result is ``{"protocol", "model", "sensor_id", "readings"}`` where
    ``readings`` is a list of ``(data_type, value)`` pairs in the shape the
    sensor platform consumes (1 = temperature, 2 = humidity, ...).
    """
    return decode_sensor_frames(timings)


def _pattern_for(command: tuple[str, str, str, str, str, Any]) -> tuple[int, ...]:
    """Return the tick pattern we would transmit for one command."""
    protocol, model, house, unit, method, level = command
    encoded = encode_command(protocol, model, house, unit, method, level)
    if not encoded:
        return ()
    frame = encoded.get("S")
    if not frame:
        return ()
    return tuple(timings_to_ticks(raw_frame_to_timings(frame)))


_pattern_cache: dict[tuple[str, str, str, str, str, Any], tuple[int, ...]] = {}


def _cached_pattern(
    protocol: str, model: str, house: str, unit: str, method: str, level: Any
) -> tuple[int, ...]:
    """Return a cached tick pattern for one command."""
    key = (protocol, model, house, unit, method, level)
    if key not in _pattern_cache:
        if len(_pattern_cache) > 20000:
            _pattern_cache.clear()
        _pattern_cache[key] = _pattern_for(key)
    return _pattern_cache[key]


def _is_dimmer(model: str, protocol: str) -> bool:
    """Return True when a device is expected to answer dim commands."""
    return "dimmer" in (model or "").lower() or "dimmer" in (protocol or "").lower()


def match_devices(
    timings: list[int], devices: dict[str, Any]
) -> list[tuple[str, str, int]]:
    """Match received timings against every stored device.

    Returns ``(device_uid, method, level)`` for each device whose transmitted
    code the received train contains.  Empty when nothing matches — a remote
    this project does not control, or a frame we cannot encode.
    """
    ticks = timings_to_ticks(timings)
    if len(ticks) < 8:
        return []

    matches: list[tuple[str, str, int]] = []
    for uid, config in (devices or {}).items():
        if not isinstance(config, dict):
            continue
        if uid.startswith("sensor_") or uid.startswith("rtl433_"):
            continue
        protocol = str(config.get("protocol", "") or "")
        model = str(config.get("model", "") or "")
        if not protocol:
            continue
        params = config.get("params") or {}
        house = str(config.get("house", "") or params.get("house", "") or "")
        unit = str(config.get("unit", "") or params.get("unit", "") or "")
        if not house and not unit:
            continue

        commands: list[tuple[str, int]] = [(method, 0) for method in _CANDIDATE_METHODS]
        if _is_dimmer(model, protocol):
            commands.extend(
                ("dim", level) for level in range(0, 256, _DIM_STEP)
            )
        for method, level in commands:
            pattern = _cached_pattern(protocol, model, house, unit, method, level)
            if pattern and _window(ticks, pattern):
                matches.append((uid, method, level))
                break
    return matches


def event_raw(decoded: dict[str, Any]) -> str:
    """Return the telldus-style raw event string for a decoded event."""
    parts = [
        "class:command",
        f"protocol:{decoded.get('protocol', '')}",
        f"model:{decoded.get('model', '')}",
        f"house:{decoded.get('house', '')}",
        f"unit:{decoded.get('unit', '')}",
        f"method:{decoded.get('method', '')}",
    ]
    if decoded.get("level"):
        parts.append(f"level:{decoded['level']}")
    return ";".join(parts) + ";"


# ---------------------------------------------------------------------------
# Luxorparts — transmit without telldus-core, so receive without it too
# ---------------------------------------------------------------------------
# A Luxorparts frame is not a telldus protocol: this project builds the raw
# pulse train itself.  Nothing in the encoder round-trip above can match it,
# so a received frame is decoded structurally and then resolved against the
# codes a device would actually send.


def decode_luxorparts(timings: list[int]) -> dict[str, Any] | None:
    """Decode one Luxorparts frame.

    Returns ``{"protocol": "luxorparts", "code": <25-bit int>}`` or None.
    """
    return decode_luxorparts_frame(timings)


def _lx_bits(code: Any) -> int | None:
    """Return the 25 on-air bits of a stored 28-bit Luxorparts code."""
    try:
        return int(code) >> 3
    except (TypeError, ValueError):
        return None


def luxorparts_device_codes(config: dict[str, Any]) -> dict[str, int]:
    """Return the ON/OFF codes a stored Luxorparts device transmits.

    A learned device carries the exact codes captured from its remote; a
    generated device gets them from the same helper the send path uses.
    """
    stored = config.get("codes")
    if isinstance(stored, dict) and (stored.get("on") or stored.get("off")):
        return {
            action: int(value)
            for action, value in stored.items()
            if action in ("on", "off") and value is not None
        }
    try:
        house = int(str(config.get("house", "") or 0))
        unit = int(str(config.get("unit", "") or 0))
    except (TypeError, ValueError):
        return {}
    try:
        return dict(luxorparts_generate_codes(house, unit))
    except (KeyError, ValueError):
        return {}


def luxorparts_targets(
    devices: dict[str, Any], learned: dict[str, Any] | None = None
) -> list[tuple[str, str, int]]:
    """Return ``(uid, method, 25-bit code)`` for every Luxorparts code known.

    Learned remotes come first: a learned code is ground truth, so it wins
    over a generated one that happens to decode to the same bits.
    """
    targets: list[tuple[str, str, int]] = []
    for uid, entry in (learned or {}).items():
        if not isinstance(entry, dict):
            continue
        for action, method in (("on", "turnon"), ("off", "turnoff")):
            bits = _lx_bits(entry.get(action))
            if bits is not None:
                targets.append((uid, method, bits))
    for uid, config in (devices or {}).items():
        if not isinstance(config, dict):
            continue
        if str(config.get("protocol", "") or "").lower() != "luxorparts":
            continue
        for action, method in (("on", "turnon"), ("off", "turnoff")):
            bits = _lx_bits(luxorparts_device_codes(config).get(action))
            if bits is not None:
                targets.append((uid, method, bits))
    return targets


def match_luxorparts(
    timings: list[int],
    devices: dict[str, Any],
    learned: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Decode a received Luxorparts frame and name the device that sent it.

    Returns ``{"uid", "method", "code"}`` or None.  An unknown code decodes
    too (``uid`` is None): that is what the learn flow stores.
    """
    frame = decode_luxorparts_frame(timings)
    if frame is None:
        return None
    code = int(frame["code"])
    for uid, method, bits in luxorparts_targets(devices, learned):
        if bits == code:
            return {"uid": uid, "method": method, "code": code}
    return {"uid": None, "method": "", "code": code}
