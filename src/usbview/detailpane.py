"""Details pane for the selected device (G8, FR3, FR14).

Card-based layout: header, identity card, technical details.
The pane is rebuilt from scratch on every selection — no stale
widget references, no deleted-object crashes.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
    QGridLayout,
    QScrollArea,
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
    """Name the USB generation for a negotiated link speed.

    This maps the sysfs `speed` value to the generation it implies.
    It is a derived label, not a separate fact: 480 Mbit/s *is*
    USB 2.0 High-Speed.
    """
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


def _kv_list(container: QWidget, pairs: list[tuple[str, str]],
             bold_value: bool = False) -> None:
    """Add label/value rows as a vertical list with separator lines.

    Labels use palette default color. Values use bold if requested.
    Each row is separated by a thin darker line.
    """
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)

    for i, (label, value) in enumerate(pairs):
        if value is None or value == "":
            continue
        # Add separator line before each row except the first
        if i > 0:
            separator = QFrame()
            separator.setFrameShape(QFrame.HLine)
            # Use a fixed darker color for visibility on any theme
            separator.setStyleSheet(
                "QFrame { border: none; border-top: 1px solid rgba(0, 0, 0, 0.2); }"
            )
            layout.addWidget(separator)

        row = QHBoxLayout()
        row.setContentsMargins(0, 6, 0, 6)
        lbl = QLabel(label)
        # Smaller font for labels
        lbl_font = lbl.font()
        lbl_font.setPointSize(10)
        lbl.setFont(lbl_font)
        val = QLabel(str(value))
        # Smaller font for values
        val_font = val.font()
        val_font.setPointSize(10)
        val.setFont(val_font)
        if bold_value:
            val.setStyleSheet("font-weight: bold;")
        row.addWidget(lbl, 1)
        row.addWidget(val, 2)
        layout.addLayout(row)


class DetailPane(QWidget):
    """Shows full details of the selected device in a card layout."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._outer = QVBoxLayout(self)
        self._outer.setContentsMargins(0, 0, 0, 0)
        self._outer.setSpacing(0)

        # Wrap in a scroll area so tall content never clips.
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._outer.addWidget(self._scroll)

        self._content = QWidget()
        self._scroll.setWidget(self._content)
        self._layout = QVBoxLayout(self._content)
        self._layout.setContentsMargins(16, 16, 16, 16)
        self._layout.setSpacing(16)

        self.set_device(None)

    def set_device(self, dev: UsbDevice | None) -> None:
        """Rebuild the pane for the given device, or clear it."""
        # Wipe everything; rebuild from scratch.
        while self._layout.count():
            item = self._layout.takeAt(0)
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
            title.setAlignment(Qt.AlignTop)
            self._layout.addWidget(title)
            self._layout.addStretch()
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
        header.addWidget(title, 1)  # stretch=1 so title takes available space
        # Speed badge on the same line, right-justified
        if dev.speed is not None:
            badge = QLabel(f"  {_speed_label(dev.speed)}  ")
            badge.setStyleSheet(
                f"QLabel {{ background-color: {_speed_badge_color(dev.speed)};"
                " color: white; padding: 4px 6px; border-radius: 6px;"
                " font-weight: bold; }"
            )
            header.addWidget(badge)
        self._layout.addLayout(header)

        # --- Subtitle: product + manufacturer + USB generation ---
        subtitle_parts = []
        if dev.product and dev.product != dev.name:
            subtitle_parts.append(dev.product)
        if dev.manufacturer:
            subtitle_parts.append(dev.manufacturer)
        # The USB generation is useful context, not a separate badge.
        # Show it as a third element in the subtitle line.
        if dev.speed is not None:
            gen = _generation_label(dev.speed)
            # Strip the "USB " prefix if it's already implied by context
            if not gen.startswith("USB "):
                gen = f"USB {gen}"
            subtitle_parts.append(gen)
        if subtitle_parts:
            subtitle = QLabel(" · ".join(subtitle_parts))
            # No color: palette default is readable on any theme.
            # Slightly smaller than the title, normal contrast.
            font = QFont()
            font.setPointSize(11)
            subtitle.setFont(font)
            subtitle.setWordWrap(True)
            self._layout.addWidget(subtitle)



        # --- Identity card: key facts ---
        # Unified card background with separator lines between fields.
        card = QFrame()
        card.setFrameShape(QFrame.StyledPanel)
        card.setStyleSheet(
            "QFrame { background-color: rgba(128, 128, 128, 0.2); "
            "border-radius: 8px; padding: 8px; }"
        )
        # Root hubs (usb1, usb2, etc.) are the motherboard's USB
        # controllers, not "devices" in the user-facing sense. Use
        # different labels depending on the entry type.
        if dev.name.startswith("usb"):
            label = "Controller"
        else:
            label = "Device path"
        _kv_list(card, [
            (label, dev.name),
            ("Product", dev.product),
            ("Manufacturer", dev.manufacturer),
            (
                "VID:PID",
                f"{dev.id_vendor}:{dev.id_product}"
                if dev.id_vendor and dev.id_product else None,
            ),
            ("Serial", dev.serial),
        ], bold_value=True)
        self._layout.addWidget(card)

        # --- Technical details: compact list with separators ---
        # Unified card background with separator lines between fields.
        tech = QFrame()
        tech.setFrameShape(QFrame.StyledPanel)
        tech.setStyleSheet(
            "QFrame { background-color: rgba(128, 128, 128, 0.15); "
            "border-radius: 8px; padding: 8px; }"
        )

        bcd = None
        if dev.bcd_usb:
            bcd = f"USB spec {dev.bcd_usb}"
        class_str = None
        if dev.device_class:
            class_str = f"{dev.device_class}/{dev.device_subclass}/{dev.device_protocol}"
        power = None
        if dev.max_power:
            power = f"{dev.max_power} mA (requested, not measured)"

        _kv_list(tech, [
            ("Device number", str(dev.devnum) if dev.devnum is not None else None),
            ("bcdUSB", bcd),
            ("Class", class_str),
            ("Max power", power),
            ("Port", dev.port),
            ("Driver", dev.driver),
            ("Authorized", dev.authorized),
            (
                "Removable media",
                dev.removable if dev.removable and dev.removable != "unknown" else None,
            ),
        ])
        self._layout.addWidget(tech)

        # --- Footnote: what "removable" means ---
        # Palette default color, just smaller — readable on any theme.
        note = QLabel(
            '"Removable media" describes removable media (card readers, '
            'thumb drives) — not whether the device is external. '
            'sysfs has no internal/external signal.'
        )
        note.setWordWrap(True)
        note_font = QFont()
        note_font.setPointSize(9)
        note.setFont(note_font)
        self._layout.addWidget(note)

        self._layout.addStretch()