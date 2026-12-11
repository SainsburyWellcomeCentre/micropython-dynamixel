"""Dynamixel control-table definitions.

Each model family has its own register map.  ``ControlTableItem`` holds
model-independent register names; each ``*_CONTROL_TABLE`` dict maps those
names to ``(address, length_in_bytes)`` for one family (or the extra
registers of a variant, merged on top of a base table).

``get_control_table(model)`` returns the map for a model number.

Where a family names a register differently but it means the same thing,
the table also lists it under the common name (e.g. the XL-320's
CONTROL_MODE is also OPERATING_MODE), so the driver needs no special cases.
"""

from .model import DynamixelModel as M


# ── Control-table item constants ─────────────────────────────────────
class ControlTableItem:
    """Abstract register IDs used as keys in the control-table dicts.

    These integers do **not** correspond to physical addresses; they are
    model-independent identifiers resolved to ``(addr, length)`` via the
    dict returned by ``get_control_table()``.
    """

    MODEL_NUMBER = 0
    MODEL_INFORMATION = 1
    FIRMWARE_VERSION = 2
    PROTOCOL_VERSION = 3
    ID = 4
    SECONDARY_ID = 5
    BAUD_RATE = 6
    DRIVE_MODE = 7
    CONTROL_MODE = 8
    OPERATING_MODE = 9
    CW_ANGLE_LIMIT = 10
    CCW_ANGLE_LIMIT = 11
    TEMPERATURE_LIMIT = 12
    MIN_VOLTAGE_LIMIT = 13
    MAX_VOLTAGE_LIMIT = 14
    PWM_LIMIT = 15
    CURRENT_LIMIT = 16
    VELOCITY_LIMIT = 17
    MAX_POSITION_LIMIT = 18
    MIN_POSITION_LIMIT = 19
    ACCELERATION_LIMIT = 20
    MAX_TORQUE = 21
    HOMING_OFFSET = 22
    MOVING_THRESHOLD = 23
    MULTI_TURN_OFFSET = 24
    RESOLUTION_DIVIDER = 25
    EXTERNAL_PORT_MODE_1 = 26
    EXTERNAL_PORT_MODE_2 = 27
    EXTERNAL_PORT_MODE_3 = 28
    EXTERNAL_PORT_MODE_4 = 29
    STATUS_RETURN_LEVEL = 30
    RETURN_DELAY_TIME = 31
    ALARM_LED = 32
    SHUTDOWN = 33
    TORQUE_ENABLE = 34
    DXL_LED = 35
    DXL_LED_RED = 36
    DXL_LED_GREEN = 37
    DXL_LED_BLUE = 38
    REGISTERED_INSTRUCTION = 39
    HARDWARE_ERROR_STATUS = 40
    VELOCITY_P_GAIN = 41
    VELOCITY_I_GAIN = 42
    POSITION_P_GAIN = 43
    POSITION_I_GAIN = 44
    POSITION_D_GAIN = 45
    FEEDFORWARD_1ST_GAIN = 46
    FEEDFORWARD_2ND_GAIN = 47
    P_GAIN = 48
    I_GAIN = 49
    D_GAIN = 50
    CW_COMPLIANCE_MARGIN = 51
    CCW_COMPLIANCE_MARGIN = 52
    CW_COMPLIANCE_SLOPE = 53
    CCW_COMPLIANCE_SLOPE = 54
    GOAL_PWM = 55
    GOAL_TORQUE = 56
    GOAL_CURRENT = 57
    GOAL_POSITION = 58
    GOAL_VELOCITY = 59
    GOAL_ACCELERATION = 60
    MOVING_SPEED = 61
    PRESENT_PWM = 62
    PRESENT_LOAD = 63
    PRESENT_SPEED = 64
    PRESENT_CURRENT = 65
    PRESENT_POSITION = 66
    PRESENT_VELOCITY = 67
    PRESENT_VOLTAGE = 68
    PRESENT_TEMPERATURE = 69
    TORQUE_LIMIT = 70
    REGISTERED = 71
    MOVING = 72
    LOCK = 73
    PUNCH = 74
    CURRENT = 75
    SENSED_CURRENT = 76
    REALTIME_TICK = 77
    TORQUE_CTRL_MODE_ENABLE = 78
    BUS_WATCHDOG = 79
    PROFILE_ACCELERATION = 80
    PROFILE_VELOCITY = 81
    MOVING_STATUS = 82
    VELOCITY_TRAJECTORY = 83
    POSITION_TRAJECTORY = 84
    PRESENT_INPUT_VOLTAGE = 85
    EXTERNAL_PORT_DATA_1 = 86
    EXTERNAL_PORT_DATA_2 = 87
    EXTERNAL_PORT_DATA_3 = 88
    EXTERNAL_PORT_DATA_4 = 89
    STARTUP_CONFIGURATION = 90
    POSITION_LIMIT_THRESHOLD = 91
    IN_POSITION_THRESHOLD = 92
    FOLLOWING_ERROR_THRESHOLD = 93
    INVERTER_TEMPERATURE_LIMIT = 94
    MOTOR_TEMPERATURE_LIMIT = 95
    ELECTRONIC_GEAR_RATIO_NUMERATOR = 96
    ELECTRONIC_GEAR_RATIO_DENOMINATOR = 97
    SAFE_STOP_TIME = 98
    BRAKE_DELAY = 99
    GOAL_UPDATE_DELAY = 100
    OVEREXCITATION_VOLTAGE = 101
    NORMAL_EXCITATION_VOLTAGE = 102
    OVEREXCITATION_TIME = 103
    PRESENT_VELOCITY_LPF_FREQUENCY = 104
    GOAL_CURRENT_LPF_FREQUENCY = 105
    POSITION_FF_LPF_TIME = 106
    VELOCITY_FF_LPF_TIME = 107
    CONTROLLER_STATE = 108
    ERROR_CODE = 109
    ERROR_CODE_HISTORY1 = 110
    HYBRID_SAVE = 111
    PROFILE_ACCELERATION_TIME = 112
    PROFILE_TIME = 113
    PWM_OFFSET = 114
    CURRENT_OFFSET = 115
    VELOCITY_OFFSET = 116
    PRESENT_MOTOR_TEMPERATURE = 117


