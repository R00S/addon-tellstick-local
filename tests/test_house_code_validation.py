"""Tests for house code validation and Telldus Live migration messages.

Validates:
1. The shared helper uses the real WIDGET_PARAMS ranges.
2. Comen and arctech self-learning errors come in the approved order.
3. The house field is a number box with the wide range.
4. The translation keys and user guide anchors are present.
5. The rootfs mirror copies match the source files.

Usage:
    python tests/test_house_code_validation.py
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import types

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

ALL_PASS = True


def report(name: str, ok: bool, detail: str = "") -> None:
    """Print a test result line."""
    global ALL_PASS  # noqa: PLW0603
    status = "PASS" if ok else "FAIL"
    if not ok:
        ALL_PASS = False
    suffix = f": {detail}" if detail else ""
    print(f"  [{status}] {name}{suffix}")


def _anchor(heading: str) -> str:
    """Return the GitHub-style anchor for a markdown heading."""
    text = heading.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text, flags=re.UNICODE)
    return text.replace(" ", "-")


def run_tests() -> None:
    """Run all house code validation tests."""
    from custom_components.tellstick_local.config_flow import (
        HOUSE_FIELD_MAX,
        HOUSE_FIELD_MIN,
        TellStickLocalAddDeviceFlow,
        _build_params_schema,
        _house_range_text,
        _validate_house_code,
    )
    from custom_components.tellstick_local.const import (
        CONF_DEVICE_MODEL,
        CONF_DEVICE_PROTOCOL,
    )
    from custom_components.tellstick_local.const import WIDGET_PARAMS
    from custom_components.tellstick_local.net_client import (
        _encode_comen_command,
    )

    # ---------------------------------------------------------------
    # Test 1: Accepted comen and arctech self-learning codes (AC1-AC3)
    # ---------------------------------------------------------------
    print("=== Test 1: Valid codes and boundaries ===")
    for code in (1, 4787719, 16777215):
        result = _validate_house_code("comen", 17, code)
        report(f"comen accepts {code}", result == [], str(result))

    for code in (1, 11184859, 18495605, 33417031, 67108863):
        result = _validate_house_code("arctech", 8, code)
        report(f"arctech self-learning accepts {code}", result == [], str(result))

    report(
        "comen rejects 0 with generic message only",
        _validate_house_code("comen", 17, 0) == ["house_out_of_range"],
    )
    report(
        "comen rejects 16777216 with generic then comen hint",
        _validate_house_code("comen", 17, 16777216)
        == ["house_out_of_range", "comen_too_large"],
    )
    report(
        "arctech rejects 0 with generic message only",
        _validate_house_code("arctech", 8, 0) == ["house_out_of_range"],
    )
    report(
        "arctech rejects 67108864 with generic then arctech hint",
        _validate_house_code("arctech", 8, 67108864)
        == ["house_out_of_range", "arctech_too_large"],
    )
    report(
        "below-minimum code has no protocol hint",
        _validate_house_code("everflourish", 11, -1)
        == ["house_out_of_range"],
    )

    # ---------------------------------------------------------------
    # Test 2: Other protocols use the real WIDGET_PARAMS range (AC8-AC9)
    # ---------------------------------------------------------------
    print("\n=== Test 2: Generic message for every protocol ===")
    report(
        "everflourish rejects 16384 with generic only",
        _validate_house_code("everflourish", 11, 16384)
        == ["house_out_of_range"],
    )
    report(
        "everflourish accepts 16383",
        _validate_house_code("everflourish", 11, 16383) == [],
    )
    for widget, fields in WIDGET_PARAMS.items():
        spec = next(
            (f for f in fields if f["name"] == "house" and f["type"] == "int"),
            None,
        )
        if spec is None:
            continue
        at_max = _validate_house_code("testproto", widget, spec["max"])
        over_max = _validate_house_code("testproto", widget, spec["max"] + 1)
        at_min = _validate_house_code("testproto", widget, spec["min"])
        under_min = _validate_house_code("testproto", widget, spec["min"] - 1)
        report(
            f"widget {widget} range comes from WIDGET_PARAMS",
            at_max == []
            and at_min == []
            and over_max == ["house_out_of_range"]
            and under_min == ["house_out_of_range"],
            f"min={spec['min']} max={spec['max']}",
        )

    report(
        "house range helper text for comen",
        _house_range_text(17) == "1 to 16777215",
        _house_range_text(17),
    )
    report(
        "house range helper text for arctech self-learning",
        _house_range_text(8) == "1 to 67108863",
        _house_range_text(8),
    )
    report(
        "house range helper text for everflourish",
        _house_range_text(11) == "0 to 16383",
        _house_range_text(11),
    )
    report(
        "widgets without a numeric or letter house field have no range text",
        _house_range_text(2) == ""
        and _house_range_text(6) == ""
        and _house_range_text(13) == ""
        and _house_range_text(20) == "",
        f"2={_house_range_text(2)!r} 6={_house_range_text(6)!r} "
        f"13={_house_range_text(13)!r} 20={_house_range_text(20)!r}",
    )

    # ---------------------------------------------------------------
    # Test 3: House field is a number box (AC10-AC11)
    # ---------------------------------------------------------------
    print("\n=== Test 3: Number box and helper description ===")
    report(
        "house number box bounds are 1 to 999999999",
        HOUSE_FIELD_MIN == 1 and HOUSE_FIELD_MAX == 999999999,
    )
    schema = _build_params_schema(17)
    house_selector = schema.schema[next(iter(schema.schema))]
    house_cfg = getattr(house_selector, "config", {})
    report(
        "house selector is a number box",
        house_cfg.get("mode") == "box",
        str(house_cfg),
    )
    report(
        "house selector has the wide range",
        house_cfg.get("min") == 1 and house_cfg.get("max") == 999999999,
        str(house_cfg),
    )
    unit_cfg = schema.schema[list(schema.schema)[1]].config
    report(
        "unit selector stays a slider",
        unit_cfg.get("mode") == "slider",
        str(unit_cfg),
    )

    # ---------------------------------------------------------------
    # Test 3b: async_step_params returns plain errors in order (AC6-AC9)
    # ---------------------------------------------------------------
    print("\n=== Test 3b: Shared parameter step ===")

    def run_params(
        protocol: str, widget: int, user_input: dict | None
    ) -> dict:
        flow = object.__new__(TellStickLocalAddDeviceFlow)
        flow._widget_id = widget
        flow._device_type = "test"
        flow._params_prefill = None
        flow._duplicate_conflicts = None
        flow._new_device = {
            CONF_DEVICE_PROTOCOL: protocol,
            CONF_DEVICE_MODEL: "selflearning-switch",
        }
        flow._get_entry = lambda: types.SimpleNamespace(options={})

        accepted: dict = {}

        async def accept(params: dict) -> dict:
            accepted["params"] = params
            return {"type": "accepted"}

        flow._accept_params = accept
        flow.async_show_form = lambda **kwargs: kwargs
        result = asyncio.run(flow.async_step_params(user_input))
        result["accepted"] = accepted
        return result

    result = run_params("comen", 17, {"house": 53656497, "unit": 1})
    report(
        "comen too large returns generic then hint",
        list(result["errors"].items())
        == [
            ("house", "house_out_of_range"),
            ("base", "comen_too_large"),
        ],
        str(result["errors"]),
    )
    placeholders = result["description_placeholders"]
    report(
        "comen error placeholders name protocol and range",
        placeholders["protocol"] == "comen"
        and placeholders["min"] == "1"
        and placeholders["max"] == "16777215"
        and placeholders["house_range_note"]
        == " **House code range: 1 to 16777215.**",
        str(placeholders),
    )
    report("comen rejected code is not stored", not result["accepted"])

    result = run_params("arctech", 8, {"house": 67108864, "unit": 1})
    report(
        "arctech too large returns generic then hint",
        list(result["errors"].items())
        == [
            ("house", "house_out_of_range"),
            ("base", "arctech_too_large"),
        ],
        str(result["errors"]),
    )
    report("arctech rejected code is not stored", not result["accepted"])

    result = run_params("everflourish", 11, {"house": 16384, "unit": 1})
    report(
        "everflourish too large returns generic only",
        result["errors"] == {"house": "house_out_of_range"}
        and result["description_placeholders"]["protocol"]
        == "everflourish",
        str(result["errors"]),
    )

    result = run_params("comen", 17, {"house": 4787719, "unit": 1})
    report(
        "valid comen code reaches accept unchanged",
        result.get("accepted", {}).get("params", {}).get("house")
        == "4787719",
        str(result.get("accepted")),
    )

    result = run_params("comen", 17, None)
    comen_placeholders = result["description_placeholders"]
    report(
        "comen form shows the house box and range sentences",
        "The house code is a number box" in comen_placeholders["house_box_note"]
        and comen_placeholders["house_range_note"]
        == " **House code range: 1 to 16777215.**",
        str(comen_placeholders),
    )

    for protocol, widget in (
        ("yidong", 13),
        ("luxorparts", 20),
        ("sartano", 2),
        ("brateck", 6),
    ):
        result = run_params(protocol, widget, None)
        placeholders = result["description_placeholders"]
        report(
            f"widget {widget} form has no house-box wording",
            placeholders["house_box_note"] == ""
            and placeholders["house_range_note"] == "",
            str(placeholders),
        )

    # ---------------------------------------------------------------
    # Test 4: Translation keys and wording (AC5, AC11)
    # ---------------------------------------------------------------
    print("\n=== Test 4: Translation keys ===")
    strings_path = os.path.join(
        REPO_ROOT, "custom_components", "tellstick_local", "strings.json"
    )
    en_path = os.path.join(
        REPO_ROOT,
        "custom_components",
        "tellstick_local",
        "translations",
        "en.json",
    )
    with open(strings_path, encoding="utf-8") as handle:
        strings = json.load(handle)
    with open(en_path, encoding="utf-8") as handle:
        en_strings = json.load(handle)

    expected_errors = {
        "house_out_of_range": (
            "This house code is outside the range for {protocol} "
            "({min} to {max})."
        ),
        "comen_too_large": (
            "This house code is above the range for Comen (1 to 16777215). "
            "Codes above that usually belong to arctech self-learning. "
            "Add the device with the arctech self-learning protocol and "
            "enter the same code."
        ),
        "arctech_too_large": (
            "This house code is above the range for arctech self-learning "
            "(1 to 67108863). Check the code from Telldus Live."
        ),
    }
    for label, data in (("strings.json", strings), ("en.json", en_strings)):
        errors = data["config_subentries"]["device"]["error"]
        for key, text in expected_errors.items():
            report(
                f"{label} error {key} matches",
                errors.get(key) == text,
                str(errors.get(key)),
            )
        description = (
            data["config_subentries"]["device"]["step"]["params"]["description"]
        )
        report(
            f"{label} params description adds house wording conditionally",
            "{house_box_note}" in description
            and "{house_range_note}" in description
            and "House code range" not in description
            and "number box" not in description
            and "Numeric fields are sliders" not in description,
        )
        rendered_no_house = description
        for key in ("device_type", "house_box_note", "house_range_note"):
            rendered_no_house = rendered_no_house.replace(f"{{{key}}}", "")
        report(
            f"{label} no-house rendered description omits house-box wording",
            "house" not in rendered_no_house.lower()
            and "number box" not in rendered_no_house.lower(),
            rendered_no_house,
        )
        report(
            f"{label} hints do not name a backend",
            "TellStick native" not in errors["comen_too_large"]
            and "unit-1 fix" not in errors["comen_too_large"]
            and "TellStick native" not in errors["arctech_too_large"]
            and "unit-1 fix" not in errors["arctech_too_large"],
        )

    # ---------------------------------------------------------------
    # Test 5: User guide sections and anchors (AC17-AC20)
    # ---------------------------------------------------------------
    print("\n=== Test 5: User guide and links ===")
    guide_path = os.path.join(REPO_ROOT, "docs", "USER_GUIDE.md")
    with open(guide_path, encoding="utf-8") as handle:
        guide = handle.read()
    headings = {
        _anchor(line.lstrip("#").strip())
        for line in guide.splitlines()
        if line.startswith("#")
    }
    report(
        "user guide has house code ranges heading",
        "house-code-ranges" in headings,
    )
    section16 = guide.split("## 16. Known limitations", 1)[1].split(
        "## 17.", 1
    )[0]
    report(
        "section 16 lists comen and arctech self-learning ranges",
        "16777215" in section16
        and "67108863" in section16
        and "House code ranges" in section16,
    )
    report(
        "section 16 states the ZNet dimmer limit",
        "full brightness" in section16 and "Net v1" in section16,
    )
    section17 = guide.split("## 17.", 1)[1].split("## 18.", 1)[0]
    report(
        "section 17 explains a too-large Telldus Live code",
        "arctech self-learning" in section17
        and "16777215" in section17
        and "Telldus Live" in section17,
    )
    for label, data in (("strings.json", strings), ("en.json", en_strings)):
        urls = re.findall(
            r"docs/USER_GUIDE\.md#([A-Za-z0-9_\-öäåé]+)",
            json.dumps(data, ensure_ascii=False),
        )
        missing = sorted({url for url in urls if url not in headings})
        report(
            f"{label} user guide anchors resolve",
            not missing,
            f"missing={missing}",
        )

    # ---------------------------------------------------------------
    # Test 6: Comen transform and WIDGET_PARAMS unchanged (AC4, AC14)
    # ---------------------------------------------------------------
    print("\n=== Test 6: Existing behaviour unchanged ===")
    encoded = _encode_comen_command("selflearning-switch", 4787719, 1, "turnon")
    report(
        "comen transform stays (house << 2) + 2",
        encoded is not None
        and encoded["protocol"] == "arctech"
        and encoded["house"] == (4787719 << 2) + 2,
        str(encoded),
    )
    expected_ranges = {
        5: (1, 4),
        8: (1, 67108863),
        9: (0, 4095),
        10: (1, 4),
        11: (0, 16383),
        12: (1, 33554432),
        14: (1, 1048575),
        15: (1, 1048575),
        16: (1, 65536),
        17: (1, 16777215),
        18: (1, 65535),
        19: (1, 65535),
    }
    ranges_match = True
    for widget, expected in expected_ranges.items():
        spec = next(
            f
            for f in WIDGET_PARAMS[widget]
            if f["name"] == "house" and f["type"] == "int"
        )
        if (spec["min"], spec["max"]) != expected:
            ranges_match = False
    report("WIDGET_PARAMS house ranges are unchanged", ranges_match)

    # ---------------------------------------------------------------
    # Test 7: Source and rootfs copies match (AC22)
    # ---------------------------------------------------------------
    print("\n=== Test 7: Rootfs mirror ===")
    pairs = [
        ("config_flow.py", "config_flow.py"),
        ("strings.json", "strings.json"),
        ("translations/en.json", "translations/en.json"),
    ]
    for source_rel, mirror_rel in pairs:
        source = os.path.join(
            REPO_ROOT, "custom_components", "tellstick_local", source_rel
        )
        mirror = os.path.join(
            REPO_ROOT,
            "tellsticklive",
            "rootfs",
            "usr",
            "share",
            "tellstick_local",
            mirror_rel,
        )
        with open(source, "rb") as handle:
            source_bytes = handle.read()
        with open(mirror, "rb") as handle:
            mirror_bytes = handle.read()
        report(f"{source_rel} is mirrored", source_bytes == mirror_bytes)

    print(f"\n{'=' * 50}")
    print(f"{'ALL TESTS PASSED' if ALL_PASS else 'SOME TESTS FAILED'}")
    print(f"{'=' * 50}")


if __name__ == "__main__":
    try:
        run_tests()
    except Exception as exc:  # noqa: BLE001
        report("Test run", False, str(exc))
        import traceback

        traceback.print_exc()
        print(f"\n{'=' * 50}")
        print("SOME TESTS FAILED")
        print(f"{'=' * 50}")
    sys.exit(0 if ALL_PASS else 1)
