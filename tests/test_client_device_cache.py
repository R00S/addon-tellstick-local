"""Offline checks for the telldusd device-registry cache (issue #133).

``async_setup_entry`` re-registers every stored device through
``find_or_add_device_params()``.  Each of those calls used to read the whole
telldusd registry — and every candidate device's parameters — over a fresh
TCP connection per command, so setup with ~40 devices opened thousands of
connections and could be cancelled by Home Assistant's bootstrap timeout.

These tests run the real ``TellStickController`` against a fake telldusd on
localhost and count the connections it makes.  The registry must be read
once per setup, not once per device, and the cached copy must stay correct
as devices are added and removed.

Run with the project's Home Assistant venv:
    .venv/bin/python tests/test_client_device_cache.py
"""
from __future__ import annotations

import asyncio
import pathlib
import sys
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from custom_components.tellstick_local import client as client_module  # noqa: E402
from custom_components.tellstick_local.client import (  # noqa: E402
    TellStickController,
    _read_token,
)

PASSED = 0
FAILED = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASSED, FAILED
    if condition:
        PASSED += 1
        print(f"  PASS  {name}")
    else:
        FAILED += 1
        print(f"  FAIL  {name}" + (f"\n        {detail}" if detail else ""))


def _str_response(value: str) -> str:
    return f"{len(value.encode('utf-8'))}:{value}"


