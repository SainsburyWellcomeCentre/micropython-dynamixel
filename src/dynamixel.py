"""High-level driver for one Dynamixel servo.

Registers are exposed as properties, e.g. ``dxl.goal_position = 2048``.
Each property names a ``ControlTableItem``; the motor's control table
(loaded by ``ping()``, ``scan()`` or the ``model`` argument) turns that into
an address.  Packet framing and UART I/O live in protocol.py.
"""

import time

from . import baudrate as _baud
from .baudrate import SCAN_BAUDRATES  # noqa: F401  (re-exported)
from .model import DynamixelModel
from .protocol import BROADCAST_ID, PacketIO, TimeoutError  # noqa: F401  (TimeoutError re-exported)
from .table import PROTOCOL_1_TABLES, ControlTableItem as _C, find_family

# Extended-position mode range (X series), used by goal_extend_position_rel.
_EXTENDED_RANGE = 1_048_575
# XL-320 velocity limit (it has no velocity-limit register).
_XL320_VELOCITY_LIMIT = 1023


# ── Property factories ───────────────────────────────────────────────
# Most registers are a plain read and/or write, so their properties are
# generated.  ``eeprom=True`` marks registers that are write-protected while
# torque is on: writing one turns torque off and back on (see _write_eeprom).

def _register(item, signed=False, eeprom=False):
    """Read / write property for control-table *item*."""
    def fget(self):
        return self._read_value(item, signed)
    if eeprom:
        def fset(self, value):
            self._write_eeprom(item, value)
    else:
        def fset(self, value):
            self._write_register(item, value)
    return property(fget, fset)


def _read_only(item, signed=False):
    """Read-only property for control-table *item*."""
    def fget(self):
        return self._read_value(item, signed)
    return property(fget)


def _to_rel(value, lo, hi):
    """Map *value* in [lo, hi] to 0.0–1.0."""
    return (value - lo) / (hi - lo)


def _from_rel(value, lo, hi):
    """Map 0.0–1.0 back to an integer in [lo, hi]."""
    return int(round(value * (hi - lo) + lo))


def _xl320_speed_to_signed(raw: int) -> int:
    """XL-320 speed register (bit 10 = reverse) -> signed value."""
    return -(raw - 1024) if raw > 1023 else raw


