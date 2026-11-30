"""Structural decoders: received pulse train to a telldus event.

:mod:`rf_decode` already answers "is this a code one of *our* devices would
send?" by re-encoding every stored device.  That only names devices the user
already has.  This module is the other half: it recognises a frame on the air
from its own layout, so a code from a remote or a sensor that was never added
to this hub still becomes a telldus event (and can be auto-added).

Every layout here mirrors the encoder for the same protocol in
:mod:`protocol_encoders`, which is itself a port of telldus-core.  Reading a
frame is therefore the inverse of writing one, and that round trip is what
``tests/test_rf_decode.py`` checks: encode -> timings -> decode -> the same
protocol/model/house/unit/method.

Three conventions matter:

* a duration is matched *relative* to the value its protocol uses (see
  :func:`_close`), never exactly.  A cheap receiver quantises, a remote's
  components drift, and the byte timings themselves are 10 us per tick.
* a decoder returns ``None`` rather than a guess.  A wrong code on the bus
  would auto-add a phantom device, which is worse than naming nothing.
* the frame is scanned from every offset, so a capture that starts mid-frame,
  repeats itself or carries a trailing terminator still decodes.

No Home Assistant imports live here on purpose: it is importable and testable
with plain Python.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Iterable

try:  # package import (Home Assistant)
    from .protocol_encoders import (
        _RISINGSUN_OFF,
        _RISINGSUN_ON,
        _X10_HOUSES,
        _everflourish_checksum,
    )
except ImportError:  # pragma: no cover - plain-Python test context
    from protocol_encoders import (  # type: ignore
        _RISINGSUN_OFF,
        _RISINGSUN_ON,
        _X10_HOUSES,
        _everflourish_checksum,
    )

_LOGGER = logging.getLogger(__name__)

# A receiver reports microseconds; the protocol encoders count 10 us ticks.
TICK_US = 10

# Relative tolerance for one duration.  A fourth of the expected value covers
# a receiver's slicing and a remote's component spread, while the short and
# long symbols of every protocol here are at least twice apart.
TOLERANCE = 0.30

# Absolute floor, so a protocol that expects a very short tick (10 us) still
# matches what a real receiver reports for it.
FLOOR_US = 90

# Pulses shorter than this do not survive an OOK receiver: they are folded
# into the pulses on either side (see to_microseconds).
MERGE_US = 100


# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------


def to_microseconds(timings: Iterable[int]) -> list[int]:
    """Normalise receiver timings to absolute microseconds.

    Two things happen here.  A receiver may open with a space (a capture that
    began mid-frame); it is dropped because every frame here starts with a
    mark.  Then every pulse shorter than MERGE_US is folded into the pulses on
    either side: no OOK receiver resolves a 10 us pulse, so ``mark, space,
    mark`` comes back as one long mark, and three protocols (x10, hasta and the
    silvanchip pair) carry 10 us pulses in their preambles.  Folding here means
    an ideal frame from the encoders and a train a real receiver reports are
    the same shape, so the patterns below describe both.
    """
    out: list[int] = []
    pending = 0
    for index, value in enumerate(timings or []):
        if index == 0 and value < 0:
            continue
        magnitude = max(50, abs(int(value)))
        sign = -1 if value < 0 else 1
        if magnitude < MERGE_US:
            pending += magnitude
            continue
        total = pending + magnitude
        pending = 0
        if out and (out[-1] < 0) == (sign < 0):
            out[-1] += sign * total
        else:
            out.append(sign * total)
    # The decoders work on magnitudes and rely on the train alternating, which
    # it still does: folding a pulse keeps its neighbours in place.
    return [abs(value) for value in out]


def _close(value: int, expected: float) -> bool:
    """Return True when a duration is the symbol *expected* stands for."""
    return abs(value - expected) <= max(FLOOR_US, expected * TOLERANCE)


def _match(sequence: list[int], start: int, pattern: tuple[float, ...]) -> bool:
    """Return True when *pattern* matches *sequence* at *start*.

    A capture can end on a mark and drop the space that follows it — and the
    transport replaces that trailing space with the gap between repeats — so a
    frame may be short by a space or two.  Only spaces may be missing, and only
    when the match begins on a mark, which keeps this from accepting a frame
    that stops in the middle of its data.
    """
    if start < 0 or start >= len(sequence):
        return False
    available = len(sequence) - start
    if available < len(pattern):
        if start % 2 or len(pattern) - available > 2:
            return False
        if any(index % 2 == 0 for index in range(available, len(pattern))):
            return False
    for index, value in enumerate(pattern[:available]):
        if not _close(sequence[start + index], value):
            return False
    return True


#: A pulse this long is a pause, not a symbol: the next transmission starts
#: after it.
_BOUNDARY_US = 2000


def _fills(sequence: list[int], position: int, slack: int = 2) -> bool:
    """Return True when a frame ending at *position* ends a transmission.

    A frame that stops in the middle of a train was matched against part of a
    longer frame: an arctech code switch fits inside a doorbell press, a UPM
    frame fits inside a risingsun one.  So the frame has to run to the end of
    the train, or to a pause where the next repeat begins.
    """
    if len(sequence) - position <= slack:
        return True
    if position < 0 or position >= len(sequence):
        return False
    # A capture can be missing the space that ends a frame while the repeat
    # that follows is already there, so look a pulse or two ahead too.
    return any(
        sequence[index] >= _BOUNDARY_US
        for index in range(position, min(len(sequence), position + slack + 1))
    )


def _pulses(text: bytes | str) -> tuple[int, ...]:
    """Return the microsecond durations a telldus protocol string stands for.

    The tellstick transport writes one byte per duration and counts 10 us per
    tick, so a printable character such as ``'$'`` (36) is the 360 us symbol.
    """
    if isinstance(text, bytes):
        return tuple(value * TICK_US for value in text)
    return tuple(ord(char) * TICK_US for char in text)


def _lsb(bits: Iterable[int]) -> int:
    """Return the value of a least-significant-bit-first bit list."""
    value = 0
    for index, bit in enumerate(bits):
        value |= (bit & 1) << index
    return value


def _msb(bits: Iterable[int]) -> int:
    """Return the value of a most-significant-bit-first bit list."""
    value = 0
    for bit in bits:
        value = (value << 1) | (bit & 1)
    return value


def _command(
    protocol: str,
    model: str,
    house: Any,
    unit: Any,
    method: str,
    level: int = 0,
) -> dict[str, Any]:
    """Return one decoded event in the shape the platforms expect."""
    return {
        "protocol": protocol,
        "model": model,
        "house": str(house),
        "unit": str(unit) if unit not in (None, "") else "",
        "method": method,
        "level": level,
    }


def _read_bits(
    sequence: list[int],
    start: int,
    count: int,
    one: tuple[float, ...],
    zero: tuple[float, ...],
) -> tuple[list[int] | None, int]:
    """Read *count* symbols, each either the *one* or the *zero* pattern.

    Returns ``(bits, position_after)``; bits is None when the train does not
    continue with a recognisable symbol.
    """
    bits: list[int] = []
    position = start
    for _ in range(count):
        if _match(sequence, position, one):
            bits.append(1)
            position += len(one)
        elif _match(sequence, position, zero):
            bits.append(0)
            position += len(zero)
        else:
            return None, position
    return bits, position


# ---------------------------------------------------------------------------
# arctech family — one alphabet, several frame layouts
#
# '$' (360 us) and 'k' (1070 us) are the pulse-width characters telldus uses
# for code switch and its relatives.  A bit is four durations: the first two
# are always short, long; the third tells the bit (long = 1).
# ---------------------------------------------------------------------------

_CS_ONE = _pulses(b"$kk$")
_CS_ZERO = _pulses(b"$k$k")

_CS_METHOD_ON = _pulses(b"$k$k$kk$$kk$$kk$$k")
_CS_METHOD_OFF = _pulses(b"$k$k$kk$$kk$$k$k$k")
_CS_METHOD_BELL = _pulses(b"$kk$$kk$$kk$$kk$$k")
_CS_METHOD_WAVEMAN_OFF = _pulses(b"$k" * 9)

#: What separates the repeats of one transmission.  A frame never holds a
#: space this long, so it is where one repeat ends and the next begins.
_REPEAT_GAP_US = 2900

#: A frame worth scanning for; shorter trains are noise.
_MIN_FRAME_PULSES = 12

# Sartano and yidong use the same two shapes the other way round: there a
# "1" is `$k$k` and a "0" is `$kk$` (ProtocolSartano, ProtocolYidong).
_SARTANO_ONE = _CS_ZERO
_SARTANO_ZERO = _CS_ONE

_SARTANO_ON = _pulses(b"$k$k$kk$$k")
_SARTANO_OFF = _pulses(b"$kk$$k$k$k")

_YIDONG_UNITS = {"0010": 1, "0001": 2, "0100": 3, "1000": 4}


def _scan_codeswitch(
    sequence: list[int],
    count: int = 8,
    one: tuple[float, ...] = _CS_ONE,
    zero: tuple[float, ...] = _CS_ZERO,
) -> Iterable[tuple[list[int], int]]:
    """Yield ``(bits, position_after)`` for every decodable header."""
    last = len(sequence) - 4 * count
    for start in range(0, max(0, last) + 1):
        bits, position = _read_bits(sequence, start, count, one, zero)
        if bits is not None:
            yield bits, position


def decode_arctech_codeswitch(sequence: list[int]) -> dict[str, Any] | None:
    """Decode an arctech code-switch frame (house letter A-P, unit 1-16)."""
    for bits, position in _scan_codeswitch(sequence):
        for method, pattern in (("turnon", _CS_METHOD_ON), ("turnoff", _CS_METHOD_OFF)):
            if _match(sequence, position, pattern) and _fills(
                sequence, position + len(pattern)
            ):
                return _command(
                    "arctech",
                    "codeswitch",
                    chr(ord("A") + _lsb(bits[0:4])),
                    _lsb(bits[4:8]) + 1,
                    method,
                )
    return None


def decode_arctech_bell(sequence: list[int]) -> dict[str, Any] | None:
    """Decode an arctech doorbell press (house repeated, unit 8, bell)."""
    for bits, position in _scan_codeswitch(sequence, 16):
        if bits[0:4] != bits[4:8] or bits[8:12] != bits[12:16]:
            continue
        if _lsb(bits[12:16]) != 7:
            continue
        if _match(sequence, position, _CS_METHOD_BELL) and _fills(
            sequence, position + len(_CS_METHOD_BELL)
        ):
            return _command(
                "arctech",
                "bell",
                chr(ord("A") + _lsb(bits[0:4])),
                "",
                "bell",
            )
    return None


def decode_waveman(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a waveman code-switch frame (same ON frame, own OFF frame)."""
    for bits, position in _scan_codeswitch(sequence):
        if _match(sequence, position, _CS_METHOD_ON):
            method, end = "turnon", position + len(_CS_METHOD_ON)
        elif _match(sequence, position, _CS_METHOD_WAVEMAN_OFF):
            method, end = "turnoff", position + len(_CS_METHOD_WAVEMAN_OFF)
        else:
            continue
        if not _fills(sequence, end):
            continue
        return _command(
            "waveman",
            "codeswitch",
            chr(ord("A") + _lsb(bits[0:4])),
            _lsb(bits[4:8]) + 1,
            method,
        )
    return None


