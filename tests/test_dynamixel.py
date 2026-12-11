"""Tests for the dynamixel driver, run on CPython against emulated motors.

    python -m unittest discover -s tests
"""

import contextlib
import io
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from support import C, FakeBus, FakeMotor, baud, crc16_reference, dynamixel  # noqa: E402

from dynamixel import Dynamixel, DynamixelModel as M  # noqa: E402
from dynamixel import crc  # noqa: E402
from dynamixel.protocol import TimeoutError as DxlTimeout  # noqa: E402
from dynamixel.table import get_control_table  # noqa: E402


def xl330(id=1, bps=57600):
    return FakeMotor(M.XL330_M288, id=id, bps=bps)


def connect(*motors, bps=57600, protocol=2, id=254):
    """Bus + driver that has already pinged *id*."""
    bus = FakeBus(*motors, bps=bps)
    dxl = Dynamixel(bus, protocol_version=protocol)
    assert dxl.ping(bps, id)
    return bus, dxl


class TestChecksums(unittest.TestCase):
    def test_crc16_matches_reference(self):
        rng = random.Random(1)
        for n in (0, 1, 7, 16, 64):
            data = bytes(rng.randrange(256) for _ in range(n))
            self.assertEqual(crc.crc16(data, n, 0), crc16_reference(data))
            self.assertEqual(crc.crc16_py(data, n, 0), crc16_reference(data))

    def test_crc16_chains(self):
        data = bytes(range(20))
        self.assertEqual(crc.crc16(data[8:], 12, crc.crc16(data, 8, 0)), crc16_reference(data))

    def test_ping_packet_matches_emanual(self):
        # Protocol 2.0 e-Manual: ping ID 1 = FF FF FD 00 01 03 00 01 19 4E
        bus = FakeBus()
        Dynamixel(bus).ping(57600, 1)
        self.assertEqual(bus.sent[0], bytes.fromhex("FFFFFD00010300 01 194E".replace(" ", "")))


class TestControlTables(unittest.TestCase):
    def all_models(self):
        return [v for k, v in M.__dict__.items() if isinstance(v, int) and not k.startswith("_") and k != "UNKNOWN"]

    def test_every_model_has_a_table(self):
        for model in self.all_models():
            table = get_control_table(model)
            for item, (addr, length) in table.items():
                self.assertIn(length, (1, 2, 4), (model, item))
                self.assertLess(addr + length, 1024, (model, item))

    def test_unknown_model(self):
        with self.assertRaises(ValueError):
            get_control_table(9999)

    def test_variant_registers_present(self):
        for model in (M.MX64_2, M.MX106_2, M.XW540_T140, M.XL330_M288):
            table = get_control_table(model)
            self.assertIn(C.CURRENT_LIMIT, table, model)
            self.assertIn(C.PRESENT_CURRENT, table, model)

    def test_xl320_aliases(self):
        t = get_control_table(M.XL320)
        self.assertEqual(t[C.OPERATING_MODE], t[C.CONTROL_MODE])
        self.assertEqual(t[C.MIN_POSITION_LIMIT], t[C.CW_ANGLE_LIMIT])
        self.assertEqual(t[C.MAX_POSITION_LIMIT], t[C.CCW_ANGLE_LIMIT])


class TestBaudrate(unittest.TestCase):
    def test_round_trip(self):
        for table in (baud.X_SERIES, baud.XL320, baud.PRO, baud.PRO_PLUS_Y):
            for raw, bps in enumerate(table):
                self.assertEqual(baud.encode(table, bps), raw)
                self.assertEqual(baud.decode(table, raw), bps)

    def test_protocol_1(self):
        self.assertEqual(baud.encode(None, 1_000_000), 1)
        self.assertEqual(baud.encode(None, 57600), 34)
        self.assertEqual(baud.decode(None, 1), 1_000_000)
        self.assertEqual(baud.decode(None, 99), 20_000)  # formula
        with self.assertRaises(ValueError):
            baud.encode(None, 3_500_000)

    def test_unsupported(self):
        with self.assertRaises(ValueError):
            baud.encode(baud.XL320, 2_000_000)

    def test_scan_order(self):
        self.assertEqual(baud.SCAN_BAUDRATES[:2], (57600, 1_000_000))
        self.assertEqual(sorted(baud.SCAN_BAUDRATES), sorted(baud.X_SERIES))
        self.assertIs(dynamixel.SCAN_BAUDRATES, baud.SCAN_BAUDRATES)


