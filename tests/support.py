"""Test helpers: load the library on CPython and emulate motors on a bus.

The library lives in ``src/`` but is installed on boards as the package
``dynamixel``, so it is imported here under that name.  MicroPython-only
``time`` functions are filled in, and sleeps are skipped to keep tests fast.
"""

import importlib.util
import os
import struct
import sys
import time

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")

# MicroPython time API on CPython
if not hasattr(time, "ticks_us"):
    time.ticks_us = lambda: int(time.perf_counter() * 1_000_000)
    time.ticks_ms = lambda: int(time.perf_counter() * 1000)
    time.ticks_diff = lambda a, b: a - b
    time.sleep_ms = lambda ms: None
time.sleep = lambda s: None


def load_package():
    if "dynamixel" not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            "dynamixel", os.path.join(SRC, "__init__.py"), submodule_search_locations=[SRC])
        module = importlib.util.module_from_spec(spec)
        sys.modules["dynamixel"] = module
        spec.loader.exec_module(module)
    return sys.modules["dynamixel"]


dynamixel = load_package()
from dynamixel import baudrate as baud  # noqa: E402
from dynamixel.table import ControlTableItem as C, get_control_table  # noqa: E402


# ── Reference checksums (independent of the library's lookup table) ──

def crc16_reference(data):
    """CRC-16/BUYPASS (poly 0x8005), bit by bit."""
    crc = 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x8005) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


def checksum_p1(data):
    return ~sum(data) & 0xFF


# ── Emulated motor and bus ───────────────────────────────────────────

ERR_ACCESS = 7  # Protocol 2.0 "access error" (e.g. EEPROM write with torque on)


class FakeMotor:
    """A motor with a 1 KB register file, answering per its control table."""

    def __init__(self, model, id=1, bps=57600, protocol=2, torque_locks_eeprom=True):
        self.model = model
        self.protocol = protocol
        self.table = get_control_table(model)
        family_base = dynamixel.table.find_family(model)[0]
        self.baud_table = baud.table_for(model, any(family_base is t for t in dynamixel.table.PROTOCOL_1_TABLES))
        self.regs = bytearray(1024)
        self.torque_locks_eeprom = torque_locks_eeprom
        self.pending_bps = None
        self.set(C.MODEL_NUMBER, model)
        self.id = id
        self.bps = bps
        self.set(C.BAUD_RATE, baud.encode(self.baud_table, bps))

    def addr(self, item):
        return self.table[item]

    def get(self, item, signed=False):
        a, n = self.table[item]
        fmt = {1: "<b", 2: "<h", 4: "<i"}[n] if signed else {1: "<B", 2: "<H", 4: "<I"}[n]
        return struct.unpack_from(fmt, self.regs, a)[0]

    def set(self, item, value):
        a, n = self.table[item]
        self.regs[a:a + n] = (value & ((1 << (8 * n)) - 1)).to_bytes(n, "little")

    def write(self, address, data):
        """Apply a WRITE; return the error code."""
        torque_addr = self.table[C.TORQUE_ENABLE][0]
        if self.torque_locks_eeprom and address < torque_addr and self.regs[torque_addr]:
            return ERR_ACCESS
        self.regs[address:address + len(data)] = data
        id_addr = self.table[C.ID][0]
        baud_addr = self.table[C.BAUD_RATE][0]
        if address <= id_addr < address + len(data):
            self.id = self.regs[id_addr]
        if address <= baud_addr < address + len(data):
            # takes effect after the status packet is sent
            self.pending_bps = baud.decode(self.baud_table, self.regs[baud_addr])
        return 0


class FakeBus:
    """UART stand-in: parses instruction packets and queues motor replies."""

    def __init__(self, *motors, bps=57600):
        self.motors = list(motors)
        self.bps = bps
        self.rx = bytearray()
        self.sent = []  # every packet written, as bytes

    # machine.UART API used by the driver
    def init(self, baudrate, **kwargs):
        self.bps = baudrate

    def any(self):
        return len(self.rx)

    def read(self, n=None):
        n = len(self.rx) if n is None else n
        data, self.rx = bytes(self.rx[:n]), self.rx[n:]
        return data

    def readinto(self, buf, n):
        data = self.read(n)
        buf[:len(data)] = data
        return len(data)

    def flush(self):
        pass

    def write(self, buf):
        pkt = bytes(buf)
        self.sent.append(pkt)
        for motor in self.motors:
            if motor.bps != self.bps:
                continue
            reply = self._handle_p2(motor, pkt) if motor.protocol == 2 else self._handle_p1(motor, pkt)
            if reply is not None:
                self.rx += reply
            if motor.pending_bps is not None:
                motor.bps, motor.pending_bps = motor.pending_bps, None
        return len(pkt)

    # Protocol 2.0
    @staticmethod
    def _status_p2(motor_id, err, params=b""):
        body = bytes([0xFF, 0xFF, 0xFD, 0x00, motor_id]) + struct.pack("<H", len(params) + 4) \
            + bytes([0x55, err]) + bytes(params)
        return body + struct.pack("<H", crc16_reference(body))

    def _handle_p2(self, motor, pkt):
        assert pkt[:4] == b"\xff\xff\xfd\x00", pkt
        length = pkt[5] | (pkt[6] << 8)
        assert len(pkt) == 7 + length, pkt
        assert struct.unpack("<H", pkt[-2:])[0] == crc16_reference(pkt[:-2]), "bad CRC from driver"
        pid, inst, params = pkt[4], pkt[7], pkt[8:-2]
        if pid not in (motor.id, 254):
            return None
        if inst == 0x01:  # PING
            return self._status_p2(motor.id, 0, struct.pack("<HB", motor.model, 0x2A))
        if pid == 254:
            return None
        if inst == 0x02:  # READ
            a, n = struct.unpack("<HH", params)
            return self._status_p2(motor.id, 0, motor.regs[a:a + n])
        if inst == 0x03:  # WRITE
            old_id = motor.id
            err = motor.write(struct.unpack("<H", params[:2])[0], params[2:])
            return self._status_p2(old_id, err)
        if inst == 0x06:  # FACTORY_RESET
            return self._status_p2(motor.id, 0)
        raise AssertionError("unexpected instruction %d" % inst)

    # Protocol 1.0
    @staticmethod
    def _status_p1(motor_id, err, params=b""):
        body = bytes([motor_id, len(params) + 2, err]) + bytes(params)
        return b"\xff\xff" + body + bytes([checksum_p1(body)])

    def _handle_p1(self, motor, pkt):
        assert pkt[:2] == b"\xff\xff", pkt
        assert len(pkt) == 4 + pkt[3], pkt
        assert pkt[-1] == checksum_p1(pkt[2:-1]), "bad checksum from driver"
        pid, inst, params = pkt[2], pkt[4], pkt[5:-1]
        if pid not in (motor.id, 254):
            return None
        if inst == 0x01:  # PING (no data in the reply)
            return self._status_p1(motor.id, 0)
        if pid == 254:
            return None
        if inst == 0x02:  # READ
            a, n = params[0], params[1]
            return self._status_p1(motor.id, 0, motor.regs[a:a + n])
        if inst == 0x03:  # WRITE
            old_id = motor.id
            motor.write(params[0], params[1:])
            return self._status_p1(old_id, 0)
        if inst == 0x06:
            return self._status_p1(motor.id, 0)
        raise AssertionError("unexpected instruction %d" % inst)
