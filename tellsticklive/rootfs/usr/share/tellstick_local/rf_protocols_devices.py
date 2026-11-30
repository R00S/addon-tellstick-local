"""``rf-protocols`` encoders exposed as devices.

Why only these protocols
------------------------
A protocol is *not* ported here when Home Assistant already has a
``radio_frequency`` consumer integration for it: those users install that
integration and point it at this hub's transmitter entity.  That currently
excludes:

* **Somfy RTS** — ``somfy-rts`` (HACS, CC1101/ESPHome RF proxy),
* **KAKU / KlikAanKlikUit** — the core KlikAanKlikUit integration,
* **Novy Cooker Hood** and **Honeywell String Lights** — core integrations.

What is left are protocols with no HA consumer: EV1527, PT2262, Hörmann HSM,
Marantec and Pilota Casa.  All are fixed-code (no rolling counter), which is
why they need no extra state.  CAME is deliberately absent: ``rf-protocols``
4.3.0 (the version Home Assistant ships) has no ``came`` module yet.

Hardware
--------
Every frame here contains a sync element far longer than 2550 µs (an 8.5 ms
space for EV1527, 10.8 ms for PT2262, a 12 ms mark for Hörmann, a 10 ms space
for Marantec, 6.6 ms for Pilota Casa).  A TellStick raw frame cannot express
that: :func:`_timing_ticks` splits long durations into 2550 µs chunks joined by
a 10 µs seam, which breaks the sync.  So these devices are only offered on an
``rf`` backend (ESPHome CC1101, Broadlink RM4 Pro, another
``radio_frequency`` transmitter) where the integration can pass true timings.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

RF_PROTOCOL_DEVICE = "rf_protocols"
RF_PROTOCOL_UID_PREFIX = "rfp_"
RF_PROTOCOL_FREQUENCY = 433_920_000


@dataclass(frozen=True)
class FieldSpec:
    """One numeric/string input of a protocol."""

    key: str
    label: str
    kind: str = "int"  # int | str | choice
    default: Any = 0
    minimum: int | None = None
    maximum: int | None = None
    choices: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        """Return the plain dict the config flow builds a schema from."""
        return {
            "key": self.key,
            "label": self.label,
            "kind": self.kind,
            "default": self.default,
            "min": self.minimum,
            "max": self.maximum,
            "choices": self.choices,
        }


@dataclass(frozen=True)
class ProtocolSpec:
    """A protocol this integration can encode for an RF transmitter."""

    key: str
    label: str
    description: str
    on_fields: tuple[FieldSpec, ...] = ()
    off_fields: tuple[FieldSpec, ...] = ()
    impulse: bool = False
    """True when the remote has one button and ON/OFF send the same frame."""


PROTOCOL_SPECS: dict[str, ProtocolSpec] = {
    "ev1527": ProtocolSpec(
        key="ev1527",
        label="EV1527 / RT1527 (self-learning sockets, 24-bit)",
        description=(
            "20-bit device ID plus a 4-bit button. The button data usually has "
            "one value per ON button and another per OFF button."
        ),
        on_fields=(
            FieldSpec("device_id", "Device ID (20-bit, 0–1048575)", "int", 0, 0, (1 << 20) - 1),
            FieldSpec("data", "ON data / button (0–15)", "int", 1, 0, 15),
            FieldSpec("timebase_us", "Time base (µs)", "int", 275, 150, 600),
        ),
        off_fields=(FieldSpec("data", "OFF data / button (0–15)", "int", 2, 0, 15),),
    ),
    "pt2262": ProtocolSpec(
        key="pt2262",
        label="PT2262 / HX2262 (tri-state sockets and remotes)",
        description=(
            "Twelve symbols, each 0, 1 or F (floating), e.g. 0FFF0F0F0F0F. "
            "X is accepted as an alias of a short/short symbol."
        ),
        on_fields=(
            FieldSpec("data", "ON code (12 symbols: 0 1 F X)", "str", "0FFF0F0F0F0F"),
            FieldSpec("timebase_us", "Time base (µs)", "int", 350, 150, 800),
            FieldSpec("repeat_count", "Frames per press", "int", 5, 1, 30),
        ),
        off_fields=(FieldSpec("data", "OFF code (12 symbols)", "str", "1FFF0F0F0F0F"),),
    ),
    "hormann": ProtocolSpec(
        key="hormann",
        label="Hörmann HSM fixed-code garage remote (44-bit)",
        description=(
            "Blue-button HSM/HS remotes at 433.92 MHz (HS4, HSM4, HSE2). "
            "BiSecur (BS) rolling-code remotes are not supported."
        ),
        impulse=True,
        on_fields=(FieldSpec("code", "Code (44-bit)", "int", 0, 0, (1 << 44) - 1),),
    ),
    "marantec": ProtocolSpec(
        key="marantec",
        label="Marantec fixed-code garage remote (49-bit)",
        description=(
            "Static-code Marantec remotes at 433.92 MHz. Rolling-code Marantec "
            "and Marantec24 cloners are not supported."
        ),
        impulse=True,
        on_fields=(FieldSpec("code", "Code (49-bit)", "int", 0, 0, (1 << 49) - 1),),
    ),
    "pilota_casa": ProtocolSpec(
        key="pilota_casa",
        label="Pilota Casa remote (32-bit PWM, groups/channels)",
        description=(
            "Group 1–4, channel 1–3, or 0/0 for the 'all' button. "
            "ON and OFF are encoded by the protocol itself."
        ),
        on_fields=(
            FieldSpec("id", "Device ID (0–65535)", "int", 0, 0, (1 << 16) - 1),
            FieldSpec("group", "Group (0–4, 0 = all)", "int", 1, 0, 4),
            FieldSpec("channel", "Channel (0–3, 0 = all)", "int", 1, 0, 3),
        ),
    ),
}


def protocol_label(key: str) -> str:
    """Return the user-facing label of *key*."""
    spec = PROTOCOL_SPECS.get(key)
    return spec.label if spec else key


def default_params(spec: ProtocolSpec) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return ``(on, off)`` defaults for *spec*."""
    on = {f.key: f.default for f in spec.on_fields}
    off = {f.key: f.default for f in spec.off_fields}
    return on, off


