"""Main application window for usbview."""

from __future__ import annotations

import sys
from pathlib import Path
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QSplitter,
    QTreeView,
    QWidget,
    QVBoxLayout,
    QLabel,
    QStatusBar,
    QStyledItemDelegate,
    QStyleOptionViewItem,
)
from PySide6.QtGui import QStandardItem, QStandardItemModel, QIcon, QColor, QFont, QPainter
from PySide6.QtCore import Qt, QSize, QRectF

from .topology import scan_devices
from .model import Topology, UsbDevice
from .config import load_config
from .detailpane import DetailPane

# Icon directory
_ICON_DIR = Path(__file__).parent / "icons"

# Speed colour coding (FR8)
_SPEED_COLOURS = {
    1.5: "#9e9e9e",   # grey: USB 1.1 Low
    12: "#9e9e9e",    # grey: USB 1.1 Full
    480: "#4caf50",   # green: USB 2.0
    5000: "#2196f3",  # blue: USB 3.0
    10000: "#00bcd4", # cyan: USB 3.1
    20000: "#00e5ff", # bright cyan: USB 3.2
}
_DEFAULT_COLOUR = "#607d8b"

# Kind to icon mapping
_KIND_ICONS = {
    "hub": "usb-port",
    "keyboard": "keyboard",
    "HID input device": "keyboard",
    "HID interface": "keyboard",
    "wireless": "wifi",
    "audio": "speaker",
    "mass storage": "database",
    "image": "database",
    "vendor-specific": "database",
}


def _speed_colour(speed: float | None) -> QColor:
    """Return the colour for a speed value."""
    if speed is None:
        return QColor(_DEFAULT_COLOUR)
    for known, colour in _SPEED_COLOURS.items():
        if abs(speed - known) < 0.5:
            return QColor(colour)
    return QColor(_DEFAULT_COLOUR)


def _kind_icon(kind: str | None) -> QIcon:
    """Load an icon for the given kind."""
    icon_name = _KIND_ICONS.get(kind, "usb") if kind else "usb"
    svg_path = _ICON_DIR / f"{icon_name}.svg"
    if svg_path.exists():
        return QIcon(str(svg_path))
    return QIcon()


class UsbTreeDelegate(QStyledItemDelegate):
    """Custom delegate for drawing tree nodes with icons, badges, and colours."""

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index):
        """Draw the tree item with icon, name, speed badge, type, removable."""
        painter.save()

        # Get the device data
        dev = index.data(Qt.UserRole + 1)  # store UsbDevice in UserRole + 1
        if dev is None:
            super().paint(painter, option, index)
            painter.restore()
            return

        # Draw background
        bg_colour = QColor("#ffffff")
        if dev.removable == "removable":
            bg_colour = QColor("#e3f2fd")  # light blue for removable
        elif dev.removable == "fixed":
            bg_colour = QColor("#f5f5f5")  # light grey for fixed

        painter.setPen(QColor("#e0e0e0"))
        painter.setBrush(bg_colour)
        painter.drawRect(option.rect)

        # Draw icon
        icon = _kind_icon(dev.kind)
        if not icon.isNull():
            icon_width = 24
            icon_height = 24
            icon_y = option.rect.top() + (option.rect.height() - icon_height) // 2
            icon_rect = QRectF(
                option.rect.left() + 8,
                icon_y,
                icon_width,
                icon_height
            )
            painter.drawPixmap(icon_rect, icon.pixmap(QSize(icon_width, icon_height)))

        # Draw text
        text_x = option.rect.left() + 40
        text_y = option.rect.top() + 8

        # Line 1: name + product
        painter.setPen(QColor("#212121"))
        painter.setFont(QFont("Sans", 10, QFont.Bold))
        name_text = dev.name
        if dev.product:
            name_text += f" — {dev.product}"
        painter.drawText(text_x, text_y, name_text)

        # Line 2: speed + type + removable
        painter.setFont(QFont("Sans", 9))
        info_parts = []
        if dev.speed is not None:
            info_parts.append(f"{dev.speed} Mbit/s")
        if dev.usb_type:
            info_parts.append(dev.usb_type)
        if dev.removable:
            info_parts.append(f"({dev.removable})")
        info_text = " · ".join(info_parts) if info_parts else "no info"

        # Colour the speed text
        speed_colour = _speed_colour(dev.speed)
        painter.setPen(speed_colour)
        painter.drawText(text_x, text_y + 20, info_text)

        painter.restore()


class UsbViewWindow(QMainWindow):
    """Main window: tree on the left, details on the right."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("usbview — USB bus viewer")
        self.setGeometry(100, 100, 1200, 700)

        self._cfg = load_config()
        self._topology = Topology()
        self._selected_device = None

        # Central widget: splitter with tree and details
        splitter = QSplitter(Qt.Horizontal)

        # Tree panel
        tree_widget = QWidget()
        tree_layout = QVBoxLayout(tree_widget)
        self._tree_view = QTreeView()
        self._tree_model = QStandardItemModel()
        self._tree_view.setModel(self._tree_model)
        self._tree_view.setItemDelegate(UsbTreeDelegate())
        tree_layout.addWidget(self._tree_view)
        splitter.addWidget(tree_widget)

        # Details panel
        self._detail_pane = DetailPane()
        splitter.addWidget(self._detail_pane)

        splitter.setSizes([500, 700])
        self.setCentralWidget(splitter)

        # Status bar
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage("Scanning...")

        # Connect tree selection to details
        self._tree_view.selectionModel().selectionChanged.connect(
            self._on_selection_changed
        )

        # Initial scan
        self._scan()

    def _scan(self) -> None:
        """Scan sysfs and update the tree."""
        try:
            self._topology = scan_devices(Path("/sys/bus/usb/devices"))
            self._update_tree()
            self._status_bar.showMessage(
                f"{len(self._topology.devices)} devices, "
                f"{len(self._topology.orphans)} orphans"
            )
        except Exception as e:
            self._status_bar.showMessage(f"Scan failed: {e}")

    def _update_tree(self) -> None:
        """Rebuild the tree from the current topology."""
        self._tree_model.clear()
        root = self._tree_model.invisibleRootItem()

        def add_node(name: str, parent_item: QStandardItem | None):
            dev = self._topology.devices[name]

            # Create item with device data
            item = QStandardItem()
            item.setData(name, Qt.UserRole)
            item.setData(dev, Qt.UserRole + 1)

            if parent_item is None:
                root.appendRow(item)
            else:
                parent_item.appendRow(item)

            # Add children
            for child in self._topology.children_of(name):
                add_node(child, item)

        for hub in self._topology.root_hubs():
            add_node(hub, None)

        self._tree_view.expandAll()

    def _on_selection_changed(self, selected, deselected) -> None:
        """Update the details pane when selection changes."""
        indexes = selected.indexes()
        if not indexes:
            self._detail_pane.set_device(None)
            return

        index = indexes[0]
        name = index.data(Qt.UserRole)
        if name in self._topology.devices:
            self._selected_device = self._topology.devices[name]
            self._detail_pane.set_device(self._selected_device)


def run() -> None:
    """Run the usbview application."""
    app = QApplication(sys.argv)
    window = UsbViewWindow()
    window.show()
    sys.exit(app.exec())