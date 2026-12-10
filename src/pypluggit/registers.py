"""Register map of Pluggit units and helpers to decode raw register values.

Addresses are zero-based protocol addresses (the Pluggit documentation lists
them one-based as 40001 + address). Every value occupies at least two 16-bit
registers and is transmitted low word first.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import Enum


class DataType(Enum):
    """Encoding of a register value."""

    UINT32 = "uint32"
    INT32 = "int32"
    FLOAT32 = "float32"
    UINT64 = "uint64"
    STRING32 = "string32"  # 32 bytes, two characters per register


REGISTER_COUNT: dict[DataType, int] = {
    DataType.UINT32: 2,
    DataType.INT32: 2,
    DataType.FLOAT32: 2,
    DataType.UINT64: 4,
    DataType.STRING32: 16,
}


@dataclass(frozen=True, slots=True)
class Register:
    """A value in the unit's holding register table."""

    name: str
    address: int
    data_type: DataType
    writable: bool = False

    @property
    def count(self) -> int:
        """Return the number of 16-bit registers this value spans."""
        return REGISTER_COUNT[self.data_type]


# Device information, read once.
SYSTEM_ID = Register("system_id", 2, DataType.UINT32)
SERIAL_NUMBER = Register("serial_number", 4, DataType.UINT64)
SYSTEM_NAME = Register("system_name", 8, DataType.STRING32)
FIRMWARE_VERSION = Register("firmware_version", 24, DataType.UINT32)
INSTALLED_COMPONENTS = Register("installed_components", 610, DataType.UINT32)

# Live state.
FAN1_SPEED = Register("fan1_speed", 100, DataType.FLOAT32)
FAN2_SPEED = Register("fan2_speed", 102, DataType.FLOAT32)
DATE_TIME = Register("date_time", 108, DataType.UINT32)
T1_OUTDOOR = Register("outdoor_temperature", 132, DataType.FLOAT32)
T2_SUPPLY = Register("supply_temperature", 134, DataType.FLOAT32)
T3_EXTRACT = Register("extract_temperature", 136, DataType.FLOAT32)
T4_EXHAUST = Register("exhaust_temperature", 138, DataType.FLOAT32)
T5_ROOM = Register("room_temperature", 140, DataType.FLOAT32)
PREHEATER_DUTY_CYCLE = Register("preheater_duty_cycle", 160, DataType.UINT32)
MODE_COMMAND = Register("mode_command", 168, DataType.UINT32, writable=True)
HUMIDITY = Register("humidity", 196, DataType.UINT32)
BYPASS_STATE = Register("bypass_state", 198, DataType.UINT32)
FAN_LEVEL = Register("fan_level", 324, DataType.UINT32, writable=True)
VOC = Register("voc", 430, DataType.UINT32)
BYPASS_MIN_TEMPERATURE = Register("bypass_min_temperature", 444, DataType.FLOAT32)
BYPASS_MAX_TEMPERATURE = Register("bypass_max_temperature", 446, DataType.FLOAT32)
WEEK_PROGRAM = Register("week_program", 466, DataType.UINT32)
UNIT_MODE = Register("unit_mode", 472, DataType.UINT32)
ALARM = Register("alarm", 516, DataType.UINT32)
FILTER_REMAINING = Register("filter_remaining_days", 554, DataType.UINT32)
FILTER_INTERVAL = Register("filter_interval_days", 556, DataType.UINT32)
WORK_TIME = Register("work_time_hours", 624, DataType.UINT32)

DEVICE_INFO_REGISTERS: tuple[Register, ...] = (
    SYSTEM_ID,
    SERIAL_NUMBER,
    SYSTEM_NAME,
    FIRMWARE_VERSION,
    INSTALLED_COMPONENTS,
)

STATE_REGISTERS: tuple[Register, ...] = (
    FAN1_SPEED,
    FAN2_SPEED,
    DATE_TIME,
    T1_OUTDOOR,
    T2_SUPPLY,
    T3_EXTRACT,
    T4_EXHAUST,
    T5_ROOM,
    PREHEATER_DUTY_CYCLE,
    HUMIDITY,
    BYPASS_STATE,
    FAN_LEVEL,
    VOC,
    BYPASS_MIN_TEMPERATURE,
    BYPASS_MAX_TEMPERATURE,
    WEEK_PROGRAM,
    UNIT_MODE,
    ALARM,
    FILTER_REMAINING,
    FILTER_INTERVAL,
    WORK_TIME,
)

#: Largest number of registers a single Modbus read may request.
MAX_READ_COUNT = 125


@dataclass(frozen=True, slots=True)
class ReadBlock:
    """A contiguous range of registers fetched with one request."""

    address: int
    count: int
    registers: tuple[Register, ...]


def plan_reads(
    registers: tuple[Register, ...], max_gap: int = 32
) -> tuple[ReadBlock, ...]:
    """Group registers into as few contiguous reads as sensible.

    Registers closer than ``max_gap`` are merged into one request, as long as the
    request stays within ``MAX_READ_COUNT`` registers.
    """
    blocks: list[ReadBlock] = []
    current: list[Register] = []
    start = end = 0
    for reg in sorted(registers, key=lambda r: r.address):
        reg_end = reg.address + reg.count
        if current and (
            reg.address - end > max_gap or reg_end - start > MAX_READ_COUNT
        ):
            blocks.append(ReadBlock(start, end - start, tuple(current)))
            current = []
        if not current:
            start = reg.address
            end = reg_end
        current.append(reg)
        end = max(end, reg_end)
    if current:
        blocks.append(ReadBlock(start, end - start, tuple(current)))
    return tuple(blocks)


def _to_bytes(words: list[int]) -> bytes:
    """Join registers transmitted low word first into a big-endian byte string."""
    return b"".join(struct.pack(">H", w) for w in reversed(words))


def decode(words: list[int], data_type: DataType) -> int | float | str:
    """Decode the raw registers of one value."""
    if len(words) != REGISTER_COUNT[data_type]:
        msg = f"{data_type.name} needs {REGISTER_COUNT[data_type]} registers"
        raise ValueError(msg)
    if data_type is DataType.STRING32:
        raw = b"".join(struct.pack("<H", w) for w in words)
        return raw.split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()
    raw = _to_bytes(words)
    if data_type is DataType.UINT32:
        return int(struct.unpack(">I", raw)[0])
    if data_type is DataType.INT32:
        return int(struct.unpack(">i", raw)[0])
    if data_type is DataType.FLOAT32:
        return float(struct.unpack(">f", raw)[0])
    return int(struct.unpack(">Q", raw)[0])


def encode(value: int, data_type: DataType) -> list[int]:
    """Encode an integer value for writing, low word first."""
    if data_type is DataType.UINT32:
        raw = struct.pack(">I", value)
    elif data_type is DataType.INT32:
        raw = struct.pack(">i", value)
    else:
        msg = f"Writing {data_type.name} is not supported"
        raise ValueError(msg)
    high, low = struct.unpack(">HH", raw)
    return [low, high]
