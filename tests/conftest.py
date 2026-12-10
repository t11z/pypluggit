"""Fixtures: a mock Modbus unit loaded with registers captured from an AP310."""

from __future__ import annotations

import pytest
from modbus_connection.mock import MockModbusConnection, MockModbusUnit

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


def load(unit: MockModbusUnit, registers: dict[int, list[int]]) -> None:
    for address, words in registers.items():
        for i, word in enumerate(words):
            unit.holding[address + i] = word


@pytest.fixture
def unit() -> MockModbusUnit:
    """A mock unit answering like an AP310."""
    mock = MockModbusConnection().for_unit(1)
    load(mock, AP310_REGISTERS)
    return mock
