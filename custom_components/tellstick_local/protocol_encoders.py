"""Protocol encoders: device parameters to raw OOK pulse trains.

Every encoder here is a port of the telldus-core C++ implementation the Duo
path uses (``service/Protocol*.cpp``), with the telldus *transport* syntax
removed: no leading ``S`` opcode, no trailing ``+`` terminator, no ``P``/``R``
bytes.  What is left is the RF timing train itself -- one byte per pulse or
space, 10 us per unit, polarity implied by position (pulse first).

That makes the output transport-independent: a TellStickNetController puts the
bytes in an ``S`` packet, the Duo wraps them in ``P``/``R``/``S``/``+`` wire
syntax, and a ``radio_frequency`` transmitter gets them converted to signed
microsecond timings by :func:`raw_frame_to_timings`.

No Home Assistant imports live in this module on purpose: it must be importable
(and testable) with plain Python.  ``_encode_net_v1_raw`` is named for its
first consumer, not for a limitation -- it is used by every transport.
"""
from __future__ import annotations

import logging
from typing import Any

_LOGGER = logging.getLogger(__name__)

_SHORT = bytes([24])

_LONG = bytes([127])

_ONE = _SHORT + _LONG + _SHORT + _SHORT

_ZERO = _SHORT + _SHORT + _SHORT + _LONG

_TURNON = 1

_TURNOFF = 2

_DIM = 16

_LEARN = 32

_METHOD_INT: dict[str, int] = {
    "turnon": _TURNON, "turnoff": _TURNOFF, "dim": _DIM,
    "learn": _LEARN, "up": 128, "down": 256, "stop": 512, "bell": 4,
}

_EF_SHORT = bytes([60])    # short pulse timing value (= 600 µs @ 10 µs/unit)

_EF_LONG = bytes([114])    # long pulse timing value  (= 1140 µs @ 10 µs/unit)

_EF_ZERO = _EF_SHORT + _EF_SHORT + _EF_SHORT + _EF_LONG    # bit "0"

_EF_ONE = _EF_SHORT + _EF_LONG + _EF_SHORT + _EF_SHORT     # bit "1"

_EF_ACTION_ON = 15

_EF_ACTION_OFF = 0

_EF_ACTION_LEARN = 10

def _everflourish_checksum(x: int) -> int:
    """Calculate everflourish checksum (Frank Stevenson algorithm).

    Ported from telldus-core ProtocolEverflourish::calculateChecksum() and
    tellstick-server ProtocolEverflourish.calculateChecksum().
    """
    bits = [
        0xF, 0xA, 0x7, 0xE,
        0xF, 0xD, 0x9, 0x1,
        0x1, 0x2, 0x4, 0x8,
        0x3, 0x6, 0xC, 0xB,
    ]
    bit = 1
    res = 0x5

    if (x & 0x3) == 3:
        lo = x & 0x00FF
        hi = x & 0xFF00
        lo += 4
        if lo > 0x100:
            lo = 0x12
        x = lo | hi

    for i in range(16):
        if x & bit:
            res = res ^ bits[i]
        bit = bit << 1
    return res

def _everflourish_pulse_train(house: int, unit1: int, action: int) -> bytes:
    """Build raw everflourish pulse-train bytes.

    Ported from tellstick-server ProtocolEverflourish.stringForMethod().
    The unit parameter is 1-indexed (1–4).

    Signal format:
      [preamble: 8×short] [deviceCode: 16 bits] [checksum: 4 bits]
      [action: 4 bits] [terminator: 4×short]
    """
    return _everflourish_pulse_train_ex(
        house, unit1, action,
        short=60, long=114, invert_bits=False, preamble_prefix=b"",
    )

