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
from rf_decode import decode_candidates, event_raw, match_devices  # noqa: E402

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


def main() -> int:
    """Run every case."""
    test_selflearning_round_trip()
    test_dimmer_round_trip()
    test_codeswitch_round_trip()
    test_damaged_captures()
    test_match_devices()
    test_event_raw()
    print()
    if FAILED:
        print(f"{len(FAILED)} FAILED: {', '.join(FAILED)}")
        return 1
    print("ALL PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
