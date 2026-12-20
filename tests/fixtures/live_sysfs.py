"""Fixtures captured from the live system's /sys/bus/usb/devices/."""

# Directory listing of /sys/bus/usb/devices/ at capture time
# (37 entries: 16 devices, 21 interfaces)
DEVICE_LISTING = """\
1-0:1.0
1-3
1-3:1.0
1-3:1.1
1-6
1-6:1.0
1-6:1.2
1-7
1-7:1.0
1-9
1-9.1
1-9.1:1.0
1-9.1:1.1
1-9.1:1.2
1-9.4
1-9.4:1.0
1-9.4:1.1
1-9.4:1.2
1-9.9
1-9.9:1.0
2-0:1.0
3-0:1.0
3-3
3-3.1
3-3.1:1.0
3-3.5
3-3.5:1.0
3-3:1.0
4-0:1.0
4-3
4-3.1
4-3.1:1.0
4-3.2
4-3.2:1.0
4-3:1.0
usb1
usb2
usb3
usb4
""".split()

# Parent derivation cases verified against the live system.
PARENT_CASES = [
    # (name, busnum, expected_parent)
    ("usb1", 1, None),          # root hub
    ("1-3", 1, "usb1"),         # top-level device on bus 1
    ("1-9", 1, "usb1"),         # top-level hub on bus 1
    ("1-9.1", None, "1-9"),     # child of hub 1-9
    ("1-9.4", None, "1-9"),     # child of hub 1-9
    ("3-3.1", None, "3-3"),     # child of hub 3-3
    ("3-3.5", None, "3-3"),     # child of hub 3-3
    ("4-3.1", None, "4-3"),     # child of hub 4-3
    ("4-3.2", None, "4-3"),     # child of hub 4-3
]

# Interface entries that must be filtered out (contain a colon).
INTERFACE_ENTRIES = [
    "1-0:1.0", "1-3:1.0", "1-3:1.1", "1-6:1.0", "1-6:1.2",
    "1-7:1.0", "1-9.1:1.0", "1-9.1:1.1", "1-9.1:1.2",
    "1-9.4:1.0", "1-9.4:1.1", "1-9.4:1.2", "1-9.9:1.0",
    "2-0:1.0", "3-0:1.0", "3-3.1:1.0", "3-3.5:1.0", "3-3:1.0",
    "4-0:1.0", "4-3.1:1.0", "4-3.2:1.0", "4-3:1.0",
]

# Device entries (no colon) that must be kept.
DEVICE_ENTRIES = [
    "1-3", "1-6", "1-7", "1-9", "1-9.1", "1-9.4", "1-9.9",
    "3-3", "3-3.1", "3-3.5", "4-3", "4-3.1", "4-3.2",
    "usb1", "usb2", "usb3", "usb4",
]