class TestProtocol2(unittest.TestCase):
    def test_ping_loads_model_and_id(self):
        _, dxl = connect(xl330(id=5))
        self.assertEqual((dxl.model, dxl.id), (M.XL330_M288, 5))

    def test_ping_no_motor(self):
        dxl = Dynamixel(FakeBus())
        self.assertFalse(dxl.ping(57600))

    def test_read_write_signed(self):
        motor = xl330()
        _, dxl = connect(motor)
        dxl.goal_position = -1234
        self.assertEqual(motor.get(C.GOAL_POSITION, signed=True), -1234)
        self.assertEqual(dxl.goal_position, -1234)
        motor.set(C.PRESENT_VELOCITY, -50)
        self.assertEqual(dxl.present_velocity, -50)

    def test_read_timeout(self):
        motor = xl330()
        bus, dxl = connect(motor)
        bus.motors.clear()
        with self.assertRaises(DxlTimeout):
            dxl.present_position

    def test_write_error_is_printed_not_raised(self):
        motor = xl330()
        bus, dxl = connect(motor)
        bus.motors.clear()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            dxl.led = True
        self.assertIn("Dynamixel write error", out.getvalue())

    def test_rel_properties(self):
        motor = xl330()
        _, dxl = connect(motor)
        motor.set(C.MIN_POSITION_LIMIT, 0)
        motor.set(C.MAX_POSITION_LIMIT, 4000)
        dxl.goal_position_rel = 0.25
        self.assertEqual(motor.get(C.GOAL_POSITION), 1000)
        self.assertAlmostEqual(dxl.goal_position_rel, 0.25)
        motor.set(C.PWM_LIMIT, 800)
        dxl.goal_pwm_rel = 0.0
        self.assertEqual(motor.get(C.GOAL_PWM, signed=True), -800)

    def test_missing_register(self):
        _, dxl = connect(FakeMotor(M.XL430_W250))
        with self.assertRaises(ValueError):
            dxl.present_current  # XL430 has no current sensing


class TestEepromTorque(unittest.TestCase):
    def check_mode_write(self, torque):
        motor = xl330()
        motor.set(C.TORQUE_ENABLE, torque)
        _, dxl = connect(motor)
        dxl.operating_mode = 16
        self.assertEqual(motor.get(C.OPERATING_MODE), 16)
        self.assertEqual(motor.get(C.TORQUE_ENABLE), torque)

    def test_mode_write_with_torque_on(self):
        self.check_mode_write(1)

    def test_mode_write_with_torque_off(self):
        self.check_mode_write(0)

    def test_limits_restore_torque(self):
        motor = xl330()
        motor.set(C.TORQUE_ENABLE, 1)
        _, dxl = connect(motor)
        dxl.pwm_limit = 500
        dxl.position_limit_low = 10
        dxl.velocity_limit = 200
        self.assertEqual((motor.get(C.PWM_LIMIT), motor.get(C.MIN_POSITION_LIMIT),
                          motor.get(C.VELOCITY_LIMIT)), (500, 10, 200))
        self.assertEqual(motor.get(C.TORQUE_ENABLE), 1)

    def test_ram_write_leaves_torque_alone(self):
        motor = xl330()
        motor.set(C.TORQUE_ENABLE, 1)
        bus, dxl = connect(motor)
        n = len(bus.sent)
        dxl.goal_position = 100
        self.assertEqual(len(bus.sent) - n, 1)

    def test_change_id(self):
        motor = xl330()
        motor.set(C.TORQUE_ENABLE, 1)
        _, dxl = connect(motor)
        dxl.motor_id = 7
        self.assertEqual((motor.id, dxl.id, dxl.motor_id), (7, 7, 7))
        self.assertEqual(motor.get(C.TORQUE_ENABLE), 1)

    def test_change_baudrate(self):
        motor = xl330()
        motor.set(C.TORQUE_ENABLE, 1)
        bus, dxl = connect(motor)
        dxl.baudrate = 1_000_000
        self.assertEqual((motor.bps, bus.bps), (1_000_000, 1_000_000))
        self.assertEqual(dxl.baudrate, 1_000_000)
        self.assertEqual(motor.get(C.TORQUE_ENABLE), 1)

    def test_baudrate_raw_leaves_torque_off(self):
        motor = xl330()
        motor.set(C.TORQUE_ENABLE, 1)
        bus, dxl = connect(motor)
        dxl.baudrate_raw = 3
        self.assertEqual((motor.bps, bus.bps), (1_000_000, 57600))
        self.assertEqual(motor.get(C.TORQUE_ENABLE), 0)

    def test_invalid_id(self):
        _, dxl = connect(xl330())
        with self.assertRaises(ValueError):
            dxl.motor_id = 253


class TestScan(unittest.TestCase):
    def test_finds_motor(self):
        bus = FakeBus(xl330(bps=1_000_000))
        dxl = Dynamixel(bus)
        self.assertEqual(dxl.scan(), 1_000_000)
        self.assertEqual(dxl.model, M.XL330_M288)

    def test_not_found(self):
        bus = FakeBus()
        dxl = Dynamixel(bus)
        self.assertIsNone(dxl.scan())
        self.assertIsNone(dxl.scan(baudrate=1_000_000))
        self.assertEqual(bus.bps, 1_000_000)

    def test_by_id_on_shared_bus(self):
        bus = FakeBus(xl330(id=1, bps=57600), xl330(id=2, bps=1_000_000))
        dxl = Dynamixel(bus)
        self.assertEqual(dxl.scan(id=2), 1_000_000)
        self.assertEqual(dxl.id, 2)

    def test_switch_baudrate(self):
        motor = xl330(bps=57600)
        motor.set(C.TORQUE_ENABLE, 1)
        bus = FakeBus(motor)
        dxl = Dynamixel(bus)
        self.assertEqual(dxl.scan(id=1, baudrate=1_000_000), 57600)
        self.assertEqual((motor.bps, bus.bps), (1_000_000, 1_000_000))
        self.assertEqual(motor.get(C.TORQUE_ENABLE), 1)

    def test_already_at_target(self):
        motor = xl330(bps=1_000_000)
        bus = FakeBus(motor)
        dxl = Dynamixel(bus)
        self.assertEqual(dxl.scan(baudrate=1_000_000), 1_000_000)
        self.assertFalse(any(p[7] == 0x03 for p in bus.sent))  # no WRITE sent

    def test_custom_rates(self):
        dxl = Dynamixel(FakeBus(xl330(bps=9600)))
        self.assertIsNone(dxl.scan(baudrates=(57600,)))