# ── Protocol 1.0 base table  (AX, DX, RX series) ────────────────────

CONTROL_TABLE_1_0 = {
    # angle limits under their common names
    ControlTableItem.MIN_POSITION_LIMIT: (6, 2),
    ControlTableItem.MAX_POSITION_LIMIT: (8, 2),
    ControlTableItem.MODEL_NUMBER: (0, 2),
    ControlTableItem.FIRMWARE_VERSION: (2, 1),
    ControlTableItem.ID: (3, 1),
    ControlTableItem.BAUD_RATE: (4, 1),
    ControlTableItem.RETURN_DELAY_TIME: (5, 1),
    ControlTableItem.CW_ANGLE_LIMIT: (6, 2),
    ControlTableItem.CCW_ANGLE_LIMIT: (8, 2),
    ControlTableItem.TEMPERATURE_LIMIT: (11, 1),
    ControlTableItem.MIN_VOLTAGE_LIMIT: (12, 1),
    ControlTableItem.MAX_VOLTAGE_LIMIT: (13, 1),
    ControlTableItem.MAX_TORQUE: (14, 2),
    ControlTableItem.STATUS_RETURN_LEVEL: (16, 1),
    ControlTableItem.ALARM_LED: (17, 1),
    ControlTableItem.SHUTDOWN: (18, 1),
    ControlTableItem.TORQUE_ENABLE: (24, 1),
    ControlTableItem.DXL_LED: (25, 1),
    ControlTableItem.CW_COMPLIANCE_MARGIN: (26, 1),
    ControlTableItem.CCW_COMPLIANCE_MARGIN: (27, 1),
    ControlTableItem.CW_COMPLIANCE_SLOPE: (28, 1),
    ControlTableItem.CCW_COMPLIANCE_SLOPE: (29, 1),
    ControlTableItem.GOAL_POSITION: (30, 2),
    ControlTableItem.MOVING_SPEED: (32, 2),
    ControlTableItem.TORQUE_LIMIT: (34, 2),
    ControlTableItem.PRESENT_POSITION: (36, 2),
    ControlTableItem.PRESENT_SPEED: (38, 2),
    ControlTableItem.PRESENT_LOAD: (40, 2),
    ControlTableItem.PRESENT_VOLTAGE: (42, 1),
    ControlTableItem.PRESENT_TEMPERATURE: (43, 1),
    ControlTableItem.REGISTERED: (44, 1),
    ControlTableItem.MOVING: (46, 1),
    ControlTableItem.LOCK: (47, 1),
    ControlTableItem.PUNCH: (48, 2),
}


# Extra registers for EX-106 (merged with CONTROL_TABLE_1_0).
EX_CONTROL_TABLE = {
    ControlTableItem.DRIVE_MODE: (10, 1),
    ControlTableItem.SENSED_CURRENT: (56, 2),
}

# ── Protocol 1.1 base table  (MX series, original firmware) ─────────