class Dynamixel(PacketIO):
    """Driver for a single Dynamixel servo on a UART bus.

    Args:
        connector: ``machine.UART`` wired to the bus.
        model: Model number (``DynamixelModel``).  Leave as ``UNKNOWN`` and
            call :meth:`ping` or :meth:`scan` to detect it.
        id: Motor ID to address (0–252, or 254 for broadcast).
        protocol_version: 1 or 2.

    Attributes:
        model: Model number in use.
        id: ID the driver addresses.
        ver: Protocol version.
    """

    def __init__(self, connector, model: int = DynamixelModel.UNKNOWN, id: int = 1, protocol_version: int = 2):
        super().__init__(connector, id, protocol_version)
        self._load_control_table(model)

    # ── Control table ────────────────────────────────────────────────

    def _load_control_table(self, model: int):
        """Select the register map for *model* and reset the address cache."""
        self.model = model
        self._reg_cache = {}
        if model == DynamixelModel.UNKNOWN:
            self._control_table = {}
            self._baud_table = None
            return
        base, extra = find_family(model)
        table = base
        if extra is not None:
            table = dict(base)
            table.update(extra)
        self._control_table = table
        protocol_1_layout = any(base is t for t in PROTOCOL_1_TABLES)
        self._baud_table = _baud.table_for(model, protocol_1_layout)

    def _addr(self, item: int):
        """``(address, length)`` of control-table *item* (cached)."""
        reg = self._reg_cache.get(item)
        if reg is None:
            reg = self._control_table.get(item)
            if reg is None:
                raise ValueError("Register not available on this model.", item)
            self._reg_cache[item] = reg
        return reg

    # ── Register access by item ──────────────────────────────────────

    def _read_value(self, item: int, signed: bool = False, retries: int = 3) -> int:
        """Read register *item*.

        Raises:
            TimeoutError: the motor did not answer after *retries* attempts.
        """
        address, length = self._addr(item)
        return self._read_address(address, length, signed, retries)

    def _write_register(self, item: int, value: int):
        """Write register *item* and wait for the motor's status packet.

        A missing or error status is printed, not raised, so a control loop
        keeps running through an occasional bus error.
        """
        try:
            address, length = self._addr(item)
            self._write_address(address, length, value)
        except Exception as e:
            print("Dynamixel write error:", e)

    def _torque_off(self) -> bool:
        """Turn torque off if it is on; return whether it was on."""
        on = self.torque_enabled
        if on:
            self.torque_enabled = False
        return on

    def _write_eeprom(self, item: int, value: int):
        """Write an EEPROM register: torque off, write, torque back on if it was on."""
        on = self._torque_off()
        self._write_register(item, value)
        if on:
            self.torque_enabled = True

    # ── Discovery ────────────────────────────────────────────────────

    def ping(self, baudrate: int, id: int = BROADCAST_ID) -> bool:
        """Ping *id* at *baudrate* and load the control table of the motor
        that answers.

        On success ``self.id`` and ``self.model`` are set.  Returns
        ``True`` / ``False``.
        """
        model = self._ping(baudrate, id)
        if model is None:
            return False
        self._load_control_table(model)
        return True

    def scan(self, id: int = BROADCAST_ID, baudrates=SCAN_BAUDRATES, baudrate: int | None = None):
        """Find a motor by pinging *id* at each rate in *baudrates*.

        Pass the motor's ID when several motors share the bus: two replies
        to a broadcast ping (the default) collide.

        If *baudrate* is given, a motor found at another rate is switched to
        it (see :attr:`baudrate`), and the UART is left at *baudrate* even
        when no motor is found.

        Returns:
            The rate the motor was found at, or ``None``.  On success the
            control table is loaded, as after :meth:`ping`.

        Raises:
            RuntimeError: the motor did not answer after the switch.
        """
        found = None
        for bps in baudrates:
            try:
                if self.ping(bps, id):
                    found = bps
                    break
            except Exception:
                pass  # the UART may not support this rate
        if found is None:
            if baudrate is not None:
                self._init_uart(baudrate)
            return None

        if baudrate is not None and found != baudrate:
            self.baudrate = baudrate
            if not self.ping(baudrate, self.id):
                raise RuntimeError("Motor %d did not answer at %d bps." % (self.id, baudrate))
        return found

    def reset(self):
        """Factory-reset the motor (ID and baud rate return to defaults)."""
        self._factory_reset()

    # ── Bus settings (EEPROM) ────────────────────────────────────────

    @property
    def motor_id(self) -> int:
        """Motor ID stored in the motor (0–252).

        Setting it also points the driver at the new ID.  Torque is turned
        off for the write and back on afterwards if it was on.
        """
        return self._read_value(_C.ID)

    @motor_id.setter
    def motor_id(self, value: int):
        if not 0 <= value <= 252:
            raise ValueError("ID must be in the range 0-252.", value)
        on = self._torque_off()
        self._write_register(_C.ID, value)
        self.id = value
        time.sleep(0.02)  # let the EEPROM write finish
        if on:
            self.torque_enabled = True  # sent to the new ID

    @property
    def baudrate_raw(self) -> int:
        """Raw baud-rate register value (model-specific encoding).

        Setting it does not switch the UART, so the motor is unreachable
        until you re-initialise the UART at the new rate, and torque is left
        off.  Use :attr:`baudrate` to change rate and keep talking.
        """
        return self._read_value(_C.BAUD_RATE)

    @baudrate_raw.setter
    def baudrate_raw(self, value: int):
        self._torque_off()
        self._write_register(_C.BAUD_RATE, value)
        time.sleep(0.02)

    @property
    def baudrate(self) -> int:
        """Bus baud rate in bps.

        Setting it writes the new rate to the motor, then switches the UART
        so communication continues.  Torque is turned off for the write and
        back on afterwards if it was on.
        """
        return _baud.decode(self._baud_table, self.baudrate_raw)

    @baudrate.setter
    def baudrate(self, bps: int):
        raw = _baud.encode(self._baud_table, bps)
        on = self._torque_off()
        self._write_register(_C.BAUD_RATE, raw)  # status comes back at the old rate
        time.sleep(0.02)
        self._init_uart(bps)
        self._clear_buffer()
        if on:
            self.torque_enabled = True  # sent at the new rate

    # ── Configuration ────────────────────────────────────────────────

    @property
    def torque_enabled(self) -> bool:
        """Whether the motor output is energised."""
        return bool(self._read_value(_C.TORQUE_ENABLE))

    @torque_enabled.setter
    def torque_enabled(self, value: bool):
        self._write_register(_C.TORQUE_ENABLE, 1 if value else 0)

    @property
    def led(self) -> bool:
        """LED on / off."""
        return bool(self._read_value(_C.DXL_LED))

    @led.setter
    def led(self, value: bool):
        self._write_register(_C.DXL_LED, 1 if value else 0)

    # Operating mode: position, velocity, PWM, ... (values are model-specific).
    operating_mode = _register(_C.OPERATING_MODE, eeprom=True)

    # ── Limits (EEPROM) ──────────────────────────────────────────────

    min_voltage_limit = _register(_C.MIN_VOLTAGE_LIMIT, eeprom=True)
    max_voltage_limit = _register(_C.MAX_VOLTAGE_LIMIT, eeprom=True)
    position_limit_low = _register(_C.MIN_POSITION_LIMIT, eeprom=True)
    position_limit_high = _register(_C.MAX_POSITION_LIMIT, eeprom=True)
    acceleration_limit = _register(_C.ACCELERATION_LIMIT, eeprom=True)
    pwm_limit = _register(_C.PWM_LIMIT, eeprom=True)
    current_limit = _register(_C.CURRENT_LIMIT, eeprom=True)

    @property
    def velocity_limit(self) -> int:
        """Maximum velocity (raw units).  Fixed at 1023 on the XL-320."""
        if self.model == DynamixelModel.XL320:
            return _XL320_VELOCITY_LIMIT
        return self._read_value(_C.VELOCITY_LIMIT)

    @velocity_limit.setter
    def velocity_limit(self, value: int):
        if self.model != DynamixelModel.XL320:
            self._write_eeprom(_C.VELOCITY_LIMIT, value)

    # ── Feedback (read-only) ─────────────────────────────────────────

    present_position = _read_only(_C.PRESENT_POSITION, signed=True)
    present_velocity = _read_only(_C.PRESENT_VELOCITY, signed=True)
    present_current = _read_only(_C.PRESENT_CURRENT, signed=True)

    @property
    def present_pwm(self) -> int:
        """Present PWM output (signed)."""
        if self.model == DynamixelModel.XL320:
            return _xl320_speed_to_signed(self._read_value(_C.PRESENT_SPEED))
        return self._read_value(_C.PRESENT_PWM, True)

    @property
    def present_position_rel(self) -> float:
        """Present position as 0.0–1.0 between the position limits."""
        return _to_rel(self.present_position, self.position_limit_low, self.position_limit_high)

    @property
    def present_velocity_rel(self) -> float:
        """Present velocity as a fraction of the velocity limit."""
        return _to_rel(self.present_velocity, 0, self.velocity_limit)

    # ── Goals ────────────────────────────────────────────────────────

    goal_position = _register(_C.GOAL_POSITION, signed=True)
    # Same register as goal_position; the name documents extended-position use.
    goal_extend_position = _register(_C.GOAL_POSITION, signed=True)
    goal_velocity = _register(_C.GOAL_VELOCITY, signed=True)
    goal_acceleration = _register(_C.GOAL_ACCELERATION)
    # Speed limit for moves in position mode.
    profile_velocity = _register(_C.PROFILE_VELOCITY)

    @property
    def goal_pwm(self) -> int:
        """Goal PWM (signed)."""
        if self.model == DynamixelModel.XL320:
            return _xl320_speed_to_signed(self._read_value(_C.MOVING_SPEED))
        return self._read_value(_C.GOAL_PWM, True)

    @goal_pwm.setter
    def goal_pwm(self, value: int):
        if self.model == DynamixelModel.XL320:
            # XL-320 speed: bits 0-9 magnitude, bit 10 = reverse
            self._write_register(_C.MOVING_SPEED, -value + 1024 if value < 0 else value)
        else:
            self._write_register(_C.GOAL_PWM, value)

    # 0.0–1.0 versions of the goals, scaled between the matching limits.

    @property
    def goal_position_rel(self) -> float:
        """Goal position as 0.0–1.0 between the position limits."""
        return _to_rel(self.goal_position, self.position_limit_low, self.position_limit_high)

    @goal_position_rel.setter
    def goal_position_rel(self, value: float):
        self.goal_position = _from_rel(value, self.position_limit_low, self.position_limit_high)

    @property
    def goal_extend_position_rel(self) -> float:
        """Goal position as 0.0–1.0 over the extended ±1 048 575 range."""
        return _to_rel(self.goal_position, -_EXTENDED_RANGE, _EXTENDED_RANGE)

    @goal_extend_position_rel.setter
    def goal_extend_position_rel(self, value: float):
        self.goal_position = _from_rel(value, -_EXTENDED_RANGE, _EXTENDED_RANGE)

    @property
    def goal_velocity_rel(self) -> float:
        """Goal velocity as a fraction of the velocity limit."""
        return _to_rel(self.goal_velocity, 0, self.velocity_limit)

    @goal_velocity_rel.setter
    def goal_velocity_rel(self, value: float):
        self.goal_velocity = _from_rel(value, 0, self.velocity_limit)

    @property
    def goal_acceleration_rel(self) -> float:
        """Goal acceleration as a fraction of the acceleration limit."""
        return _to_rel(self.goal_acceleration, 0, self.acceleration_limit)

    @goal_acceleration_rel.setter
    def goal_acceleration_rel(self, value: float):
        self.goal_acceleration = _from_rel(value, 0, self.acceleration_limit)

    @property
    def goal_pwm_rel(self) -> float:
        """Goal PWM as 0.0–1.0 over ±pwm_limit (0.5 = stopped)."""
        limit = self.pwm_limit
        return _to_rel(self.goal_pwm, -limit, limit)

    @goal_pwm_rel.setter
    def goal_pwm_rel(self, value: float):
        limit = self.pwm_limit
        self.goal_pwm = _from_rel(value, -limit, limit)
