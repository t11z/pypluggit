"""Constants and enumerations for Pluggit ventilation units."""

from __future__ import annotations

from enum import IntEnum, IntFlag

DEFAULT_PORT = 502
DEFAULT_DEVICE_ID = 1
DEFAULT_TIMEOUT = 5.0

#: The unit reports this value for T5 when no room sensor is connected.
NO_SENSOR_TEMPERATURE = 88.0

FAN_LEVEL_MIN = 0
FAN_LEVEL_MAX = 4


class UnitMode(IntEnum):
    """Operating state reported by the unit (prmCurrentBLState)."""

    STANDBY = 0
    MANUAL = 1
    DEMAND = 2
    WEEK_PROGRAM = 3
    SERVO_FLOW = 4
    AWAY = 5
    SUMMER = 6
    DI_OVERRIDE = 7
    HYGROSTAT_OVERRIDE = 8
    FIREPLACE = 9
    INSTALLER = 10
    FAIL_SAFE_1 = 11
    FAIL_SAFE_2 = 12
    FAIL_OFF = 13
    DEFROST_OFF = 14
    DEFROST = 15
    NIGHT = 16


class ModeCommand(IntEnum):
    """Commands accepted by the mode register (prmRamIdxUnitMode)."""

    DEMAND = 0x0002
    MANUAL = 0x0004
    WEEK_PROGRAM = 0x0008
    START_AWAY = 0x0010
    END_AWAY = 0x8010
    START_NIGHT = 0x0020
    END_NIGHT = 0x8020
    START_FIREPLACE = 0x0040
    END_FIREPLACE = 0x8040
    START_MANUAL_BYPASS = 0x0080
    END_MANUAL_BYPASS = 0x8080
    START_SUMMER = 0x0800
    END_SUMMER = 0x8800


class Alarm(IntEnum):
    """Last active alarm (prmLastActiveAlarm)."""

    NONE = 0
    EXHAUST_FAN = 1
    SUPPLY_FAN = 2
    BYPASS = 3
    T1_OUTDOOR = 4
    T2_SUPPLY = 5
    T3_EXTRACT = 6
    T4_EXHAUST = 7
    T5_ROOM = 8
    HUMIDITY_SENSOR = 9
    OUTDOOR_TEMPERATURE = 10
    SUPPLY_TEMPERATURE = 11
    OVERHEAT = 12
    COMMUNICATION = 13
    FIRE = 14
    HIGH_WATER_LEVEL = 15
    FIRE_PROTECTION = 16


class BypassState(IntEnum):
    """Bypass damper state (prmRamIdxBypassActualState)."""

    CLOSED = 0
    IN_PROGRESS = 1
    CLOSING = 32
    OPENING = 64
    OPENED = 255


class Component(IntFlag):
    """Installed components, from the low word of the system ID."""

    FIREPLACE = 0x0001
    WEEK_PROGRAM = 0x0002
    BYPASS = 0x0004
    LEFT_RIGHT_SWITCH = 0x0008
    PREHEATER = 0x0010
    SERVO_FLOW = 0x0020
    HUMIDITY_SENSOR = 0x0040
    VOC_SENSOR = 0x0080
    EXTERNAL_OVERRIDE = 0x0100
    HAC1 = 0x0200
    HRC2 = 0x0400
    PC_TOOL = 0x0800
    APPS = 0x1000
    ZIGBEE = 0x2000
    DI1_OVERRIDE = 0x4000
    DI2_OVERRIDE = 0x8000
