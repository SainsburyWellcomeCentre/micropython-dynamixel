# Benchmark: checksum speed and per-command latency / heap allocation.
#
#   mpremote run example/benchmark.py
#
# Part 1 needs no motor.  Part 2 runs if a motor answers at BAUDRATE; it
# only toggles the LED (safe — the motor will not move).

from machine import UART
from dynamixel import Dynamixel, DynamixelModel
from dynamixel import crc
import time
import gc

# ---------------------------------------------------------------------------
TX_PIN = 0
RX_PIN = 1
UART_ID = 0
PROTOCOL_VERSION = 2
BAUDRATE = 1_000_000
N = 500  # iterations per measurement
# ---------------------------------------------------------------------------

ticks_us = time.ticks_us
ticks_diff = time.ticks_diff


def per_call_us(fn, *args):
    t = ticks_us()
    for _ in range(N):
        fn(*args)
    return ticks_diff(ticks_us(), t) / N


def alloc_per_call(fn, *args):
    gc.collect()
    gc.disable()
    before = gc.mem_alloc()
    for _ in range(N):
        fn(*args)
    used = gc.mem_alloc() - before
    gc.enable()
    return used / N


# ── Part 1: checksum ─────────────────────────────────────────────────
buf = bytearray(range(16))  # typical status packet size
n = len(buf) - 2

print("viper CRC active:", crc.HAVE_VIPER)
t_py = per_call_us(crc.crc16_py, buf, n, 0)
t_fast = per_call_us(crc.crc16, buf, n, 0)
print("CRC-16 python : %7.1f us/packet  (%5.2f us/byte)" % (t_py, t_py / n))
print("CRC-16 active : %7.1f us/packet  (%5.2f us/byte)  x%.1f" % (t_fast, t_fast / n, t_py / t_fast))

# ── Part 2: real bus transactions ────────────────────────────────────
uart = UART(UART_ID, baudrate=BAUDRATE, tx=TX_PIN, rx=RX_PIN)
dxl = Dynamixel(uart, protocol_version=PROTOCOL_VERSION)

if not dxl.ping(baudrate=BAUDRATE):
    print("No motor at", BAUDRATE, "bps — skipping bus benchmark.")
else:
    print("Motor:", DynamixelModel.get_name(dxl.model), "ID", dxl.id)

    def read_pos():
        return dxl.present_position

    def write_led(v):
        dxl.led = v

    read_pos()  # warm up caches (register lookup, TX buffer)
    write_led(0)

    print("read  present_position: %7.1f us  %6.1f bytes alloc/call"
          % (per_call_us(read_pos), alloc_per_call(read_pos)))
    print("write led             : %7.1f us  %6.1f bytes alloc/call"
          % (per_call_us(write_led, 0), alloc_per_call(write_led, 0)))
