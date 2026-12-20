"""Details pane for the selected device (G8, FR3, FR14).

Simple, clean layout: header, subtitle, speed badge, then a single
unified card with plain text rows. No separators, no per-row styling.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QScrollArea,
    QGridLayout,
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont

from .model import UsbDevice

# Speed → colour mapping for the badge
_SPEED_COLORS = {
    1.5: "#9e9e9e",   # USB 1.1 Low — grey
    12: "#4caf50",    # USB 1.1 Full — green
    480: "#2196f3",   # USB 2.0 — blue
    5000: "#ff9800",  # USB 3.0 — orange
    10000: "#9c27b0", # USB 3.1 — purple
    20000: "#e91e63", # USB 3.2 — pink
}


def _speed_badge_color(speed: float | None) -> str:
    """Return a colour for the speed badge."""
    if speed is None:
        return "#757575"
    return _SPEED_COLORS.get(speed, "#757575")


def _speed_label(speed: float | None) -> str:
    """Human-readable speed label."""
    if speed is None:
        return "unknown"
    if speed >= 1000:
        return f"{int(speed / 1000)} Gbit/s"
    return f"{int(speed)} Mbit/s"


def _generation_label(speed: float | None) -> str:
    """Name the USB generation for a negotiated link speed."""
    if speed is None:
        return "unknown"
    names = {
        1.5: "USB 1.1 Low-Speed",
        12: "USB 1.1 Full-Speed",
        480: "USB 2.0 High-Speed",
        5000: "USB 3.0/3.1 Gen 1 Super-Speed",
        10000: "USB 3.1 Gen 2 Super-Speed+",
        20000: "USB 3.2 Gen 2x2 Super-Speed+",
    }
    return names.get(speed, "unknown generation")


# Class/subclass/protocol triplet -> human-readable description
_CLASS_LABELS = {
    ("00", "00", "00"): "no class declared",
    ("01", "01", "01"): "audio",
    ("01", "02", "01"): "audio (control)",
    ("01", "03", "00"): "audio (MIDI)",
    ("02", "00", "00"): "communications",
    ("02", "01", "01"): "communications (Ethernet)",
    ("02", "02", "00"): "communications (AT command)",
    ("03", "00", "00"): "HID",
    ("03", "01", "01"): "HID (boot)",
    ("03", "01", "02"): "HID (keyboard)",
    ("05", "00", "00"): "physical",
    ("06", "01", "01"): "image (still capture)",
    ("06", "02", "01"): "image (scanner)",
    ("07", "01", "01"): "printer",
    ("07", "02", "01"): "printer (parallel)",
    ("08", "01", "01"): "mass storage (floppy)",
    ("08", "02", "01"): "mass storage (removable)",
    ("08", "05", "50"): "mass storage (SD reader)",
    ("08", "06", "50"): "mass storage",
    ("09", "00", "00"): "hub",
    ("09", "00", "01"): "hub (USB 2.0)",
    ("09", "00", "02"): "hub (USB 3.0)",
    ("0a", "00", "00"): "CDC data",
    ("0a", "01", "00"): "CDC data (ISDN)",
    ("0a", "02", "00"): "CDC data (HDLC)",
    ("0b", "00", "00"): "CCID (smart card)",
    ("0e", "01", "01"): "video (camera)",
    ("0e", "02", "01"): "video (TV)",
    ("0f", "00", "00"): "personal (DCB)",
    ("0f", "01", "01"): "personal (sensor)",
    ("e0", "01", "01"): "wireless (Bluetooth)",
    ("e0", "02", "01"): "wireless (NFC)",
    ("ef", "01", "01"): "miscellaneous (active sync)",
    ("ef", "02", "01"): "miscellaneous (CH341)",
    ("ff", "00", "00"): "vendor-specific",
}


def _class_label(cls: str | None, sub: str | None, proto: str | None) -> str | None:
    """Return a human-readable description for a class triplet."""
    if cls is None:
        return None
    key = (cls or "", sub or "", proto or "")
    return _CLASS_LABELS.get(key)


class DetailPane(QWidget):
    """Shows full details of the selected device in a clean, simple layout."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(16, 16, 16, 16)
        self._outer.setSpacing(12)

        self.set_device(None)

    def set_device(self, dev: UsbDevice | None) -> None:
        """Rebuild the pane for the given device, or clear it."""
        # Wipe everything; rebuild from scratch.
        while self._outer.count():
            item = self._outer.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
            child = item.layout()
            if child is not None:
                while child.count():
                    ci = child.takeAt(0)
                    if ci.widget() is not None:
                        ci.widget().deleteLater()

        if dev is None:
            title = QLabel("No device selected")
            font = QFont()
            font.setPointSize(16)
            font.setBold(True)
            title.setFont(font)
            self._outer.addWidget(title)
            self._outer.addStretch()
            return

        # --- Header: device name as a large title, speed badge right-justified ---
        header = QHBoxLayout()
        header.setSpacing(12)
        title = QLabel(dev.product or dev.name)
        font = QFont()
        font.setPointSize(16)
        font.setBold(True)
        title.setFont(font)
        title.setWordWrap(True)
        header.addWidget(title, 1)
        # Speed badge on the same line, right-justified
        if dev.speed is not None:
            badge = QLabel(f"  {_speed_label(dev.speed)}  ")
            badge.setStyleSheet(
                f"QLabel {{ background-color: {_speed_badge_color(dev.speed)};"
                " color: white; padding: 4px 6px; border-radius: 6px;"
                " font-weight: bold; }"
            )
            header.addWidget(badge)
        self._outer.addLayout(header)

        # --- Subtitle: product + manufacturer + USB generation ---
        subtitle_parts = []
        if dev.product and dev.product != dev.name:
            subtitle_parts.append(dev.product)
        if dev.manufacturer:
            subtitle_parts.append(dev.manufacturer)
        # The USB generation is useful context, not a separate badge.
        if dev.speed is not None:
            gen = _generation_label(dev.speed)
            if not gen.startswith("USB "):
                gen = f"USB {gen}"
            subtitle_parts.append(gen)
        if subtitle_parts:
            subtitle = QLabel(" · ".join(subtitle_parts))
            font = QFont()
            font.setPointSize(11)
            subtitle.setFont(font)
            subtitle.setWordWrap(True)
            self._outer.addWidget(subtitle)

        # --- Single unified card: key facts + technical details ---
        # One card, no separators, plain text rows (no label widgets).
        card = QFrame()
        card.setFrameShape(QFrame.StyledPanel)
        card.setStyleSheet(
            "QFrame { background-color: rgba(128, 128, 128, 0.12); "
            "border-radius: 8px; }"
        )
        card_layout = QGridLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(6)
        card_layout.setColumnMinimumWidth(0, 120)  # fixed width for key column
        card_layout.setColumnStretch(1, 1)  # value column stretches

        # Build the attribute list
        # First row: universal "Connection" label. The value is the
        # sysfs path (stable, matches the tree). Root hubs get a
        # "(controller)" hint since usbN is not a port path.
        attrs = []
        if dev.name.startswith("usb"):
            attrs.append(("Connection", f"{dev.name} (controller)"))
        else:
            attrs.append(("Connection", dev.name))
        if dev.product:
            attrs.append(("Product", dev.product))
        if dev.manufacturer:
            attrs.append(("Manufacturer", dev.manufacturer))
        if dev.id_vendor and dev.id_product:
            attrs.append(("VID:PID", f"{dev.id_vendor}:{dev.id_product}"))
        if dev.serial:
            attrs.append(("Serial", dev.serial))
        if dev.bcd_usb:
            attrs.append(("USB spec", f"USB {dev.bcd_usb}"))
        if dev.device_class:
            class_label = _class_label(dev.device_class, dev.device_subclass, dev.device_protocol)
            if class_label:
                attrs.append(("Class", f"{dev.device_class}/{dev.device_subclass}/{dev.device_protocol} - {class_label}"))
        if dev.max_power:
            attrs.append(("Max power", f"{dev.max_power} (requested, not measured)"))
        if dev.port:
            attrs.append(("Port", dev.port))
        if dev.driver:
            attrs.append(("Driver", dev.driver))
        if dev.authorized:
            if dev.authorized == "0":
                status = "Blocked (cannot communicate)"
            else:
                status = "Authorized (allowed to communicate)"
            attrs.append(("Status", status))
        if dev.removable and dev.removable != "unknown":
            if dev.removable == "removable":
                attrs.append(("Removable media", "yes"))
            elif dev.removable == "fixed":
                attrs.append(("Removable media", "no"))

        # Add each attribute as a key-value row in the grid
        row = 0
        for label, value in attrs:
            lbl = QLabel(label)
            lbl.setStyleSheet("background-color: transparent; border: none;")
            val = QLabel(str(value))
            val.setStyleSheet("background-color: transparent; border: none; font-weight: bold;")
            card_layout.addWidget(lbl, row, 0)
            card_layout.addWidget(val, row, 1)
            row += 1

        self._outer.addWidget(card)

        # --- Footnote: what "removable" means ---
        note = QLabel(
            '"Removable media" describes removable media (card readers, '
            'thumb drives) — not whether the device is external. '
            'sysfs has no internal/external signal.'
        )
        note.setWordWrap(True)
        note_font = QFont()
        note_font.setPointSize(9)
        note.setFont(note_font)
        self._outer.addWidget(note)

        self._outer.addStretch()