CONTROL_TABLE_1_1 = {
    # angle limits under their common names
    ControlTableItem.MIN_POSITION_LIMIT: (6, 2),
    ControlTableItem.MAX_POSITION_LIMIT: (8, 2),
    ControlTableItem.MODEL_NUMBER: (0, 2),
    ControlTableItem.FIRMWARE_VERSION: (2, 1),
    ControlTableItem.ID: (3, 1),
    ControlTableItem.BAUD_RATE: (4, 1),
    ControlTableItem.RETURN_DELAY_TIME: (5, 1),
    ControlTableItem.CW_ANGLE_LIMIT: (6, 2),
    ControlTableItem.CCW_ANGLE_LIMIT: (8, 2),
    ControlTableItem.TEMPERATURE_LIMIT: (11, 1),
    ControlTableItem.MIN_VOLTAGE_LIMIT: (12, 1),
    ControlTableItem.MAX_VOLTAGE_LIMIT: (13, 1),
    ControlTableItem.MAX_TORQUE: (14, 2),
    ControlTableItem.STATUS_RETURN_LEVEL: (16, 1),
    ControlTableItem.ALARM_LED: (17, 1),
    ControlTableItem.SHUTDOWN: (18, 1),
    ControlTableItem.MULTI_TURN_OFFSET: (20, 2),
    ControlTableItem.RESOLUTION_DIVIDER: (22, 1),
    ControlTableItem.TORQUE_ENABLE: (24, 1),
    ControlTableItem.DXL_LED: (25, 1),
    ControlTableItem.D_GAIN: (26, 1),
    ControlTableItem.I_GAIN: (27, 1),
    ControlTableItem.P_GAIN: (28, 1),
    ControlTableItem.GOAL_POSITION: (30, 2),
    ControlTableItem.MOVING_SPEED: (32, 2),
    ControlTableItem.TORQUE_LIMIT: (34, 2),
    ControlTableItem.PRESENT_POSITION: (36, 2),
    ControlTableItem.PRESENT_SPEED: (38, 2),
    ControlTableItem.PRESENT_LOAD: (40, 2),
    ControlTableItem.PRESENT_VOLTAGE: (42, 1),
    ControlTableItem.PRESENT_TEMPERATURE: (43, 1),
    ControlTableItem.REGISTERED: (44, 1),
    ControlTableItem.MOVING: (46, 1),
    ControlTableItem.LOCK: (47, 1),
    ControlTableItem.PUNCH: (48, 2),
    ControlTableItem.REALTIME_TICK: (50, 2),
    ControlTableItem.GOAL_ACCELERATION: (73, 1),
}

# Variant overlays merged with CONTROL_TABLE_1_1 for specific MX models.
MX64_CONTROL_TABLE = {
    ControlTableItem.CURRENT: (68, 2),
    ControlTableItem.TORQUE_CTRL_MODE_ENABLE: (70, 1),
    ControlTableItem.GOAL_TORQUE: (71, 2),
}

MX106_CONTROL_TABLE = {
    ControlTableItem.DRIVE_MODE: (10, 1),
    ControlTableItem.CURRENT: (68, 2),
    ControlTableItem.TORQUE_CTRL_MODE_ENABLE: (70, 1),
    ControlTableItem.GOAL_TORQUE: (71, 2),
}

# ── XL-320 (Protocol 2.0 but unique layout) ─────────────────────────

XL320_CONTROL_TABLE = {
    # control mode and angle limits under their common names
    ControlTableItem.OPERATING_MODE: (11, 1),
    ControlTableItem.MIN_POSITION_LIMIT: (6, 2),
    ControlTableItem.MAX_POSITION_LIMIT: (8, 2),
    ControlTableItem.MODEL_NUMBER: (0, 2),
    ControlTableItem.FIRMWARE_VERSION: (2, 1),
    ControlTableItem.ID: (3, 1),
    ControlTableItem.BAUD_RATE: (4, 1),
    ControlTableItem.RETURN_DELAY_TIME: (5, 1),
    ControlTableItem.CW_ANGLE_LIMIT: (6, 2),
    ControlTableItem.CCW_ANGLE_LIMIT: (8, 2),
    ControlTableItem.CONTROL_MODE: (11, 1),
    ControlTableItem.TEMPERATURE_LIMIT: (12, 1),
    ControlTableItem.MIN_VOLTAGE_LIMIT: (13, 1),
    ControlTableItem.MAX_VOLTAGE_LIMIT: (14, 1),
    ControlTableItem.MAX_TORQUE: (15, 2),
    ControlTableItem.STATUS_RETURN_LEVEL: (17, 1),
    ControlTableItem.SHUTDOWN: (18, 1),
    ControlTableItem.TORQUE_ENABLE: (24, 1),
    ControlTableItem.DXL_LED: (25, 1),
    ControlTableItem.D_GAIN: (27, 1),
    ControlTableItem.I_GAIN: (28, 1),
    ControlTableItem.P_GAIN: (29, 1),
    ControlTableItem.GOAL_POSITION: (30, 2),
    ControlTableItem.MOVING_SPEED: (32, 2),
    ControlTableItem.TORQUE_LIMIT: (35, 2),
    ControlTableItem.PRESENT_POSITION: (37, 2),
    ControlTableItem.PRESENT_SPEED: (39, 2),
    ControlTableItem.PRESENT_LOAD: (41, 2),
    ControlTableItem.PRESENT_VOLTAGE: (45, 1),
    ControlTableItem.PRESENT_TEMPERATURE: (46, 1),
    ControlTableItem.REGISTERED: (47, 1),
    ControlTableItem.MOVING: (49, 1),
    ControlTableItem.HARDWARE_ERROR_STATUS: (50, 1),
    ControlTableItem.PUNCH: (51, 2),
}

