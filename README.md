# micropython-dynamixel

[![GitHub release](https://img.shields.io/github/v/release/SainsburyWellcomeCentre/micropython-dynamixel?style=flat-square&cacheSeconds=3600)](https://github.com/SainsburyWellcomeCentre/micropython-dynamixel/releases)
[![GitHub issues](https://img.shields.io/github/issues/SainsburyWellcomeCentre/micropython-dynamixel?style=flat-square)](https://github.com/SainsburyWellcomeCentre/micropython-dynamixel/issues)

MicroPython driver for [Dynamixel](https://www.robotis.com/en/dynamixel.php) servo motors over UART.

- **Protocol 1.0 and 2.0**, with the control table picked automatically from the model number
- **Property-based API**: `dxl.goal_position = 2048`, `print(dxl.present_velocity)`
- **Bus setup helpers**: scan for a motor, then change its ID and baud rate
- **Fast and light**: native-code (viper) checksums and reusable packet buffers, so writes don't allocate on the heap

## Contents

- [Supported models](#supported-models)
- [Hardware](#hardware)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Examples](#examples)
- [API reference](#api-reference)
- [Performance](#performance)
- [Troubleshooting](#troubleshooting)

## Supported models

AX-12A · AX-12W · AX-18A · DX-113 · DX-116 · DX-117 · RX-10 · RX-24F ·
RX-28 · RX-64 · EX-106 · MX-12W · MX-28 · MX-64 · MX-106 · MX-28(2.0) ·
MX-64(2.0) · MX-106(2.0) · XL-320 · XL-330 · XC-330 · XC-430 · XL-430 ·
XM-430 · XH-430 · XD-430 · XM-540 · XH-540 · XD-540 · XW-430 · XW-540 ·
PRO series · PRO+ series · Y series

Model numbers and names are in [`src/model.py`](src/model.py) (`DynamixelModel`).

## Hardware

Dynamixel motors talk over a single **half-duplex** data line: TTL for the XL / XC / AX series, RS-485 for most others. To connect it to a microcontroller UART you need:

- **A half-duplex interface** between the board's TX/RX pins and the motor's data line: a tri-state buffer circuit for TTL, or an RS-485 transceiver. The driver has no direction-control pin, so the interface must switch direction by itself.
- **A separate motor supply** at the motor's rated voltage (e.g. 5 V for XL-330, 12 V for most XM-430). Don't power motors from the board's 3.3 V / 5 V pins. Connect the motor ground to the board's ground.

The driver has been tested on the Raspberry Pi Pico (RP2040) and Seeed XIAO RP2350, and should work on any MicroPython port with `machine.UART`.

## Installation

### Via `mip` (network-capable boards)

```python
import mip
mip.install("github:SainsburyWellcomeCentre/micropython-dynamixel")
```

### Via `mpremote` (from your PC)

```bash
mpremote mip install github:SainsburyWellcomeCentre/micropython-dynamixel
```

### Manual

Copy the files in `src/` to `/lib/dynamixel/` on the board.

## Quick start

**1. Find your motor.** Edit `UART_ID`, `TX_PIN` and `RX_PIN` in [`example/scan_and_set_id.py`](example/scan_and_set_id.py) to match your wiring, then run it:

```bash
mpremote run example/scan_and_set_id.py
```

```bash
Scanning 8 baud rates...
Found motor
  model     : XL330_M288 (1200)
  ID        : 1
  baud rate : 1000000 bps
```

**2. Drive it.** With the ID and baud rate known:

```python
from machine import UART
from dynamixel import Dynamixel
import time

uart = UART(0, baudrate=57600, tx=0, rx=1)
dxl = Dynamixel(uart, protocol_version=2)

# Ping the motor's ID: checks the connection and loads its control table.
if not dxl.ping(baudrate=57600, id=1):
    raise SystemExit("No motor found")

dxl.torque_enabled = False   # operating mode can only change with torque off
dxl.operating_mode = 3       # 3 = position control (X series)
dxl.torque_enabled = True

dxl.goal_position = 1024     # encoder ticks, 0-4095 = one turn
time.sleep(1)
print("Position:", dxl.present_position)

dxl.torque_enabled = False
```

If you already know the model you can skip the ping and pass it to the constructor instead:

```python
from dynamixel import Dynamixel, DynamixelModel
dxl = Dynamixel(uart, model=DynamixelModel.XM430_W350_T, id=1, protocol_version=2)
```

## Examples

| File                                                       | What it does                                                                                                                             |
| ---------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| [`example/scan_and_set_id.py`](example/scan_and_set_id.py) | Finds a motor by scanning baud rates, then optionally changes its ID and baud rate. Only scans unless you set `NEW_ID` / `NEW_BAUDRATE`. |
| [`example/motor_control.py`](example/motor_control.py)     | Drives a motor in position, velocity and PWM mode, printing feedback. **The motor moves.**                                               |
| [`tools/benchmark.py`](tools/benchmark.py)                 | Measures checksum speed, and per-command latency and heap use if a motor is connected. Only toggles the LED.                             |

Run any of them with `mpremote run <file>` after setting the configuration block at the top.

### Changing the ID and baud rate

Both live in the motor's EEPROM, which is write-protected while torque is on:

```python
dxl.torque_enabled = False
dxl.motor_id = 2            # the driver now addresses ID 2
dxl.baudrate = 1_000_000    # the driver re-initialises the UART at 1 Mbps
```

Connect one motor at a time while doing this, so two motors never share an ID.

## API reference

### Constructor

```python
Dynamixel(connector, model=DynamixelModel.UNKNOWN, id=1, protocol_version=2)
```

| Argument           | Description                                                                                           |
| ------------------ | ----------------------------------------------------------------------------------------------------- |
| `connector`        | A `machine.UART` wired to the bus                                                                     |
| `model`            | Model number; loads its control table immediately. Leave as `UNKNOWN` and call `ping()` to detect it. |
| `id`               | Motor ID to address (1–252, 254 = broadcast)                                                          |
| `protocol_version` | `1` or `2`                                                                                            |

### Methods

| Method                   | Description                                                                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `ping(baudrate, id=254)` | Sets the UART to `baudrate`, pings `id` (broadcast by default) and, on a reply, loads the control table and stores the motor's ID. Returns `True` / `False`. |
| `reset()`                | Factory-reset the motor. ID and baud rate go back to defaults.                                                                                               |

### Properties

Values are raw register units unless noted; see the motor's e-Manual for scaling. `_rel` variants map a value to 0.0–1.0 within its limits.

**Setup** (EEPROM: torque must be off to write)

| Property                                    | Access       | Description                                            |
| ------------------------------------------- | ------------ | ------------------------------------------------------ |
| `motor_id`                                  | read / write | Motor ID (0–252)                                       |
| `baudrate`                                  | read / write | Baud rate in bps; writing also re-initialises the UART |
| `baudrate_raw`                              | read / write | Raw baud-rate register value                           |
| `operating_mode`                            | read / write | Control mode (see below)                               |
| `position_limit_low`, `position_limit_high` | read / write | Position limits                                        |
| `velocity_limit`                            | read / write | Velocity limit                                         |
| `acceleration_limit`                        | read / write | Acceleration limit                                     |
| `pwm_limit`                                 | read / write | PWM limit                                              |
| `current_limit`                             | read / write | Current limit                                          |
| `min_voltage_limit`, `max_voltage_limit`    | read / write | Input voltage limits                                   |

**Control**

| Property                                           | Access       | Description                                   |
| -------------------------------------------------- | ------------ | --------------------------------------------- |
| `torque_enabled`                                   | read / write | Energise / release the motor                  |
| `led`                                              | read / write | LED on / off                                  |
| `goal_position`, `goal_position_rel`               | read / write | Target position                               |
| `goal_extend_position`, `goal_extend_position_rel` | read / write | Target position in extended (multi-turn) mode |
| `goal_velocity`, `goal_velocity_rel`               | read / write | Target velocity (signed)                      |
| `goal_acceleration`, `goal_acceleration_rel`       | read / write | Target acceleration                           |
| `goal_pwm`, `goal_pwm_rel`                         | read / write | Target PWM (signed)                           |
| `profile_velocity`                                 | read / write | Speed limit for position moves                |

**Feedback** (read-only)

| Property                                   | Description                                                               |
| ------------------------------------------ | ------------------------------------------------------------------------- |
| `present_position`, `present_position_rel` | Current position (signed)                                                 |
| `present_velocity`, `present_velocity_rel` | Current velocity (signed)                                                 |
| `present_pwm`                              | Current PWM output (signed)                                               |
| `present_current`                          | Current draw (signed)                                                     |
| `model`, `id`                              | Model number and ID the driver is using (plain attributes, no bus access) |

### Operating modes (X series / MX 2.0)

| Value | Mode                                    |
| ----- | --------------------------------------- |
| `0`   | Current control                         |
| `1`   | Velocity control                        |
| `3`   | Position control (single turn, default) |
| `4`   | Extended position control (multi-turn)  |
| `5`   | Current-based position control          |
| `16`  | PWM control                             |

Other families use different values (XL-320: `1` wheel, `2` joint); check the motor's e-Manual.

### Errors

- Reads raise `dynamixel.dynamixel.TimeoutError` after 3 failed attempts.
- Writes wait for the motor's acknowledgement and print an error if it is missing or reports a problem.

## Performance

- The Protocol 2.0 CRC-16 and Protocol 1.0 checksum run as [viper](https://docs.micropython.org/en/latest/reference/speed_python.html#the-viper-code-emitter) native code when the port supports it (`dynamixel.crc.HAVE_VIPER`), and fall back to pure Python otherwise.
- Packets are built and received in reusable buffers, so register writes don't allocate on the heap and reads allocate very little. That means fewer GC pauses in control loops.

Measured with `tools/benchmark.py` on a Seeed XIAO RP2350 (MicroPython 1.29) and an XL330-M288 at 1 Mbps:

| Test                           | Result                                     |
| ------------------------------ | ------------------------------------------ |
| CRC-16, viper (16-byte packet) | 15.8 µs (pure Python: 133 µs, 8.4× slower) |
| Read `present_position`        | 1.29 ms per call, 48 bytes allocated       |
| Write `led`                    | 1.22 ms per call, 0 bytes allocated        |

Most of a transaction is time on the wire and the motor's own reply delay (the _Return Delay Time_ register). Lowering that register, e.g. with DYNAMIXEL Wizard, shortens every command.

## Troubleshooting

- **No motor found**: check that the motor has its own power, the grounds are connected and `PROTOCOL_VERSION` matches the motor. X-series motors ship at 57600 bps and ID 1.
- **Found at scan but not afterwards**: another motor may share the same ID. Connect one at a time and give each a unique ID.
- **Writes to ID, baud rate, mode or limits are ignored**: these are EEPROM registers; set `torque_enabled = False` first.
- **`Dynamixel read error` / `TimeoutError`**: check the half-duplex interface and baud rate; long cables may need a lower rate.

## License

**Sainsbury Wellcome Centre code, firmware, and software is released under the [BSD 3-Clause License](https://opensource.org/license/bsd-3-clause).**

## 📚 Credits

This library references the following resources:

- [Dynamixel2Arduino](https://github.com/ROBOTIS-GIT/dynamixel2arduino)
- [DynamixelSDK](https://github.com/ROBOTIS-GIT/DynamixelSDK/tree/main)

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## ❤ Contributors

 <a href = "https://github.com/SainsburyWellcomeCentre/micropython-dynamixel/graphs/contributors">
   <img src = "https://contrib.rocks/image?repo=SainsburyWellcomeCentre/micropython-dynamixel" alt="Contributors"/>
 </a>

## 📧 Contact

- **Author**: [Sainsbury Wellcome Centre FabLabs](https://www.sainsburywellcome.org/content/fablab)
- **Email**: [swc.fablabs@ucl.ac.uk](mailto:swc.fablabs@ucl.ac.uk)
- **Website**: [FabLabs](https://sainsburywellcomecentre.github.io/fablabs-documentation/#micropython-dynamixel)
