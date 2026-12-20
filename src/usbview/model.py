"""Pure-Python model of the USB device forest.

No Qt imports here: this module is unit-testable without a display.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class UsbDevice:
    """A single USB device or hub, as reported by sysfs."""

    name: str  # sysfs directory name, e.g. "1-9.1"
    parent: str | None  # parent device name, or None for a root hub
    busnum: int | None
    product: str | None
    manufacturer: str | None
    id_vendor: str | None
    id_product: str | None
    speed: int | None  # negotiated speed in Mbit/s
    bcd_usb: str | None
    device_class: str | None
    device_subclass: str | None
    device_protocol: str | None
    max_power: str | None
    devnum: int | None
    removable: str | None  # "fixed" | "removable" | "unknown"
    port: str | None
    driver: str | None
    authorized: str | None
    serial: str | None
    # Derived indicators (computed, not raw attributes)
    usb_type: str | None = None
    kind: str | None = None
    # Interface class triplets found for this device, for kind derivation
    interfaces: list[tuple[str, str, str]] = field(default_factory=list)


@dataclass
class Topology:
    """The full USB forest: root hubs plus every device beneath them."""

    devices: dict[str, UsbDevice] = field(default_factory=dict)
    orphans: list[str] = field(default_factory=list)

    def children_of(self, name: str) -> list[str]:
        return sorted(
            d.name for d in self.devices.values() if d.parent == name
        )

    def root_hubs(self) -> list[str]:
        return sorted(
            d.name for d in self.devices.values() if d.parent is None
        )

    def walk(self) -> list[str]:
        """Depth-first pre-order traversal from every root hub."""
        out: list[str] = []
        visited: set[str] = set()

        def visit(name: str) -> None:
            if name in visited:
                return
            visited.add(name)
            out.append(name)
            for child in self.children_of(name):
                visit(child)

        for hub in self.root_hubs():
            visit(hub)
        return out


# ---------------------------------------------------------------------------
# Derived indicators (SPEC 3.5)
# ---------------------------------------------------------------------------

_SPEED_TO_USB_TYPE = {
    1.5: "USB 1.1 (Low)",
    12: "USB 1.1 (Full)",
    480: "USB 2.0",
    5000: "USB 3.0",
    10000: "USB 3.1",
    20000: "USB 3.2",
}


def derive_usb_type(speed: int | None, bcd_usb: str | None) -> str | None:
    """USB type label from negotiated speed, or from root-hub bcdUSB."""
    if speed is not None:
        try:
            s = float(speed)
        except (TypeError, ValueError):
            return None
        for known, label in _SPEED_TO_USB_TYPE.items():
            if abs(s - known) < 0.5:
                return label
        return None
    if bcd_usb:
        # bcdUSB may be "0x0310" (hex) or "2.00"/"3.10" (dotted).
        s = bcd_usb.strip().lower()
        try:
            if s.startswith("0x"):
                v = int(s, 16)
                major, minor = v // 256, (v % 256) // 16
            else:
                major_str, _, minor_str = s.partition(".")
                major = int(major_str)
                minor = int(minor_str) if minor_str else 0
        except ValueError:
            return None
        return f"USB {major}.{minor}"
    return None


def derive_kind(triplets: list[tuple[str, str, str]]) -> str | None:
    """Device kind from interface class triplets; None when unrecognised.

    The product name is always the displayed label (FR15): this kind is a
    hint, never a replacement.
    """
    if not triplets:
        return None
    # Scan all triplets: a device is a keyboard when ANY interface is a
    # boot-protocol HID keyboard (03/01/02), even if another interface
    # only matches the generic HID rule (03/01/01).
    has_hid = False
    has_hid_generic = False
    for cls, sub, proto in triplets:
        c = cls.lower()
        if c == "09":
            return "hub"
        if c == "e0":
            return "wireless"
        if c == "0e":
            return "audio"
        if c == "08":
            return "mass storage"
        if c == "06":
            return "image"
        if c == "ff":
            return "vendor-specific"
        if c == "03":
            has_hid = True
            if sub == "01" and proto == "02":
                return "keyboard"  # boot-protocol HID keyboard
            if sub == "01":
                has_hid_generic = True
    if has_hid:
        return "HID input device"
    return None