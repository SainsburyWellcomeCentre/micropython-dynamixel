"""Baud-rate register encodings.

Most families store an index into a fixed list of rates.  Protocol 1.0
motors (AX / RX / EX / DX / MX 1.0) store ``raw`` with
``bps = 2 000 000 / (raw + 1)`` instead; for those the table is ``None``.
"""

from .model import DynamixelModel

XL320 = (9600, 57600, 115200, 1_000_000)
X_SERIES = (9600, 57600, 115200, 1_000_000, 2_000_000, 3_000_000, 4_000_000, 4_500_000)
PRO = X_SERIES + (10_500_000,)
PRO_PLUS_Y = X_SERIES + (6_000_000, 10_500_000)

# Protocol 1.0: nominal rates of the documented raw values (+ MX high-speed codes)
P1_RAW = {
    1: 1_000_000, 3: 500_000, 4: 400_000, 7: 250_000, 9: 200_000,
    16: 115200, 34: 57600, 103: 19200, 207: 9600,
    250: 2_250_000, 251: 2_500_000, 252: 3_000_000,
}

# Rates tried by Dynamixel.scan(): the X-series rates with the X-series
# (57600) and AX / MX (1 Mbps) factory defaults first.
_FACTORY = (57600, 1_000_000)
SCAN_BAUDRATES = _FACTORY + tuple(b for b in X_SERIES if b not in _FACTORY)


def table_for(model: int, protocol_1_layout: bool):
    """Return the index -> bps table for *model*, or ``None`` for the
    Protocol 1.0 formula encoding."""
    if model == DynamixelModel.XL320:
        return XL320
    if protocol_1_layout:
        return None
    if 2000 <= model < 2200 or 4000 <= model < 5000:
        return PRO_PLUS_Y
    if model >= 40000:
        return PRO
    return X_SERIES


def decode(table, raw: int) -> int:
    """Register value -> bps."""
    if table is None:
        return P1_RAW.get(raw) or 2_000_000 // (raw + 1)
    if raw >= len(table):
        raise ValueError("Unknown baud-rate register value.", raw)
    return table[raw]


def encode(table, bps: int) -> int:
    """bps -> register value.

    Raises:
        ValueError: the rate is not supported by this encoding.
    """
    if table is not None:
        if bps not in table:
            raise ValueError("Baud rate not supported by this model.", bps, table)
        return table.index(bps)
    for raw, rate in P1_RAW.items():
        if rate == bps:
            return raw
    raw = round(2_000_000 / bps) - 1
    if raw < 0 or raw > 249 or abs(2_000_000 / (raw + 1) - bps) > bps * 0.03:
        raise ValueError("Baud rate not supported by this model.", bps)
    return raw