class TestProtocol1(unittest.TestCase):
    def ax12(self, **kw):
        return FakeMotor(M.AX12A, protocol=1, bps=1_000_000, torque_locks_eeprom=False, **kw)

    def test_ping_reads_model(self):
        _, dxl = connect(self.ax12(id=3), bps=1_000_000, protocol=1, id=3)
        self.assertEqual((dxl.model, dxl.id), (M.AX12A, 3))

    def test_read_write(self):
        motor = self.ax12()
        _, dxl = connect(motor, bps=1_000_000, protocol=1, id=1)
        dxl.goal_position = 512
        self.assertEqual(motor.get(C.GOAL_POSITION), 512)
        motor.set(C.PRESENT_POSITION, 300)
        self.assertEqual(dxl.present_position, 300)

    def test_position_limits_alias(self):
        motor = self.ax12()
        motor.set(C.CCW_ANGLE_LIMIT, 1023)
        _, dxl = connect(motor, bps=1_000_000, protocol=1, id=1)
        self.assertEqual(dxl.position_limit_high, 1023)

    def test_baudrate(self):
        motor = self.ax12()
        _, dxl = connect(motor, bps=1_000_000, protocol=1, id=1)
        self.assertEqual(dxl.baudrate, 1_000_000)
        dxl.baudrate = 57600
        self.assertEqual(motor.bps, 57600)
        self.assertEqual(dxl.baudrate, 57600)


class TestXL320(unittest.TestCase):
    def test_mode_limits_and_pwm(self):
        motor = FakeMotor(M.XL320)
        _, dxl = connect(motor)
        dxl.operating_mode = 1
        self.assertEqual(motor.get(C.CONTROL_MODE), 1)
        motor.set(C.CW_ANGLE_LIMIT, 100)
        self.assertEqual(dxl.position_limit_low, 100)
        dxl.goal_pwm = -300
        self.assertEqual(motor.get(C.MOVING_SPEED), 1324)
        self.assertEqual(dxl.goal_pwm, -300)
        self.assertEqual(dxl.velocity_limit, 1023)


class TestEveryProperty(unittest.TestCase):
    """Read every public property on every model, and write the value back.

    A property must either work or raise ValueError ("register not
    available on this model"); writable ones must round-trip.
    """

    NOT_WRITTEN = ("baudrate_raw",)  # would leave the motor at another rate
    # registers every family is expected to have
    CORE = ("motor_id", "baudrate", "torque_enabled", "goal_position", "present_position")

    def properties(self):
        return sorted(n for n in dir(Dynamixel)
                      if not n.startswith("_") and isinstance(getattr(Dynamixel, n), property))

    def motor_for(self, model):
        base = dynamixel.table.find_family(model)[0]
        p1 = any(base is t for t in dynamixel.table.PROTOCOL_1_TABLES)
        motor = FakeMotor(model, protocol=1 if p1 else 2, torque_locks_eeprom=not p1)
        # non-zero limits so the _rel properties have a range to scale over
        for item, value in ((C.MAX_POSITION_LIMIT, 1000), (C.VELOCITY_LIMIT, 200),
                            (C.ACCELERATION_LIMIT, 50), (C.PWM_LIMIT, 800)):
            if item in motor.table:
                motor.set(item, value)
        return motor, 1 if p1 else 2

    def test_all_models(self):
        models = sorted(v for k, v in M.__dict__.items()
                        if isinstance(v, int) and not k.startswith("_") and k != "UNKNOWN")
        for model in models:
            motor, protocol = self.motor_for(model)
            bus = FakeBus(motor)
            dxl = Dynamixel(bus, protocol_version=protocol)
            self.assertTrue(dxl.ping(57600, 1), M.get_name(model))
            for name in self.properties():
                with self.subTest(model=M.get_name(model), prop=name):
                    try:
                        value = getattr(dxl, name)
                    except ValueError:
                        self.assertNotIn(name, self.CORE)
                        continue
                    if name in self.NOT_WRITTEN:
                        continue
                    try:
                        setattr(dxl, name, value)
                    except AttributeError:
                        continue  # read-only
                    again = getattr(dxl, name)
                    if isinstance(value, float):
                        self.assertAlmostEqual(again, value, places=2)
                    else:
                        self.assertEqual(again, value)


if __name__ == "__main__":
    unittest.main()
