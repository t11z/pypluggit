from datetime import datetime

import pytest
from modbus_connection import (
    IllegalDataAddressError,
    ModbusConnectionError,
    ModbusError,
)
from modbus_connection.mock import MockModbusUnit, WriteEvent

from pypluggit import (
    Alarm,
    BypassState,
    Component,
    ModeCommand,
    Pluggit,
    UnitMode,
)


async def test_device_info(unit: MockModbusUnit) -> None:
    pluggit = Pluggit(unit)
    info = await pluggit.async_get_device_info()
    assert info.serial_number == 1903051550882
    assert info.name == "Ventilation unit"
    assert info.device_type == 2
    assert info.firmware_version == "2.68"
    assert info.has(Component.WEEK_PROGRAM)
    assert not info.has(Component.HAC1)
    assert pluggit.device_info is info


async def test_device_info_is_read_once(unit: MockModbusUnit) -> None:
    pluggit = Pluggit(unit)
    await pluggit.async_update()
    reads = len(unit.read_events)
    await pluggit.async_update()
    await pluggit.async_get_device_info()
    # Second poll reads only the live block(s), not the info block(s) again.
    assert 0 < len(unit.read_events) - reads < reads


async def test_state(unit: MockModbusUnit) -> None:
    pluggit = Pluggit(unit)
    state = await pluggit.async_update()
    assert pluggit.state is state
    assert state.outdoor_temperature == 11.6
    assert state.supply_temperature == 16.7
    assert state.extract_temperature == 24.2
    assert state.exhaust_temperature == 12.8
    assert state.room_temperature is None  # 88.0 means no T5 sensor
    assert state.fan1_speed == 1139
    assert state.fan2_speed == 1128
    assert state.fan_level == 2
    assert state.unit_mode is UnitMode.MANUAL
    assert state.alarm is Alarm.NONE
    assert state.bypass_state is BypassState.CLOSED
    assert state.bypass_min_temperature == 13.0
    assert state.bypass_max_temperature == 21.0
    assert state.humidity == 0
    assert state.voc == 0
    assert state.preheater_duty_cycle == 0
    assert state.week_program == 2
    assert state.filter_remaining_days == 133
    assert state.filter_interval_days == 360
    assert state.work_time_hours == 62015
    assert state.device_time == datetime(2026, 12, 10, 14, 42, 47)


async def test_unknown_enum_value_is_kept(unit: MockModbusUnit) -> None:
    unit.holding[472] = 99
    unit.holding[516] = 42
    state = await Pluggit(unit).async_update()
    assert state.unit_mode == 99
    assert not isinstance(state.unit_mode, UnitMode)
    assert state.alarm == 42


async def test_nan_fan_speed_raises(unit: MockModbusUnit) -> None:
    unit.holding[100] = 0
    unit.holding[101] = 0x7FC0  # NaN, high word
    with pytest.raises(ValueError, match="NaN"):
        await Pluggit(unit).async_update()


async def test_properties_before_update(unit: MockModbusUnit) -> None:
    pluggit = Pluggit(unit)
    with pytest.raises(RuntimeError):
        _ = pluggit.state
    with pytest.raises(RuntimeError):
        _ = pluggit.device_info


async def test_connection_error_propagates(unit: MockModbusUnit) -> None:
    unit.fail_requests(ModbusConnectionError("down"))
    with pytest.raises(ModbusConnectionError):
        await Pluggit(unit).async_update()


async def test_failed_setup_is_retried(unit: MockModbusUnit) -> None:
    pluggit = Pluggit(unit)
    unit.fail_read(2, IllegalDataAddressError())
    with pytest.raises(ModbusError):
        await pluggit.async_update()
    unit.fail_read(2, None)
    assert (await pluggit.async_update()).fan_level == 2


async def test_set_fan_level(unit: MockModbusUnit) -> None:
    events: list[WriteEvent] = []
    unit.on_write(events.append)
    await Pluggit(unit).async_set_fan_level(3)
    assert [(e.address, e.values) for e in events] == [(324, [3, 0])]


@pytest.mark.parametrize("level", [-1, 5])
async def test_set_fan_level_out_of_range(unit: MockModbusUnit, level: int) -> None:
    events: list[WriteEvent] = []
    unit.on_write(events.append)
    with pytest.raises(ValueError, match="Fan level"):
        await Pluggit(unit).async_set_fan_level(level)
    assert events == []


async def test_mode_command(unit: MockModbusUnit) -> None:
    events: list[WriteEvent] = []
    unit.on_write(events.append)
    await Pluggit(unit).async_send_mode_command(ModeCommand.END_AWAY)
    assert [(e.address, e.values) for e in events] == [(168, [0x8010, 0])]


async def test_mode_command_rejects_unknown(unit: MockModbusUnit) -> None:
    with pytest.raises(ValueError):
        await Pluggit(unit).async_send_mode_command(0x1234)  # type: ignore[arg-type]
