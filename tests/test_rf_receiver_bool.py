"""The radio_frequency receiver callback must report whether a frame is ours.

Home Assistant 2026.12 (core PR #196465) updates a receiver entity's state
only when a subscribed consumer says the signal is a frame meant for it.
Callbacks that return None keep working but count as "not recognized" and log
a deprecation warning.  Returning a bool is backwards compatible: older
versions ignore the value.

The module under test imports Home Assistant, so the few names it uses are
stubbed here.  The decoding itself is the real code from the component.

Run:  python3 tests/test_rf_receiver_bool.py
"""
from __future__ import annotations

import importlib
import random
import sys
import types
from pathlib import Path
from types import SimpleNamespace

COMPONENT_DIR = (
    Path(__file__).resolve().parents[1] / "custom_components" / "tellstick_local"
)

ALL_PASS = True


def report(name: str, ok: bool, detail: str = "") -> None:
    """Print one result line and remember a failure."""
    global ALL_PASS  # noqa: PLW0603
    if not ok:
        ALL_PASS = False
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{': ' + detail if detail else ''}")


def _stub_home_assistant() -> None:
    """Install the handful of Home Assistant names rf_transport imports."""

    def _module(name: str) -> types.ModuleType:
        module = types.ModuleType(name)
        sys.modules[name] = module
        return module

    _module("homeassistant")
    components = _module("homeassistant.components")
    radio_frequency = _module("homeassistant.components.radio_frequency")
    radio_frequency.async_get_receivers = lambda *a, **k: []
    radio_frequency.async_get_transmitters = lambda *a, **k: []
    radio_frequency.async_subscribe_receiver = lambda *a, **k: (lambda: None)
    radio_frequency.async_send_command = lambda *a, **k: None
    components.radio_frequency = radio_frequency

    core = _module("homeassistant.core")
    core.HomeAssistant = type("HomeAssistant", (), {})
    core.callback = lambda func: func

    exceptions = _module("homeassistant.exceptions")
    exceptions.HomeAssistantError = type("HomeAssistantError", (Exception,), {})

    helpers = _module("homeassistant.helpers")
    helpers.__path__ = []  # a package, so the submodules below resolve
    entity_registry = _module("homeassistant.helpers.entity_registry")
    entity_registry.async_get = lambda hass: None
    event = _module("homeassistant.helpers.event")
    event.async_track_state_change_event = lambda *a, **k: (lambda: None)
    event.async_track_time_interval = lambda *a, **k: (lambda: None)
    helpers.entity_registry = entity_registry
    helpers.event = event


class _Loop:
    """Run what the listener schedules through ``call_soon`` at once."""

    def __init__(self) -> None:
        self.calls: list[tuple[object, tuple]] = []

    def call_soon(self, func, *args):  # noqa: ANN001, ANN002, ANN202
        self.calls.append((func, args))
        func(*args)


class _Hass:
    """The only part of HomeAssistant the signal path touches."""

    def __init__(self) -> None:
        self.loop = _Loop()


def _load() -> types.ModuleType:
    """Import rf_transport as part of a synthetic package from the repo."""
    package = types.ModuleType("tellstick_receiver_test")
    package.__path__ = [str(COMPONENT_DIR)]  # type: ignore[attr-defined]
    sys.modules["tellstick_receiver_test"] = package
    return importlib.import_module("tellstick_receiver_test.rf_transport")


# One real receiver capture, the silvanchip KP100 "up" frame from
# tests/test_rf_captures.py.  No device is configured in these checks: the
# structural decoder is what has to name it.
SILVANCHIP_UP = [
    461, -3010, 461, -3011, 461, -3011, 461, -3010, 3012, -460, 3012, -459,
    461, -3011, 3012, -460, 461, -3011, 3012, -459, 461, -3011, 461, -3010,
    462, -3010, 461, -3011, 3012, -460, 3011, -460, 461, -3011, 461, -3010,
    462, -3010, 3012, -460, 461, -3010, 461, -3011, 3012, -460, 461, -3010,
    461,
]


def _signal(timings: list[int], frequency: object = 433_920_000) -> SimpleNamespace:
    """Build the object a receiver hands a subscriber."""
    return SimpleNamespace(timings=timings, frequency=frequency, modulation=None)


def _noise() -> list[int]:
    """Return a train no decoder should name, from a fixed seed."""
    rng = random.Random(20261212)
    return [
        value if index % 2 == 0 else -value
        for index, value in enumerate(rng.randint(80, 2400) for _ in range(120))
    ]


def main() -> None:
    """Run the checks."""
    _stub_home_assistant()
    rf_transport = _load()

    hass = _Hass()
    emitted: list[object] = []
    listener = rf_transport.RfReceiverListener(
        hass, [], {}, emitted.append
    )

    print("=== A decodable frame is ours ===")
    got = listener._on_signal("rf.receiver", _signal(SILVANCHIP_UP))
    report("returns a bool, not None", isinstance(got, bool), repr(got))
    report("True for a real receiver capture", got is True)
    report("the frame still raises an event", len(emitted) == 1, str(len(emitted)))
    report("counted as heard", listener.heard == 1, str(listener.heard))

    print("\n=== A repeat press is ours even when no state changes ===")
    before = len(emitted)
    got = listener._on_signal("rf.receiver", _signal(SILVANCHIP_UP))
    report("True inside the dedupe window", got is True)
    report("but no second event", len(emitted) == before, str(len(emitted)))
    report("decoded counter counts the press once", listener.decoded == 1,
           str(listener.decoded))

    print("\n=== Noise is not ours ===")
    got = listener._on_signal("rf.receiver", _signal(_noise()))
    report("False for a train no decoder names", got is False, repr(got))

    print("\n=== Signals this hub cannot use are not ours ===")
    got = listener._on_signal("rf.receiver", _signal(SILVANCHIP_UP[:4]))
    report("False for a train shorter than 8 pulses", got is False)
    got = listener._on_signal(
        "rf.receiver", _signal(SILVANCHIP_UP, frequency=868_000_000)
    )
    report("False for a signal off the 433.92 MHz band", got is False)

    print("\n=== The callback Home Assistant calls returns the same value ===")
    handler = rf_transport.RfReceiverListener(_Hass(), [], {}, lambda e: None)
    callback = handler._handler("rf.receiver")
    report("wrapper returns True", callback(_signal(SILVANCHIP_UP)) is True)
    report("wrapper returns False", callback(_signal(_noise())) is False)

    print(f"\n{'=' * 50}")
    print("ALL TESTS PASSED" if ALL_PASS else "SOME TESTS FAILED")
    print(f"{'=' * 50}")
    sys.exit(0 if ALL_PASS else 1)


if __name__ == "__main__":
    main()