# ── Protocol 2.0 base table  (X-series, MX-2, etc.) ────────────────

CONTROL_TABLE_2_0 = {
    ControlTableItem.MODEL_NUMBER: (0, 2),
    ControlTableItem.MODEL_INFORMATION: (2, 4),
    ControlTableItem.FIRMWARE_VERSION: (6, 1),
    ControlTableItem.ID: (7, 1),
    ControlTableItem.BAUD_RATE: (8, 1),
    ControlTableItem.RETURN_DELAY_TIME: (9, 1),
    ControlTableItem.DRIVE_MODE: (10, 1),
    ControlTableItem.OPERATING_MODE: (11, 1),
    ControlTableItem.SECONDARY_ID: (12, 1),
    ControlTableItem.PROTOCOL_VERSION: (13, 1),
    ControlTableItem.HOMING_OFFSET: (20, 4),
    ControlTableItem.MOVING_THRESHOLD: (24, 4),
    ControlTableItem.TEMPERATURE_LIMIT: (31, 1),
    ControlTableItem.MAX_VOLTAGE_LIMIT: (32, 2),
    ControlTableItem.MIN_VOLTAGE_LIMIT: (34, 2),
    ControlTableItem.PWM_LIMIT: (36, 2),
    ControlTableItem.VELOCITY_LIMIT: (44, 4),
    ControlTableItem.MAX_POSITION_LIMIT: (48, 4),
    ControlTableItem.MIN_POSITION_LIMIT: (52, 4),
    ControlTableItem.SHUTDOWN: (63, 1),
    ControlTableItem.TORQUE_ENABLE: (64, 1),
    ControlTableItem.DXL_LED: (65, 1),
    ControlTableItem.STATUS_RETURN_LEVEL: (68, 1),
    ControlTableItem.REGISTERED_INSTRUCTION: (69, 1),
    ControlTableItem.HARDWARE_ERROR_STATUS: (70, 1),
    ControlTableItem.VELOCITY_I_GAIN: (76, 2),
    ControlTableItem.VELOCITY_P_GAIN: (78, 2),
    ControlTableItem.POSITION_D_GAIN: (80, 2),
    ControlTableItem.POSITION_I_GAIN: (82, 2),
    ControlTableItem.POSITION_P_GAIN: (84, 2),
    ControlTableItem.FEEDFORWARD_2ND_GAIN: (88, 2),
    ControlTableItem.FEEDFORWARD_1ST_GAIN: (90, 2),
    ControlTableItem.BUS_WATCHDOG: (98, 2),
    ControlTableItem.GOAL_PWM: (100, 2),
    ControlTableItem.GOAL_VELOCITY: (104, 4),
    ControlTableItem.PROFILE_ACCELERATION: (108, 4),
    ControlTableItem.PROFILE_VELOCITY: (112, 4),
    ControlTableItem.GOAL_POSITION: (116, 4),
    ControlTableItem.REALTIME_TICK: (120, 2),
    ControlTableItem.MOVING: (122, 1),
    ControlTableItem.MOVING_STATUS: (123, 1),
    ControlTableItem.PRESENT_PWM: (124, 2),
    ControlTableItem.PRESENT_VELOCITY: (128, 4),
    ControlTableItem.PRESENT_POSITION: (132, 4),
    ControlTableItem.VELOCITY_TRAJECTORY: (136, 4),
    ControlTableItem.POSITION_TRAJECTORY: (140, 4),
    ControlTableItem.PRESENT_INPUT_VOLTAGE: (144, 2),
    ControlTableItem.PRESENT_TEMPERATURE: (146, 1),
}

# Variant overlays merged with CONTROL_TABLE_2_0 for specific models.
MX28_2_CONTROL_TABLE = {
    ControlTableItem.ACCELERATION_LIMIT: (40, 4),
    ControlTableItem.PRESENT_LOAD: (126, 2),
}

MX64_106_2_CONTROL_TABLE = {
    ControlTableItem.CURRENT_LIMIT: (38, 2),
    ControlTableItem.ACCELERATION_LIMIT: (40, 4),
    ControlTableItem.GOAL_CURRENT: (102, 2),
    ControlTableItem.PRESENT_CURRENT: (126, 2),
}