def _require_int(value: Any, field_spec: FieldSpec) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError) as err:
        raise ValueError(f"{field_spec.label} must be a number") from err
    if field_spec.minimum is not None and number < field_spec.minimum:
        raise ValueError(f"{field_spec.label} is below {field_spec.minimum}")
    if field_spec.maximum is not None and number > field_spec.maximum:
        raise ValueError(f"{field_spec.label} is above {field_spec.maximum}")
    return number


def clean_params(
    key: str, on_input: dict[str, Any], off_input: dict[str, Any] | None
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """Validate and normalise form input for *key*.

    Returns ``(on, off)`` with numeric fields as ``int`` and no unknown keys.
    An empty OFF mapping means "this device has no separate OFF code".
    """
    spec = PROTOCOL_SPECS[key]

    def _clean(fields: tuple[FieldSpec, ...], values: dict[str, Any]) -> dict[str, Any]:
        cleaned: dict[str, Any] = {}
        for f in fields:
            if f.key not in values:
                continue
            raw = values[f.key]
            if f.kind == "int":
                cleaned[f.key] = _require_int(raw, f)
            elif f.kind == "choice":
                text = str(raw)
                if f.choices and text not in f.choices:
                    raise ValueError(f"{f.label} must be one of {', '.join(f.choices)}")
                cleaned[f.key] = text
            else:
                text = str(raw).strip().upper()
                if not text:
                    raise ValueError(f"{f.label} is required")
                cleaned[f.key] = text
        return cleaned

    on = _clean(spec.on_fields, on_input)
    off = _clean(spec.off_fields, off_input or {}) if spec.off_fields else None
    return on, off


def build_command(
    key: str,
    on: dict[str, Any],
    off: dict[str, Any] | None,
    *,
    turn_on: bool,
) -> Any:
    """Build the ``rf_protocols`` command for one action.

    Raises:
        ValueError: unknown protocol or a combination the encoder rejects.
    """
    try:
        from rf_protocols.commands.ev1527 import EV1527Command
        from rf_protocols.commands.hormann import HormannCommand
        from rf_protocols.commands.marantec import MarantecCommand
        from rf_protocols.commands.pilota_casa import PilotaCasaCommand
        from rf_protocols.commands.pt2262 import PT2262Command
    except ImportError as err:  # pragma: no cover - old HA without rf_protocols
        raise ValueError(
            "This Home Assistant version has no rf-protocols library"
        ) from err

    if key == "ev1527":
        data = on
        if not turn_on and off:
            data = {**on, **off}
        return EV1527Command(
            device_id=int(data.get("device_id", 0)),
            data=int(data.get("data", 0)),
            timebase_us=int(on.get("timebase_us", 275)),
            frequency=RF_PROTOCOL_FREQUENCY,
        )
    if key == "pt2262":
        data = on if turn_on or not off else {**on, **off}
        return PT2262Command(
            data=str(data.get("data", "")),
            timebase_us=int(on.get("timebase_us", 350)),
            repeat_count=int(on.get("repeat_count", 5)),
            frequency=RF_PROTOCOL_FREQUENCY,
        )
    if key == "hormann":
        return HormannCommand(
            code=int(on.get("code", 0)),
            frequency=RF_PROTOCOL_FREQUENCY,
        )
    if key == "marantec":
        return MarantecCommand(
            code=int(on.get("code", 0)),
            frequency=RF_PROTOCOL_FREQUENCY,
        )
    if key == "pilota_casa":
        return PilotaCasaCommand(
            id=int(on.get("id", 0)),
            group=int(on.get("group", 0)),
            channel=int(on.get("channel", 0)),
            on=turn_on,
            frequency=RF_PROTOCOL_FREQUENCY,
        )
    raise ValueError(f"Unknown RF protocol {key}")


def validate_device(
    key: str, on: dict[str, Any], off: dict[str, Any] | None
) -> None:
    """Prove both actions encode before the device is stored."""
    build_command(key, on, off, turn_on=True)
    if off:
        build_command(key, on, off, turn_on=False)


def has_off(spec: ProtocolSpec) -> bool:
    """Return True when the spec offers a separate OFF code."""
    return bool(spec.off_fields)

