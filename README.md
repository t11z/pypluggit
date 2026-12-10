# pypluggit

Async Python client for Pluggit ventilation units (Avent AP190/AP310/AP460) over
Modbus TCP. It has no dependency on Home Assistant and is meant as the device
library behind a Home Assistant integration.

Tested against an AP310 with firmware 2.68.

## Installation

```bash
pip install pypluggit
```

## Usage

```python
import asyncio

from pypluggit import PluggitClient


async def main() -> None:
    async with PluggitClient("192.0.2.10") as client:
        info = await client.async_get_device_info()
        print(info.serial_number, info.firmware_version)

        state = await client.async_get_state()
        print(state.outdoor_temperature, state.fan_level, state.unit_mode)


asyncio.run(main())
```

### Reading

- `async_get_device_info()` returns serial number, name, device type, firmware
  version and the component flags the unit reports. The result is cached.
- `async_get_state()` returns temperatures T1 to T5, fan speeds, fan level,
  operating mode, alarm, bypass state and thresholds, humidity, VOC, preheater
  duty cycle, week program, filter days and operating hours. It needs seven
  Modbus requests.

Temperatures are `None` when the unit reports no sensor (it sends 88.0 for a
missing T5). Enum values the library does not know are passed through as `int`.

### Writing

- `async_set_fan_level(level)` sets the fan level, 0 to 4.
- `async_send_mode_command(ModeCommand.START_AWAY)` switches the operating mode.

### Errors

All errors derive from `PluggitError`: `PluggitConnectionError` when the unit is
unreachable or the connection drops, `PluggitResponseError` when the unit answers
with a Modbus exception or unexpected data.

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
