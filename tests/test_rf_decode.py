"""Plain-Python checks for the received-timing decoder.

Run with::

    python tests/test_rf_decode.py

No Home Assistant, no hardware: every case encodes a frame with the same
encoder the transmit path uses, turns it into the timings a receiver would
report, and checks what the decoder makes of it.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "custom_components", "tellstick_local"))

from protocol_encoders import encode_command, raw_frame_to_timings  # noqa: E402
from rf_decode import (  # noqa: E402
    decode_candidates,
    decode_sensors,
    event_raw,
    match_devices,
)

FAILED: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    """Record one assertion."""
    if condition:
        print(f"  PASS  {name}")
    else:
        print(f"  FAIL  {name} {detail}")
        FAILED.append(name)


def timings_for(protocol, model, house, unit, method, level=None) -> list[int]:
    """Return receiver-style timings for one command."""
    encoded = encode_command(protocol, model, house, unit, method, level)
    assert encoded, f"no encoder for {protocol}/{model} {method}"
    return raw_frame_to_timings(encoded["S"])


def test_selflearning_round_trip() -> None:
    """A self-learning on/off frame decodes to its own house/unit/method."""
    print("self-learning")
    for method in ("turnon", "turnoff"):
        decoded = decode_candidates(
            timings_for("arctech", "selflearning-switch", "12345678", "3", method)
        )
        check(f"{method} decodes", bool(decoded), f"got {decoded}")
        if not decoded:
            continue
        first = decoded[0]
        check(f"{method} protocol", first["protocol"] == "arctech", str(first))
        check(f"{method} house", first["house"] == "12345678", str(first))
        check(f"{method} unit", first["unit"] == "3", str(first))
        check(f"{method} method", first["method"] == method, str(first))


def test_dimmer_round_trip() -> None:
    """A dim frame decodes with the level and unit in the right places."""
    print("dimmer")
    decoded = decode_candidates(
        timings_for("arctech", "selflearning-dimmer", "9876543", "7", "dim", 128)
    )
    check("dim decodes", bool(decoded), f"got {decoded}")
    if not decoded:
        return
    first = decoded[0]
    check("dim method", first["method"] == "dim", str(first))
    check("dim level", first["level"] == 128, str(first))
    check("dim unit", first["unit"] == "7", str(first))
    check("dim house", first["house"] == "9876543", str(first))
    check("dim model", first["model"] == "selflearning-dimmer", str(first))


def test_codeswitch_round_trip() -> None:
    """A code-switch frame decodes to its letter/unit/method."""
    print("code switch")
    for method in ("turnon", "turnoff"):
        decoded = decode_candidates(
            timings_for("arctech", "codeswitch", "B", "4", method)
        )
        check(f"{method} decodes", bool(decoded), f"got {decoded}")
        if not decoded:
            continue
        first = decoded[0]
        check(f"{method} house", first["house"] == "B", str(first))
        check(f"{method} unit", first["unit"] == "4", str(first))
        check(f"{method} method", first["method"] == method, str(first))


def test_damaged_captures() -> None:
    """Scaling, repeats and partial captures still decode."""
    print("damaged captures")
    base = timings_for("arctech", "selflearning-switch", "42", "2", "turnon")

    scaled = [int(round(value * 1.12)) for value in base]
    decoded = decode_candidates(scaled)
    check("12% slower decodes", bool(decoded) and decoded[0]["unit"] == "2", str(decoded))

    doubled = base + [20000] + base
    decoded = decode_candidates(doubled)
    check("doubled frame decodes", bool(decoded), str(decoded))

    # A capture that opens with a space (it began just before the frame).
    check("leading space decodes", bool(decode_candidates([-2000] + base)))

    check("garbage ignored", decode_candidates([12, 34, 56, 78, 90, 11, 13, 17]) == [])
    check("short capture ignored", decode_candidates([24, 255, 24]) == [])


def test_match_devices() -> None:
    """Stored devices are found from the timings their own code produces."""
    print("device matching")
    devices = {
        "arctech_selflearning-switch_12345678_3": {
            "protocol": "arctech",
            "model": "selflearning-switch",
            "house": "12345678",
            "unit": "3",
        },
        "comen_selflearning_5_1": {
            "protocol": "comen",
            "model": "selflearning",
            "house": "5",
            "unit": "1",
        },
        "sartano_codeswitch_1011001_3": {
            "protocol": "sartano",
            "model": "codeswitch",
            "house": "1011001",
            "unit": "3",
        },
        "sensor_x": {"protocol": "fineoffset", "model": "temperature"},
    }

    arctech = match_devices(
        timings_for("arctech", "selflearning-switch", "12345678", "3", "turnoff"),
        devices,
    )
    check(
        "arctech device matched",
        arctech == [("arctech_selflearning-switch_12345678_3", "turnoff", 0)],
        str(arctech),
    )

    comen = match_devices(
        timings_for("comen", "selflearning", "5", "1", "turnon"), devices
    )
    check("comen device matched", [m[0] for m in comen] == ["comen_selflearning_5_1"], str(comen))

    sartano = match_devices(
        timings_for("sartano", "codeswitch", "1011001", "3", "turnon"), devices
    )
    check(
        "sartano device matched",
        [m[0] for m in sartano] == ["sartano_codeswitch_1011001_3"],
        str(sartano),
    )

    foreign = timings_for("arctech", "selflearning-switch", "111", "9", "turnon")
    check("unknown code matches nothing", match_devices(foreign, devices) == [])


def test_event_raw() -> None:
    """The decoded event serialises into the telldus event form."""
    raw = event_raw(
        {
            "protocol": "arctech",
            "model": "selflearning-dimmer",
            "house": "42",
            "unit": "2",
            "method": "dim",
            "level": 128,
        }
    )
    check(
        "event string",
        raw
        == "class:command;protocol:arctech;model:selflearning-dimmer;"
        "house:42;unit:2;method:dim;level:128;",
        raw,
    )


def _decoded(protocol, model, house, unit, method, level=None):
    """Return the candidate for *protocol*, preferring the exact model."""
    candidates = decode_candidates(timings_for(protocol, model, house, unit, method, level))
    for candidate in candidates:
        if candidate.get("protocol") == protocol and candidate.get("model") == model:
            return candidate
    for candidate in candidates:
        if candidate.get("protocol") == protocol:
            return candidate
    return None


def _expect(
    name: str,
    protocol: str,
    model: str,
    house: str,
    unit: str,
    method: str,
    level=None,
    expect_level=None,
) -> None:
    """Encode one command, decode it, and check every field."""
    decoded = _decoded(protocol, model, house, unit, method, level)
    check(f"{name} decodes", decoded is not None, "nothing decoded")
    if decoded is None:
        return
    check(f"{name} house", decoded["house"] == str(house), str(decoded))
    check(f"{name} unit", decoded["unit"] == str(unit), str(decoded))
    check(f"{name} method", decoded["method"] == method, str(decoded))
    if expect_level is not None:
        check(f"{name} level", decoded["level"] == expect_level, str(decoded))


def test_every_protocol_round_trip() -> None:
    """Every protocol this project can send is also readable from the air."""
    print("all protocols")
    _expect("arctech bell", "arctech", "bell", "A", "", "bell")
    _expect("waveman on", "waveman", "codeswitch", "C", "2", "turnon")
    _expect("waveman off", "waveman", "codeswitch", "C", "2", "turnoff")
    _expect(
        "everflourish on", "everflourish", "selflearning", "100", "2", "turnon"
    )
    _expect(
        "everflourish learn", "everflourish", "selflearning", "7", "4", "learn"
    )
    _expect("upm on", "upm", "selflearning", "1234", "3", "turnon")
    _expect("upm off", "upm", "selflearning", "4095", "1", "turnoff")
    _expect("fuhaote on", "fuhaote", "codeswitch", "1011001110", "", "turnon")
    _expect("fuhaote off", "fuhaote", "codeswitch", "0100110011", "", "turnoff")
    _expect("x10 on", "x10", "codeswitch", "C", "5", "turnon")
    _expect("x10 off", "x10", "codeswitch", "P", "16", "turnoff")
    _expect("brateck up", "brateck", "selflearning", "101-0", "", "up")
    _expect("brateck down", "brateck", "selflearning", "101-0", "", "down")
    _expect("brateck stop", "brateck", "selflearning", "101-0", "", "stop")
    _expect("hasta v1 up", "hasta", "selflearning", "12345", "3", "up")
    _expect("hasta v1 stop", "hasta", "selflearning", "1", "1", "stop")
    _expect("hasta v2 down", "hasta", "selflearningv2", "4321", "12", "down")
    _expect(
        "ikea on", "ikea", "selflearning-switch", "3", "1,3", "turnon"
    )
    _expect(
        "ikea dim", "ikea", "selflearning", "5", "7", "dim", 128, expect_level=128
    )
    _expect("kp100 up", "silvanchip", "kp100", "54321", "", "up")
    _expect(
        "ecosavers on", "silvanchip", "ecosavers", "9876", "2", "turnon"
    )
    _expect(
        "risingsun cs on", "risingsun", "codeswitch", "2", "3", "turnon"
    )
    _expect(
        "risingsun self off",
        "risingsun",
        "selflearning",
        "1234567",
        "5",
        "turnoff",
    )
    _expect("sartano on", "sartano", "codeswitch", "1011001", "", "turnon")
    _expect("sartano off", "sartano", "codeswitch", "111000111", "", "turnoff")
    _expect("yidong on", "yidong", "codeswitch", "1110001110", "2", "turnon")
    check("noise names nothing", decode_candidates([500, -500] * 40) == [])


def test_received_variation() -> None:
    """A real receiver is never exact: slower clocks, repeats and noise."""
    print("tolerance")
    cases = (
        ("everflourish", "selflearning", "100", "2", "turnon"),
        ("sartano", "codeswitch", "1011001", "", "turnon"),
        ("x10", "codeswitch", "C", "5", "turnoff"),
        ("hasta", "selflearning", "12345", "3", "up"),
        ("silvanchip", "ecosavers", "9876", "2", "turnon"),
    )
    for protocol, model, house, unit, method in cases:
        base = timings_for(protocol, model, house, unit, method)
        slower = [int(round(value * 1.12)) for value in base]
        candidate = next(
            (frame for frame in decode_candidates(slower) if frame["protocol"] == protocol),
            None,
        )
        check(
            f"{protocol} 12% slower",
            candidate is not None and candidate["method"] == method,
            str(candidate),
        )
        # A gap between repeats is a space, the way a real transport joins them.
        repeated = base + [-20000] + base
        candidate = next(
            (frame for frame in decode_candidates(repeated) if frame["protocol"] == protocol),
            None,
        )
        check(
            f"{protocol} repeated",
            candidate is not None and candidate["method"] == method,
            str(candidate),
        )
        check(
            f"{protocol} leading space",
            bool([
                frame
                for frame in decode_candidates([-2000] + base)
                if frame["protocol"] == protocol
            ]),
        )

    # Code-switch remotes transmit 320/1020 us where the telldus characters
    # say 360/1070; the shape is what matters.
    base = timings_for("arctech", "codeswitch", "B", "4", "turnon")
    physical = [
        (320 if abs(value) == 360 else 1020) * (1 if value > 0 else -1)
        for value in base
    ]
    candidate = next(
        (frame for frame in decode_candidates(physical) if frame["protocol"] == "arctech"),
        None,
    )
    check(
        "codeswitch at 320/1020 us",
        candidate is not None and candidate["unit"] == "4",
        str(candidate),
    )


def fineoffset_timings(sensor_id: int, temperature: float, humidity: int) -> list[int]:
    """Build the air timings of one fineoffset sensor frame."""
    raw_temp = int(round(abs(temperature) * 10)) & 0x7FF
    if temperature < 0:
        raw_temp |= 0x800
    nibbles = [
        0xF, 0xF, 0x4,
        (sensor_id >> 4) & 0xF, sensor_id & 0xF,
        (raw_temp >> 8) & 0xF, (raw_temp >> 4) & 0xF, raw_temp & 0xF,
        (humidity >> 4) & 0xF, humidity & 0xF,
        0xC, 0xC,
    ]
    bits = [
        (nibble >> shift) & 1
        for nibble in nibbles
        for shift in (3, 2, 1, 0)
    ]
    timings: list[int] = []
    for bit in bits:
        timings.append(1500 if bit else 500)
        timings.append(-1036)
    return timings


def test_sensor_decode() -> None:
    """A fineoffset temperature-humidity frame becomes two readings."""
    print("sensors")
    decoded = decode_sensors(fineoffset_timings(27, 21.5, 48))
    check("fineoffset decodes", bool(decoded), str(decoded))
    if not decoded:
        return
    first = decoded[0]
    check("fineoffset protocol", first["protocol"] == "fineoffset", str(first))
    check(
        "fineoffset model", first["model"] == "temperaturehumidity", str(first)
    )
    check("fineoffset id", first["sensor_id"] == 27, str(first))
    check(
        "fineoffset readings",
        first["readings"] == [(1, "21.5"), (2, "48")],
        str(first),
    )

    negative = decode_sensors(fineoffset_timings(200, -12.3, 0xFF))
    check("temperature-only decodes", bool(negative), str(negative))
    if negative:
        check(
            "temperature-only model",
            negative[0]["model"] == "temperature",
            str(negative[0]),
        )
        check(
            "negative temperature",
            negative[0]["readings"] == [(1, "-12.3")],
            str(negative[0]),
        )

    check("noise is not a sensor", decode_sensors([500, -500] * 40) == [])


def main() -> int:
    """Run every case."""
    test_selflearning_round_trip()
    test_dimmer_round_trip()
    test_codeswitch_round_trip()
    test_damaged_captures()
    test_match_devices()
    test_event_raw()
    test_every_protocol_round_trip()
    test_received_variation()
    test_sensor_decode()
    print()
    if FAILED:
        print(f"{len(FAILED)} FAILED: {', '.join(FAILED)}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
