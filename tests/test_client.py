from datetime import datetime

import pytest
from pymodbus.exceptions import ConnectionException, ModbusException

from pypluggit import (
    Alarm,
    BypassState,
    Component,
    ModeCommand,
    PluggitClient,
    PluggitConnectionError,
    PluggitResponseError,
    UnitMode,
)

from .conftest import FakeModbusClient


async def test_device_info(fake: list[FakeModbusClient]) -> None:
    async with PluggitClient("10.0.0.2") as client:
        info = await client.async_get_device_info()
        assert client.connected
    assert info.serial_number == 1903051550882
    assert info.name == "Ventilation unit"
    assert info.device_type == 2
    assert info.firmware_version == "2.68"
    assert info.has(Component.WEEK_PROGRAM)
    assert not info.has(Component.HAC1)
    assert not client.connected


async def test_device_info_is_cached(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    first = await client.async_get_device_info()
    reads = len(fake[0].reads)
    assert await client.async_get_device_info() is first
    assert len(fake[0].reads) == reads
    await client.async_get_device_info(refresh=True)
    assert len(fake[0].reads) > reads


async def test_state(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    state = await client.async_get_state()
    assert state.outdoor_temperature == 11.6
    assert state.supply_temperature == 16.7
    assert state.extract_temperature == 24.2
    assert state.exhaust_temperature == 12.8
    assert state.room_temperature is None  # 88.0 means no T5 sensor
    assert state.fan1_speed == 1139
    assert state.fan_level == 2
    assert state.unit_mode is UnitMode.MANUAL
    assert state.alarm is Alarm.NONE
    assert state.bypass_state is BypassState.CLOSED
    assert state.bypass_min_temperature == 13.0
    assert state.bypass_max_temperature == 21.0
    assert state.filter_remaining_days == 133
    assert state.filter_interval_days == 360
    assert state.work_time_hours == 62015
    assert state.device_time == datetime(2026, 12, 10, 14, 42, 47)
    assert len(fake[0].reads) == 7


async def test_unknown_enum_value_is_kept(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    fake[0].memory[472] = 99
    fake[0].memory[516] = 42
    state = await client.async_get_state()
    assert state.unit_mode == 99
    assert not isinstance(state.unit_mode, UnitMode)
    assert state.alarm == 42


async def test_connect_failure(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    fake[0].connect_result = False
    with pytest.raises(PluggitConnectionError):
        await client.async_get_state()


async def test_connect_exception(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    fake[0].connect_exc = OSError("unreachable")
    with pytest.raises(PluggitConnectionError):
        await client.connect()


@pytest.mark.parametrize(
    "exc", [ConnectionException("gone"), ModbusException("timeout")]
)
async def test_read_exception(fake: list[FakeModbusClient], exc: BaseException) -> None:
    client = PluggitClient("10.0.0.2")
    fake[0].read_exc = exc
    with pytest.raises(PluggitConnectionError):
        await client.async_get_state()


async def test_read_rejected(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    fake[0].reject = True
    with pytest.raises(PluggitResponseError):
        await client.async_get_state()


async def test_short_read(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    fake[0].short_read = True
    with pytest.raises(PluggitResponseError):
        await client.async_get_state()


async def test_set_fan_level(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    await client.async_set_fan_level(3)
    assert fake[0].writes == [(324, [3, 0])]


@pytest.mark.parametrize("level", [-1, 5])
async def test_set_fan_level_out_of_range(
    fake: list[FakeModbusClient], level: int
) -> None:
    client = PluggitClient("10.0.0.2")
    with pytest.raises(ValueError, match="Fan level"):
        await client.async_set_fan_level(level)
    assert fake[0].writes == []


async def test_mode_command(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    await client.async_send_mode_command(ModeCommand.END_AWAY)
    assert fake[0].writes == [(168, [0x8010, 0])]


async def test_mode_command_rejects_unknown(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    with pytest.raises(ValueError):
        await client.async_send_mode_command(0x1234)  # type: ignore[arg-type]


async def test_write_rejected(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    fake[0].reject = True
    with pytest.raises(PluggitResponseError):
        await client.async_set_fan_level(1)


async def test_write_exception(fake: list[FakeModbusClient]) -> None:
    client = PluggitClient("10.0.0.2")
    fake[0].write_exc = ModbusException("timeout")
    with pytest.raises(PluggitConnectionError):
        await client.async_set_fan_level(1)
