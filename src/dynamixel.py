"""Dynamixel servo motor driver for MicroPython.

Provides a high-level property-based interface for communicating with
Dynamixel actuators over UART using Protocol 1.0 or 2.0 packet framing.
"""

from machine import UART
from .table import get_control_table, ControlTableItem
from .crc import crc16, sum8
import time
from struct import pack_into, unpack_from
from .model import DynamixelModel

# ── Module-level constants (MicroPython const() replaces name lookups
#    with literal values at compile time, saving RAM and CPU cycles) ──────
try:
    from micropython import const
except ImportError:  # allow running on CPython for testing
    const = lambda x: x  # noqa: E731

_INS_PING = const(1)
_INS_READ = const(2)
_INS_WRITE = const(3)
_INS_ACK = const(85)
_INS_FACTORY_RESET = const(6)
_TIMEOUT_US = const(5000)  # response timeout in microseconds

# Struct formats indexed by register byte-length (unsigned / signed).
# Pre-built so the hot path never concatenates format strings.
_FMT_U = {1: "<B", 2: "<H", 4: "<I"}
_FMT_S = {1: "<b", 2: "<h", 4: "<i"}

_PING_PARAM = b"\x01"
_RESET_PARAM = b"\xff"

# Size of the reusable status-packet body buffer (everything after the
# length field).  Our largest reply is a 4-byte register read.
_RX_BODY_MAX = const(32)

# Baud-rate register encodings (index -> bps).
_BAUD_XL320 = (9600, 57600, 115200, 1_000_000)
_BAUD_V2 = (9600, 57600, 115200, 1_000_000, 2_000_000, 3_000_000, 4_000_000, 4_500_000)
_BAUD_PRO = _BAUD_V2 + (10_500_000,)
_BAUD_PRO_PLUS_Y = _BAUD_V2 + (6_000_000, 10_500_000)
# Protocol 1.0 uses bps = 2 000 000 / (raw + 1); these are the nominal
# rates for the documented raw values (plus the MX high-speed codes).
_BAUD_V1 = {
    1: 1_000_000, 3: 500_000, 4: 400_000, 7: 250_000, 9: 200_000,
    16: 115200, 34: 57600, 103: 19200, 207: 9600,
    250: 2_250_000, 251: 2_500_000, 252: 3_000_000,
}


class TimeoutError(Exception):
    """Raised when a Dynamixel motor does not respond within the timeout."""

    pass


