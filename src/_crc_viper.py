"""Viper (native machine code) versions of the checksum helpers.

Imported by ``crc.py`` inside a try/except: on ports without the viper
emitter this module fails to compile and the pure-Python versions are used.
``TABLE`` is set by ``crc.py`` to the CRC-16 lookup table after import.
"""

import micropython

TABLE = None  # assigned by crc.py: array("H") of 256 entries


@micropython.viper
def crc16(buf: ptr8, n: int, crc: int) -> int:
    """CRC-16 of ``buf[0:n]``, continuing from *crc* (pass 0 to start)."""
    table = ptr16(TABLE)
    i = 0
    while i < n:
        crc = table[((crc >> 8) ^ buf[i]) & 0xFF] ^ ((crc << 8) & 0xFFFF)
        i += 1
    return crc


@micropython.viper
def sum8(buf: ptr8, start: int, end: int) -> int:
    """Sum of ``buf[start:end]`` (Protocol 1.0 checksum helper)."""
    total = 0
    i = start
    while i < end:
        total += buf[i]
        i += 1
    return total