XC430_XL430_CONTROL_TABLE = {
    ControlTableItem.PRESENT_LOAD: (126, 2),
}

XMH430_XL330_CONTROL_TABLE = {
    ControlTableItem.CURRENT_LIMIT: (38, 2),
    ControlTableItem.GOAL_CURRENT: (102, 2),
    ControlTableItem.PRESENT_CURRENT: (126, 2),
}

XMH540_CONTROL_TABLE = {
    ControlTableItem.CURRENT_LIMIT: (38, 2),
    ControlTableItem.EXTERNAL_PORT_MODE_1: (56, 1),
    ControlTableItem.EXTERNAL_PORT_MODE_2: (57, 1),
    ControlTableItem.EXTERNAL_PORT_MODE_3: (58, 1),
    ControlTableItem.GOAL_CURRENT: (102, 2),
    ControlTableItem.PRESENT_CURRENT: (126, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_1: (152, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_2: (154, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_3: (156, 2),
}

XW430_540_CONTROL_TABLE = {
    ControlTableItem.CURRENT_LIMIT: (38, 2),
    ControlTableItem.GOAL_CURRENT: (102, 2),
    ControlTableItem.PRESENT_CURRENT: (126, 2),
}

# ── PRO series (R firmware — older layout) ───────────────────────────

PRO_R_CONTROL_TABLE = {
    ControlTableItem.MODEL_NUMBER: (0, 2),
    ControlTableItem.MODEL_INFORMATION: (2, 4),
    ControlTableItem.FIRMWARE_VERSION: (6, 1),
    ControlTableItem.ID: (7, 1),
    ControlTableItem.BAUD_RATE: (8, 1),
    ControlTableItem.RETURN_DELAY_TIME: (9, 1),
    ControlTableItem.OPERATING_MODE: (11, 1),
    ControlTableItem.HOMING_OFFSET: (13, 4),
    ControlTableItem.MOVING_THRESHOLD: (17, 4),
    ControlTableItem.TEMPERATURE_LIMIT: (21, 1),
    ControlTableItem.MAX_VOLTAGE_LIMIT: (22, 2),
    ControlTableItem.MIN_VOLTAGE_LIMIT: (24, 2),
    ControlTableItem.ACCELERATION_LIMIT: (26, 4),
    ControlTableItem.TORQUE_LIMIT: (30, 2),
    ControlTableItem.VELOCITY_LIMIT: (32, 4),
    ControlTableItem.MAX_POSITION_LIMIT: (36, 4),
    ControlTableItem.MIN_POSITION_LIMIT: (40, 4),
    ControlTableItem.EXTERNAL_PORT_MODE_1: (44, 1),
    ControlTableItem.EXTERNAL_PORT_MODE_2: (45, 1),
    ControlTableItem.EXTERNAL_PORT_MODE_3: (46, 1),
    ControlTableItem.EXTERNAL_PORT_MODE_4: (47, 1),
    ControlTableItem.SHUTDOWN: (48, 1),
    ControlTableItem.TORQUE_ENABLE: (562, 1),
    ControlTableItem.DXL_LED_RED: (563, 1),
    ControlTableItem.DXL_LED_GREEN: (564, 1),
    ControlTableItem.DXL_LED_BLUE: (565, 1),
    ControlTableItem.VELOCITY_I_GAIN: (586, 2),
    ControlTableItem.VELOCITY_P_GAIN: (588, 2),
    ControlTableItem.POSITION_P_GAIN: (594, 2),
    ControlTableItem.GOAL_POSITION: (596, 4),
    ControlTableItem.GOAL_VELOCITY: (600, 4),
    ControlTableItem.GOAL_TORQUE: (604, 2),
    ControlTableItem.GOAL_ACCELERATION: (606, 4),
    ControlTableItem.MOVING: (610, 1),
    ControlTableItem.PRESENT_POSITION: (611, 4),
    ControlTableItem.PRESENT_VELOCITY: (615, 4),
    ControlTableItem.PRESENT_CURRENT: (621, 2),
    ControlTableItem.PRESENT_INPUT_VOLTAGE: (623, 2),
    ControlTableItem.PRESENT_TEMPERATURE: (625, 1),
    ControlTableItem.EXTERNAL_PORT_DATA_1: (626, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_2: (628, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_3: (630, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_4: (632, 2),
    ControlTableItem.REGISTERED_INSTRUCTION: (890, 1),
    ControlTableItem.STATUS_RETURN_LEVEL: (891, 1),
    ControlTableItem.HARDWARE_ERROR_STATUS: (892, 1),
}

# ── PRO series (RA firmware) / PRO+ ──────────────────────────────────

PRO_RA_PRO_PLUS_CONTROL_TABLE = {
    ControlTableItem.MODEL_NUMBER: (0, 2),
    ControlTableItem.MODEL_INFORMATION: (2, 4),
    ControlTableItem.FIRMWARE_VERSION: (6, 1),
    ControlTableItem.ID: (7, 1),
    ControlTableItem.BAUD_RATE: (8, 1),
    ControlTableItem.RETURN_DELAY_TIME: (9, 1),
    ControlTableItem.DRIVE_MODE: (10, 1),
    ControlTableItem.OPERATING_MODE: (11, 1),
    ControlTableItem.SECONDARY_ID: (12, 1),
    ControlTableItem.HOMING_OFFSET: (20, 4),
    ControlTableItem.MOVING_THRESHOLD: (24, 4),
    ControlTableItem.TEMPERATURE_LIMIT: (31, 1),
    ControlTableItem.MAX_VOLTAGE_LIMIT: (32, 2),
    ControlTableItem.MIN_VOLTAGE_LIMIT: (34, 2),
    ControlTableItem.PWM_LIMIT: (36, 2),
    ControlTableItem.CURRENT_LIMIT: (38, 2),
    ControlTableItem.ACCELERATION_LIMIT: (40, 4),
    ControlTableItem.VELOCITY_LIMIT: (44, 4),
    ControlTableItem.MAX_POSITION_LIMIT: (48, 4),
    ControlTableItem.MIN_POSITION_LIMIT: (52, 4),
    ControlTableItem.EXTERNAL_PORT_MODE_1: (56, 1),
    ControlTableItem.EXTERNAL_PORT_MODE_2: (57, 1),
    ControlTableItem.EXTERNAL_PORT_MODE_3: (58, 1),
    ControlTableItem.EXTERNAL_PORT_MODE_4: (59, 1),
    ControlTableItem.SHUTDOWN: (63, 1),
    ControlTableItem.TORQUE_ENABLE: (512, 1),
    ControlTableItem.DXL_LED_RED: (513, 1),
    ControlTableItem.DXL_LED_GREEN: (514, 1),
    ControlTableItem.DXL_LED_BLUE: (515, 1),
    ControlTableItem.STATUS_RETURN_LEVEL: (516, 1),
    ControlTableItem.REGISTERED_INSTRUCTION: (517, 1),
    ControlTableItem.HARDWARE_ERROR_STATUS: (518, 1),
    ControlTableItem.VELOCITY_I_GAIN: (524, 2),
    ControlTableItem.VELOCITY_P_GAIN: (526, 2),
    ControlTableItem.POSITION_D_GAIN: (528, 2),
    ControlTableItem.POSITION_I_GAIN: (530, 2),
    ControlTableItem.POSITION_P_GAIN: (532, 2),
    ControlTableItem.FEEDFORWARD_2ND_GAIN: (536, 2),
    ControlTableItem.FEEDFORWARD_1ST_GAIN: (538, 2),
    ControlTableItem.BUS_WATCHDOG: (546, 2),
    ControlTableItem.GOAL_PWM: (548, 2),
    ControlTableItem.GOAL_CURRENT: (550, 2),
    ControlTableItem.GOAL_VELOCITY: (552, 4),
    ControlTableItem.PROFILE_ACCELERATION: (556, 4),
    ControlTableItem.PROFILE_VELOCITY: (560, 4),
    ControlTableItem.GOAL_POSITION: (564, 4),
    ControlTableItem.REALTIME_TICK: (568, 2),
    ControlTableItem.MOVING: (570, 1),
    ControlTableItem.MOVING_STATUS: (571, 1),
    ControlTableItem.PRESENT_PWM: (572, 2),
    ControlTableItem.PRESENT_CURRENT: (574, 2),
    ControlTableItem.PRESENT_VELOCITY: (576, 4),
    ControlTableItem.PRESENT_POSITION: (580, 4),
    ControlTableItem.VELOCITY_TRAJECTORY: (584, 4),
    ControlTableItem.POSITION_TRAJECTORY: (588, 4),
    ControlTableItem.PRESENT_INPUT_VOLTAGE: (592, 2),
    ControlTableItem.PRESENT_TEMPERATURE: (594, 1),
    ControlTableItem.EXTERNAL_PORT_DATA_1: (600, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_2: (602, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_3: (604, 2),
    ControlTableItem.EXTERNAL_PORT_DATA_4: (606, 2),
}


# ── Y series ─────────────────────────────────────────────────────────

Y_CONTROL_TABLE = {
    ControlTableItem.MODEL_NUMBER: (0, 2),
    ControlTableItem.MODEL_INFORMATION: (2, 4),
    ControlTableItem.FIRMWARE_VERSION: (6, 1),
    ControlTableItem.ID: (7, 1),
    ControlTableItem.BUS_WATCHDOG: (8, 2),
    ControlTableItem.SECONDARY_ID: (10, 1),
    ControlTableItem.BAUD_RATE: (12, 1),
    ControlTableItem.RETURN_DELAY_TIME: (13, 1),
    ControlTableItem.STATUS_RETURN_LEVEL: (15, 1),
    ControlTableItem.REGISTERED_INSTRUCTION: (16, 1),
    ControlTableItem.DRIVE_MODE: (32, 1),
    ControlTableItem.OPERATING_MODE: (33, 1),
    ControlTableItem.STARTUP_CONFIGURATION: (34, 1),
    ControlTableItem.POSITION_LIMIT_THRESHOLD: (38, 2),
    ControlTableItem.IN_POSITION_THRESHOLD: (40, 4),
    ControlTableItem.FOLLOWING_ERROR_THRESHOLD: (44, 4),
    ControlTableItem.MOVING_THRESHOLD: (48, 4),
    ControlTableItem.HOMING_OFFSET: (52, 4),
    ControlTableItem.INVERTER_TEMPERATURE_LIMIT: (56, 1),
    ControlTableItem.MOTOR_TEMPERATURE_LIMIT: (57, 1),
    ControlTableItem.MAX_VOLTAGE_LIMIT: (60, 2),
    ControlTableItem.MIN_VOLTAGE_LIMIT: (62, 2),
    ControlTableItem.PWM_LIMIT: (64, 2),
    ControlTableItem.CURRENT_LIMIT: (66, 2),
    ControlTableItem.ACCELERATION_LIMIT: (68, 4),
    ControlTableItem.VELOCITY_LIMIT: (72, 4),
    ControlTableItem.MAX_POSITION_LIMIT: (76, 4),
    ControlTableItem.MIN_POSITION_LIMIT: (84, 4),
    ControlTableItem.ELECTRONIC_GEAR_RATIO_NUMERATOR: (96, 4),
    ControlTableItem.ELECTRONIC_GEAR_RATIO_DENOMINATOR: (100, 4),
    ControlTableItem.SAFE_STOP_TIME: (104, 2),
    ControlTableItem.BRAKE_DELAY: (106, 2),
    ControlTableItem.GOAL_UPDATE_DELAY: (108, 2),
    ControlTableItem.OVEREXCITATION_VOLTAGE: (110, 1),
    ControlTableItem.NORMAL_EXCITATION_VOLTAGE: (111, 1),
    ControlTableItem.OVEREXCITATION_TIME: (112, 2),
    ControlTableItem.PRESENT_VELOCITY_LPF_FREQUENCY: (132, 2),
    ControlTableItem.GOAL_CURRENT_LPF_FREQUENCY: (134, 2),
    ControlTableItem.POSITION_FF_LPF_TIME: (136, 2),
    ControlTableItem.VELOCITY_FF_LPF_TIME: (138, 2),
    ControlTableItem.CONTROLLER_STATE: (152, 1),
    ControlTableItem.ERROR_CODE: (153, 1),
    ControlTableItem.ERROR_CODE_HISTORY1: (154, 1),
    ControlTableItem.HYBRID_SAVE: (170, 1),
    ControlTableItem.VELOCITY_I_GAIN: (212, 4),
    ControlTableItem.VELOCITY_P_GAIN: (216, 4),
    ControlTableItem.FEEDFORWARD_2ND_GAIN: (220, 4),
    ControlTableItem.POSITION_D_GAIN: (224, 4),
    ControlTableItem.POSITION_I_GAIN: (228, 4),
    ControlTableItem.POSITION_P_GAIN: (232, 4),
    ControlTableItem.FEEDFORWARD_1ST_GAIN: (236, 4),
    ControlTableItem.PROFILE_ACCELERATION: (240, 4),
    ControlTableItem.PROFILE_VELOCITY: (244, 4),
    ControlTableItem.PROFILE_ACCELERATION_TIME: (248, 4),
    ControlTableItem.PROFILE_TIME: (252, 4),
    ControlTableItem.TORQUE_ENABLE: (512, 1),
    ControlTableItem.DXL_LED: (513, 1),
    ControlTableItem.PWM_OFFSET: (516, 2),
    ControlTableItem.CURRENT_OFFSET: (518, 2),
    ControlTableItem.VELOCITY_OFFSET: (520, 4),
    ControlTableItem.GOAL_PWM: (524, 2),
    ControlTableItem.GOAL_CURRENT: (526, 2),
    ControlTableItem.GOAL_VELOCITY: (528, 4),
    ControlTableItem.GOAL_POSITION: (532, 4),
    ControlTableItem.MOVING_STATUS: (541, 1),
    ControlTableItem.REALTIME_TICK: (542, 2),
    ControlTableItem.PRESENT_PWM: (544, 2),
    ControlTableItem.PRESENT_CURRENT: (546, 2),
    ControlTableItem.PRESENT_VELOCITY: (548, 4),
    ControlTableItem.PRESENT_POSITION: (552, 4),
    ControlTableItem.POSITION_TRAJECTORY: (560, 4),
    ControlTableItem.VELOCITY_TRAJECTORY: (564, 4),
    ControlTableItem.PRESENT_INPUT_VOLTAGE: (568, 2),
    ControlTableItem.PRESENT_TEMPERATURE: (570, 1),
    ControlTableItem.PRESENT_MOTOR_TEMPERATURE: (571, 1),
}


# ── Model -> control table ───────────────────────────────────────────
# (models, base table, extra registers or None), checked in order.

_FAMILIES = (
    ((M.AX12A, M.AX12W, M.AX18A, M.DX113, M.DX116, M.DX117,
      M.RX10, M.RX24F, M.RX28, M.RX64), CONTROL_TABLE_1_0, None),
    ((M.EX106,), CONTROL_TABLE_1_0, EX_CONTROL_TABLE),
    ((M.MX12W, M.MX28), CONTROL_TABLE_1_1, None),
    ((M.MX64,), CONTROL_TABLE_1_1, MX64_CONTROL_TABLE),
    ((M.MX106,), CONTROL_TABLE_1_1, MX106_CONTROL_TABLE),
    ((M.MX28_2,), CONTROL_TABLE_2_0, MX28_2_CONTROL_TABLE),
    ((M.MX64_2, M.MX106_2), CONTROL_TABLE_2_0, MX64_106_2_CONTROL_TABLE),
    ((M.XL320,), XL320_CONTROL_TABLE, None),
    ((M.XC430_W150, M.XC430_W240, M.XL430_W250, M.XXL430_W250, M.XXC430_W250),
     CONTROL_TABLE_2_0, XC430_XL430_CONTROL_TABLE),
    ((M.XL330_M077, M.XL330_M288, M.XC330_T181, M.XC330_T288, M.XC330_M181, M.XC330_M288,
      M.XM430_W210, M.XM430_W350, M.XH430_V210, M.XH430_V350, M.XH430_W210, M.XH430_W350,
      M.XD430_T210, M.XD430_T350), CONTROL_TABLE_2_0, XMH430_XL330_CONTROL_TABLE),
    ((M.XM540_W150, M.XM540_W270, M.XH540_W150, M.XH540_W270, M.XH540_V150, M.XH540_V270,
      M.XD540_T150, M.XD540_T270), CONTROL_TABLE_2_0, XMH540_CONTROL_TABLE),
    ((M.XW540_T140, M.XW540_T260, M.XW430_T200, M.XW430_T333),
     CONTROL_TABLE_2_0, XW430_540_CONTROL_TABLE),
    ((M.PRO_M42_10_S260_R, M.PRO_M54_40_S250_R, M.PRO_M54_60_S250_R,
      M.PRO_H42_20_S300_R, M.PRO_H54_100_S500_R, M.PRO_H54_200_S500_R),
     PRO_R_CONTROL_TABLE, None),
    ((M.PRO_M42_10_S260_RA, M.PRO_M54_40_S250_RA, M.PRO_M54_60_S250_RA,
      M.PRO_H42_20_S300_RA, M.PRO_H54_100_S500_RA, M.PRO_H54_200_S500_RA,
      M.PRO_H42P_020_S300_R, M.PRO_H54P_100_S500_R, M.PRO_H54P_200_S500_R,
      M.PRO_M42P_010_S260_R, M.PRO_M54P_040_S250_R, M.PRO_M54P_060_S250_R),
     PRO_RA_PRO_PLUS_CONTROL_TABLE, None),
    ((M.YM070_210_M001_RH, M.YM070_210_B001_RH, M.YM070_210_R051_RH,
      M.YM070_210_R099_RH, M.YM070_210_A051_RH, M.YM070_210_A099_RH,
      M.YM080_230_M001_RH, M.YM080_230_B001_RH, M.YM080_230_R051_RH,
      M.YM080_230_R099_RH, M.YM080_230_A051_RH, M.YM080_230_A099_RH),
     Y_CONTROL_TABLE, None),
)

# Base tables that use the Protocol 1.0 register layout (and baud encoding).
PROTOCOL_1_TABLES = (CONTROL_TABLE_1_0, CONTROL_TABLE_1_1)


def find_family(model: int):
    """Return ``(base_table, extra_table_or_None)`` for *model*.

    Raises:
        ValueError: unknown model number.
    """
    for models, base, extra in _FAMILIES:
        if model in models:
            return base, extra
    raise ValueError("Unsupported model number.", model)


def get_control_table(model: int) -> dict:
    """Return the ``{ControlTableItem: (address, length)}`` map for *model*.

    Raises:
        ValueError: unknown model number.
    """
    base, extra = find_family(model)
    if extra is None:
        return base
    table = dict(base)
    table.update(extra)
    return table
