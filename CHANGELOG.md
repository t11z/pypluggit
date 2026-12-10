# Changelog

## 0.2.0 (2026-12-10)

- Breaking: build on modbus-connection. `Pluggit(unit)` takes a
  `modbus_connection.ModbusUnit` and replaces `PluggitClient`, so the library
  can share a connection (as Home Assistant's Modbus integration provides).
- Errors are `modbus_connection.ModbusError` subclasses; the `Pluggit*Error`
  classes are gone.
- Backends are optional extras: `pypluggit[pymodbus]` or `pypluggit[tmodbus]`.

## 0.1.0 (2026-12-10)

- First version: device info, live state, fan level and mode commands over
  Modbus TCP.