def _scan_sartano(sequence: list[int]) -> Iterable[tuple[str, str]]:
    """Yield ``(code, method)`` for every sartano-layout frame.

    Sartano carries a free-form binary code instead of a house/unit pair, so
    the code length is whatever is left in front of the ten-tick method tail.
    A tail is only accepted near the end of the train, which keeps a real
    frame from matching inside itself.
    """
    for bits, position in _scan_codeswitch(
        sequence, 2, _SARTANO_ONE, _SARTANO_ZERO
    ):
        code = list(bits)
        # Grow the code one four-tick symbol at a time.
        while True:
            for method, tail in (("turnon", _SARTANO_ON), ("turnoff", _SARTANO_OFF)):
                if not _match(sequence, position, tail):
                    continue
                if not _fills(sequence, position + len(tail)):
                    continue
                if len(code) >= 2:
                    yield "".join(str(bit) for bit in code), method
            extended, next_position = _read_bits(
                sequence, position, 1, _SARTANO_ONE, _SARTANO_ZERO
            )
            if extended is None or len(code) > 26:
                break
            code.extend(extended)
            position = next_position


def decode_sartano(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a sartano (Brennenstuhl/Elro/Rusta) code-switch frame."""
    for code, method in _scan_sartano(sequence):
        return _command("sartano", "codeswitch", code, "", method)
    return None


def decode_yidong(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a yidong (Goobay) frame: a fixed sartano code per button."""
    for code, method in _scan_sartano(sequence):
        if len(code) != 10 or not code.startswith("111") or not code.endswith("110"):
            continue
        unit = _YIDONG_UNITS.get(code[3:7])
        if unit is None:
            continue
        return _command("yidong", "codeswitch", code, unit, method)
    return None


# ---------------------------------------------------------------------------
# everflourish — GAO, self-learning
# ---------------------------------------------------------------------------

_EF_SHORT = 600.0
_EF_LONG = 1140.0
_EF_ONE = (_EF_SHORT, _EF_LONG, _EF_SHORT, _EF_SHORT)
_EF_ZERO = (_EF_SHORT, _EF_SHORT, _EF_SHORT, _EF_LONG)


def decode_everflourish(sequence: list[int]) -> dict[str, Any] | None:
    """Decode an everflourish frame (8-short preamble, 16-bit code, checksum)."""
    for start in range(0, max(0, len(sequence) - 8 - 24 * 4) + 1):
        if not all(_close(sequence[start + index], _EF_SHORT) for index in range(8)):
            continue
        bits, position = _read_bits(sequence, start + 8, 16, _EF_ONE, _EF_ZERO)
        if bits is None:
            continue
        device_code = _msb(bits)
        checksum_bits, position = _read_bits(sequence, position, 4, _EF_ONE, _EF_ZERO)
        if checksum_bits is None or _msb(checksum_bits) != _everflourish_checksum(device_code):
            continue
        action_bits, position = _read_bits(sequence, position, 4, _EF_ONE, _EF_ZERO)
        if action_bits is None:
            continue
        # The checksum and the action table are the validation here; the frame
        # is followed by a few filler pulses, so it need not end the train.
        method = {15: "turnon", 0: "turnoff", 10: "learn"}.get(_msb(action_bits))
        if method is None:
            continue
        return _command(
            "everflourish",
            "selflearning",
            device_code >> 2,
            (device_code & 0x3) + 1,
            method,
        )
    return None


# ---------------------------------------------------------------------------
# upm — self-learning
# ---------------------------------------------------------------------------

_UPM_SHORT = 590.0   # ';'
_UPM_LONG = 1260.0   # '~'
_UPM_ONE = (_UPM_LONG, _UPM_SHORT)
_UPM_ZERO = (_UPM_SHORT, _UPM_LONG)


def decode_upm(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a UPM frame (start tick, 12-bit house, 6-bit command, parity)."""
    for start in range(0, max(0, len(sequence) - 41) + 1):
        if not _close(sequence[start], _UPM_SHORT):
            continue
        house_bits, position = _read_bits(sequence, start + 1, 12, _UPM_ONE, _UPM_ZERO)
        if house_bits is None:
            continue
        command_bits, position = _read_bits(sequence, position, 6, _UPM_ONE, _UPM_ZERO)
        if command_bits is None:
            continue
        parity, position = _read_bits(sequence, position, 2, _UPM_ONE, _UPM_ZERO)
        if parity is None:
            continue
        command = _lsb(command_bits)
        expected_high = sum(command_bits[0::2]) % 2
        expected_low = sum(command_bits[1::2]) % 2
        if parity != [expected_high, expected_low]:
            continue
        if not _fills(sequence, position):
            continue
        action = command >> 2
        if action == 2:
            method = "turnon"
        elif action == 0:
            method = "turnoff"
        else:
            continue
        return _command(
            "upm", "selflearning", _msb(house_bits), (command & 0x3) + 1, method
        )
    return None


# ---------------------------------------------------------------------------
# fuhaote — HQ, code switch
# ---------------------------------------------------------------------------

_FH_SHORT = 190.0
_FH_LONG = 580.0
_FH_ZERO = (_FH_SHORT, _FH_LONG, _FH_LONG, _FH_SHORT)
_FH_ONE = (_FH_LONG, _FH_SHORT, _FH_LONG, _FH_SHORT)
_FH_UNIT_ONE = (_FH_SHORT, _FH_LONG, _FH_SHORT, _FH_LONG)
_FH_ON = (190.0, 580.0, 580.0, 190.0, 190.0, 580.0, 190.0, 580.0)
_FH_OFF = (190.0, 580.0, 190.0, 580.0, 190.0, 580.0, 580.0, 190.0)


def decode_fuhaote(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a fuhaote frame (5 house bits, 5 unit bits, action, terminator)."""
    for start in range(0, max(0, len(sequence) - 49) + 1):
        code = ""
        position = start
        # The first five symbols are house bits...
        bits, position = _read_bits(sequence, position, 5, _FH_ONE, _FH_ZERO)
        if bits is None:
            position = start
            continue
        code += "".join(str(bit) for bit in bits)
        # ...the next five are unit bits, whose "1" pattern differs.
        for _ in range(5):
            if _match(sequence, position, _FH_UNIT_ONE):
                code += "1"
            elif _match(sequence, position, _FH_ZERO):
                code += "0"
            else:
                break
            position += 4
        if len(code) != 10:
            continue
        if _match(sequence, position, _FH_ON):
            method, end = "turnon", position + len(_FH_ON)
        elif _match(sequence, position, _FH_OFF):
            method, end = "turnoff", position + len(_FH_OFF)
        else:
            continue
        if not _fills(sequence, end):
            continue
        return _command("fuhaote", "codeswitch", code, "", method)
    return None


# ---------------------------------------------------------------------------
# x10 — code switch with a complement half
# ---------------------------------------------------------------------------

_X10_SHORT = 590.0
_X10_LONG = 1690.0


def _x10_start(sequence: list[int], start: int) -> int | None:
    """Return where the data of an X10 start code begins, or None.

    The start code is three 2.55 ms marks and a 1 ms mark separated by 10 us
    spaces, then a 2.55 ms space and a 1.8 ms space.  No receiver resolves a 10
    us space, so on air it arrives as one ~8.7 ms mark and one ~4.4 ms space;
    :func:`to_microseconds` folds the encoder's frame the same way, so this is
    the only shape a decoder sees.
    """
    if start + 6 > len(sequence):
        return None
    if sequence[start] >= 6000 and sequence[start + 1] >= 3000:
        return start + 2
    return None


def decode_x10(sequence: list[int]) -> dict[str, Any] | None:
    """Decode an X10 frame (start code, address, method, complement halves)."""
    for start in range(0, max(0, len(sequence) - 75) + 1):
        data = _x10_start(sequence, start)
        if data is None:
            continue
        bits, position = _read_bits(
            sequence, data, 8, (_X10_SHORT, _X10_LONG), (_X10_SHORT, _X10_SHORT)
        )
        if bits is None:
            continue
        complement, position = _read_bits(
            sequence, position, 8, (_X10_SHORT, _X10_LONG), (_X10_SHORT, _X10_SHORT)
        )
        if complement is None or complement != [1 - bit for bit in bits]:
            continue
        payload, position = _read_bits(
            sequence, position, 8, (_X10_SHORT, _X10_LONG), (_X10_SHORT, _X10_SHORT)
        )
        if payload is None:
            continue
        tail, position = _read_bits(
            sequence, position, 8, (_X10_SHORT, _X10_LONG), (_X10_SHORT, _X10_SHORT)
        )
        if tail is None or tail != [1 - bit for bit in payload]:
            continue
        if not _fills(sequence, position):
            continue
        raw_house = _lsb(bits[0:4])
        try:
            house_index = _X10_HOUSES.index(raw_house)
        except ValueError:
            continue
        unit = (payload[1] << 2) | (payload[3] << 0) | (payload[4] << 1) | (bits[5] << 3)
        method = "turnoff" if payload[2] else "turnon"
        return _command(
            "x10", "codeswitch", chr(ord("A") + house_index), unit + 1, method
        )
    return None


# ---------------------------------------------------------------------------
# brateck — projector screens, DIP-switch house code
# ---------------------------------------------------------------------------

_BR_SHORT = 330.0
_BR_LONG = 860.0
_BR_ONE = (_BR_LONG, _BR_SHORT, _BR_LONG, _BR_SHORT)
_BR_ZERO = (_BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG)
_BR_DONT_CARE = (_BR_SHORT, _BR_LONG, _BR_LONG, _BR_SHORT)

_BR_UP = (
    _BR_LONG, _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_SHORT, _BR_LONG, _BR_SHORT,
    _BR_LONG, _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG,
    _BR_SHORT, _BR_LONG, _BR_SHORT,
)
_BR_DOWN = (
    _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG, _BR_SHORT,
    _BR_LONG, _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG, _BR_LONG, _BR_SHORT,
    _BR_LONG, _BR_SHORT, _BR_SHORT,
)
_BR_STOP = (
    _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG, _BR_LONG, _BR_SHORT, _BR_LONG,
    _BR_SHORT, _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG, _BR_SHORT, _BR_LONG,
    _BR_SHORT, _BR_LONG, _BR_SHORT,
)


def decode_brateck(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a Brateck/Roxcore projector-screen frame.

    The action is a 17-tick tail; everything in front of it is the DIP switch
    code, four ticks per position, transmitted last position first.
    """
    end = len(sequence) - len(_BR_UP)
    if end <= 0:
        return None
    for method, tail in (("up", _BR_UP), ("down", _BR_DOWN), ("stop", _BR_STOP)):
        position = end
        # The last pulse of a burst is the one a receiver stretches, and this
        # tail differs between the three actions long before its end.
        if not _match(sequence, position, tail[:-1]):
            continue
        for start in range(0, position):
            if (position - start) % 4:
                continue
            code = _brateck_code(sequence, start, position)
            if code:
                return _command("brateck", "selflearning", code[::-1], "", method)
    return None


def _brateck_code(sequence: list[int], start: int, position: int) -> str:
    """Return the DIP-switch code between *start* and *position*, or ""."""
    code = ""
    for offset in range(start, position, 4):
        if _match(sequence, offset, _BR_ONE):
            code += "1"
        elif _match(sequence, offset, _BR_ZERO):
            code += "0"
        elif _match(sequence, offset, _BR_DONT_CARE):
            code += "-"
        else:
            return ""
    return code


# ---------------------------------------------------------------------------
# hasta — blinds, two RF variants
# ---------------------------------------------------------------------------

_HASTA_V1_PREAMBLE = (4940.0, 1640.0)
_HASTA_V2_PREAMBLE = (4910.0, 2450.0, 1630.0, 350.0)
_HASTA_V1_ONE = (330.0, 170.0)
_HASTA_V1_ZERO = (170.0, 330.0)
_HASTA_V2_ONE = (630.0, 350.0)
_HASTA_V2_ZERO = (350.0, 630.0)


def _hasta_byte(
    sequence: list[int],
    position: int,
    one: tuple[float, ...],
    zero: tuple[float, ...],
) -> tuple[int, int] | None:
    """Read one LSB-first byte, tolerating a capture that ends one tick early."""
    bits: list[int] = []
    for index in range(8):
        if position + 2 > len(sequence):
            # The last byte of a v1 frame drops its final space on the wire.
            bits.append(0)
            position = len(sequence)
            continue
        if _match(sequence, position, one):
            bits.append(1)
        elif _match(sequence, position, zero):
            bits.append(0)
        else:
            return None
        position += 2
    return _lsb(bits), position


def decode_hasta(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a Hasta (v1 or selflearningv2) blind frame."""
    for start in range(0, len(sequence) - 6):
        if _match(sequence, start, _HASTA_V1_PREAMBLE):
            variant = "selflearning"
            one, zero = _HASTA_V1_ONE, _HASTA_V1_ZERO
            position = start + len(_HASTA_V1_PREAMBLE)
        elif _match(sequence, start, _HASTA_V2_PREAMBLE):
            variant = "selflearningv2"
            one, zero = _HASTA_V2_ONE, _HASTA_V2_ZERO
            position = start + len(_HASTA_V2_PREAMBLE)
        else:
            continue

        values: list[int] = []
        for _ in range(5):
            result = _hasta_byte(sequence, position, one, zero)
            if result is None:
                values = []
                break
            value, position = result
            values.append(value)
        if len(values) != 5:
            continue
        first, second, command, constant, checksum = values
        if constant != 0x01 and variant == "selflearningv2":
            continue
        # The high nibble of the command byte is the button: 0 up, 1 down,
        # 5 stop, 4 learn (0xC up and 8 down in the v2 variant).
        button = (command >> 4) & 0xF
        if variant == "selflearning":
            house = (second << 8) | first
            method = {0: "up", 1: "down", 5: "stop", 4: "learn"}.get(button)
        else:
            house = (first << 8) | second
            total = first + second + command + constant
            expected = ((total // 256 + 1) * 256 + 1) - total
            if (expected & 0xFF) != checksum:
                continue
            method = {
                0xC: "up",
                0x1: "down",
                0x8: "down",
                0x5: "stop",
                0x4: "learn",
            }.get(button)
        if method is None or not 1 <= house <= 65535:
            continue
        unit = command & 0x0F
        if not 1 <= unit <= 16:
            continue
        if not _fills(sequence, position):
            continue
        return _command("hasta", variant, house, unit, method)
    return None


# ---------------------------------------------------------------------------
# ikea — Koppla
# ---------------------------------------------------------------------------

_IKEA_SHORT = 840.0
_IKEA_LONG = 1700.0


def _ikea_bits(
    sequence: list[int], position: int, count: int
) -> tuple[list[int] | None, int]:
    """Read Koppla bits: a long tick is 0, two short ticks are 1."""
    bits: list[int] = []
    for _ in range(count):
        if _match(sequence, position, (_IKEA_LONG,)):
            bits.append(0)
            position += 1
        elif _match(sequence, position, (_IKEA_SHORT, _IKEA_SHORT)):
            bits.append(1)
            position += 2
        else:
            return None, position
    return bits, position


def decode_ikea(sequence: list[int]) -> dict[str, Any] | None:
    """Decode an IKEA Koppla frame (system, unit bitmask, level, checksums)."""
    for start in range(0, len(sequence) - 7):
        if not all(_close(sequence[start + index], _IKEA_SHORT) for index in range(6)):
            continue
        position = start + 6
        if not _match(sequence, position, (_IKEA_LONG,)):
            continue
        position += 1

        first, position = _ikea_bits(sequence, position, 14)
        if first is None:
            continue
        first_checks, position = _ikea_bits(sequence, position, 2)
        if first_checks is None:
            continue
        # A checksum symbol is a 1 when its bit count is even (ProtocolIkea).
        if first_checks != [1 - sum(first[0::2]) % 2, 1 - sum(first[1::2]) % 2]:
            continue

        second, position = _ikea_bits(sequence, position, 6)
        if second is None:
            continue
        second_checks, position = _ikea_bits(sequence, position, 2)
        if second_checks is None:
            continue
        if second_checks != [1 - sum(second[0::2]) % 2, 1 - sum(second[1::2]) % 2]:
            continue
        if not _fills(sequence, position):
            continue

        code = _msb(first)
        system = (code >> 10) + 1
        # A unit is a set bit; bit 9 is unit 10, bit 8 is unit 1 (ProtocolIkea).
        units = [
            10 if position == 9 else 9 - position
            for position in range(10)
            if (code >> position) & 1
        ]
        # The level/fade field is sent least-significant bit first.
        level_code = _lsb(second) & 0xF
        if level_code == 10:
            method, level = "turnoff", 0
        elif level_code == 0:
            method, level = "turnon", 255
        else:
            method, level = "dim", round(level_code * 255 / 10)
        return _command(
            "ikea",
            "selflearning-switch",
            system,
            ",".join(str(unit) for unit in sorted(units)) or "1",
            method,
            level,
        )
    return None


# ---------------------------------------------------------------------------
# silvanchip — KingPin KP100 and Ecosavers
# ---------------------------------------------------------------------------

# KP100 codes a bit as (2.55 ms, 10 us, 460 us, 460 us) for a one and
# (460 us, 2.55 ms, 10 us, 460 us) for a zero; a receiver folds each 10 us
# space away, leaving two pulses per bit.
_KP100_ONE = (3020.0, 460.0)
_KP100_ZERO = (460.0, 3020.0)
_KP100_PREAMBLE = (1000.0, 31720.0)
_ECO_ONE = (1050.0, 370.0)
_ECO_ZERO = (370.0, 1050.0)
#: The ecosavers preamble is one 370 us mark and the long space its four 2.55
#: ms spaces make.  A receiver that drops the 10 us marks between them reports
#: the space a little longer than a fold does, so only its ends are checked.
_ECO_PREAMBLE = (370.0, 8050.0)
_ECO_PREAMBLE_MIN = 7000.0
_KP100_BUTTONS = {2: "up", 8: "down", 4: "stop", 1: "learn"}
_ECO_BUTTONS = {7: 1, 3: 2, 5: 3, 6: 4}


def _silvanchip_frame(
    sequence: list[int], start: int, one: tuple[float, ...], zero: tuple[float, ...]
) -> tuple[int, int, int] | None:
    """Return ``(house, button, position)`` for one silvanchip payload."""
    bits, position = _read_bits(sequence, start, 20, one, zero)
    if bits is None:
        return None
    button_bits, position = _read_bits(sequence, position, 4, one, zero)
    if button_bits is None:
        return None
    return _msb(bits), _msb(button_bits), position


def _silvanchip_start(
    sequence: list[int], start: int, preamble: tuple[float, ...]
) -> int:
    """Return where a silvanchip frame's symbols begin at *start*.

    Both variants open with one mark and a long space built from a dozen 2.55
    ms spaces separated by 10 us marks, so it arrives as one very long space.
    A receiver that drops those 10 us marks instead of folding them loses the
    preamble altogether and the capture starts on the symbols, so a frame may
    also begin there.
    """
    if _match(sequence, start, preamble):
        return start + len(preamble)
    return start


def _silvanchip_eco_start(sequence: list[int], start: int) -> int | None:
    """Return where an ecosavers frame's symbols begin, or None.

    The preamble is required: the eco alphabet is within a third of arctech's,
    so without the preamble an arctech code switch decodes as an ecosavers
    frame.  The KP100 alphabet (one 3.02 ms pulse per bit) is nothing like it,
    which is why that variant may also arrive with the preamble truncated away.
    """
    if start + 1 >= len(sequence):
        return None
    if _close(sequence[start], _ECO_PREAMBLE[0]) and sequence[start + 1] >= _ECO_PREAMBLE_MIN:
        return start + 2
    return None


def decode_silvanchip(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a KingPin KP100 or Ecosavers frame."""
    for start in range(0, len(sequence) - 16):
        frame = _silvanchip_frame(
            sequence,
            _silvanchip_start(sequence, start, _KP100_PREAMBLE),
            _KP100_ONE,
            _KP100_ZERO,
        )
        if frame is not None:
            house, button, position = frame
            method = _KP100_BUTTONS.get(button)
            if method is not None and _fills(sequence, position):
                return _command("silvanchip", "kp100", house, "", method)

        eco_start = _silvanchip_eco_start(sequence, start)
        if eco_start is None:
            continue
        eco = _silvanchip_frame(sequence, eco_start, _ECO_ONE, _ECO_ZERO)
        if eco is None:
            continue
        house, button, position = eco
        unit = _ECO_BUTTONS.get(button & 0x7)
        if unit is None or not _fills(sequence, position):
            continue
        method = "turnon" if button & 0x8 else "turnoff"
        return _command("silvanchip", "ecosavers", house, unit, method)
    return None


# ---------------------------------------------------------------------------
# risingsun — Conrad, Otio, Kjell & Company
# ---------------------------------------------------------------------------

_RS_SELF_ONE = (1200.0, 510.0)
_RS_SELF_ZERO = (510.0, 1200.0)
_RS_CS_ONE = _pulses(b"e..e")
_RS_CS_ZERO = _pulses(b".e.e")
_RS_CS_ON = _pulses(b"e..ee..ee..ee..e")
_RS_CS_OFF = _pulses(b"e..ee..ee..e.e.e")


def _risingsun_tuple(
    sequence: list[int], position: int
) -> tuple[int, int] | None:
    """Read one four-symbol tuple; its value is the position that is ".e.e"."""
    found = None
    for index in range(4):
        if _match(sequence, position + index * 4, _RS_CS_ZERO):
            if found is not None:
                return None
            found = index
    if found is None:
        return None
    for index in range(4):
        if index == found:
            continue
        if not _match(sequence, position + index * 4, _RS_CS_ONE):
            return None
    return found, position + 16


def decode_risingsun_codeswitch(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a risingsun code-switch frame (house 1-4, unit 1-4)."""
    for start in range(0, max(0, len(sequence) - 52) + 1):
        if not _match(sequence, start, _pulses(b".e")):
            continue
        house = _risingsun_tuple(sequence, start + 2)
        if house is None:
            continue
        house_value, position = house
        unit = _risingsun_tuple(sequence, position)
        if unit is None:
            continue
        unit_value, position = unit
        for method, pattern in (("turnon", _RS_CS_ON), ("turnoff", _RS_CS_OFF)):
            if _match(sequence, position, pattern) and _fills(
                sequence, position + len(pattern)
            ):
                return _command(
                    "risingsun", "codeswitch", house_value + 1, unit_value + 1, method
                )
    return None


def decode_risingsun_selflearning(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a risingsun self-learning frame (action table + 25-bit house)."""
    for start in range(0, max(0, len(sequence) - 66) + 1):
        bits, position = _read_bits(
            sequence, start, 33, _RS_SELF_ONE, _RS_SELF_ZERO
        )
        if bits is None:
            continue
        if bits[0:2] != [1, 0] or not _fills(sequence, position):
            continue
        action = "".join(str(bit) for bit in bits[2:8])
        house = _lsb(bits[8:]) + 1
        if not 1 <= house <= 33554432:
            continue
        if action in _RISINGSUN_ON:
            method, unit = "turnon", _RISINGSUN_ON.index(action) + 1
        elif action in _RISINGSUN_OFF:
            method, unit = "turnoff", _RISINGSUN_OFF.index(action) + 1
        else:
            continue
        return _command("risingsun", "selflearning", house, unit, method)
    return None


# ---------------------------------------------------------------------------
# Sensors
# ---------------------------------------------------------------------------

# fineoffset: the Telldus/Nexa temperature-humidity sensor model.  OOK pulse
# width coding -- a mark of 500 us is a 0, 1500 us is a 1, and every mark is
# followed by the same ~1036 us space.  48 bits, twelve nibbles:
#
#   [pre][pre][type][id][id][temp][temp][temp][humi][humi][crc][crc]
#
_FO_SHORT = 500.0
_FO_LONG = 1500.0
_FO_SPACE = 1036.0
_FO_BITS = 48
_FO_MAX_GAP = 5000


def _fineoffset_bits(sequence: list[int], start: int) -> tuple[list[int], int]:
    """Read as many fineoffset bits as the train holds from *start*."""
    bits: list[int] = []
    position = start
    while position + 1 < len(sequence) and len(bits) < _FO_BITS:
        mark = sequence[position]
        if mark > _FO_MAX_GAP:
            break
        if _close(mark, _FO_SHORT):
            bits.append(0)
        elif _close(mark, _FO_LONG):
            bits.append(1)
        else:
            break
        # The space is fixed; a long one ends the burst.
        if sequence[position + 1] > _FO_MAX_GAP:
            position += 1
            break
        position += 2
    return bits, position


def decode_fineoffset(sequence: list[int]) -> dict[str, Any] | None:
    """Decode a fineoffset/Telldus temperature-humidity sensor frame.

    Mirrors telldus-core ``ProtocolFineoffset::decodeData``: the id is the low
    byte of the first five nibbles, the temperature is the next three on a
    tenth-degree scale with a sign bit, and two nibbles of humidity (0xFF means
    the sensor reports temperature only).
    """
    for start in range(0, len(sequence) - 8):
        bits, _position = _fineoffset_bits(sequence, start)
        if len(bits) < _FO_BITS:
            continue
        nibbles = [_msb(bits[index : index + 4]) for index in range(0, 48, 4)]
        if nibbles[0] != 0xF or nibbles[1] != 0xF or nibbles[2] != 0x4:
            continue
        sensor_id = (nibbles[3] << 4) | nibbles[4]
        raw_temp = (nibbles[5] << 8) | (nibbles[6] << 4) | nibbles[7]
        temperature = (raw_temp & 0x7FF) / 10.0
        if raw_temp & 0x800:
            temperature = -temperature
        humidity = (nibbles[8] << 4) | nibbles[9]
        readings: list[tuple[int, str]] = []
        if humidity == 0xFF:
            model = "temperature"
        elif humidity <= 100:
            model = "temperaturehumidity"
            readings.append((2, str(humidity)))
        else:
            continue
        readings.insert(0, (1, f"{temperature:.1f}"))
        return {
            "protocol": "fineoffset",
            "model": model,
            "sensor_id": sensor_id,
            "readings": readings,
        }
    return None


#: Every command decoder, in the order a decoded frame is preferred.  A frame
#: that two protocols describe identically (arctech code switch and waveman
#: send the same ON code) yields the first one, so a remote never auto-adds
#: twice.
_COMMAND_DECODERS: tuple[Callable[[list[int]], dict[str, Any] | None], ...] = (
    decode_everflourish,
    decode_hasta,
    decode_ikea,
    decode_silvanchip,
    decode_x10,
    decode_upm,
    decode_fuhaote,
    decode_brateck,
    decode_risingsun_codeswitch,
    decode_risingsun_selflearning,
    decode_arctech_bell,
    decode_arctech_codeswitch,
    decode_waveman,
    decode_yidong,
    decode_sartano,
)

_SENSOR_DECODERS: tuple[Callable[[list[int]], dict[str, Any] | None], ...] = (
    decode_fineoffset,
)


def _segments(sequence: list[int]) -> list[list[int]]:
    """Split a train into the repeats a transmitter sent.

    A remote repeats its frame a few times and the transport joins the repeats
    with a gap of a few milliseconds; no frame holds a space that long.  Each
    repeat is a whole frame, so decoding them one at a time keeps a decoder
    from matching half of a frame, and a train of repeats longer than a frame
    still gives the decoders something frame-sized to look at.
    """
    segments: list[list[int]] = []
    current: list[int] = []
    for index, value in enumerate(sequence):
        if index % 2 and value >= _REPEAT_GAP_US:
            if len(current) >= _MIN_FRAME_PULSES:
                segments.append(current)
            current = []
            continue
        current.append(value)
    if len(current) >= _MIN_FRAME_PULSES:
        segments.append(current)
    return segments


def _run_decoders(
    attempt: list[int], decoders: tuple[Callable[[list[int]], dict[str, Any] | None], ...]
) -> list[dict[str, Any]]:
    """Run every decoder over one candidate train."""
    decoded: list[dict[str, Any]] = []
    for decoder in decoders:
        try:
            frame = decoder(attempt)
        except Exception:  # noqa: BLE001 - a decoder must never break the listener
            _LOGGER.debug("Decoder %s failed", decoder.__name__, exc_info=True)
            continue
        if frame:
            decoded.append(frame)
    return decoded


def _attempts(sequence: list[int]) -> list[list[int]]:
    """Return the trains worth decoding, best first.

    Repeats come first.  The whole train is the last resort, for frames with a
    space as long as the gap between repeats (a KP100 preamble does that).
    """
    attempts = _segments(sequence)
    if attempts != [sequence]:
        attempts.append(sequence)
    return attempts or [sequence]


def decode_frames(timings: list[int]) -> list[dict[str, Any]]:
    """Decode a received train into every command frame it matches."""
    sequence = to_microseconds(timings)
    if len(sequence) < _MIN_FRAME_PULSES:
        return []
    for attempt in _attempts(sequence):
        decoded = _run_decoders(attempt, _COMMAND_DECODERS)
        if decoded:
            return decoded
    return []


def decode_sensor_frames(timings: list[int]) -> list[dict[str, Any]]:
    """Decode a received train into every sensor reading it matches."""
    sequence = to_microseconds(timings)
    if len(sequence) < _MIN_FRAME_PULSES:
        return []
    decoded: list[dict[str, Any]] = []
    for attempt in _attempts(sequence):
        for frame in _run_decoders(attempt, _SENSOR_DECODERS):
            if frame not in decoded:
                decoded.append(frame)
    return decoded


# ---------------------------------------------------------------------------
# Luxorparts — the one protocol this project transmits without telldus-core
# ---------------------------------------------------------------------------
# telldus-core has no Luxorparts encoder, so this project builds the raw frame
# itself (``const.luxorparts_build_raw_command``): 25 bits on a constant
# period, where a 1 is a short mark and a long space and a 0 a long mark and a
# short space, and the last space of the frame is the pause between repeats
# rather than a data space.  Nothing about that shape can be borrowed from a
# telldus decoder, which is why the receive path had no Luxorparts support at
# all until now.
_LX_MARK_SHORT = (300, 520)    # us — the encoder's 390 us mark
_LX_MARK_LONG = (900, 1400)    # us — the encoder's 1150 us mark
_LX_SPACE_SHORT = (240, 480)   # us — the encoder's 350 us space
_LX_SPACE_LONG = (880, 1400)   # us — the encoder's 1110 us space
_LX_FRAME_BITS = 25
_LX_FRAME_PAUSE = 1500         # us — the pause a frame ends with (at least)


def _lx_in(value: int, bounds: tuple[int, int]) -> bool:
    """Return True when *value* lies inside *bounds*."""
    return bounds[0] <= value <= bounds[1]


def decode_luxorparts(timings: list[int]) -> dict[str, Any] | None:
    """Decode one Luxorparts frame and return its 25-bit code.

    The code is what ``const.luxorparts_build_raw_command()`` shifts left by
    three before transmitting, so ``code << 3`` is the 28-bit value the send
    paths and the generated-code tables speak.

    Returns ``{"protocol": "luxorparts", "code": <25-bit int>}`` or None.
    """
    sequence = to_microseconds(timings)
    need = _LX_FRAME_BITS * 2
    if len(sequence) < need:
        return None
    for start in range(len(sequence) - need + 1):
        code = 0
        position = start
        ok = True
        for bit_index in range(_LX_FRAME_BITS):
            mark = sequence[position]
            if _lx_in(mark, _LX_MARK_SHORT):
                bit = 1
            elif _lx_in(mark, _LX_MARK_LONG):
                bit = 0
            else:
                ok = False
                break
            space = sequence[position + 1] if position + 1 < len(sequence) else 0
            if bit_index == _LX_FRAME_BITS - 1:
                # The last space is the pause between repeats; when the
                # capture stops at the end of the frame there is none.
                if space and space < _LX_FRAME_PAUSE:
                    ok = False
                    break
            elif bit:
                if not _lx_in(space, _LX_SPACE_LONG):
                    ok = False
                    break
            elif not _lx_in(space, _LX_SPACE_SHORT):
                ok = False
                break
            code = (code << 1) | bit
            position += 2
        if ok:
            return {"protocol": "luxorparts", "code": code}
    return None