def _everflourish_pulse_train_ex(
    house: int, unit1: int, action: int,
    *, short: int = 60, long: int = 114,
    invert_bits: bool = False,
    preamble_prefix: bytes = b"",
) -> bytes:
    """Build raw everflourish pulse-train bytes with configurable timing.

    Parameters
    ----------
    short, long : int
        Pulse timing byte values (default 60/114 from tellstick-server).
    invert_bits : bool
        If True, swap the bit-0 and bit-1 pulse patterns.
    preamble_prefix : bytes
        Extra bytes prepended before the 8×short preamble (e.g. ``b'\\xff'``
        sync marker like arctech uses).
    """
    s = bytes([short])
    l = bytes([long])  # noqa: E741 (intentionally lowercase L like telldus source)
    zero = s + s + s + l    # bit "0": sssl
    one = s + l + s + s     # bit "1": slss
    if invert_bits:
        zero, one = one, zero
    bits = [zero, one]

    device_code = (house << 2) | (unit1 - 1)
    checksum = _everflourish_checksum(device_code)

    # Preamble: optional prefix + 8 × short pulse
    code = preamble_prefix + s * 8

    # Device code: 16 bits, MSB first
    for i in range(15, -1, -1):
        code += bits[(device_code >> i) & 0x01]

    # Checksum: 4 bits, MSB first
    for i in range(3, -1, -1):
        code += bits[(checksum >> i) & 0x01]

    # Action: 4 bits, MSB first
    for i in range(3, -1, -1):
        code += bits[(action >> i) & 0x01]

    # Terminator: 4 × short pulse
    code += s * 4

    return code

def _encode_everflourish_command(
    house: Any, unit: Any, method_name: str
) -> bytes | None:
    """Return raw pulse-train bytes for an everflourish UDP 'send' command.

    The TellStick Net/ZNet firmware only accepts raw pulse-train bytes via
    the ``S`` key for non-arctech protocols.  Native protocol dicts are
    silently dropped by the firmware.

    Encoding ported from tellstick-server ProtocolEverflourish.stringForMethod().

    >>> _encode_everflourish_command(100, 1, "turnon") is not None
    True
    >>> _encode_everflourish_command(100, 1, "turnoff") is not None
    True
    >>> _encode_everflourish_command(100, 1, "learn") is not None
    True
    >>> _encode_everflourish_command(100, 1, "dim") is None
    True
    >>> len(_encode_everflourish_command(0, 1, "turnon"))
    108
    """
    action_map = {
        "turnon": _EF_ACTION_ON,
        "turnoff": _EF_ACTION_OFF,
        "learn": _EF_ACTION_LEARN,
    }
    action = action_map.get(method_name)
    if action is None:
        return None
    try:
        house_int = max(0, min(16383, int(house)))
    except (TypeError, ValueError):
        _LOGGER.warning("Everflourish: non-integer house %r", house)
        return None
    try:
        unit1 = max(1, min(4, int(unit)))
    except (TypeError, ValueError):
        unit1 = 1
    return _everflourish_pulse_train(house_int, unit1, action)

def _everflourish_pulse_train_ex_preamble(
    house: int, unit1: int, action: int,
    *, preamble_count: int = 8,
    short: int = 60, long: int = 114,
) -> bytes:
    """Build raw everflourish pulse-train bytes with custom preamble length.

    Same as ``_everflourish_pulse_train_ex`` but allows overriding the
    preamble length (number of short pulses).  Standard is 8.
    """
    s = bytes([short])
    l = bytes([long])  # noqa: E741
    zero = s + s + s + l
    one = s + l + s + s
    bits = [zero, one]

    device_code = (house << 2) | (unit1 - 1)
    checksum = _everflourish_checksum(device_code)

    # Preamble: preamble_count × short pulse
    code = s * preamble_count

    # Device code: 16 bits, MSB first
    for i in range(15, -1, -1):
        code += bits[(device_code >> i) & 0x01]

    # Checksum: 4 bits, MSB first
    for i in range(3, -1, -1):
        code += bits[(checksum >> i) & 0x01]

    # Action: 4 bits, MSB first
    for i in range(3, -1, -1):
        code += bits[(action >> i) & 0x01]

    # Terminator: 4 × short pulse
    code += s * 4

    return code

