"""Dynamixel Protocol 1.0 / 2.0 packet I/O over a UART.

``PacketIO`` frames instruction packets, sends them, and parses the status
packets that come back.  It works in raw register *addresses*; the
``Dynamixel`` driver (dynamixel.py) maps named control-table items onto it.

Packet layouts::

    TX  v2: [FF FF FD 00][ID][LEN_L LEN_H][INST][PARAM @8 ...][CRC_L CRC_H]
        v1: [FF FF][ID][LEN][INST][PARAM @5 ...][CHECKSUM]
    RX header  v2: [FF FF FD 00][ID][LEN_L LEN_H]   (7 bytes, _rx_hdr)
               v1: [FF FF][ID][LEN]                 (4 bytes, _rx_hdr)
    RX body    v2: [INST][ERR][PARAM @2 ...][CRC_L CRC_H]   (_rx_body)
               v1: [ERR][PARAM @1 ...][CHECKSUM]

TX packets are built in place in cached, exact-size bytearrays (one per
packet size) and status packets are read with ``readinto()`` into two fixed
buffers, so steady-state reads and writes allocate (almost) nothing.
"""

import time
from struct import pack_into, unpack_from

from .crc import crc16, sum8

try:
    from micropython import const
except ImportError:  # CPython (tests)
    const = lambda x: x  # noqa: E731

INS_PING = const(0x01)
INS_READ = const(0x02)
INS_WRITE = const(0x03)
INS_FACTORY_RESET = const(0x06)
INS_STATUS = const(0x55)  # instruction byte of a Protocol 2.0 status packet

BROADCAST_ID = const(254)

_TIMEOUT_US = const(5000)  # max wait for each part of a status packet
_PING_WAIT_S = 0.1         # time given to a motor to answer a ping
_RX_BODY_MAX = const(32)   # largest status body we accept (4-byte read + overhead)

# struct formats by register length, unsigned / signed
_FMT_U = {1: "<B", 2: "<H", 4: "<I"}
_FMT_S = {1: "<b", 2: "<h", 4: "<i"}


class TimeoutError(Exception):
    """Raised when a motor does not answer a read."""


