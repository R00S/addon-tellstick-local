"""Offline checks for the transport-neutral encoders (no hardware, no HA).

Run with plain Python:

    python3 tests/test_rf_timings.py

The encoders were lifted out of `net_client.py`, which imports Home Assistant.
This module deliberately imports *only* `protocol_encoders.py`, so it runs in a
checkout without HA installed.

The 21 golden frames are the same table `tests/test_net_protocol_encoding.py`
asserts through the Net controller, repeated here so the extraction is verified
without that import chain: same length, same leading bytes.
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODULE = ROOT / "custom_components/tellstick_local/protocol_encoders.py"

spec = importlib.util.spec_from_file_location("protocol_encoders", MODULE)
assert spec and spec.loader
pe = importlib.util.module_from_spec(spec)
sys.modules["protocol_encoders"] = pe
spec.loader.exec_module(pe)

# const.py is HA-free too; used for the Luxorparts frame round trip below.
CONST_MODULE = ROOT / "custom_components/tellstick_local/const.py"
cspec = importlib.util.spec_from_file_location("tl_const", CONST_MODULE)
assert cspec and cspec.loader
const = importlib.util.module_from_spec(cspec)
sys.modules["tl_const"] = const
cspec.loader.exec_module(const)

FAILED = 0


def report(name: str, ok: bool, detail: str = "") -> None:
    global FAILED
    if not ok:
        FAILED += 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{'' if ok else f'  <- {detail}'}")


# (name, protocol, model, house, unit, method, param, expected len, prefix)
CASES = [
    ("arctech on", "arctech", "selflearning-switch", 12345, "1", "turnon", None, 131, b"\x18\xff"),
    ("arctech dim", "arctech", "selflearning-dimmer", 12345, "1", "dim", 128, 147, b"\x18\xff"),
    ("arctech codeswitch", "arctech", "codeswitch", "C", "5", "turnon", None, 50, b"$k$k"),
    ("arctech bell", "arctech", "bell", "C", "1", "bell", None, 82, b"$k$k"),
    ("comen", "comen", "selflearning-switch", 100, "1", "turnon", None, 131, b"\x18\xff"),
    ("everflourish", "everflourish", "selflearning-switch", 100, "1", "turnon", None, 108, b"\x3c"),
    ("sartano", "sartano", "codeswitch", "0101010101", "1", "turnon", None, 50, b"$kk$"),
    ("yidong", "yidong", "goobay", "0", "3", "turnon", None, 50, b"$k$k"),
    ("waveman", "waveman", "codeswitch", "K", "5", "turnon", None, 50, b"$k$k"),
    ("upm", "upm", "selflearning", 2047, "2", "turnon", None, 41, b";"),
    ("fuhaote", "fuhaote", "codeswitch", "0101010101", "1", "turnon", None, 49, b"\x13\x3a"),
    ("brateck up", "brateck", "codeswitch", "01010100", "1", "up", None, 49, b"!V"),
    ("risingsun selflearning", "risingsun", "selflearning", 1000, "3", "turnon", None, 66, b"\x78"),
    ("risingsun codeswitch", "risingsun", "codeswitch", "2", "3", "turnoff", None, 50, b".e"),
    ("x10", "x10", "codeswitch", "B", "5", "turnon", None, 75, b"\xff\x01"),
    ("hasta v1 up", "hasta", "selflearning", 1234, "2", "up", None, 85, b"\xa4\x01"),
    ("hasta v2 stop", "hasta", "selflearningv2", 1234, "2", "stop", None, 92, b"\xf5\x01"),
    ("ikea dim", "ikea", "selflearning", 3, "1,4", "dim", 100, 39, b"\x54"),
    ("silvanchip kp100", "silvanchip", "kp100", 123456, "1", "up", None, 126, b"\x64"),
    ("silvanchip ecosavers", "silvanchip", "ecosavers", 123456, "2", "turnon", None, 60, b"\x25"),
    ("kangtai has no encoder", "kangtai", "selflearning", 1, "1", "turnon", None, None, b""),
]


def main() -> int:
    print("=== Encoder golden frames (transport-neutral) ===")
    for name, proto, model, house, unit, method, param, exp_len, prefix in CASES:
        frame = pe.encode_raw_pulses(proto, model, house, unit, method, param)
        if exp_len is None:
            report(f"{name}: returns None", frame is None, f"got {frame!r:.40}")
            continue
        if not isinstance(frame, bytes):
            report(f"{name}: returns bytes", False, f"got {type(frame)}")
            continue
        report(f"{name}: length {exp_len}", len(frame) == exp_len, f"len={len(frame)}")
        report(f"{name}: prefix", frame.startswith(prefix), f"head={frame[:4].hex()}")

    print("\n=== Frame -> timings conversion ===")
    frame = pe.encode_raw_pulses("arctech", "selflearning-switch", 12345, "1", "turnon")
    assert isinstance(frame, bytes)
    timings = pe.raw_frame_to_timings(frame)
    report("one timing per byte", len(timings) == len(frame), f"{len(timings)} vs {len(frame)}")
    report(
        "alternates mark/space, mark first",
        all((t > 0) if i % 2 == 0 else (t < 0) for i, t in enumerate(timings)),
    )
    report("first value is 240 us (24 ticks)", timings[0] == 240, f"{timings[0]}")
    report("second value is -2550 us (255 ticks)", timings[1] == -2550, f"{timings[1]}")
    report(
        "every value within +/-2550 us",
        all(abs(t) <= 2550 for t in timings),
        f"max={max(abs(t) for t in timings)}",
    )

    print("\n=== Round trip: timings -> tick bytes ===")
    # Inverse of const.timings_to_tellstick_bytes, reimplemented here because
    # const.py lives in the HA package and this test stays HA-free.
    def to_ticks(values: list[int]) -> bytes:
        return bytes(min(255, max(1, round(abs(v) / 10))) for v in values)

    ok = True
    for name, proto, model, house, unit, method, param, exp_len, _ in CASES:
        if exp_len is None:
            continue
        f = pe.encode_raw_pulses(proto, model, house, unit, method, param)
        if not isinstance(f, bytes):
            ok = False
            report(f"round trip {name}", False, "frame missing")
            continue
        if to_ticks(pe.raw_frame_to_timings(f)) != f:
            ok = False
            report(f"round trip {name}", False, "bytes changed")
    report("all 20 frames survive the round trip", ok)

    print("\n=== No transport limit in the encoder ===")
    long_frame = bytes([20] * 400)
    report("long frame not rejected by _s_only", pe._s_only(long_frame) is not None)
    report(
        "long frame rejected when the transport says 199",
        pe._s_only(long_frame, max_bytes=199) is None,
    )

    print("\n=== Catalog model suffix (what a stored device carries) ===")
    for model, protocol in (
        ("codeswitch:proove", "arctech"),
        ("codeswitch:nexa", "arctech"),
        ("bell:proove", "arctech"),
    ):
        base = model.split(":")[0]
        for method in ("turnon", "turnoff"):
            with_suffix = pe.encode_command(
                protocol, model, "C", 3, method
            )
            without = pe.encode_command(protocol, base, "C", 3, method)
            report(
                f"{model} {method} encodes like {base}",
                with_suffix is not None and with_suffix == without,
            )

    print("\n=== A built frame survives the radio_frequency round trip ===")
    # RfController.send_raw_command() parses P/R/S, turns the S payload into
    # OOK timings, and TellStickRadioFrequency.async_send_command() rebuilds a
    # Duo frame from them.  For protocols this integration builds itself
    # (Luxorparts) that round trip has to be lossless: the receiver must hear
    # exactly the frame a Duo would have sent.  It is — pause, repeats and
    # every pulse byte are unchanged.
    def _parse_duo_frame(command: bytes) -> tuple[bytes, int, int]:
        pause, repeats, index = 2, 10, 0
        while index + 1 < len(command) and command[index:index + 1] in (b"P", b"R"):
            if command[index:index + 1] == b"P":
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

    codes = const.luxorparts_generate_codes(1, 1)
    for action in ("on", "off"):
        for variant in ("lx_live", ""):
            duo_frame = const.luxorparts_build_raw_command(codes[action], variant)
            pulses, pause, repeats = _parse_duo_frame(duo_frame)
            timings = pe.raw_frame_to_timings(pulses)
            rf_frame = const.timings_to_raw_frame(timings, repeats)
            label = f"luxorparts {action} ({variant or 'default'})"
            report(f"{label}: S payload unchanged", rf_frame[5:-1] == pulses)
            report(f"{label}: pause and repeats unchanged",
                   rf_frame[1] == pause and rf_frame[3] == repeats)
            report(f"{label}: frame byte-identical", rf_frame == duo_frame)

    # RF receiver: a decoded event is re-encoded into timings.
    selflearning = pe.event_to_timings(
        "arctech", "selflearning-switch", "12345678", "1", "turnon"
    )
    report("receiver: arctech selflearning on yields timings",
           bool(selflearning))
    report("receiver: timings alternate from a mark",
           bool(selflearning)
           and selflearning[0] > 0
           and all(v > 0 if i % 2 == 0 else v < 0
                   for i, v in enumerate(selflearning)))
    report("receiver: catalog model suffix is stripped",
           pe.event_to_timings("arctech", "codeswitch:proove", "C", "3",
                               "turnon") is not None)
    report("receiver: unknown protocol yields nothing",
           pe.event_to_timings("no-such-protocol", "x", "A", "1",
                               "turnon") is None)
    report("receiver: letter house works for code switches",
           pe.event_to_timings("arctech", "codeswitch", "C", "3",
                               "turnon") is not None)

    print("\n" + ("=" * 50))
    print("ALL PASSED" if FAILED == 0 else f"{FAILED} FAILED")
    print("=" * 50)
    return 0 if FAILED == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
