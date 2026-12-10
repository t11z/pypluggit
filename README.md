# pypluggit

Async Python library for Pluggit ventilation units (Avent AP190/AP310/AP460)
over Modbus. It has no dependency on Home Assistant and is the device library
behind the Home Assistant integration.

The library builds on [modbus-connection](https://github.com/home-assistant-libs/modbus-connection):
it takes a `ModbusUnit` instead of opening its own socket, so it can share a
connection with other consumers. Inside Home Assistant that unit comes from the
Modbus integration's `async_get_unit`.

Tested against an AP310 with firmware 2.68.

## Installation

```bash
pip install "pypluggit[pymodbus]"   # or [tmodbus]; the bare package pulls no backend
```

## Usage

```python
import asyncio

from modbus_connection import ModbusTcpParams
from modbus_connection.pymodbus import ModbusConnection

from pypluggit import Pluggit


async def main() -> None:
    conn = ModbusConnection(ModbusTcpParams(host="192.0.2.10", port=502))
    try:
        pluggit = Pluggit(conn.for_unit(1))
        state = await pluggit.async_update()
        print(pluggit.device_info.serial_number, pluggit.device_info.firmware_version)
        print(state.outdoor_temperature, state.fan_level, state.unit_mode)
    finally:
        await conn.close()


asyncio.run(main())
```

### Reading

- `async_update()` reads the device information on first use, then all live
  values: temperatures T1 to T5, fan speeds, fan level, operating mode, alarm,
  bypass state and thresholds, humidity, VOC, preheater duty cycle, week
  program, filter days, operating hours and device time. It returns a
  `PluggitState` and keeps it in `state`.
- `device_info` / `async_get_device_info()` give serial number, name, device
  type, firmware version and the component flags the unit reports.

Temperatures are `None` when the unit reports no sensor (it sends 88.0 for a
missing T5). Enum values the library does not know are passed through as `int`.
Note that the component flags the unit reports are not reliable on every
firmware.

### Writing

- `async_set_fan_level(level)` sets the fan level, 0 to 4.
- `async_send_mode_command(ModeCommand.START_AWAY)` switches the operating mode.

### Errors

Communication errors are raised as `modbus_connection.ModbusError` subclasses,
for example `ModbusConnectionError` or `ModbusTimeoutError`.

## Protocol notes

The unit serves holding registers on port 502 (the unit ID is ignored). Register
addresses in this library are zero-based; Pluggit's documentation lists them as
40001 + address. Every value spans at least two registers, sent low word first.

## Development

```bash
uv sync
uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run mypy src tests
```

Releases are published to PyPI from GitHub releases through Trusted Publishing.

## License

MIT