_NEXA_TUPLE_ONE = b"$kk$"

_NEXA_TUPLE_ZERO = b"$k$k"

def _pulse_int(value: Any, default: int = 0) -> int:
    """Best-effort int conversion for house/unit/level values."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

def _s_only(
    pulses: bytes | None, max_bytes: int | None = None, **extra: Any
) -> dict[str, Any] | None:
    """Wrap a raw train in send arguments.

    ``max_bytes`` is the *transport's* payload limit, not an encoder property:
    the Net v1 firmware caps a packet at 199 bytes, a radio_frequency
    transmitter may accept far more, so the caller decides.  ``None`` means
    "no check here" and is what the encoder itself uses.
    """
    if not pulses:
        return None
    if max_bytes is not None and len(pulses) > max_bytes:
        _LOGGER.warning(
            "Raw frame is %d bytes (transport limit %d); refusing to send",
            len(pulses), max_bytes,
        )
        return None
    return dict(S=pulses, **extra)

def _nexa_tuple(value: int) -> bytes:
    """Port of ProtocolNexa::getCodeSwitchTuple (4 bits, LSB first)."""
    out = b""
    for _ in range(4):
        out += _NEXA_TUPLE_ONE if value & 1 else _NEXA_TUPLE_ZERO
        value >>= 1
    return out

def _arctech_selflearning_train(
    house: int, unit0: int, method_name: str, param: Any = None
) -> bytes | None:
    """Raw arctech selflearning train (molobrakos nexa.encode, hardware-proven)."""
    code = _SHORT + bytes([255])
    for i in range(25, -1, -1):
        code += _ONE if house & (1 << i) else _ZERO
    code += _ZERO                                    # group bit = 0
    if method_name == "dim":
        code += _SHORT + _SHORT + _SHORT + _SHORT    # dim indicator
        level = max(0, min(255, _pulse_int(param, 255))) // 16
    elif method_name == "turnoff":
        code += _ZERO
        level = 0
    elif method_name in ("turnon", "bell", "learn"):
        # LEARN is a plain ON frame in telldus-core (ProtocolNexa).
        code += _ONE
        level = 0
    else:
        return None
    for i in range(3, -1, -1):
        code += _ONE if unit0 & (1 << i) else _ZERO
    if method_name == "dim":
        for i in range(3, -1, -1):
            code += _ONE if level & (1 << i) else _ZERO
    return code + _SHORT

def _arctech_codeswitch_train(
    house: Any, unit: Any, method_name: str, *, bell: bool = False
) -> bytes | None:
    """Raw arctech code-switch (and bell) train — ProtocolNexa."""
    house_str = str(house or "").strip().upper()
    if not house_str or not house_str[0].isalpha():
        return None
    int_house = max(0, min(15, ord(house_str[0]) - ord("A")))
    if bell:
        unit_seven = _nexa_tuple(7)
        return (
            _nexa_tuple(int_house) + _nexa_tuple(int_house)
            + unit_seven + unit_seven
            + b"$kk$$kk$$kk$$kk$$k"
        )
    unit0 = max(0, min(15, _pulse_int(unit, 1) - 1))
    code = _nexa_tuple(int_house) + _nexa_tuple(unit0)
    if method_name == "turnon":
        code += b"$k$k$kk$$kk$$kk$$k"
    elif method_name == "turnoff":
        code += b"$k$k$kk$$kk$$k$k$k"
    else:
        return None
    return code

def _waveman_train(house: Any, unit: Any, method_name: str) -> bytes | None:
    """Raw waveman train — ProtocolWaveman (arctech framing, own OFF code).

    ON reuses ProtocolArctech::getStringCodeSwitch; ProtocolWaveman overrides
    only getOffCode() with nine short pairs.
    """
    house_str = str(house or "").strip().upper()
    if not house_str or not house_str[0].isalpha():
        return None
    int_house = max(0, min(15, ord(house_str[0]) - ord("A")))
    unit0 = max(0, min(15, _pulse_int(unit, 1) - 1))
    code = _nexa_tuple(int_house) + _nexa_tuple(unit0)
    if method_name == "turnon":
        return code + b"$k$k$kk$$kk$$kk$$k"
    if method_name == "turnoff":
        return code + b"$k" * 9
    return None

def _sartano_train(code_str: str, method_name: str) -> bytes | None:
    """Raw sartano train — ProtocolSartano::getStringForCode."""
    if not code_str or any(ch not in "01" for ch in code_str):
        return None
    out = b""
    for ch in code_str:
        out += b"$k$k" if ch == "1" else b"$kk$"
    if method_name == "turnon":
        out += b"$k$k$kk$$k"
    elif method_name == "turnoff":
        out += b"$kk$$k$k$k"
    else:
        return None
    return out

def _yidong_train(unit: Any, method_name: str) -> bytes | None:
    """Raw yidong (Goobay) train — ProtocolYidong, sartano framing."""
    patterns = {1: "0010", 2: "0001", 3: "0100", 4: "1000"}
    unit1 = max(1, min(4, _pulse_int(unit, 1)))
    return _sartano_train("111" + patterns[unit1] + "110", method_name)

def _upm_train(house: Any, unit: Any, method_name: str) -> bytes | None:
    """Raw upm train — ProtocolUpm::getStringForMethod."""
    b1, b0, start = b"~;", b";~", b";"
    code = _pulse_int(house)
    house_part = b""
    for _ in range(12):
        house_part = (b1 if code & 1 else b0) + house_part
        code >>= 1
    if method_name in ("turnon", "learn"):
        cmd = 2
    elif method_name == "turnoff":
        cmd = 0
    else:
        return None
    cmd = (cmd << 2) + max(0, min(3, _pulse_int(unit, 1) - 1))

    out = start + house_part
    check1 = check2 = 0
    for i in range(6):
        if cmd & 1:
            if i % 2 == 0:
                check1 += 1
            else:
                check2 += 1
            out += b1
        else:
            out += b0
        cmd >>= 1
    out += b0 if check1 % 2 == 0 else b1
    out += b0 if check2 % 2 == 0 else b1
    return out

def _fuhaote_train(code_str: str, method_name: str) -> bytes | None:
    """Raw fuhaote (HQ) train — ProtocolFuhaote::getStringForMethod."""
    if not code_str or len(code_str) < 10 or any(
        ch not in "01" for ch in code_str[:10]
    ):
        return None
    b0 = bytes([19, 58, 58, 19])          # S L L S
    b1 = bytes([58, 19, 58, 19])          # L S L S
    unit_one = bytes([19, 58, 19, 58])    # S L S L
    out = b""
    for ch in code_str[:5]:
        out += b0 if ch == "0" else b1
    for ch in code_str[5:10]:
        out += b0 if ch == "0" else unit_one
    if method_name == "turnon":
        out += bytes([19, 58, 58, 19, 19, 58, 19, 58])
    elif method_name == "turnoff":
        out += bytes([19, 58, 19, 58, 19, 58, 58, 19])
    else:
        return None
    out += bytes([19])
    return out

def _brateck_train(house: Any, method_name: str) -> bytes | None:
    """Raw brateck train — ProtocolBrateck::getStringForMethod."""
    house_str = str(house or "")
    if not house_str:
        return None
    s, l = ord("!"), ord("V")
    b1 = bytes([l, s, l, s])
    bx = bytes([s, l, l, s])
    b0 = bytes([s, l, s, l])
    up = bytes([l, s, l, s, s, l, s, l, s, l, s, l, s, l, s, l, s])
    stop = bytes([s, l, s, l, l, s, l, s, s, l, s, l, s, l, s, l, s])
    down = bytes([s, l, s, l, s, l, s, l, s, l, s, l, l, s, l, s, s])
    out = b""
    for ch in house_str:
        if ch == "1":
            out = b1 + out
        elif ch == "-":
            out = bx + out
        elif ch == "0":
            out = b0 + out
    if method_name == "up":
        return out + up
    if method_name == "down":
        return out + down
    if method_name == "stop":
        return out + stop
    return None

_RISINGSUN_ON = (
    "110110", "001110", "100110", "010110",
    "111001", "000101", "101001", "011001",
    "110000", "001000", "100000", "010000",
    "111100", "000010", "101100", "011100",
)

_RISINGSUN_OFF = (
    "111110", "000001", "101110", "011110",
    "110101", "001101", "100101", "010101",
    "111000", "000100", "101000", "011000",
    "110010", "001010", "100010", "010010",
)

def _risingsun_selflearning_train(
    house: Any, unit: Any, method_name: str
) -> bytes | None:
    """Raw risingsun selflearning train — ProtocolRisingSun."""
    int_house = max(0, min(33554431, _pulse_int(house, 1) - 1))
    int_code = max(0, min(15, _pulse_int(unit, 1) - 1))
    if method_name in ("turnon", "learn"):
        bits = "10" + _RISINGSUN_ON[int_code]
    elif method_name == "turnoff":
        bits = "10" + _RISINGSUN_OFF[int_code]
    else:
        return None
    for _ in range(25):
        bits += "1" if int_house & 1 else "0"
        int_house >>= 1
    out = b""
    for ch in bits:
        out += bytes([120, 51]) if ch == "1" else bytes([51, 120])
    return out

def _risingsun_codeswitch_train(
    house: Any, unit: Any, method_name: str
) -> bytes | None:
    """Raw risingsun code-switch train — ProtocolRisingSun."""
    int_house = max(0, min(3, _pulse_int(house, 1) - 1))
    int_unit = max(0, min(3, _pulse_int(unit, 1) - 1))

    def _tuple(value: int) -> str:
        return "".join(".e.e" if i == value else "e..e" for i in range(4))

    out = ".e" + _tuple(int_house) + _tuple(int_unit)
    if method_name == "turnon":
        out += "e..ee..ee..ee..e"
    elif method_name == "turnoff":
        out += "e..ee..ee..e.e.e"
    else:
        return None
    return out.encode("ascii")

# House table used by the X10 encoder (ProtocolX10::stringForMethod order).
_X10_HOUSES = (6, 0xE, 2, 0xA, 1, 9, 5, 0xD, 7, 0xF, 3, 0xB, 0, 8, 4, 0xC)


def _x10_train(
house: Any, unit: Any, method_name: str) -> bytes | None:
    """Raw X10 train — ProtocolX10::getStringForMethod."""
    house_str = str(house or "").strip().upper()
    if not house_str or not house_str[0].isalpha():
        return None
    idx = max(0, min(15, ord(house_str[0]) - ord("A")))
    int_house = _X10_HOUSES[idx]
    int_code = max(0, min(15, _pulse_int(unit, 1) - 1))
    b0 = bytes([59, 59])
    b1 = bytes([59, 169])
    out = bytearray([255, 1, 255, 1, 255, 1, 100, 255, 1, 180])
    comp = bytearray()

    def _bit(value: int) -> None:
        if value:
            out.extend(b1)
            comp.extend(b0)
        else:
            out.extend(b0)
            comp.extend(b1)

    for _ in range(4):
        _bit(int_house & 1)
        int_house >>= 1
    _bit(0)
    _bit(1 if int_code >= 8 else 0)
    _bit(0)
    _bit(0)
    out.extend(comp)
    comp.clear()
    _bit(0)
    _bit((int_code >> 2) & 1)
    if method_name == "turnon":
        _bit(0)
    elif method_name == "turnoff":
        _bit(1)
    else:
        return None
    _bit(int_code & 1)
    _bit((int_code >> 1) & 1)
    for _ in range(3):
        _bit(0)
    out.extend(comp)
    out.append(59)
    return bytes(out)

def _hasta_byte_v1(byte: int) -> bytes:
    out = b""
    for _ in range(8):
        out += b"\x21\x11" if byte & 1 else b"\x11\x21"
        byte >>= 1
    return out

def _hasta_byte_v2(byte: int) -> bytes:
    out = b""
    for _ in range(8):
        out += b"\x3f\x23" if byte & 1 else b"\x23\x3f"
        byte >>= 1
    return out

def _hasta_train(
    model: str, house: Any, unit: Any, method_name: str
) -> tuple[bytes, dict[str, Any]] | None:
    """Raw hasta train — ProtocolHasta (v1 and selflearningv2)."""
    house_i = max(1, min(65536, _pulse_int(house, 1)))
    unit1 = max(1, min(15, _pulse_int(unit, 1)))
    byte = unit1 & 0x0F

    if model == "selflearningv2":
        if method_name == "up":
            byte |= 0xC0
        elif method_name == "down":
            byte |= 0x10
        elif method_name == "stop":
            byte |= 0x50
        elif method_name == "learn":
            byte |= 0x40
        else:
            return None
        total = ((house_i >> 8) & 0xFF) + (house_i & 0xFF) + byte + 0x01
        checksum = ((total // 256 + 1) * 256 + 1) - total
        out = (
            b"\xf5\x01\xf5\xf5\x3f\x01\x3f\x01\x23\x23"
            + _hasta_byte_v2((house_i >> 8) & 0xFF)
            + _hasta_byte_v2(house_i & 0xFF)
            + _hasta_byte_v2(byte)
            + _hasta_byte_v2(0x01)
            + _hasta_byte_v2(checksum)
            + b"\x3f\x23"
        )
        # No P/R: telldus-core's hasta string carries none, so the Duo
        # transmits with the hardware defaults.  Match that exactly.
        return out, {}

    if method_name == "up":
        byte |= 0x00
    elif method_name == "down":
        byte |= 0x10
    elif method_name == "stop":
        byte |= 0x50
    elif method_name == "learn":
        byte |= 0x40
    else:
        return None
    out = (
        b"\xa4\x01\xa4\x01\xa4\xa4"
        + _hasta_byte_v1(house_i & 0xFF)
        + _hasta_byte_v1((house_i >> 8) & 0xFF)
        + _hasta_byte_v1(byte)
        + _hasta_byte_v1(0x00)
        + _hasta_byte_v1(0x00)
    )
    return out[:-1], {}

def _ikea_train(
    house: Any, unit: Any, method_name: str, param: Any = None
) -> bytes | None:
    """Raw IKEA Koppla train — ProtocolIkea::getStringForMethod."""
    system = max(1, min(16, _pulse_int(house, 1))) - 1
    units_str = str(unit or "")
    if not units_str:
        return None
    int_units = 0
    try:
        for token in units_str.split(","):
            int_unit = int(token.strip())
            if int_unit == 10:
                int_unit = 0
            int_units |= 1 << (9 - int_unit)
    except (TypeError, ValueError):
        return None

    if method_name == "turnon":
        level = 255
    elif method_name == "turnoff":
        level = 0
    elif method_name == "dim":
        level = max(0, min(255, _pulse_int(param, 255)))
    else:
        return None

    b1 = bytes([84, 84])
    b0 = bytes([170])
    out = b"\x54" * 6 + b"\xaa"

    int_code = (system << 10) | int_units
    checksum1 = checksum2 = 0
    for i in range(13, -1, -1):
        if (int_code >> i) & 1:
            out += b1
            if i % 2 == 0:
                checksum2 += 1
            else:
                checksum1 += 1
        else:
            out += b0
    out += b1 if checksum1 % 2 == 0 else b0
    out += b1 if checksum2 % 2 == 0 else b0

    if level <= 12:
        int_level = 10
    elif level <= 37:
        int_level = 1
    elif level <= 62:
        int_level = 2
    elif level <= 87:
        int_level = 3
    elif level <= 112:
        int_level = 4
    elif level <= 137:
        int_level = 5
    elif level <= 162:
        int_level = 6
    elif level <= 187:
        int_level = 7
    elif level <= 212:
        int_level = 8
    elif level <= 237:
        int_level = 9
    else:
        int_level = 0

    int_code = int_level | (1 << 4)  # instant fade
    checksum1 = checksum2 = 0
    for i in range(6):
        if (int_code >> i) & 1:
            out += b1
            if i % 2 == 0:
                checksum1 += 1
            else:
                checksum2 += 1
        else:
            out += b0
    out += b1 if checksum1 % 2 == 0 else b0
    out += b1 if checksum2 % 2 == 0 else b0
    return out

def _silvanchip_train(
    model: str, house: Any, unit: Any, method_name: str
) -> bytes | None:
    """Raw silvanchip train — ProtocolSilvanChip (kp100/ecosavers)."""
    house_i = max(1, min(1048575, _pulse_int(house, 1)))
    if model == "kp100":
        preamble = bytes([100] + [255, 1] * 12 + [100])
        one = b"\xff\x01\x2e\x2e"
        zero = b"\x2e\xff\x01\x2e"
        buttons = {"up": 2, "down": 8, "stop": 4, "learn": 1}
        button = buttons.get(method_name)
        if button is None:
            return None
    elif model == "ecosavers":
        preamble = bytes([0x25, 255, 1, 255, 1, 255, 1, 255, 1, 0x25])
        one = b"\x69\x25"
        zero = b"\x25\x69"
        buttons = {1: 7, 2: 3, 3: 5, 4: 6}
        unit1 = max(1, min(4, _pulse_int(unit, 1)))
        button = buttons[unit1]
        if method_name in ("turnon", "learn"):
            button |= 8
        elif method_name != "turnoff":
            return None
    else:
        return None

    out = preamble
    for i in range(19, -1, -1):
        out += one if house_i & (1 << i) else zero
    for i in range(3, -1, -1):
        out += one if button & (1 << i) else zero
    return out + zero

def _encode_net_v1_raw(
    protocol: str,
    model: str,
    house: Any,
    unit: Any,
    method_name: str,
    param: Any = None,
) -> dict[str, Any] | None:
    """Return S-only (plus R/P) send arguments for a TellStick Net v1.

    None means "no raw encoder for this protocol/model/method" — the caller
    then falls back to the firmware-dict path.
    """
    protocol = (protocol or "").lower()
    model = (model or "").lower()

    if protocol == "arctech":
        if model == "codeswitch":
            return _s_only(_arctech_codeswitch_train(house, unit, method_name))
        if model == "bell":
            return _s_only(_arctech_codeswitch_train(house, unit, method_name, bell=True))
        house_i = _pulse_int(house, -1)
        if house_i < 0:
            return None
        unit0 = max(0, _pulse_int(unit, 1) - 1)
        return _s_only(_arctech_selflearning_train(house_i, unit0, method_name, param))

    if protocol == "comen":
        house_i = _pulse_int(house, -1)
        if house_i < 0:
            return None
        unit0 = max(0, _pulse_int(unit, 1) - 1)
        return _s_only(
            _arctech_selflearning_train((house_i << 2) + 2, unit0, method_name, param)
        )

    if protocol == "everflourish":
        return _s_only(_encode_everflourish_command(house, unit, method_name))

    if protocol == "sartano":
        return _s_only(_sartano_train(str(house or "").strip(), method_name))

    if protocol == "yidong":
        return _s_only(_yidong_train(unit, method_name))

    if protocol in ("waveman",):
        return _s_only(_waveman_train(house, unit, method_name))

    if protocol == "upm":
        return _s_only(_upm_train(house, unit, method_name))

    if protocol == "fuhaote":
        return _s_only(_fuhaote_train(str(house or "").strip(), method_name))

    if protocol == "brateck":
        return _s_only(_brateck_train(house, method_name))

    if protocol == "risingsun":
        if "selflearning" in model:
            pulses = _risingsun_selflearning_train(house, unit, method_name)
            if pulses is None:
                return None
            if method_name == "learn":
                return _s_only(pulses, P=5, R=50)
            return _s_only(pulses, P=5)
        return _s_only(_risingsun_codeswitch_train(house, unit, method_name))

    if protocol == "x10":
        return _s_only(_x10_train(house, unit, method_name))

    if protocol == "hasta":
        result = _hasta_train(model, house, unit, method_name)
        if result is None:
            return None
        pulses, extra = result
        return _s_only(pulses, **extra)

    if protocol == "ikea":
        return _s_only(_ikea_train(house, unit, method_name, param))

    if protocol == "silvanchip":
        return _s_only(_silvanchip_train(model, house, unit, method_name))

    return None

# ---------------------------------------------------------------------------
# Transport-independent helpers
# ---------------------------------------------------------------------------

_RF_TICK_US = 10


def raw_frame_to_timings(pulses: bytes) -> list[int]:
    """Convert a pulse-train byte frame to signed microsecond timings.

    Inverse of ``const.timings_to_tellstick_bytes``: byte values are 10 us
    ticks and polarity is positional (pulse first, alternating), so the sign
    is reconstructed here.

    This is what lets the same encoder feed a ``radio_frequency`` transmitter,
    which wants Flipper-style ``[+mark, -space, ...]`` timings rather than
    firmware tick bytes.
    """
    out: list[int] = []
    for index, tick in enumerate(pulses):
        us = int(tick) * _RF_TICK_US
        out.append(us if index % 2 == 0 else -us)
    return out


def encode_command(
    protocol: str,
    model: str,
    house: Any,
    unit: Any,
    method_name: str,
    param: Any = None,
) -> dict[str, Any] | None:
    """Return ``{"S": pulses[, "R": repeats, "P": pause_ms]}`` or None.

    Same result the Net v1 path consumes, exposed for transports that also want
    the per-protocol repeat/pause hints (``risingsun`` learn asks for P=5 R=50).

    Stored devices carry the catalog model with its vendor suffix
    (``codeswitch:proove``), while the encoders dispatch on the base model
    (``codeswitch``).  The Net path strips it before encoding; doing it here
    too keeps every transport honest.
    """
    base_model = str(model or "").split(":")[0]
    return _encode_net_v1_raw(
        protocol, base_model, house, unit, method_name, param
    )


def event_to_timings(
    protocol: str,
    model: str,
    house: Any,
    unit: Any,
    method_name: str,
    param: Any = None,
) -> list[int] | None:
    """Re-encode a decoded receive event into OOK timings.

    Home Assistant's ``radio_frequency`` receiver contract wants raw timings,
    but telldusd (Duo) and the Net firmware hand us an *interpreted* event
    (protocol/model/house/unit/method), never the pulse train.  This turns that
    event back into timings with the same encoder that would send it, so a
    consumer integration gets a usable signal for every protocol we can encode.

    The result is our encoding of the code, not a capture of what was on air:
    the timings are correct for the protocol, but they are not measured.

    Returns None when the protocol has no encoder or the event lacks the
    parameters that encoder needs.
    """
    encoded = encode_command(protocol, model, house, unit, method_name, param)
    if not encoded:
        return None
    frame = encoded.get("S")
    if not frame:
        return None
    return raw_frame_to_timings(frame)


def encode_raw_pulses(
    protocol: str,
    model: str,
    house: Any,
    unit: Any,
    method_name: str,
    param: Any = None,
) -> bytes | None:
    """Return the pulse train for one command, or None if unsupported."""
    result = _encode_net_v1_raw(protocol, model, house, unit, method_name, param)
    if result is None:
        return None
    return result.get("S")
