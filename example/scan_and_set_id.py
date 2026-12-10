# Example: find a Dynamixel motor, then (optionally) change its ID and baud rate.
#
#   mpremote run example/scan_and_set_id.py
#
# With NEW_ID and NEW_BAUDRATE left at None the script only scans and reports
# what it found, so it is safe to run on any motor.  Set either value to
# write it to the motor's EEPROM.
#
# Connect ONE motor at a time: the scan uses a broadcast ping, and two motors
# answering at once (or sharing an ID) will collide on the bus.

from machine import UART
from dynamixel import Dynamixel, DynamixelModel

# ---------------------------------------------------------------------------
# Configuration: adjust these to match your wiring and servo setup
# ---------------------------------------------------------------------------
UART_ID = 0             # UART peripheral index (0 or 1 on RP2040 / RP2350)
TX_PIN = 0              # GPIO pin wired to the half-duplex data line (TX)
RX_PIN = 1              # GPIO pin wired to the half-duplex data line (RX)
PROTOCOL_VERSION = 2    # 1 for AX / RX / EX / MX(1.0), 2 for X / MX(2.0) / XL-320 / PRO

# Baud rates to try, in order.  57600 (X series) and 1 Mbps (AX / MX) are the
# usual factory defaults, so they go first.
SCAN_BAUDRATES = (57600, 1_000_000, 115200, 9600, 2_000_000, 3_000_000, 4_000_000, 4_500_000)

NEW_ID = None           # e.g. 2 to change the ID (0-252), None to keep it
NEW_BAUDRATE = None     # e.g. 1_000_000 to change the baud rate, None to keep it
#   X / MX(2.0) series: 9600, 57600, 115200, 1M, 2M, 3M, 4M, 4.5M
#   XL-320:             9600, 57600, 115200, 1M
#   AX / RX / MX(1.0):  9600, 19200, 57600, 115200, 200k, 250k, 400k, 500k, 1M
# ---------------------------------------------------------------------------

uart = UART(UART_ID, baudrate=SCAN_BAUDRATES[0], tx=TX_PIN, rx=RX_PIN)
dxl = Dynamixel(uart, protocol_version=PROTOCOL_VERSION)

# ── 1. Scan ──────────────────────────────────────────────────────────
# ping() re-initialises the UART at each rate, sends a broadcast ping and,
# on a reply, loads the motor's control table and remembers its ID.
print("Scanning", len(SCAN_BAUDRATES), "baud rates...")
found = None
for baud in SCAN_BAUDRATES:
    if dxl.ping(baudrate=baud):
        found = baud
        break

if found is None:
    raise SystemExit("No motor found. Check wiring, motor power and PROTOCOL_VERSION.")

print("Found motor")
print("  model     :", DynamixelModel.get_name(dxl.model), "(%d)" % dxl.model)
print("  ID        :", dxl.id)
print("  baud rate :", found, "bps")

# Light the LED while we work so you can see which motor answered.
dxl.led = True

# ── 2. Change ID / baud rate (optional) ──────────────────────────────
change_id = NEW_ID is not None and NEW_ID != dxl.id
change_baud = NEW_BAUDRATE is not None and NEW_BAUDRATE != found

if not (change_id or change_baud):
    dxl.led = False
    print("Nothing to change (set NEW_ID / NEW_BAUDRATE to update the motor).")
    raise SystemExit

# ID and baud rate live in the EEPROM area, which is locked while torque is on.
dxl.torque_enabled = False

if change_id:
    # The driver addresses the motor by its new ID from here on.
    dxl.motor_id = NEW_ID
    print("ID changed to", NEW_ID)

if change_baud:
    # The motor acknowledges at the old rate, then the driver re-initialises
    # the UART at the new rate.
    dxl.baudrate = NEW_BAUDRATE
    print("Baud rate changed to", NEW_BAUDRATE, "bps")

# ── 3. Verify ────────────────────────────────────────────────────────
target_id = dxl.id
target_baud = NEW_BAUDRATE if change_baud else found
if dxl.ping(baudrate=target_baud, id=target_id):
    dxl.led = False
    print("OK: motor answers as ID %d at %d bps." % (dxl.id, target_baud))
else:
    print("Motor did not answer with the new settings; run this script again to rescan.")
