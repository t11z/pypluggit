"""Pluggit device model on top of a shared Modbus unit.

Register addresses are zero-based protocol addresses; the Pluggit documentation
lists them one-based as 40001 + address. Every value spans at least two 16-bit
registers and is transmitted low word first.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, override

from modbus_connection import ModbusUnit
from modbus_connection.model import Component, Device, RegisterField, float32, uint32
from modbus_connection.model import uint64 as _uint64

from .const import (
    FAN_LEVEL_MAX,
    FAN_LEVEL_MIN,
    NO_SENSOR_TEMPERATURE,
    Alarm,
    BypassState,
    ModeCommand,
    UnitMode,
)
from .const import (
    Component as ComponentFlag,
)
from .models import PluggitDeviceInfo, PluggitState


class _SwappedString(RegisterField[str]):
    """ASCII string with the two bytes of every register swapped."""

    def decode(self, words: list[int], scale_exponent: int | None = None) -> str:
        raw = b"".join((w & 0xFFFF).to_bytes(2, "little") for w in words)
        return raw.split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()


def _u32(address: int, *, writable: bool = False) -> Any:
    return uint32(address, word_order="little", writable=writable)


def _f32(address: int) -> Any:
    return float32(address, word_order="little")


class PluggitInfo(Component):
    """Registers that describe the unit and never change at runtime."""

    max_gap = 32

    system_id = _u32(2)
    serial_number = _uint64(4, word_order="little")
    system_name = _SwappedString(8, count=16)
    firmware_version = _u32(24)
    installed_components = _u32(610)


class PluggitStatus(Component):
    """Live values, read on every poll."""

    max_gap = 32

    fan1_speed = _f32(100)
    fan2_speed = _f32(102)
    date_time = _u32(108)
    outdoor_temperature = _f32(132)
    supply_temperature = _f32(134)
    extract_temperature = _f32(136)
    exhaust_temperature = _f32(138)
    room_temperature = _f32(140)
    preheater_duty_cycle = _u32(160)
    humidity = _u32(196)
    bypass_state = _u32(198)
    fan_level = _u32(324, writable=True)
    voc = _u32(430)
    bypass_min_temperature = _f32(444)
    bypass_max_temperature = _f32(446)
    week_program = _u32(466)
    unit_mode = _u32(472)
    alarm = _u32(516)
    filter_remaining_days = _u32(554)
    filter_interval_days = _u32(556)
    work_time_hours = _u32(624)


class PluggitCommands(Component):
    """Write-only command registers."""

    mode_command = _u32(168, writable=True)


def _enum[E: (UnitMode, Alarm, BypassState)](cls: type[E], value: int) -> E | int:
    """Return the enum member for value, or the plain integer if unknown."""
    try:
        return cls(value)
    except ValueError:
        return value


def _temperature(value: float | None) -> float | None:
    """Round a temperature and map the unit's no-sensor marker to None."""
    if value is None or value == NO_SENSOR_TEMPERATURE:
        return None
    return round(value, 1)


def _int(value: int | None) -> int:
    if value is None:  # pragma: no cover - uint32 never decodes to None
        msg = "Register returned no value"
        raise ValueError(msg)
    return int(value)


def _float(value: float | None) -> float:
    if value is None:
        msg = "Register returned NaN"
        raise ValueError(msg)
    return float(value)


class Pluggit(Device):
    """A Pluggit ventilation unit (AP190/AP310/AP460) reached through a Modbus unit.

    Pass any ``modbus_connection.ModbusUnit``: in Home Assistant the one from
    ``async_get_unit``, standalone one from ``ModbusConnection.for_unit``.
    """

    def __init__(self, unit: ModbusUnit) -> None:
        """Create the device; nothing is read until the first update."""
        super().__init__(unit)
        self._info = PluggitInfo(unit)
        self._status = PluggitStatus(unit)
        self._commands = PluggitCommands(unit)
        self._device_info: PluggitDeviceInfo | None = None
        self._state: PluggitState | None = None

    @override
    async def _async_setup(self) -> None:
        await self._info.async_update()
        info = self._info
        system_id = _int(info.system_id)
        firmware = _int(info.firmware_version)
        components = (system_id | _int(info.installed_components)) & 0xFFFF
        self._device_info = PluggitDeviceInfo(
            serial_number=_int(info.serial_number),
            name=info.system_name or "",
            device_type=(system_id >> 24) & 0xFF,
            firmware_version=f"{(firmware >> 8) & 0xFF}.{firmware & 0xFF:02d}",
            components=ComponentFlag(components),
        )

    @property
    def device_info(self) -> PluggitDeviceInfo:
        """Static information, available after the first update."""
        if self._device_info is None:
            msg = "Call async_update() first"
            raise RuntimeError(msg)
        return self._device_info

    @property
    def state(self) -> PluggitState:
        """The values of the last update."""
        if self._state is None:
            msg = "Call async_update() first"
            raise RuntimeError(msg)
        return self._state

    async def async_get_device_info(self) -> PluggitDeviceInfo:
        """Read (once) and return the static device information."""
        await self.async_ensure_setup()
        return self.device_info

    async def async_update(self) -> PluggitState:
        """Read all live values; reads the device information on first use.

        Raises ``modbus_connection.ModbusError`` subclasses on failure.
        """
        await self.async_ensure_setup()
        await self._status.async_update()
        s = self._status
        self._state = PluggitState(
            outdoor_temperature=_temperature(s.outdoor_temperature),
            supply_temperature=_temperature(s.supply_temperature),
            extract_temperature=_temperature(s.extract_temperature),
            exhaust_temperature=_temperature(s.exhaust_temperature),
            room_temperature=_temperature(s.room_temperature),
            fan1_speed=round(_float(s.fan1_speed)),
            fan2_speed=round(_float(s.fan2_speed)),
            fan_level=_int(s.fan_level),
            unit_mode=_enum(UnitMode, _int(s.unit_mode)),
            alarm=_enum(Alarm, _int(s.alarm)),
            bypass_state=_enum(BypassState, _int(s.bypass_state)),
            bypass_min_temperature=round(_float(s.bypass_min_temperature), 1),
            bypass_max_temperature=round(_float(s.bypass_max_temperature), 1),
            humidity=_int(s.humidity),
            voc=_int(s.voc),
            preheater_duty_cycle=_int(s.preheater_duty_cycle),
            week_program=_int(s.week_program),
            filter_remaining_days=_int(s.filter_remaining_days),
            filter_interval_days=_int(s.filter_interval_days),
            work_time_hours=_int(s.work_time_hours),
            # The unit keeps local time but encodes it as a Unix timestamp.
            device_time=datetime.fromtimestamp(_int(s.date_time), UTC).replace(
                tzinfo=None
            ),
        )
        return self._state

    async def async_set_fan_level(self, level: int) -> None:
        """Set the fan level (0 to 4) used in manual mode."""
        if not FAN_LEVEL_MIN <= level <= FAN_LEVEL_MAX:
            msg = f"Fan level must be {FAN_LEVEL_MIN}..{FAN_LEVEL_MAX}, got {level}"
            raise ValueError(msg)
        await self._status.write("fan_level", level)

    async def async_send_mode_command(self, command: ModeCommand) -> None:
        """Switch the unit's operating mode, e.g. start away or summer mode."""
        await self._commands.write("mode_command", int(ModeCommand(command)))
