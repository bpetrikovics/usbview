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


# Link speed -> colour, shared by the details-pane badge and the graph
# view's accent bars, so the same speed reads as the same colour in
# both places.
_SPEED_COLOURS = {
    1.5: "#9e9e9e",    # USB 1.1 Low
    12: "#4caf50",     # USB 1.1 Full
    480: "#2196f3",    # USB 2.0 High
    5000: "#ff9800",   # USB 3.0/3.1 Gen 1
    10000: "#9c27b0",  # USB 3.1 Gen 2
    20000: "#e91e63",  # USB 3.2 Gen 2x2
}
_UNKNOWN_SPEED_COLOUR = "#757575"


def speed_colour(speed: float | None) -> str:
    """Colour for a negotiated link speed, as a CSS colour string.

    Falls back to a neutral grey for a speed we have no colour for, so
    the caller always gets something renderable.
    """
    if speed is None:
        return _UNKNOWN_SPEED_COLOUR
    return _SPEED_COLOURS.get(speed, _UNKNOWN_SPEED_COLOUR)


def speed_label(speed: float | None) -> str | None:
    """Render a negotiated link speed, in Mbit/s or Gbit/s.

    Computed rather than looked up, so an off-table speed (a hub
    negotiating something unusual) still renders instead of being
    dropped. Returns None when there is no speed to render.
    """
    if speed is None:
        return None
    if speed >= 1000:
        return f"{speed / 1000:g} Gbit/s"
    return f"{speed:g} Mbit/s"


def usb_type_label(usb_type: str | None) -> str | None:
    """Shorten a derived USB type to its version for compact labels.

    "USB 2.0 High-Speed" -> "USB 2.0"; "USB 3.1" is left alone.
    """
    if not usb_type:
        return None
    # Take the first two dot-separated words: "USB", "2.0".
    words = usb_type.split()
    return " ".join(words[:2]) if len(words) >= 2 else usb_type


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
                # "3.20" is USB 3.2: only the first digit is the minor.
                minor = int(minor_str[:1]) if minor_str else 0
        except ValueError:
            return None
        return f"USB {major}.{minor}"
    return None


def derive_kind(triplets: list[tuple[str, str, str]]) -> str | None:
    """Device kind from interface class triplets; None when unrecognised.

    The product name is always the displayed label (FR15): this kind is a
    hint, never a replacement.

    Every triplet is examined and the most specific match wins, so the
    result does not depend on the order sysfs happened to report the
    interfaces in. A keyboard with a vendor-specific interface alongside
    it is a keyboard, not "vendor-specific".
    """
    if not triplets:
        return None

    kinds: set[str] = set()
    for cls, sub, proto in triplets:
        c = (cls or "").lower()
        if c == "09":
            kinds.add("hub")
        elif c == "e0":
            kinds.add("wireless")
        elif c == "0e":
            kinds.add("audio")
        elif c == "08":
            kinds.add("mass storage")
        elif c == "06":
            kinds.add("image")
        elif c == "ff":
            kinds.add("vendor-specific")
        elif c == "03":
            # Boot-interface protocol: 1 is keyboard, 2 is mouse.
            kinds.add({("01", "01"): "keyboard", ("01", "02"): "mouse"}
                      .get((sub, proto), "HID input device"))

    # Most specific first. "vendor-specific" is only a last resort: it
    # means "no recognised interface class", not a device type.
    for preferred in ("keyboard", "mouse", "hub", "wireless", "audio",
                      "mass storage", "image", "HID input device",
                      "vendor-specific"):
        if preferred in kinds:
            return preferred
    return None