class Dynamixel:
    """High-level driver for a single Dynamixel servo motor.

    Wraps UART communication with Dynamixel Protocol 1.0 / 2.0 packet
    framing, exposing motor registers (position, velocity, PWM, operating
    mode, etc.) as Python properties.
    """

    def __init__(self, connector: UART, model: int = DynamixelModel.UNKNOWN, id: int = 1, protocol_version: int = 2):
        """
        Args:
            connector: UART interface connected to the Dynamixel bus.
            model: Motor model number; loads the control table immediately
                   when not ``DynamixelModel.UNKNOWN``.
            id: Motor ID on the bus (1–253, or 254 for broadcast).
            protocol_version: Dynamixel protocol version (1 or 2).
        """
        self._connector = connector
        self.id = id
        self.ver = protocol_version
        self._load_control_table(model)

        # Reusable I/O buffers (see "UART I/O primitives" below).
        self._tx_cache = {}                      # packet size -> bytearray
        self._rx_hdr = bytearray(7)              # status header
        self._rx_body = bytearray(_RX_BODY_MAX)  # status body

    # ── Utility helpers ──────────────────────────────────────────────

    @staticmethod
    def _to_rel(value, lo, hi):
        """Normalise *value* to the 0.0–1.0 range within [lo, hi]."""
        return (value - lo) / (hi - lo)

    @staticmethod
    def _to_abs(value, lo, hi):
        """Convert a 0.0–1.0 relative value back to the [lo, hi] range."""
        return value * (hi - lo) + lo

    # ── Low-level register helpers ───────────────────────────────────

    def _load_control_table(self, model: int):
        """Select the control table for *model* and reset the register cache."""
        self.model = model
        self._control_table = get_control_table(model) if model != DynamixelModel.UNKNOWN else {}
        self._reg_cache = {}

    def _get_addr_length(self, item: int):
        """Return ``(address, byte_length)`` for a control-table *item*.

        The tuple is cached per item, so repeated lookups allocate nothing.
        """
        reg = self._reg_cache.get(item)
        if reg is None:
            entry = self._control_table.get(item)
            if entry is None:
                raise ValueError("Control table item not found.", item)
            addr, length = entry.get("addr"), entry.get("length")
            if addr is None or length is None:
                raise ValueError("Control table item missing address or length.", item)
            if length not in _FMT_U:
                raise ValueError("Unsupported data length.", length)
            reg = (addr, length)
            self._reg_cache[item] = reg
        return reg

    # ── UART I/O primitives ──────────────────────────────────────────
    #
    # TX packets are built in place in cached, exact-size bytearrays (one
    # per packet size), and status packets are read with readinto() into
    # two fixed buffers, so a steady-state read or write allocates nothing.
    #
    # TX layout   v2: [FF FF FD 00][ID][LEN_L LEN_H][INST][PARAM @8 ...][CRC_L CRC_H]
    #             v1: [FF FF][ID][LEN][INST][PARAM @5 ...][CHECKSUM]
    # RX header   v2: [FF FF FD 00][ID][LEN_L LEN_H]      (7 bytes, _rx_hdr)
    #             v1: [FF FF][ID][LEN]                    (4 bytes, _rx_hdr)
    # RX body     v2: [INST][ERR][PARAM @2 ...][CRC_L CRC_H]   (_rx_body)
    #             v1: [ERR][PARAM @1 ...][CHECKSUM]

    def _clear_buffer(self):
        """Drain any stale bytes from the UART receive buffer."""
        conn = self._connector
        while conn.any():
            conn.read()

    def _tx_buffer(self, n_param: int) -> bytearray:
        """Return a reusable TX buffer with room for *n_param* parameter bytes."""
        size = n_param + (10 if self.ver == 2 else 6)
        buf = self._tx_cache.get(size)
        if buf is None:
            buf = bytearray(size)
            self._tx_cache[size] = buf
        return buf

    def _transmit(self, buf: bytearray, instruction: int):
        """Frame *buf* (see :meth:`_frame`) and write it to the bus."""
        self._frame(buf, instruction)
        conn = self._connector
        conn.write(buf)
        conn.flush()

    def _frame(self, buf: bytearray, instruction: int):
        """Fill in header, ID, length, instruction and checksum of *buf*
        (parameters must already be in place)."""
        n = len(buf)
        if self.ver == 2:
            buf[0] = 0xFF
            buf[1] = 0xFF
            buf[2] = 0xFD
            buf[3] = 0x00
            buf[4] = self.id
            buf[5] = (n - 7) & 0xFF
            buf[6] = (n - 7) >> 8
            buf[7] = instruction
            crc = crc16(buf, n - 2, 0)
            buf[n - 2] = crc & 0xFF
            buf[n - 1] = crc >> 8
        else:
            buf[0] = 0xFF
            buf[1] = 0xFF
            buf[2] = self.id
            buf[3] = n - 4
            buf[4] = instruction
            buf[n - 1] = ~sum8(buf, 2, n - 1) & 0xFF

    def _send_packet(self, instruction: int, param):
        """Send *instruction* with arbitrary *param* bytes (infrequent commands)."""
        n = len(param)
        buf = self._tx_buffer(n)
        ofs = 8 if self.ver == 2 else 5
        for i in range(n):
            buf[ofs + i] = param[i]
        self._transmit(buf, instruction)

    def _receive(self) -> int:
        """Read one status packet into ``_rx_hdr`` / ``_rx_body``.

        Returns:
            The body length (bytes after the length field, incl. checksum).

        Raises:
            TimeoutError: no (complete) response within the timeout.
            ValueError: malformed packet or checksum mismatch.
        """
        conn = self._connector
        hdr = self._rx_hdr
        body = self._rx_body
        v2 = self.ver == 2
        hlen = 7 if v2 else 4
        ticks_us = time.ticks_us
        ticks_diff = time.ticks_diff

        # Phase 1 – fixed-length header
        t_start = ticks_us()
        while conn.any() < hlen:
            if ticks_diff(ticks_us(), t_start) > _TIMEOUT_US:
                raise TimeoutError("No response from the Dynamixel motor.")
        conn.readinto(hdr, hlen)
        if hdr[0] != 0xFF or hdr[1] != 0xFF:
            raise ValueError("Bad header in response packet.")

        n = (hdr[5] | (hdr[6] << 8)) if v2 else hdr[3]
        if n > _RX_BODY_MAX or n < (4 if v2 else 2):
            raise ValueError("Bad length in response packet.", n)

        # Phase 2 – instruction/error, parameters and checksum
        t_start = ticks_us()
        while conn.any() < n:
            if ticks_diff(ticks_us(), t_start) > _TIMEOUT_US:
                raise TimeoutError("Incomplete response from the Dynamixel motor.")
        conn.readinto(body, n)

        if v2:
            # CRC runs over header + body (minus the CRC itself), chained.
            ok = crc16(body, n - 2, crc16(hdr, 7, 0)) == (body[n - 2] | (body[n - 1] << 8))
        else:
            ok = (~(sum8(hdr, 2, 4) + sum8(body, 0, n - 1)) & 0xFF) == body[n - 1]
        if not ok:
            raise ValueError("Invalid checksum in response packet.")
        return n

    def _read_buffer(self, log_errors: bool = True) -> int:
        """Receive a status packet; return its body length, or 0 on failure."""
        try:
            return self._receive()
        except Exception as e:
            if log_errors:
                print("Dynamixel read error:", e)
            return 0

    def _rx_id(self) -> int:
        """ID field of the last received status packet."""
        return self._rx_hdr[4 if self.ver == 2 else 2]

    # ── Register read / write ────────────────────────────────────────

    def _build_read(self, address: int, length: int) -> bytearray:
        """Return a fully framed READ packet for *length* bytes at *address*.

        Protocol 2.0 encodes address and length as uint16 each; Protocol 1.0
        uses one byte for each.
        """
        if self.ver == 2:
            buf = self._tx_buffer(4)
            pack_into("<HH", buf, 8, address, length)
        else:
            buf = self._tx_buffer(2)
            buf[5] = address
            buf[6] = length
        self._frame(buf, _INS_READ)
        return buf

    def _send_read(self, address: int, length: int):
        """Transmit a READ instruction for *length* bytes at *address*."""
        conn = self._connector
        conn.write(self._build_read(address, length))
        conn.flush()

    def _send_read_instruction(self, item: int):
        """Transmit a READ instruction for the given control-table *item*."""
        address, length = self._get_addr_length(item)
        self._send_read(address, length)

    def _read_value(self, item: int, signed: bool = False, retries: int = 3):
        """Read a numeric register, retrying up to *retries* times.

        Signed registers are unpacked as signed directly, which avoids a
        heap-allocated big int for negative 4-byte values.

        The request packet is framed (and its CRC computed) once and simply
        re-sent on each retry. Intermediate failures are not logged, since
        printing over the REPL is slow and would delay the retry; only the
        last error is reported.

        Raises:
            TimeoutError: if all attempts fail.
        """
        address, length = self._get_addr_length(item)
        fmt = (_FMT_S if signed else _FMT_U)[length]
        v2 = self.ver == 2
        ofs = 2 if v2 else 1
        need = ofs + length + (2 if v2 else 1)
        id_pos = 4 if v2 else 2
        my_id = self.id
        buf = self._build_read(address, length)
        conn = self._connector
        receive = self._receive
        clear = self._clear_buffer
        err = None
        for _ in range(retries):
            clear()
            conn.write(buf)
            conn.flush()
            try:
                if receive() >= need and self._rx_hdr[id_pos] == my_id:
                    return unpack_from(fmt, self._rx_body, ofs)[0]
                err = "short or foreign response"
            except Exception as e:
                err = e
        raise TimeoutError("Failed to read register after retries:", err)

    def _write_register(self, item: int, data: int):
        """Write *data* to the given control-table register and wait for ACK.

        Logs an error if the ACK is missing, malformed, or reports an error.
        """
        try:
            address, length = self._get_addr_length(item)
            fmt = (_FMT_S if data < 0 else _FMT_U)[length]
            if self.ver == 2:
                buf = self._tx_buffer(length + 2)
                pack_into("<H", buf, 8, address)
                pack_into(fmt, buf, 10, data)
            else:
                buf = self._tx_buffer(length + 1)
                buf[5] = address
                pack_into(fmt, buf, 6, data)

            self._clear_buffer()
            self._transmit(buf, _INS_WRITE)

            # Read the status/ACK packet so the bus is clear for the next command
            if not self._read_buffer():
                raise ValueError("No ACK received after write instruction.")
            body = self._rx_body
            if self.ver == 2:
                if body[0] != _INS_ACK:
                    raise ValueError("Unexpected instruction in ACK:", body[0])
                err = body[1] & 0x7F  # bit 7 = hardware alert, not a write error
            else:
                err = body[0]  # Protocol 1.0 status has no instruction byte
            if err:
                raise ValueError("Motor rejected write, error code:", err)
        except Exception as e:
            print("Error in _write_register:", e)

    # ── High-level commands ──────────────────────────────────────────

    def ping(self, baudrate: int, id: int = 254):
        """Scan for a motor at *baudrate*.

        On success, loads the appropriate control table and stores the
        discovered motor ID.  Returns ``True`` / ``False``.
        """
        self._connector.init(baudrate=baudrate, bits=8, parity=None, stop=1)
        self._clear_buffer()
        self.id = id
        # Protocol 1.0 PING takes no parameters.
        self._send_packet(_INS_PING, _PING_PARAM if self.ver == 2 else b"")

        time.sleep(0.1)  # give the motor a moment to respond

        n = self._read_buffer(log_errors=False)
        if not n:
            return False
        self.id = self._rx_id()

        if self.ver == 2:
            # Body: [INST][ERR][MODEL_L][MODEL_H][FW][CRC_L][CRC_H]
            if n < 7:
                return False
            model = unpack_from("<H", self._rx_body, 2)[0]
        else:
            # Protocol 1.0 PING replies carry no data; read the model
            # number register (address 0, 2 bytes) from the responding ID.
            self._clear_buffer()
            self._send_read(0, 2)
            if self._read_buffer(log_errors=False) < 4:
                return False
            model = unpack_from("<H", self._rx_body, 1)[0]
        self._load_control_table(model)
        return True

    def reset(self):
        """Issue a factory-reset instruction and wait for the motor to reboot."""
        # Protocol 1.0 FACTORY_RESET takes no parameters.
        self._send_packet(_INS_FACTORY_RESET, _RESET_PARAM if self.ver == 2 else b"")
        time.sleep(0.1)
        self._clear_buffer()

    # ── Properties: bus settings (EEPROM area) ───────────────────────

    def _require_torque_off(self):
        """EEPROM registers are write-protected while torque is on."""
        if self.torque_enabled:
            raise RuntimeError("Disable torque before writing EEPROM registers.")

    def _baud_table(self):
        """Return the index->bps tuple for this model, or ``None`` for the
        Protocol 1.0 formula encoding."""
        model = self.model
        if model == DynamixelModel.XL320:
            return _BAUD_XL320
        if self._get_addr_length(ControlTableItem.BAUD_RATE)[0] == 4:
            return None  # AX / RX / EX / DX / MX (Protocol 1.0 table)
        if 2000 <= model < 2200 or 4000 <= model < 5000:
            return _BAUD_PRO_PLUS_Y
        if model >= 40000:
            return _BAUD_PRO
        return _BAUD_V2

    @property
    def motor_id(self) -> int:
        """Motor ID stored in the control table (EEPROM).

        Setting it writes the new ID to the motor and updates ``self.id``
        so subsequent commands go to the new address.  Torque must be off.
        """
        return self._read_value(ControlTableItem.ID)

    @motor_id.setter
    def motor_id(self, value: int):
        if not 0 <= value <= 252:
            raise ValueError("ID must be in the range 0-252.", value)
        self._require_torque_off()
        self._write_register(ControlTableItem.ID, value)
        self.id = value
        time.sleep(0.02)  # allow the EEPROM write to complete

    @property
    def baudrate_raw(self) -> int:
        """Raw value of the baud-rate register (model-specific encoding)."""
        return self._read_value(ControlTableItem.BAUD_RATE)

    @baudrate_raw.setter
    def baudrate_raw(self, value: int):
        self._require_torque_off()
        self._write_register(ControlTableItem.BAUD_RATE, value)
        time.sleep(0.02)

    @property
    def baudrate(self) -> int:
        """Bus baud rate in bps, decoded from the baud-rate register.

        Setting it writes the new rate to the motor and then re-initialises
        the UART at that rate so communication continues.  Torque must be off.
        """
        raw = self.baudrate_raw
        table = self._baud_table()
        if table is None:
            return _BAUD_V1.get(raw) or 2_000_000 // (raw + 1)
        if raw >= len(table):
            raise ValueError("Unknown baud-rate register value.", raw)
        return table[raw]

    @baudrate.setter
    def baudrate(self, bps: int):
        table = self._baud_table()
        if table is None:
            raw = None
            for k, v in _BAUD_V1.items():
                if v == bps:
                    raw = k
                    break
            if raw is None:
                raw = round(2_000_000 / bps) - 1
                if raw < 0 or raw > 249 or abs(2_000_000 / (raw + 1) - bps) > bps * 0.03:
                    raise ValueError("Baud rate not supported by this model.", bps)
        else:
            if bps not in table:
                raise ValueError("Baud rate not supported by this model.", bps, table)
            raw = table.index(bps)

        # The status packet is returned at the old rate; switch afterwards.
        self.baudrate_raw = raw
        self._connector.init(baudrate=bps, bits=8, parity=None, stop=1)
        self._clear_buffer()

    # ── Properties: configuration registers ──────────────────────────

    @property
    def led(self) -> bool:
        """LED on / off state."""
        return bool(self._read_value(ControlTableItem.DXL_LED))

    @led.setter
    def led(self, value: bool):
        self._write_register(ControlTableItem.DXL_LED, int(value))

    @property
    def operating_mode(self) -> int:
        """Current operating mode (position, velocity, PWM, extended-position, etc.)."""
        if self.model == DynamixelModel.XL320:
            return self._read_value(ControlTableItem.CONTROL_MODE)
        return self._read_value(ControlTableItem.OPERATING_MODE)

    @operating_mode.setter
    def operating_mode(self, value: int):
        if self.model == DynamixelModel.XL320:
            self._write_register(ControlTableItem.CONTROL_MODE, value)
        else:
            self._write_register(ControlTableItem.OPERATING_MODE, value)

    @property
    def torque_enabled(self) -> bool:
        """Whether the motor output is energised."""
        return bool(self._read_value(ControlTableItem.TORQUE_ENABLE))

    @torque_enabled.setter
    def torque_enabled(self, value: bool):
        self._write_register(ControlTableItem.TORQUE_ENABLE, 1 if value else 0)

    # ── Properties: limits ───────────────────────────────────────────

    @property
    def min_voltage_limit(self) -> int:
        """Minimum allowed input voltage."""
        return self._read_value(ControlTableItem.MIN_VOLTAGE_LIMIT)

    @min_voltage_limit.setter
    def min_voltage_limit(self, value: int):
        self._write_register(ControlTableItem.MIN_VOLTAGE_LIMIT, value)

    @property
    def max_voltage_limit(self) -> int:
        """Maximum allowed input voltage."""
        return self._read_value(ControlTableItem.MAX_VOLTAGE_LIMIT)

    @max_voltage_limit.setter
    def max_voltage_limit(self, value: int):
        self._write_register(ControlTableItem.MAX_VOLTAGE_LIMIT, value)

    @property
    def position_limit_low(self) -> int:
        """Minimum allowed position (raw encoder ticks)."""
        if self.model == DynamixelModel.XL320:
            return self._read_value(ControlTableItem.CW_ANGLE_LIMIT)
        return self._read_value(ControlTableItem.MIN_POSITION_LIMIT)

    @position_limit_low.setter
    def position_limit_low(self, value: int):
        if self.model == DynamixelModel.XL320:
            self._write_register(ControlTableItem.CW_ANGLE_LIMIT, value)
        else:
            self._write_register(ControlTableItem.MIN_POSITION_LIMIT, value)

    @property
    def position_limit_high(self) -> int:
        """Maximum allowed position (raw encoder ticks)."""
        if self.model == DynamixelModel.XL320:
            return self._read_value(ControlTableItem.CCW_ANGLE_LIMIT)
        return self._read_value(ControlTableItem.MAX_POSITION_LIMIT)

    @position_limit_high.setter
    def position_limit_high(self, value: int):
        if self.model == DynamixelModel.XL320:
            self._write_register(ControlTableItem.CCW_ANGLE_LIMIT, value)
        else:
            self._write_register(ControlTableItem.MAX_POSITION_LIMIT, value)

    @property
    def velocity_limit(self) -> int:
        """Maximum allowed velocity (raw units)."""
        if self.model == DynamixelModel.XL320:
            return 1023  # fixed limit for XL-320 in velocity mode
        else:
            return self._read_value(ControlTableItem.VELOCITY_LIMIT)

    @velocity_limit.setter
    def velocity_limit(self, value: int):
        if self.model != DynamixelModel.XL320:
            self._write_register(ControlTableItem.VELOCITY_LIMIT, value)

    @property
    def acceleration_limit(self) -> int:
        """Maximum allowed acceleration (raw units)."""
        return self._read_value(ControlTableItem.ACCELERATION_LIMIT)

    @acceleration_limit.setter
    def acceleration_limit(self, value: int):
        self._write_register(ControlTableItem.ACCELERATION_LIMIT, value)

    @property
    def pwm_limit(self) -> int:
        """Maximum allowed PWM value."""
        return self._read_value(ControlTableItem.PWM_LIMIT)

    @pwm_limit.setter
    def pwm_limit(self, value: int):
        self._write_register(ControlTableItem.PWM_LIMIT, value)

    @property
    def current_limit(self) -> int:
        """Maximum allowed current draw."""
        return self._read_value(ControlTableItem.CURRENT_LIMIT)

    @current_limit.setter
    def current_limit(self, value: int):
        self._write_register(ControlTableItem.CURRENT_LIMIT, value)

    # ── Properties: present state (read-only) ────────────────────────

    @property
    def present_position(self) -> int:
        """Present position in raw encoder ticks (signed)."""
        return self._read_value(ControlTableItem.PRESENT_POSITION, True)

    @property
    def present_position_rel(self) -> float:
        """Present position normalised to 0.0–1.0 within the position limits."""
        return self._to_rel(self.present_position, self.position_limit_low, self.position_limit_high)

    @property
    def present_velocity(self) -> int:
        """Present velocity in raw units (signed)."""
        return self._read_value(ControlTableItem.PRESENT_VELOCITY, True)

    @property
    def present_velocity_rel(self) -> float:
        """Present velocity normalised to 0.0–1.0 within the velocity limit."""
        return self._to_rel(self.present_velocity, 0, self.velocity_limit)

    @property
    def present_pwm(self) -> int:
        """Present PWM value (signed)."""
        if self.model == DynamixelModel.XL320:
            tmp = self._read_value(ControlTableItem.PRESENT_SPEED, True)
            if tmp > 1023:
                tmp = -(tmp - 1024)
            return tmp
        return self._read_value(ControlTableItem.PRESENT_PWM, True)

    @property
    def present_current(self) -> int:
        """Present current draw (signed)."""
        return self._read_value(ControlTableItem.PRESENT_CURRENT, True)

    # ── Properties: goal registers ───────────────────────────────────

    @property
    def goal_position(self) -> int:
        """Goal position in raw encoder ticks (signed)."""
        return self._read_value(ControlTableItem.GOAL_POSITION, True)

    @goal_position.setter
    def goal_position(self, value: int):
        self._write_register(ControlTableItem.GOAL_POSITION, value)

    @property
    def goal_position_rel(self) -> float:
        """Goal position normalised within the position limits."""
        return self._to_rel(self.goal_position, self.position_limit_low, self.position_limit_high)

    @goal_position_rel.setter
    def goal_position_rel(self, value: float):
        self.goal_position = int(round(self._to_abs(value, self.position_limit_low, self.position_limit_high)))

    @property
    def goal_extend_position(self) -> int:
        """Goal position for extended-position mode (signed, full multi-turn range)."""
        return self._read_value(ControlTableItem.GOAL_POSITION, True)

    @goal_extend_position.setter
    def goal_extend_position(self, value: int):
        self._write_register(ControlTableItem.GOAL_POSITION, value)

    @property
    def goal_extend_position_rel(self) -> float:
        """Goal position normalised within the extended ±1 048 575 range."""
        return self._to_rel(self.goal_position, -1_048_575, 1_048_575)

    @goal_extend_position_rel.setter
    def goal_extend_position_rel(self, value: float):
        self.goal_extend_position = int(round(self._to_abs(value, -1_048_575, 1_048_575)))

    @property
    def goal_velocity(self) -> int:
        """Goal velocity in raw units (signed)."""
        return self._read_value(ControlTableItem.GOAL_VELOCITY, True)

    @goal_velocity.setter
    def goal_velocity(self, value: int):
        self._write_register(ControlTableItem.GOAL_VELOCITY, value)

    @property
    def goal_velocity_rel(self) -> float:
        """Goal velocity normalised to 0.0–1.0 within the velocity limit."""
        return self._to_rel(self.goal_velocity, 0, self.velocity_limit)

    @goal_velocity_rel.setter
    def goal_velocity_rel(self, value: float):
        self.goal_velocity = int(round(self._to_abs(value, 0, self.velocity_limit)))

    @property
    def goal_acceleration(self) -> int:
        """Goal acceleration in raw units."""
        return self._read_value(ControlTableItem.GOAL_ACCELERATION)

    @goal_acceleration.setter
    def goal_acceleration(self, value: int):
        self._write_register(ControlTableItem.GOAL_ACCELERATION, value)

    @property
    def goal_acceleration_rel(self) -> float:
        """Goal acceleration normalised to 0.0–1.0 within the acceleration limit."""
        return self._to_rel(self.goal_acceleration, 0, self.acceleration_limit)

    @goal_acceleration_rel.setter
    def goal_acceleration_rel(self, value: float):
        self.goal_acceleration = int(round(self._to_abs(value, 0, self.acceleration_limit)))

    @property
    def goal_pwm(self) -> int:
        """Goal PWM value (signed)."""
        if self.model == DynamixelModel.XL320:
            tmp = self._read_value(ControlTableItem.MOVING_SPEED, True)
            if tmp > 1023:
                tmp = -(tmp - 1024)
            return tmp
        return self._read_value(ControlTableItem.GOAL_PWM, True)

    @goal_pwm.setter
    def goal_pwm(self, value: int):
        if self.model == DynamixelModel.XL320:
            if value < 0:
                value = -value + 1024  # two's complement encoding for reverse direction
            self._write_register(ControlTableItem.MOVING_SPEED, value)
        else:
            self._write_register(ControlTableItem.GOAL_PWM, value)

    @property
    def goal_pwm_rel(self) -> float:
        """Goal PWM normalised within ±pwm_limit."""
        return self._to_rel(self.goal_pwm, -self.pwm_limit, self.pwm_limit)

    @goal_pwm_rel.setter
    def goal_pwm_rel(self, value: float):
        self.goal_pwm = int(round(self._to_abs(value, -self.pwm_limit, self.pwm_limit)))

    @property
    def profile_velocity(self) -> int:
        """Profile velocity used for trajectory generation."""
        return self._read_value(ControlTableItem.PROFILE_VELOCITY)

    @profile_velocity.setter
    def profile_velocity(self, value: int):
        self._write_register(ControlTableItem.PROFILE_VELOCITY, value)
