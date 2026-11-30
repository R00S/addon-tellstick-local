"""Parse RF code text into OOK timings.

Two shapes are accepted:

* a Flipper Zero ``.sub`` file (one or more ``RAW_Data:`` lines, which is what
  ``rf-protocols`` ships in its ``codes/`` directory), and
* a bare list of signed microsecond durations copied from a capture.

Flipper stores levels with a sign and may start on either level.  The rest of
this integration speaks "alternating durations, positive = mark", so the result
is normalised: leading/trailing spaces are trimmed, zeros dropped, and the whole
list is flipped if it starts on a space.

Only RAW (OOK) files are useful here.  A ``.sub`` that uses a named protocol
(Princeton/Keeloq/…) carries no timings and is rejected with a clear message,
because replaying it would mean porting a decoder, not importing a code.
"""

from __future__ import annotations

import re

_RAW_DATA = re.compile(r"^\s*RAW_Data\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
_HEADER = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_ ]*)\s*:", re.MULTILINE)
_NUMBER = re.compile(r"-?\d+")


def parse_raw_timings(text: str) -> list[int]:
    """Return alternating µs timings (positive = mark) from *text*.

    Args:
        text: ``.sub`` file contents or a whitespace-separated list of
            signed microsecond values.

    Raises:
        ValueError: no numbers, or a ``.sub`` without ``RAW_Data``.
    """
    if not text or not text.strip():
        raise ValueError("no code supplied")

    values: list[int] = []
    if _RAW_DATA.search(text):
        for line in text.splitlines():
            match = _RAW_DATA.match(line)
            if match:
                values.extend(int(v) for v in _NUMBER.findall(match.group(1)))
    else:
        if "Protocol" in text and "RAW_Data" not in text:
            raise ValueError("this .sub has no RAW_Data (not a raw OOK code)")
        values = [int(v) for v in _NUMBER.findall(text)]

    values = [v for v in values if v != 0]
    if len(values) < 6:
        raise ValueError("the code is too short to replay")

    # Flipper may begin on a space; our encoders always begin on a mark.
    if values[0] < 0:
        values = [-v for v in values]
    if values[0] < 0:  # pragma: no cover - defensive
        raise ValueError("the code has no leading pulse")

    # A trailing space would be sent as a pulse by the frame builder.
    if values[-1] < 0:
        values.pop()
    if len(values) < 6:
        raise ValueError("the code is too short to replay")
    return values

