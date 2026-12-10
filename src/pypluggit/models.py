"""Data models returned by the client."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from .const import Alarm, BypassState, Component, UnitMode


@dataclass(frozen=True, slots=True)
class PluggitDeviceInfo:
    """Static information about a unit."""

    serial_number: int
    name: str
    device_type: int
    firmware_version: str
    components: Component

    def has(self, component: Component) -> bool:
        """Return whether the given component is installed."""
        return component in self.components


@dataclass(frozen=True, slots=True)
class PluggitState:
    """A snapshot of the unit's live values.

    Temperatures are ``None`` when the unit reports no sensor for them.
    Enumerated values the library does not know are kept as plain integers.
    Humidity and VOC read 0 on units without those sensors.
    """

    outdoor_temperature: float | None
    supply_temperature: float | None
    extract_temperature: float | None
    exhaust_temperature: float | None
    room_temperature: float | None
    fan1_speed: float
    fan2_speed: float
    fan_level: int
    unit_mode: UnitMode | int
    alarm: Alarm | int
    bypass_state: BypassState | int
    bypass_min_temperature: float
    bypass_max_temperature: float
    humidity: int
    voc: int
    preheater_duty_cycle: int
    week_program: int
    filter_remaining_days: int
    filter_interval_days: int
    work_time_hours: int
    device_time: datetime
