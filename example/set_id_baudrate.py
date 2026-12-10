# Example: Read and change a Dynamixel motor's ID and baud rate.
# Tested on Raspberry Pi Pico with Protocol 2.0 servos (e.g. XL430-W250).
#
# Connect ONE motor at a time when changing IDs — two motors that answer to
# the same ID will collide on the bus.

from machine import UART
from dynamixel import Dynamixel, DynamixelModel

# ---------------------------------------------------------------------------
# Configuration — adjust these to match your wiring and servo setup
# ---------------------------------------------------------------------------
TX_PIN = 0              # GPIO pin connected to the half-duplex data line (TX)
RX_PIN = 1              # GPIO pin connected to the half-duplex data line (RX)
UART_ID = 0             # RP2040 UART peripheral index (0 or 1)
PROTOCOL_VERSION = 2    # 1 for legacy AX/RX servos, 2 for X/MX-series servos

CURRENT_BAUDRATE = 57600  # baud rate the motor uses now (run scan.py if unsure)
NEW_ID = 2                # 0–252
NEW_BAUDRATE = 1_000_000  # must be supported by the model (see below)
# ---------------------------------------------------------------------------

uart = UART(UART_ID, baudrate=CURRENT_BAUDRATE, tx=TX_PIN, rx=RX_PIN)
dxl = Dynamixel(uart, protocol_version=PROTOCOL_VERSION)

# Find the motor (broadcast ping) and load its control table.
if not dxl.ping(baudrate=CURRENT_BAUDRATE):
    raise SystemExit("No motor found — check wiring, power and CURRENT_BAUDRATE.")

print("Model:     ", DynamixelModel.get_name(dxl.model))
print("ID:        ", dxl.motor_id)
print("Baud rate: ", dxl.baudrate, "bps (raw register value:", dxl.baudrate_raw, ")")

# ID and baud rate live in the EEPROM area, which is locked while torque is on.
dxl.torque_enabled = False

# Change the ID.  The driver automatically addresses the motor by its new ID.
dxl.motor_id = NEW_ID
print("New ID:    ", dxl.motor_id)

# Change the baud rate.  The driver re-initialises the UART at the new rate.
#   X / MX(2.0) series: 9600, 57600, 115200, 1M, 2M, 3M, 4M, 4.5M
#   XL-320:             9600, 57600, 115200, 1M
#   AX / RX / MX(1.0):  e.g. 9600, 19200, 57600, 115200, 200k, 250k, 400k, 500k, 1M
dxl.baudrate = NEW_BAUDRATE
print("New baud:  ", dxl.baudrate, "bps")

# Verify: ping the new ID at the new baud rate.
if dxl.ping(baudrate=NEW_BAUDRATE, id=NEW_ID):
    print(f"OK — motor responds as ID {dxl.id} at {NEW_BAUDRATE} bps.")
else:
    print("Motor did not respond with the new settings.")
