# Example: drive one motor in position, velocity and PWM mode.
#
#   mpremote run example/motor_control.py
#
# Written for X-series / MX(2.0) servos (Protocol 2.0).  The motor WILL move:
# make sure it can rotate freely before running this.  Torque is switched off
# at the end, or when you press Ctrl-C.
#
# Don't know the ID or baud rate?  Run example/scan_and_set_id.py first.

from machine import UART
from dynamixel import Dynamixel, DynamixelModel
import time

# ---------------------------------------------------------------------------
# Configuration: adjust these to match your wiring and servo setup
# ---------------------------------------------------------------------------
UART_ID = 0             # UART peripheral index (0 or 1 on RP2040 / RP2350)
TX_PIN = 0              # GPIO pin wired to the half-duplex data line (TX)
RX_PIN = 1              # GPIO pin wired to the half-duplex data line (RX)
BAUDRATE = 57600        # motor baud rate (X-series factory default: 57600)
MOTOR_ID = 1            # motor ID (factory default: 1)

PROFILE_VELOCITY = 100  # position-mode speed limit (raw units, 0 = maximum)
VELOCITY = 100          # velocity-mode speed (raw units; 0.229 rpm each on X series)
PWM_RATIO = 0.3         # PWM-mode output as a fraction of pwm_limit
# ---------------------------------------------------------------------------

# Operating modes (X series / MX 2.0).
CURRENT_MODE = 0
VELOCITY_MODE = 1
POSITION_MODE = 3
EXTENDED_POSITION_MODE = 4
CURRENT_BASED_POSITION_MODE = 5
PWM_MODE = 16

uart = UART(UART_ID, baudrate=BAUDRATE, tx=TX_PIN, rx=RX_PIN)
dxl = Dynamixel(uart, protocol_version=2)

# Ping the known ID: this checks the connection and loads the control table
# for whatever model answers.  (If you know the model you can instead pass
# model=DynamixelModel.XL330_M288 etc. to the constructor and skip the ping.)
if not dxl.ping(baudrate=BAUDRATE, id=MOTOR_ID):
    raise SystemExit("No motor with ID %d at %d bps." % (MOTOR_ID, BAUDRATE))
print("Connected:", DynamixelModel.get_name(dxl.model), "ID", dxl.id)


def set_mode(mode):
    """Switch operating mode and energise the motor.

    Operating mode is an EEPROM register: the driver turns torque off for
    the write and restores its previous state, so we switch it on after.
    """
    dxl.operating_mode = mode
    dxl.torque_enabled = True


def move_to(target, tolerance=20, timeout_ms=5000):
    """Command a goal position and wait until the motor gets there."""
    dxl.goal_position = target
    t0 = time.ticks_ms()
    while True:
        pos = dxl.present_position
        if abs(pos - target) <= tolerance:
            break
        if time.ticks_diff(time.ticks_ms(), t0) > timeout_ms:
            print("  timed out")
            break
        time.sleep_ms(20)
    print("  goal %5d  ->  present %5d" % (target, pos))


def run_for(seconds, label):
    """Print present velocity and PWM a few times while the motor runs."""
    for _ in range(int(seconds / 0.25)):
        print("  %-8s velocity %5d  pwm %5d" % (label, dxl.present_velocity, dxl.present_pwm))
        time.sleep(0.25)


try:
    # ── 1. Position mode ─────────────────────────────────────────────
    # Goal positions are encoder ticks within the position limits
    # (0-4095 = one turn by default on X series).
    print("Position mode")
    set_mode(POSITION_MODE)
    dxl.profile_velocity = PROFILE_VELOCITY
    lo, hi = dxl.position_limit_low, dxl.position_limit_high
    for fraction in (0.5, 0.25, 0.75, 0.5):
        move_to(int(lo + (hi - lo) * fraction))

    # goal_position_rel does the same scaling for you (0.0 = low limit,
    # 1.0 = high limit):
    #     dxl.goal_position_rel = 0.5

    # ── 2. Velocity mode ─────────────────────────────────────────────
    # The motor turns continuously; the sign gives the direction.
    print("Velocity mode")
    set_mode(VELOCITY_MODE)
    speed = min(VELOCITY, dxl.velocity_limit)
    dxl.goal_velocity = speed
    run_for(2, "forward")
    dxl.goal_velocity = -speed
    run_for(2, "reverse")
    dxl.goal_velocity = 0

    # ── 3. PWM mode ──────────────────────────────────────────────────
    # Raw motor output without a control loop, limited by pwm_limit.
    print("PWM mode")
    set_mode(PWM_MODE)
    pwm = int(dxl.pwm_limit * PWM_RATIO)
    dxl.goal_pwm = pwm
    run_for(2, "forward")
    dxl.goal_pwm = -pwm
    run_for(2, "reverse")
    dxl.goal_pwm = 0

finally:
    # Always leave the motor de-energised and back in position mode.
    dxl.torque_enabled = False
    dxl.operating_mode = POSITION_MODE
    print("Torque off. Done.")