class FakeTelldusd:
    """Minimal telldusd command socket: one command per connection."""

    def __init__(self) -> None:
        self.devices: list[dict[str, Any]] = []
        self.connections = 0
        self.calls: dict[str, int] = {}
        self.fail_on: str | None = None
        self._server: asyncio.AbstractServer | None = None
        self.port = 0

    async def start(self) -> "FakeTelldusd":
        self._server = await asyncio.start_server(
            self._handle, "127.0.0.1", 0
        )
        self.port = self._server.sockets[0].getsockname()[1]
        return self

    async def stop(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._server = None

    def controller(self) -> TellStickController:
        return TellStickController(
            host="127.0.0.1", command_port=self.port, event_port=self.port
        )

    def _find(self, device_id: int) -> dict[str, Any] | None:
        for dev in self.devices:
            if dev["id"] == device_id:
                return dev
        return None

    async def _handle(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        self.connections += 1
        try:
            try:
                kind, function = await _read_token(reader)
            except (asyncio.IncompleteReadError, ConnectionError):
                # The event-socket health check connects without sending.
                return
            if kind != "str":
                return
            self.calls[function] = self.calls.get(function, 0) + 1
            if self.fail_on == function:
                writer.write(b"x\n")
                await writer.drain()
                return

            if function == "tdGetNumberOfDevices":
                response = f"i{len(self.devices)}s"
            elif function == "tdGetDeviceId":
                _, index = await _read_token(reader)
                dev = (
                    self.devices[index]
                    if 0 <= index < len(self.devices)
                    else None
                )
                response = f"i{dev['id'] if dev else -1}s"
            elif function == "tdGetProtocol":
                _, device_id = await _read_token(reader)
                dev = self._find(device_id) or {}
                response = _str_response(dev.get("protocol", ""))
            elif function == "tdGetDeviceParameter":
                _, device_id = await _read_token(reader)
                _, name = await _read_token(reader)
                _, _default = await _read_token(reader)
                dev = self._find(device_id) or {}
                response = _str_response(dev.get("params", {}).get(name, ""))
            elif function == "tdGetName":
                _, device_id = await _read_token(reader)
                dev = self._find(device_id) or {}
                response = _str_response(dev.get("name", ""))
            elif function == "tdGetModel":
                _, device_id = await _read_token(reader)
                dev = self._find(device_id) or {}
                response = _str_response(dev.get("model", ""))
            elif function == "tdAddDevice":
                next_id = max((d["id"] for d in self.devices), default=0) + 1
                self.devices.append(
                    {
                        "id": next_id,
                        "name": "",
                        "protocol": "",
                        "model": "",
                        "params": {},
                    }
                )
                response = f"i{next_id}s"
            elif function == "tdSetName":
                _, device_id = await _read_token(reader)
                _, value = await _read_token(reader)
                self._find(device_id)["name"] = value
                response = "i0s"
            elif function == "tdSetProtocol":
                _, device_id = await _read_token(reader)
                _, value = await _read_token(reader)
                self._find(device_id)["protocol"] = value
                response = "i0s"
            elif function == "tdSetModel":
                _, device_id = await _read_token(reader)
                _, value = await _read_token(reader)
                self._find(device_id)["model"] = value
                response = "i0s"
            elif function == "tdSetDeviceParameter":
                _, device_id = await _read_token(reader)
                _, name = await _read_token(reader)
                _, value = await _read_token(reader)
                self._find(device_id)["params"][name] = value
                response = "i0s"
            elif function == "tdRemoveDevice":
                _, device_id = await _read_token(reader)
                self.devices = [
                    d for d in self.devices if d["id"] != device_id
                ]
                response = "i0s"
            else:
                response = "i-1s"

            writer.write(response.encode("utf-8") + b"\n")
            await writer.drain()
        finally:
            writer.close()
            try:
                await writer.wait_closed()
            except Exception:  # noqa: BLE001
                pass


def _params(index: int) -> dict[str, str]:
    return {"house": str(900000 + index), "unit": str(index % 16 + 1)}


async def _register_all(controller: TellStickController, count: int) -> list[int]:
    ids = []
    for index in range(count):
        ids.append(
            await controller.find_or_add_device_params(
                f"Light {index}",
                "arctech",
                "selflearning-switch",
                _params(index),
            )
        )
    return ids


async def scenario_cold_setup_is_linear() -> None:
    """A cold telldusd: 40 devices must cost O(N) connections, not O(N²)."""
    print("\nCold setup registers 40 devices")
    fake = await FakeTelldusd().start()
    try:
        ids = await _register_all(fake.controller(), 40)
        # Per device: tdAddDevice, tdSetName, tdSetProtocol, tdSetModel and
        # one tdSetDeviceParameter per parameter (2) = 6 connections, plus the
        # single registry read for the first lookup.
        budget = 40 * 6 + 1
        check("all 40 devices registered", len(set(ids)) == 40, f"ids={ids}")
        check(
            "no duplicate telldusd devices",
            len(fake.devices) == 40,
            f"devices={len(fake.devices)}",
        )
        check(
            f"setup used at most {budget} connections",
            fake.connections <= budget,
            f"connections={fake.connections}",
        )
        # Before the fix each lookup re-read the whole registry (1 + 5i for
        # the i devices already present), compared parameters with one
        # connection per candidate (~i), then wrote the new device (6).
        naive = sum(1 + 5 * index + index + 6 for index in range(40))
        print(
            f"        connections={fake.connections} "
            f"(before the fix: about {naive})"
        )
    finally:
        await fake.stop()


async def scenario_linear_growth() -> None:
    """Doubling the device count must roughly double the work."""
    print("\nConnection count grows linearly, not quadratically")
    counts: dict[int, int] = {}
    for size in (10, 40):
        fake = await FakeTelldusd().start()
        try:
            await _register_all(fake.controller(), size)
            counts[size] = fake.connections
        finally:
            await fake.stop()
    check(
        "40 devices cost less than 6x the 10-device setup",
        counts[40] <= counts[10] * 6,
        f"10 devices: {counts[10]}, 40 devices: {counts[40]}",
    )
    check(
        "40 devices cost more than the 10-device setup",
        counts[40] > counts[10],
        f"10 devices: {counts[10]}, 40 devices: {counts[40]}",
    )


async def scenario_reload_finds_everything() -> None:
    """A reload (new controller) finds all devices and adds no duplicates."""
    print("\nReload finds the registered devices without duplicating them")
    fake = await FakeTelldusd().start()
    try:
        await _register_all(fake.controller(), 41)
        before = len(fake.devices)

        second = fake.controller()
        start = fake.connections
        ids = await _register_all(second, 41)
        added = fake.connections - start

        check(
            "reload did not add a duplicate device",
            len(fake.devices) == before,
            f"{before} before, {len(fake.devices)} after",
        )
        check(
            "reload returned the existing IDs",
            sorted(ids) == sorted(d["id"] for d in fake.devices),
            f"ids={ids}",
        )
        # One registry read (1 + 5 per device) and nothing else.
        check(
            "reload read the registry once",
            added <= 1 + 41 * 5,
            f"connections={added}",
        )
        print(f"        connections={added} for 41 devices")
    finally:
        await fake.stop()


async def scenario_cache_is_reused() -> None:
    """Repeated lookups on one controller must not re-read the registry."""
    print("\nThe registry read is reused until it expires")
    fake = await FakeTelldusd().start()
    try:
        controller = fake.controller()
        await controller.list_devices()
        start = fake.connections
        for _ in range(5):
            await controller.list_devices()
        check(
            "repeat list_devices() calls make no new connections",
            fake.connections == start,
            f"{fake.connections - start} extra connections",
        )

        # The first lookup creates the device; repeating it must be free.
        created = await controller.find_or_add_device(
            "Light", "arctech", "selflearning-switch", "111", "1"
        )
        start = fake.connections
        repeated = [
            await controller.find_or_add_device(
                "Light", "arctech", "selflearning-switch", "111", "1"
            )
            for _ in range(5)
        ]
        check(
            "repeat find_or_add_device() calls make no new connections",
            fake.connections == start,
            f"{fake.connections - start} extra connections",
        )
        check(
            "repeat find_or_add_device() calls return the same ID",
            repeated == [created] * 5,
            f"created={created} repeated={repeated}",
        )

        # Expiry: with the window at zero every lookup reads telldusd again.
        original = client_module.DEVICE_LIST_CACHE_SECONDS
        client_module.DEVICE_LIST_CACHE_SECONDS = 0
        try:
            start = fake.connections
            await controller.list_devices()
            check(
                "an expired cache is read again",
                fake.connections > start,
                f"{fake.connections - start} connections",
            )
        finally:
            client_module.DEVICE_LIST_CACHE_SECONDS = original
    finally:
        await fake.stop()


async def scenario_cache_tracks_writes() -> None:
    """Devices added or removed through the controller stay in sync."""
    print("\nThe cached registry follows add_device() and remove_device()")
    fake = await FakeTelldusd().start()
    try:
        controller = fake.controller()
        await controller.list_devices()

        start = fake.connections
        device_id = await controller.add_device(
            "Kitchen", "arctech", "selflearning-switch",
            {"house": "424242", "unit": "3"},
        )
        after_add = fake.connections
        found = await controller.find_or_add_device(
            "Kitchen", "arctech", "selflearning-switch", "424242", "3"
        )
        by_params = await controller.find_or_add_device_params(
            "Kitchen", "arctech", "selflearning-switch",
            {"house": "424242", "unit": "3"},
        )
        check(
            "a just-added device is found without a new registry read",
            fake.connections == after_add,
            f"{fake.connections - after_add} extra connections",
        )
        check(
            "find_or_add_device returns the added ID",
            found == device_id,
            f"found={found} added={device_id}",
        )
        check(
            "find_or_add_device_params returns the added ID",
            by_params == device_id,
            f"found={by_params} added={device_id}",
        )
        check(
            "adding a device costs only its own writes",
            after_add - start == 6,
            f"{after_add - start} connections",
        )

        await controller.remove_device(device_id)
        removed = await controller.list_devices()
        check(
            "a removed device disappears from the cached registry",
            all(dev["id"] != device_id for dev in removed),
            f"devices={removed}",
        )
    finally:
        await fake.stop()


async def scenario_unknown_parameter_read_once() -> None:
    """A parameter the cached entry does not know is read once, then reused."""
    print("\nParameters outside house/unit/code are read once")
    fake = await FakeTelldusd().start()
    try:
        await fake.controller().add_device(
            "Screen", "sartano", "codeswitch",
            {"system": "7", "units": "2"},
        )
        controller = fake.controller()
        await controller.list_devices()

        start = fake.connections
        params = {"system": "7", "units": "2"}
        first = await controller.find_or_add_device_params(
            "Screen", "sartano", "codeswitch", params
        )
        first_cost = fake.connections - start

        start = fake.connections
        second = await controller.find_or_add_device_params(
            "Screen", "sartano", "codeswitch", params
        )
        second_cost = fake.connections - start

        check(
            "the device is found by its non-house parameters",
            first == fake.devices[0]["id"] and second == first,
            f"first={first} second={second}",
        )
        check(
            "the parameters were read from telldusd",
            first_cost == 2,
            f"{first_cost} connections",
        )
        check(
            "the parameters are cached for the next lookup",
            second_cost == 0,
            f"{second_cost} connections",
        )
        check(
            "no duplicate device was created",
            len(fake.devices) == 1,
            f"devices={len(fake.devices)}",
        )
    finally:
        await fake.stop()


async def scenario_import_uses_one_read() -> None:
    """The app-config import path sees the devices setup just registered."""
    print("\nApp-config import reuses the setup registry read")
    fake = await FakeTelldusd().start()
    try:
        controller = fake.controller()
        await _register_all(controller, 12)
        start = fake.connections
        devices = await controller.list_devices()
        name, model = await controller.get_device_name_model(devices[0]["id"])
        check(
            "the import path sees every registered device",
            len(devices) == 12,
            f"devices={len(devices)}",
        )
        check(
            "no second registry read for the import path",
            fake.connections - start == 2,
            f"{fake.connections - start} connections",
        )
        check(
            "name and model are still readable",
            name == "Light 0" and model == "selflearning-switch",
            f"name={name!r} model={model!r}",
        )
    finally:
        await fake.stop()


async def scenario_partial_read_not_cached() -> None:
    """A registry read that failed on a device must not be cached."""
    print("\nA partial registry read is not cached")
    fake = await FakeTelldusd().start()
    try:
        controller = fake.controller()
        await controller.add_device(
            "Only", "arctech", "selflearning-switch", {"house": "5", "unit": "5"}
        )

        fake.fail_on = "tdGetDeviceId"
        partial = await controller.list_devices()
        start = fake.connections
        again = await controller.list_devices()
        retried = fake.connections > start
        fake.fail_on = None

        recovered = await controller.list_devices()
        start = fake.connections
        await controller.list_devices()

        check(
            "a read that failed on a device reports no devices",
            partial == [],
            f"devices={partial}",
        )
        check(
            "the partial read is not cached",
            retried and again == [],
            f"retried={retried} again={again}",
        )
        check(
            "the next read recovers the device and is cached",
            len(recovered) == 1 and fake.connections == start,
            f"recovered={recovered} connections={fake.connections - start}",
        )
    finally:
        await fake.stop()


async def scenario_invalidation() -> None:
    """connect() and disconnect() must drop the cached registry."""
    print("\nConnecting and disconnecting drop the cached registry")
    fake = await FakeTelldusd().start()
    try:
        controller = TellStickController(
            host="127.0.0.1", command_port=fake.port, event_port=fake.port
        )
        await controller.list_devices()
        start = fake.connections
        await controller.list_devices()
        check(
            "the cached read is free to repeat",
            fake.connections == start,
            f"{fake.connections - start} connections",
        )

        await controller.connect()
        start = fake.connections
        await controller.list_devices()
        check(
            "connect() invalidates the cache",
            fake.connections > start,
            f"{fake.connections - start} connections",
        )
        await controller.disconnect()

        start = fake.connections
        await controller.list_devices()
        check(
            "disconnect() invalidates the cache",
            fake.connections > start,
            f"{fake.connections - start} connections",
        )
    finally:
        await fake.stop()


async def scenario_overlapping_add_and_fetch() -> None:
    """A registry read that overlaps an add must not duplicate the entry."""
    print("\nAn add that overlaps a registry read leaves one entry")
    fake = await FakeTelldusd().start()
    try:
        controller = fake.controller()
        await controller.list_devices()
        await asyncio.gather(
            controller.list_devices(),
            controller.add_device(
                "Overlap",
                "arctech",
                "selflearning-switch",
                {"house": "777", "unit": "2"},
            ),
            controller.list_devices(),
        )
        devices = await controller.list_devices()
        ids = [dev["id"] for dev in devices]

        # The same guard, deterministically: remembering a device the cache
        # already holds replaces its entry instead of adding a second.
        first = fake.devices[0]
        controller._remember_added_device(  # noqa: SLF001
            first["id"], first["protocol"], first["params"]
        )
        again = [dev["id"] for dev in await controller.list_devices()]

        check(
            "overlapping reads and an add leave no duplicate entry",
            len(ids) == len(set(ids)) and len(ids) == len(fake.devices),
            f"cache ids={ids} telldusd devices={len(fake.devices)}",
        )
        check(
            "remembering a known ID replaces the entry",
            again == ids,
            f"{again} != {ids}",
        )
        check(
            "the device was only added once in telldusd",
            len(fake.devices) == 1,
            f"devices={len(fake.devices)}",
        )
    finally:
        await fake.stop()


async def scenario_failed_add_leaves_no_stub() -> None:
    """A failed add must not leave a stub that a retry duplicates."""
    print("\nA failed add leaves no half-configured device")
    fake = await FakeTelldusd().start()
    try:
        controller = fake.controller()
        good = await controller.add_device(
            "Good",
            "arctech",
            "selflearning-switch",
            {"house": "111", "unit": "1"},
        )
        fake.fail_on = "tdSetDeviceParameter"
        raised = False
        try:
            await controller.add_device(
                "Broken",
                "arctech",
                "selflearning-switch",
                {"house": "888", "unit": "4"},
            )
        except Exception:  # noqa: BLE001
            raised = True
        finally:
            fake.fail_on = None

        after_failure = [dev["id"] for dev in await controller.list_devices()]
        devices_after_failure = len(fake.devices)
        retried = await controller.add_device(
            "Broken",
            "arctech",
            "selflearning-switch",
            {"house": "888", "unit": "4"},
        )
        final = [dev["id"] for dev in await controller.list_devices()]

        check(
            "the failed add raises",
            raised,
            "add_device returned without raising",
        )
        check(
            "the half-configured device was removed from telldusd",
            after_failure == [good] and devices_after_failure == 1,
            f"cache={after_failure} telldusd={devices_after_failure}",
        )
        check(
            "retrying registers one device, not two",
            retried != good
            and len(final) == len(set(final)) == 2
            and len(fake.devices) == 2,
            f"retried={retried} cache={final} telldusd={len(fake.devices)}",
        )
    finally:
        await fake.stop()


async def main() -> None:
    await scenario_cold_setup_is_linear()
    await scenario_linear_growth()
    await scenario_reload_finds_everything()
    await scenario_cache_is_reused()
    await scenario_cache_tracks_writes()
    await scenario_unknown_parameter_read_once()
    await scenario_import_uses_one_read()
    await scenario_partial_read_not_cached()
    await scenario_invalidation()
    await scenario_overlapping_add_and_fetch()
    await scenario_failed_add_leaves_no_stub()

    print()
    print("=" * 50)
    print(f"{PASSED} checks passed, {FAILED} failed")
    if FAILED:
        print("SOME TESTS FAILED")
        raise SystemExit(1)
    print("ALL TESTS PASSED")


if __name__ == "__main__":
    asyncio.run(main())
