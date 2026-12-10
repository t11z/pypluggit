"""Async Modbus TCP client for Pluggit ventilation units."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from types import TracebackType
from typing import Self

from pymodbus.client import AsyncModbusTcpClient
from pymodbus.exceptions import ConnectionException, ModbusException

from . import registers as r
from .const import (
    DEFAULT_DEVICE_ID,
    DEFAULT_PORT,
    DEFAULT_TIMEOUT,
    FAN_LEVEL_MAX,
    FAN_LEVEL_MIN,
    NO_SENSOR_TEMPERATURE,
    Alarm,
    BypassState,
    Component,
    ModeCommand,
    UnitMode,
)
from .exceptions import PluggitConnectionError, PluggitResponseError
from .models import PluggitDeviceInfo, PluggitState

_LOGGER = logging.getLogger(__name__)

Value = int | float | str


def _enum[E: (UnitMode, Alarm, BypassState)](cls: type[E], value: int) -> E | int:
    """Return the enum member for value, or the plain integer if unknown."""
    try:
        return cls(value)
    except ValueError:
        return value


def _temperature(value: float) -> float | None:
    """Round a temperature and map the unit's no-sensor marker to None."""
    if value == NO_SENSOR_TEMPERATURE:
        return None
    return round(value, 1)


class PluggitClient:
    """Talk to one Pluggit unit over Modbus TCP.

    All requests are serialized, since the unit handles one request at a time.
    The connection is opened on first use and reopened after it drops.
    """

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        *,
        device_id: int = DEFAULT_DEVICE_ID,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        """Create a client; no connection is made until the first request."""
        self.host = host
        self.port = port
        self._device_id = device_id
        self._client = AsyncModbusTcpClient(host, port=port, timeout=timeout)
        self._lock = asyncio.Lock()
        self._device_info: PluggitDeviceInfo | None = None

    async def __aenter__(self) -> Self:
        """Connect when used as an async context manager."""
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        """Close the connection on leaving the context."""
        self.close()

    @property
    def connected(self) -> bool:
        """Return whether the TCP connection is open."""
        return bool(self._client.connected)

    async def connect(self) -> None:
        """Open the connection to the unit."""
        if self._client.connected:
            return
        try:
            ok = await self._client.connect()
        except (ModbusException, OSError) as err:
            msg = f"Cannot connect to {self.host}:{self.port}"
            raise PluggitConnectionError(msg) from err
        if not ok:
            msg = f"Cannot connect to {self.host}:{self.port}"
            raise PluggitConnectionError(msg)

    def close(self) -> None:
        """Close the connection."""
        self._client.close()

    async def _read(self, address: int, count: int) -> list[int]:
        await self.connect()
        try:
            response = await self._client.read_holding_registers(
                address, count=count, device_id=self._device_id
            )
        except ConnectionException as err:
            msg = f"Connection to {self.host} lost"
            raise PluggitConnectionError(msg) from err
        except ModbusException as err:
            msg = f"Reading {count} registers at {address} failed: {err}"
            raise PluggitConnectionError(msg) from err
        if response.isError():
            msg = f"Unit rejected reading {count} registers at {address}: {response}"
            raise PluggitResponseError(msg)
        words = list(response.registers)
        if len(words) != count:
            msg = f"Expected {count} registers at {address}, got {len(words)}"
            raise PluggitResponseError(msg)
        return words

    async def _write(self, address: int, words: list[int]) -> None:
        await self.connect()
        try:
            response = await self._client.write_registers(
                address, words, device_id=self._device_id
            )
        except ModbusException as err:
            msg = f"Writing registers at {address} failed: {err}"
            raise PluggitConnectionError(msg) from err
        if response.isError():
            msg = f"Unit rejected writing registers at {address}: {response}"
            raise PluggitResponseError(msg)

    async def async_read(self, registers: tuple[r.Register, ...]) -> dict[str, Value]:
        """Read and decode the given registers, merging nearby ones into blocks."""
        values: dict[str, Value] = {}
        async with self._lock:
            for block in r.plan_reads(registers):
                words = await self._read(block.address, block.count)
                for reg in block.registers:
                    offset = reg.address - block.address
                    values[reg.name] = r.decode(
                        words[offset : offset + reg.count], reg.data_type
                    )
        return values

    async def async_get_device_info(
        self, *, refresh: bool = False
    ) -> PluggitDeviceInfo:
        """Return serial number, name, firmware and installed components.

        The result is cached; pass ``refresh=True`` to read it again.
        """
        if self._device_info is not None and not refresh:
            return self._device_info
        v = await self.async_read(r.DEVICE_INFO_REGISTERS)
        system_id = int(v[r.SYSTEM_ID.name])
        firmware = int(v[r.FIRMWARE_VERSION.name])
        components = (system_id | int(v[r.INSTALLED_COMPONENTS.name])) & 0xFFFF
        self._device_info = PluggitDeviceInfo(
            serial_number=int(v[r.SERIAL_NUMBER.name]),
            name=str(v[r.SYSTEM_NAME.name]),
            device_type=(system_id >> 24) & 0xFF,
            firmware_version=f"{(firmware >> 8) & 0xFF}.{firmware & 0xFF:02d}",
            components=Component(components),
        )
        return self._device_info

    async def async_get_state(self) -> PluggitState:
        """Read all live values in one go."""
        v = await self.async_read(r.STATE_REGISTERS)

        def num(reg: r.Register) -> float:
            return float(v[reg.name])

        def integer(reg: r.Register) -> int:
            return int(v[reg.name])

        return PluggitState(
            outdoor_temperature=_temperature(num(r.T1_OUTDOOR)),
            supply_temperature=_temperature(num(r.T2_SUPPLY)),
            extract_temperature=_temperature(num(r.T3_EXTRACT)),
            exhaust_temperature=_temperature(num(r.T4_EXHAUST)),
            room_temperature=_temperature(num(r.T5_ROOM)),
            fan1_speed=round(num(r.FAN1_SPEED)),
            fan2_speed=round(num(r.FAN2_SPEED)),
            fan_level=integer(r.FAN_LEVEL),
            unit_mode=_enum(UnitMode, integer(r.UNIT_MODE)),
            alarm=_enum(Alarm, integer(r.ALARM)),
            bypass_state=_enum(BypassState, integer(r.BYPASS_STATE)),
            bypass_min_temperature=round(num(r.BYPASS_MIN_TEMPERATURE), 1),
            bypass_max_temperature=round(num(r.BYPASS_MAX_TEMPERATURE), 1),
            humidity=integer(r.HUMIDITY),
            voc=integer(r.VOC),
            preheater_duty_cycle=integer(r.PREHEATER_DUTY_CYCLE),
            week_program=integer(r.WEEK_PROGRAM),
            filter_remaining_days=integer(r.FILTER_REMAINING),
            filter_interval_days=integer(r.FILTER_INTERVAL),
            work_time_hours=integer(r.WORK_TIME),
            # The unit keeps local time but encodes it as a Unix timestamp.
            device_time=datetime.fromtimestamp(integer(r.DATE_TIME), UTC).replace(
                tzinfo=None
            ),
        )

    async def async_set_fan_level(self, level: int) -> None:
        """Set the fan level (0 to 4) used in manual mode."""
        if not FAN_LEVEL_MIN <= level <= FAN_LEVEL_MAX:
            msg = f"Fan level must be {FAN_LEVEL_MIN}..{FAN_LEVEL_MAX}, got {level}"
            raise ValueError(msg)
        async with self._lock:
            await self._write(
                r.FAN_LEVEL.address, r.encode(level, r.FAN_LEVEL.data_type)
            )

    async def async_send_mode_command(self, command: ModeCommand) -> None:
        """Switch the unit's operating mode, e.g. start away or summer mode."""
        command = ModeCommand(command)
        async with self._lock:
            await self._write(
                r.MODE_COMMAND.address,
                r.encode(int(command), r.MODE_COMMAND.data_type),
            )
