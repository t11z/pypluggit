"""Fixtures: a fake Modbus client backed by registers captured from an AP310."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import pytest

from pypluggit import client as client_module

# Raw register values read from a Pluggit AP310 (firmware 2.68), low word first.
AP310_REGISTERS: dict[int, list[int]] = {
    2: [13795, 512],
    4: [12450, 5814, 443, 0],
    8: [25942, 29806, 27753, 29793, 28521, 8302, 28277, 29801] + [0] * 8,
    24: [580, 0],
    100: [24577, 17550],
    102: [3728, 17549],
    108: [47719, 27418],
    132: [34338, 16697],
    134: [47974, 16773],
    136: [41450, 16833],
    138: [22995, 16717],
    140: [0, 17072],
    160: [0, 0],
    168: [4, 0],
    196: [0, 0],
    198: [0, 0],
    324: [2, 0],
    430: [0, 0],
    444: [0, 16720],
    446: [0, 16808],
    448: [0, 0],
    466: [2, 0],
    472: [1, 0],
    516: [0, 0],
    554: [133, 0],
    556: [360, 0],
    610: [13607, 512],
    612: [1, 0],
    624: [62015, 0],
}


@dataclass
class FakeResponse:
    registers: list[int] = field(default_factory=list)
    error: bool = False

    def isError(self) -> bool:
        return self.error


class FakeModbusClient:
    """Stand-in for AsyncModbusTcpClient with an in-memory register table."""

    def __init__(self, host: str, **kwargs: Any) -> None:
        self.host = host
        self.kwargs = kwargs
        self.connected = False
        self.connect_result = True
        self.connect_exc: BaseException | None = None
        self.read_exc: BaseException | None = None
        self.write_exc: BaseException | None = None
        self.reject = False
        self.short_read = False
        self.reads: list[tuple[int, int]] = []
        self.writes: list[tuple[int, list[int]]] = []
        self.memory: dict[int, int] = {}
        for address, words in AP310_REGISTERS.items():
            for i, word in enumerate(words):
                self.memory[address + i] = word

    async def connect(self) -> bool:
        if self.connect_exc:
            raise self.connect_exc
        self.connected = self.connect_result
        return self.connect_result

    def close(self) -> None:
        self.connected = False

    async def read_holding_registers(
        self, address: int, *, count: int, device_id: int
    ) -> FakeResponse:
        if self.read_exc:
            raise self.read_exc
        self.reads.append((address, count))
        if self.reject:
            return FakeResponse(error=True)
        words = [self.memory.get(address + i, 0) for i in range(count)]
        if self.short_read:
            words = words[:-1]
        return FakeResponse(words)

    async def write_registers(
        self, address: int, values: list[int], *, device_id: int
    ) -> FakeResponse:
        if self.write_exc:
            raise self.write_exc
        if self.reject:
            return FakeResponse(error=True)
        self.writes.append((address, values))
        return FakeResponse()


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[FakeModbusClient]]:
    """Patch the Modbus client; yields the list of fakes created."""
    created: list[FakeModbusClient] = []

    def factory(host: str, **kwargs: Any) -> FakeModbusClient:
        inst = FakeModbusClient(host, **kwargs)
        created.append(inst)
        return inst

    monkeypatch.setattr(client_module, "AsyncModbusTcpClient", factory)
    yield created
