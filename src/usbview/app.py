"""Main application window for usbview."""

from __future__ import annotations

import sys
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QSplitter,
    QTreeView,
    QWidget,
    QVBoxLayout,
    QLabel,
    QStatusBar,
)
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtCore import Qt, QTimer

from .topology import scan_devices
from .model import Topology
from .config import load_config
from .detailpane import DetailPane
from pathlib import Path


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
            item = QStandardItem(f"{name}: {dev.product or 'unknown'}")
            item.setData(name, Qt.UserRole)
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