"""Offline checks for the RF protocol devices, .sub import and family hints.

These are the pieces that turned an ``rf-protocols`` encoder into something a
user can add from the UI:

* the protocol registry and its parameter validation,
* the command builder (which encoder, which frequency, which repeat meaning),
* the Flipper ``.sub`` / RAW text parser used by the import step, and
* the structural family hint shown in diagnostics for unknown signals.

No Home Assistant instance is needed: ``rf_protocols_devices``, ``rf_codes``
and the conversion helper in ``const`` are stdlib (+ ``rf-protocols``) only.
``rf-protocols`` requires Python 3.13, so on an older interpreter the script
falls back to the vendored checkout in ``.cache/rf-protocols`` when present.

Run with:
    python tests/test_rf_protocols_devices.py
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

try:
    import rf_protocols  # noqa: F401

    HAVE_RF_PROTOCOLS = True
except ImportError:  # pragma: no cover - Python < 3.13 without the checkout
    _CACHE = ROOT / ".cache" / "rf-protocols"
    if _CACHE.exists():
        sys.path.insert(0, str(_CACHE))
        try:
            import rf_protocols  # noqa: F401

            HAVE_RF_PROTOCOLS = True
        except ImportError:
            HAVE_RF_PROTOCOLS = False
    else:
        HAVE_RF_PROTOCOLS = False


class SkipTest(Exception):
    """The encoder-dependent checks need the rf-protocols package."""


def _require_library() -> None:
    if not HAVE_RF_PROTOCOLS:
        raise SkipTest("rf-protocols is not importable (needs Python 3.13)")


def _load(name: str, relative: str):
    """Load one integration module without importing the HA-dependent package."""
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


const = _load("tellstick_const", "custom_components/tellstick_local/const.py")
devices = _load(
    "tellstick_rf_protocols", "custom_components/tellstick_local/rf_protocols_devices.py"
)
codes = _load("tellstick_rf_codes", "custom_components/tellstick_local/rf_codes.py")

# rf_decode uses package-relative imports (no Home Assistant ones), so give it a
# package to live in without executing the HA-dependent __init__.
import types  # noqa: E402

_pkg = types.ModuleType("tellstick_local")
_pkg.__path__ = [str(ROOT / "custom_components" / "tellstick_local")]
sys.modules.setdefault("tellstick_local", _pkg)
import importlib  # noqa: E402

rf_decode = importlib.import_module("tellstick_local.rf_decode")


def test_registry_excludes_covered_protocols() -> None:
    """Protocols with an HA consumer integration must not be offered here."""
    keys = set(devices.PROTOCOL_SPECS)
    assert keys == {"ev1527", "pt2262", "hormann", "marantec", "pilota_casa"}, keys
    for covered in ("somfy_rts", "kaku", "novy", "honeywell", "came"):
        assert covered not in keys


def test_defaults_validate_and_encode() -> None:
    """Every protocol's defaults must produce a real frame."""
    _require_library()
    for key, spec in devices.PROTOCOL_SPECS.items():
        on, off = devices.default_params(spec)
        devices.validate_device(key, on, off)
        command = devices.build_command(key, on, off, turn_on=True)
        timings = command.get_raw_timings()
        assert timings, key
        assert command.frequency == devices.RF_PROTOCOL_FREQUENCY, key
        assert all(t != 0 for t in timings), key
        # Every one of these has a sync element longer than a TellStick raw
        # frame can express (2550 µs), which is why the UI only offers them on
        # an RF backend.
        assert max(abs(t) for t in timings) > 2550, key


def test_repeat_meaning_is_additional_sends() -> None:
    """The stored repeat count is the library's additional-send count."""
    _require_library()
    on, off = devices.default_params(devices.PROTOCOL_SPECS["pt2262"])
    command = devices.build_command("pt2262", on, off, turn_on=True)
    assert command.repeat_count == int(on["repeat_count"])
    # Bridge from total frames (what our UI and firmware speak) to the library.
    assert const.total_frames_to_additional_repeats(10) == 9
    assert const.total_frames_to_additional_repeats(1) == 0
    assert const.total_frames_to_additional_repeats(0) == 0
    assert const.total_frames_to_additional_repeats(255) == 254


def test_parameter_validation() -> None:
    """Out-of-range and malformed values are rejected before storing."""
    _require_library()
    for bad in (
        {"device_id": 1 << 20, "data": 1, "timebase_us": 275},
        {"device_id": 1, "data": 16, "timebase_us": 275},
        {"device_id": 1, "data": 1, "timebase_us": 100},
    ):
        try:
            devices.clean_params("ev1527", bad, None)
        except ValueError:
            pass
        else:  # pragma: no cover
            raise AssertionError(f"accepted {bad}")
    try:
        devices.validate_device("pt2262", {"data": "0FFF0F0F0F0", "timebase_us": 350,
                                          "repeat_count": 5}, None)
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("accepted an 11-symbol PT2262 code")
    try:
        devices.validate_device("pilota_casa", {"id": 1, "group": 2, "channel": 0}, None)
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("accepted an undefined Pilota Casa group/channel")


def test_flipper_sub_and_raw_lists() -> None:
    """A RAW .sub and a bare timing list both parse to mark-first timings."""
    sub = """Filetype: Flipper SubGhz Key File
Version: 1
Frequency: 433920000
Preset: FuriHalSubGhzPresetOok650Async
Protocol: RAW
RAW_Data: 300 -900 300 -900 300 -2700
RAW_Data: 900 -300 300 -900
"""
    timings = codes.parse_raw_timings(sub)
    # The trailing space belongs between repeats, not in one frame.
    assert timings == [300, -900, 300, -900, 300, -2700, 900, -300, 300]
    # A capture that begins on a space is flipped so it starts on a mark.
    assert codes.parse_raw_timings("-900, 300, -900, 300, -900, 300, -900, 300")[0] == 900
    # Non-RAW .sub files carry no timings.
    try:
        codes.parse_raw_timings("Protocol: Princeton\nBit: 24\nKey: 00 00 00")
    except ValueError:
        pass
    else:  # pragma: no cover
        raise AssertionError("accepted a .sub without RAW_Data")
    for junk in ("", "1 2 3", "0 0 0 0 0 0"):
        try:
            codes.parse_raw_timings(junk)
        except ValueError:
            continue
        raise AssertionError(f"accepted {junk!r}")


def test_family_hint() -> None:
    """An EV1527 frame is recognised as the EV1527/PT2262 family."""
    _require_library()
    from rf_protocols.commands.ev1527 import EV1527Command

    command = EV1527Command(device_id=0x12345, data=3)
    hint = rf_decode.classify_family(command.get_raw_timings())
    assert hint is not None
    assert hint["family"] in ("ev1527", "ev1527_or_pt2262"), hint
    ev = hint.get("ev1527", hint)
    assert ev["id"] == 0x12345
    assert ev["data"] == 3
    assert ev["timebase_us"] == 275

    from rf_protocols.commands.pilota_casa import PilotaCasaCommand

    pilota = PilotaCasaCommand(id=1, group=1, channel=1, on=True)
    hint = rf_decode.classify_family(pilota.get_raw_timings())
    assert hint is not None and hint["family"] == "pilota_casa", hint

    assert rf_decode.classify_family([100, -200] * 3) is None


if __name__ == "__main__":
    for name, func in sorted(globals().items()):
        if name.startswith("test_") and callable(func):
            try:
                func()
            except SkipTest as err:
                print(f"skip {name}: {err}")
                continue
            print(f"ok  {name}")
    print("all RF protocol device checks passed")
