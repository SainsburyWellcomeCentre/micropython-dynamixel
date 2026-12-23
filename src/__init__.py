"""MicroPython driver for Dynamixel smart servos (Protocol 1.0 & 2.0).

Eagerly imports the two most-used classes; everything else is loaded on
first access via ``__getattr__`` to save RAM on constrained boards.

Modules:
    dynamixel  Dynamixel driver: registers as properties, ping / scan
    protocol   packet framing and UART I/O (PacketIO)
    table      control tables: register addresses per model family
    model      model numbers (DynamixelModel)
    baudrate   baud-rate register encodings
    crc        checksums (viper native code when available)
"""

from .dynamixel import Dynamixel as Dynamixel
from .model import DynamixelModel as DynamixelModel

# Lazy-loaded symbols — mapped to their submodule name.
_attrs = {
    "ControlTableItem": "table",
    "get_control_table": "table",
    "CRC_TABLE_V2": "crc",
    "SCAN_BAUDRATES": "baudrate",
    "TimeoutError": "protocol",
}


def __getattr__(attr):
    """Import secondary symbols on first access to reduce startup memory."""
    if attr in _attrs:
        module_name = _attrs[attr]
        # MicroPython's __import__ takes positional arguments only:
        # (name, globals, locals, fromlist); a non-empty fromlist returns
        # the submodule itself.
        module = __import__(__name__ + "." + module_name, None, None, (attr,))
        return getattr(module, attr)
    raise AttributeError(f"module 'dynamixel' has no attribute '{attr}'")
