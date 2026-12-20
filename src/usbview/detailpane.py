"""Details pane for the selected device (G8, FR3, FR14)."""

from __future__ import annotations

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QGroupBox
from PySide6.QtCore import Qt

from .model import UsbDevice


class DetailPane(QWidget):
    """Shows full details of the selected device."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(12, 12, 12, 12)
        self._layout.setSpacing(12)

        self._title = QLabel("No device selected")
        self._title.setAlignment(Qt.AlignTop)
        self._layout.addWidget(self._title)

        self._group = QGroupBox("Attributes")
        self._group_layout = QVBoxLayout(self._group)
        self._group_layout.setContentsMargins(12, 12, 12, 12)
        self._layout.addWidget(self._group)

        self._layout.addStretch()

    def set_device(self, dev: UsbDevice | None) -> None:
        """Show details for the given device, or clear the pane."""
        # Clear existing content
        while self._group_layout.count():
            item = self._group_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if dev is None:
            self._title.setText("No device selected")
            return

        self._title.setText(f"{dev.product or dev.name}")

        # Build the attribute table
        attrs = [
            ("Name", dev.name),
            ("Product", dev.product),
            ("Manufacturer", dev.manufacturer),
            ("VID:PID", f"{dev.id_vendor}:{dev.id_product}" if dev.id_vendor and dev.id_product else None),
            ("Speed", f"{dev.speed} Mbit/s" if dev.speed is not None else None),
            ("USB type", dev.usb_type),
            ("Kind", dev.kind),
            ("bcdUSB", dev.bcd_usb),
            ("Class", dev.device_class),
            ("Subclass", dev.device_subclass),
            ("Protocol", dev.device_protocol),
            ("Max power", dev.max_power),
            ("Device number", dev.devnum),
            ("Removable", dev.removable),
            ("Port", dev.port),
            ("Driver", dev.driver),
            ("Authorized", dev.authorized),
            ("Serial", dev.serial),
        ]

        # Explain what the removable flag actually means, so nobody
        # reads it as internal-vs-external (sysfs has no such signal).
        removable_note = QLabel(
            'Note: "Removable" describes removable media (card reader, '
            'thumb drive), not whether the device is external. sysfs has '
            'no internal/external signal.'
        )
        removable_note.setWordWrap(True)
        self._group_layout.addWidget(removable_note)

        for label, value in attrs:
            if value is None:
                continue
            row = QLabel(f"<b>{label}:</b> {value}")
            self._group_layout.addWidget(row)