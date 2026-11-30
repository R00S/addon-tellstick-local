"""Round-trip the Luxorparts pulse format through the receive decoder.

Luxorparts is the one protocol this project transmits without telldus-core, so
its receive side has to be decoded against the same raw frame the send path
builds.  These checks cut the transmitted bytes into microsecond timings (with
the 2 ms pause between repeats the firmware adds), decode them back, and make
sure other protocols are not mistaken for it.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "custom_components", "tellstick_local"))

import const  # noqa: E402
import protocol_encoders  # noqa: E402
import rf_decode  # noqa: E402

FAILED: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    suffix = f": {detail}" if detail else ""
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{suffix}")
    if not ok:
        FAILED.append(name)


def timings_for(code: int, repeats: int = 10) -> list[int]:
    """Return the received timings of one transmitted Luxorparts code."""
    packet = const.luxorparts_bits_to_pulse_bytes(
        code, gap_inter=const.LX_GAP_INTER_DUO
    )
    timings: list[int] = []
    for _ in range(repeats):
        for index, value in enumerate(packet):
            micro = value * 10
            if index % 2 == 0:
                timings.append(micro)
            else:
                pause = const.LX_PAUSE_MS * 1000 if index == len(packet) - 1 else 0
                timings.append(-(micro + pause))
    return timings


def main() -> int:
    print("=== decoder round-trips the transmitted frame ===")
    codes = [
        const.LX_GROUND_TRUTH_CODES[(1, 1)]["on"],
        const.LX_GROUND_TRUTH_CODES[(7, 1)]["on"],
        const.LX_GROUND_TRUTH_CODES[(7, 1)]["off"],
        const.luxorparts_generate_codes(1234, 1)["on"],
        const.luxorparts_channel_codes(13, 12)["off"],
    ]
    for code in codes:
        timings = timings_for(code)
        decoded = rf_decode.decode_luxorparts(timings)
        check(
            f"code 0x{code:x}",
            decoded is not None and decoded["code"] == code >> 3,
            f"decoded={decoded}",
        )

    print("=== a single repeat decodes too ===")
    one = rf_decode.decode_luxorparts(timings_for(codes[1], repeats=1))
    check("one repeat", one is not None and one["code"] == codes[1] >> 3, str(one))

    print("=== resolution against generated and learned codes ===")
    generated = const.luxorparts_generate_codes(7, 1)
    devices = {
        "luxorparts_selflearning_7_1": {
            "protocol": "luxorparts",
            "model": const.LX_BETA_MODEL,
            "house": "7",
            "unit": "1",
        }
    }
    match = rf_decode.match_luxorparts(timings_for(generated["on"]), devices)
    check(
        "generated device on",
        match is not None
        and match["uid"] == "luxorparts_selflearning_7_1"
        and match["method"] == "turnon",
        str(match),
    )
    match = rf_decode.match_luxorparts(timings_for(generated["off"]), devices)
    check(
        "generated device off",
        match is not None and match["method"] == "turnoff",
        str(match),
    )

    learned_codes = const.luxorparts_generate_codes(4242, 1)
    uid = const.luxorparts_learned_uid(learned_codes)
    learned = {uid: {"name": "remote", **learned_codes}}
    match = rf_decode.match_luxorparts(timings_for(learned_codes["on"]), {}, learned)
    check(
        "learned remote on",
        match is not None and match["uid"] == uid and match["method"] == "turnon",
        str(match),
    )
    stray = rf_decode.match_luxorparts(timings_for(learned_codes["off"]), {}, {})
    check(
        "unknown code decodes without a name",
        stray is not None and stray["uid"] is None and stray["method"] == "",
        str(stray),
    )

    print("=== other protocols are not Luxorparts ===")
    arctech = protocol_encoders.encode_command(
        "arctech", "selflearning-switch", "12345678", "3", "turnon"
    )
    everflourish = protocol_encoders.encode_command(
        "everflourish", "selflearning", "100", "2", "turnon"
    )
    for name, encoded in (("arctech", arctech), ("everflourish", everflourish)):
        timings = protocol_encoders.raw_frame_to_timings(encoded["S"])
        check(f"{name} frame is not Luxorparts", rf_decode.decode_luxorparts(timings) is None)

    print("=== noise is not Luxorparts ===")
    check("noise", rf_decode.decode_luxorparts([500, -500] * 40) is None)
    check("short train", rf_decode.decode_luxorparts([390, -1110] * 4) is None)

    print()
    print("ALL PASSED" if not FAILED else f"FAILED: {FAILED}")
    return 0 if not FAILED else 1


if __name__ == "__main__":
    sys.exit(main())
