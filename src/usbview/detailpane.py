"""Details pane for the selected device (G8, FR3, FR14).

Card-based layout: header, identity card, technical details.
No flat attribute lists — everything is visually organised.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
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
        return f"{int(speed / 1000)} GBit"
    return f"{int(speed)} MBit"


class DetailPane(QWidget):
    """Shows full details of the selected device in a card layout."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(16, 16, 16, 16)
        self._layout.setSpacing(16)

        # Header: device name + kind icon
        self._header_layout = QHBoxLayout()
        self._header_layout.setSpacing(12)
        self._title = QLabel("No device selected")
        font = QFont()
        font.setPointSize(16)
        font.setBold(True)
        self._title.setFont(font)
        self._header_layout.addWidget(self._title)
        self._header_layout.addStretch()
        self._layout.addLayout(self._header_layout)

        # Subtitle: product + manufacturer
        self._subtitle = QLabel("")
        self._subtitle.setWordWrap(True)
        self._subtitle.setStyleSheet("color: #666; font-size: 13px;")
        self._layout.addWidget(self._subtitle)

        # Speed badge
        self._badge_layout = QHBoxLayout()
        self._badge_layout.setSpacing(8)
        self._layout.addLayout(self._badge_layout)

        # Identity card
        self._identity_card = QFrame()
        self._identity_card.setFrameShape(QFrame.StyledPanel)
        self._identity_card.setStyleSheet("""
            QFrame {
                background-color: #f5f5f5;
                border-radius: 8px;
                padding: 12px;
            }
        """)
        self._identity_layout = QGridLayout(self._identity_card)
        self._identity_layout.setContentsMargins(12, 12, 12, 12)
        self._identity_layout.setSpacing(8)
        self._layout.addWidget(self._identity_card)

        # Technical details (compact, two-column)
        self._tech_frame = QFrame()
        self._tech_frame.setFrameShape(QFrame.StyledPanel)
        self._tech_frame.setStyleSheet("""
            QFrame {
                background-color: #fafafa;
                border-radius: 8px;
                padding: 8px;
            }
        """)
        self._tech_layout = QGridLayout(self._tech_frame)
        self._tech_layout.setContentsMargins(8, 8, 8, 8)
        self._tech_layout.setSpacing(4)
        self._layout.addWidget(self._tech_frame)

        # Removable note (muted footnote)
        self._removable_note = QLabel(
            'Note: "Removable" describes removable media (card reader, '
            'thumb drive), not whether the device is external. sysfs has '
            'no internal/external signal.'
        )
        self._removable_note.setWordWrap(True)
        self._removable_note.setStyleSheet("color: #999; font-size: 11px;")
        self._layout.addWidget(self._removable_note)

        self._layout.addStretch()

    def set_device(self, dev: UsbDevice | None) -> None:
        """Show details for the given device, or clear the pane."""
        # Clear everything
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if dev is None:
            self._title.setText("No device selected")
            self._subtitle.setText("")
            return

        # Header: device name
        self._title.setText(f"{dev.product or dev.name}")

        # Subtitle: product + manufacturer
        subtitle_parts = []
        if dev.product:
            subtitle_parts.append(dev.product)
        if dev.manufacturer:
            subtitle_parts.append(dev.manufacturer)
        self._subtitle.setText(" · ".join(subtitle_parts) if subtitle_parts else "")

        # Speed badge
        speed_text = _speed_label(dev.speed)
        badge_color = _speed_badge_color(dev.speed)
        badge = QLabel(f"USB speed: {speed_text}")
        badge.setStyleSheet(f"""
            QLabel {{
                background-color: {badge_color};
                color: white;
                padding: 4px 8px;
                border-radius: 4px;
                font-weight: bold;
            }}
        """)
        self._badge_layout.addWidget(badge)
        self._badge_layout.addStretch()

        # Identity card: key facts
        row = 0
        if dev.name:
            self._identity_layout.addWidget(QLabel("Name:"), row, 0)
            self._identity_layout.addWidget(QLabel(f"<b>{dev.name}</b>"), row, 1)
            row += 1
        if dev.product:
            self._identity_layout.addWidget(QLabel("Product:"), row, 0)
            self._identity_layout.addWidget(QLabel(f"<b>{dev.product}</b>"), row, 1)
            row += 1
        if dev.manufacturer:
            self._identity_layout.addWidget(QLabel("Manufacturer:"), row, 0)
            self._identity_layout.addWidget(QLabel(f"<b>{dev.manufacturer}</b>"), row, 1)
            row += 1
        if dev.id_vendor and dev.id_product:
            self._identity_layout.addWidget(QLabel("VID:PID:"), row, 0)
            self._identity_layout.addWidget(QLabel(f"<b>{dev.id_vendor}:{dev.id_product}</b>"), row, 1)
            row += 1
        if dev.serial:
            self._identity_layout.addWidget(QLabel("Serial:"), row, 0)
            self._identity_layout.addWidget(QLabel(f"<b>{dev.serial}</b>"), row, 1)
            row += 1

        # Technical details: compact two-column grid
        tech_row = 0
        if dev.usb_type:
            self._tech_layout.addWidget(QLabel("USB type:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(dev.usb_type), tech_row, 1)
            tech_row += 1
        if dev.bcd_usb:
            self._tech_layout.addWidget(QLabel("bcdUSB:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(dev.bcd_usb), tech_row, 1)
            tech_row += 1
        if dev.device_class:
            self._tech_layout.addWidget(QLabel("Class:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(f"{dev.device_class}/{dev.device_subclass}/{dev.device_protocol}"), tech_row, 1)
            tech_row += 1
        if dev.max_power:
            self._tech_layout.addWidget(QLabel("Max power:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(f"{dev.max_power} mA (requested)"), tech_row, 1)
            tech_row += 1
        if dev.devnum:
            self._tech_layout.addWidget(QLabel("Device #:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(str(dev.devnum)), tech_row, 1)
            tech_row += 1
        if dev.removable:
            self._tech_layout.addWidget(QLabel("Removable:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(f"<b>{dev.removable}</b>"), tech_row, 1)
            tech_row += 1
        if dev.port:
            self._tech_layout.addWidget(QLabel("Port:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(dev.port), tech_row, 1)
            tech_row += 1
        if dev.driver:
            self._tech_layout.addWidget(QLabel("Driver:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(dev.driver), tech_row, 1)
            tech_row += 1
        if dev.authorized:
            self._tech_layout.addWidget(QLabel("Authorized:"), tech_row, 0)
            self._tech_layout.addWidget(QLabel(dev.authorized), tech_row, 1)
            tech_row += 1