class PacketIO:
    """Packet-level access to one motor on a Dynamixel bus.

    Attributes:
        id:  ID the next packet is addressed to.
        ver: Protocol version, 1 or 2.
    """

    def __init__(self, connector, id: int = 1, protocol_version: int = 2):
        if protocol_version not in (1, 2):
            raise ValueError("protocol_version must be 1 or 2.", protocol_version)
        self._connector = connector
        self.id = id
        self.ver = protocol_version
        self._tx_cache = {}                      # packet size -> bytearray
        self._rx_hdr = bytearray(7)              # status header
        self._rx_body = bytearray(_RX_BODY_MAX)  # status body

    # ── UART ─────────────────────────────────────────────────────────

    def _init_uart(self, baudrate: int):
        """(Re)initialise the UART at *baudrate*, 8N1."""
        self._connector.init(baudrate=baudrate, bits=8, parity=None, stop=1)

    def _clear_buffer(self):
        """Drop any stale bytes waiting in the UART receive buffer."""
        conn = self._connector
        while conn.any():
            conn.read()

    # ── Sending ──────────────────────────────────────────────────────

    def _tx_buffer(self, n_param: int) -> bytearray:
        """Return a reusable TX buffer with room for *n_param* parameter bytes."""
        size = n_param + (10 if self.ver == 2 else 6)
        buf = self._tx_cache.get(size)
        if buf is None:
            buf = self._tx_cache[size] = bytearray(size)
        return buf

    def _frame(self, buf: bytearray, instruction: int):
        """Fill in the header, ID, length, instruction and checksum of *buf*.

        The parameters must already be in place.
        """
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

    def _send(self, buf: bytearray):
        conn = self._connector
        conn.write(buf)
        conn.flush()

    def _send_packet(self, instruction: int, param=b""):
        """Frame and send *instruction* with arbitrary *param* bytes."""
        n = len(param)
        buf = self._tx_buffer(n)
        ofs = 8 if self.ver == 2 else 5
        for i in range(n):
            buf[ofs + i] = param[i]
        self._frame(buf, instruction)
        self._send(buf)

    def _build_read(self, address: int, length: int) -> bytearray:
        """Return a framed READ packet for *length* bytes at *address*.

        Protocol 2.0 encodes address and length as uint16, 1.0 as one byte each.
        """
        if self.ver == 2:
            buf = self._tx_buffer(4)
            pack_into("<HH", buf, 8, address, length)
        else:
            buf = self._tx_buffer(2)
            buf[5] = address
            buf[6] = length
        self._frame(buf, INS_READ)
        return buf

    # ── Receiving ────────────────────────────────────────────────────

    def _receive(self) -> int:
        """Read one status packet into ``_rx_hdr`` / ``_rx_body``.

        Returns:
            The body length (bytes after the length field, incl. checksum).

        Raises:
            TimeoutError: no (complete) packet within the timeout.
            ValueError: malformed packet or bad checksum.
        """
        conn = self._connector
        hdr = self._rx_hdr
        body = self._rx_body
        v2 = self.ver == 2
        hlen = 7 if v2 else 4
        ticks_us = time.ticks_us
        ticks_diff = time.ticks_diff

        # 1. fixed-length header
        t0 = ticks_us()
        while conn.any() < hlen:
            if ticks_diff(ticks_us(), t0) > _TIMEOUT_US:
                raise TimeoutError("No response from the Dynamixel motor.")
        conn.readinto(hdr, hlen)
        if hdr[0] != 0xFF or hdr[1] != 0xFF:
            raise ValueError("Bad header in response packet.")

        n = (hdr[5] | (hdr[6] << 8)) if v2 else hdr[3]
        if n > _RX_BODY_MAX or n < (4 if v2 else 2):
            raise ValueError("Bad length in response packet.", n)

        # 2. instruction/error, parameters and checksum
        t0 = ticks_us()
        while conn.any() < n:
            if ticks_diff(ticks_us(), t0) > _TIMEOUT_US:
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

    def _try_receive(self) -> int:
        """Like :meth:`_receive`, but return 0 instead of raising."""
        try:
            return self._receive()
        except Exception:
            return 0

    def _rx_id(self) -> int:
        """ID field of the last status packet."""
        return self._rx_hdr[4 if self.ver == 2 else 2]

    # ── Register access by address ───────────────────────────────────

    def _read_address(self, address: int, length: int, signed: bool = False, retries: int = 3) -> int:
        """Read a *length*-byte register at *address*, retrying on failure.

        The request is framed once and re-sent on each retry.  Failed
        attempts are not printed (printing over USB is slow and would delay
        the retry); only the last error is reported.

        Raises:
            TimeoutError: all attempts failed.
        """
        fmt = (_FMT_S if signed else _FMT_U)[length]
        v2 = self.ver == 2
        ofs = 2 if v2 else 1                    # first parameter byte in the body
        need = ofs + length + (2 if v2 else 1)  # expected body length
        id_pos = 4 if v2 else 2
        my_id = self.id
        buf = self._build_read(address, length)
        err = None
        for _ in range(retries):
            self._clear_buffer()
            self._send(buf)
            try:
                if self._receive() >= need and self._rx_hdr[id_pos] == my_id:
                    return unpack_from(fmt, self._rx_body, ofs)[0]
                err = "short or foreign response"
            except Exception as e:
                err = e
        raise TimeoutError("Failed to read register after retries:", err)

    def _write_address(self, address: int, length: int, value: int):
        """Write *value* to the *length*-byte register at *address*.

        Waits for the status packet so the bus is free for the next command.

        Raises:
            TimeoutError: no status packet.
            ValueError: bad status packet, or the motor reported an error.
        """
        fmt = (_FMT_S if value < 0 else _FMT_U)[length]
        if self.ver == 2:
            buf = self._tx_buffer(length + 2)
            pack_into("<H", buf, 8, address)
            pack_into(fmt, buf, 10, value)
        else:
            buf = self._tx_buffer(length + 1)
            buf[5] = address
            pack_into(fmt, buf, 6, value)
        self._frame(buf, INS_WRITE)

        self._clear_buffer()
        self._send(buf)
        self._receive()
        body = self._rx_body
        if self.ver == 2:
            if body[0] != INS_STATUS:
                raise ValueError("Unexpected instruction in status packet.", body[0])
            err = body[1] & 0x7F  # bit 7 = hardware alert, not a write error
        else:
            err = body[0]
        if err:
            raise ValueError("Motor rejected write, error code:", err)

    # ── Instructions ─────────────────────────────────────────────────

    def _ping(self, baudrate: int, id: int):
        """Ping *id* at *baudrate*.

        Returns the model number of the motor that answered (and sets
        ``self.id`` to its ID), or ``None`` if nothing answered.
        """
        self._init_uart(baudrate)
        self._clear_buffer()
        self.id = id
        v2 = self.ver == 2
        self._send_packet(INS_PING)
        time.sleep(_PING_WAIT_S)

        n = self._try_receive()
        if not n:
            return None
        self.id = self._rx_id()

        if v2:
            # body: [INST][ERR][MODEL_L][MODEL_H][FW][CRC_L][CRC_H]
            return unpack_from("<H", self._rx_body, 2)[0] if n >= 7 else None

        # Protocol 1.0 ping replies carry no data: read the model number
        # register (address 0, 2 bytes) instead.
        self._clear_buffer()
        self._send(self._build_read(0, 2))
        if self._try_receive() < 4:
            return None
        return unpack_from("<H", self._rx_body, 1)[0]

    def _factory_reset(self):
        """Send FACTORY_RESET (reset everything) and wait for the reboot."""
        self._send_packet(INS_FACTORY_RESET, b"\xff" if self.ver == 2 else b"")
        time.sleep(0.1)
        self._clear_buffer()
