"""Main application window for usbview.

Uses QTreeWidget with item icons and rich-text labels rather than a
hand-rolled delegate: QTreeWidget renders icons and HTML text reliably
without custom paint code, so there is no geometry to get wrong.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
    QVBoxLayout,
    QStatusBar,
    QTabWidget,
)
from PySide6.QtGui import QIcon
from PySide6.QtCore import Qt, QSize, QTimer, QThread, Signal

from .topology import scan_devices
from .model import Topology, speed_label, usb_type_label
from .detailpane import DetailPane
from .watcher import UsbWatcher
from .graphview import TopologyGraphView
from . import icons as iconset


def _kind_icon(kind: str | None) -> QIcon:
    """Icon for a device kind, or the generic USB icon."""
    return iconset.kind_icon(kind)


def _node_label(dev) -> str:
    """Plain-text label for a tree node: name · product · speed · type.

    QTreeWidgetItem does not render HTML, so this is plain text.

    The `removable` sysfs flag is left to the tooltip and details pane
    to keep the row short.
    """
    parts = [dev.name]
    if dev.product:
        parts.append(dev.product)
    if dev.speed is not None:
        # Same unit spelling as the details pane: "Mbit/s", "Gbit/s".
        parts.append(speed_label(dev.speed))
    if dev.usb_type:
        parts.append(usb_type_label(dev.usb_type))
    return " · ".join(parts)


def _node_tooltip(dev) -> str:
    """Tooltip with the full attribute set."""
    lines = [dev.name]
    if dev.product:
        lines.append(f"product: {dev.product}")
    if dev.manufacturer:
        lines.append(f"manufacturer: {dev.manufacturer}")
    if dev.id_vendor and dev.id_product:
        lines.append(f"VID:PID: {dev.id_vendor}:{dev.id_product}")
    if dev.speed is not None:
        lines.append(f"speed: {int(dev.speed)} Mbit/s")
    if dev.usb_type:
        lines.append(f"type: {dev.usb_type}")
    if dev.kind:
        lines.append(f"kind: {dev.kind} (derived from interface class)")
    if dev.removable:
        lines.append(f"removable: {dev.removable}")
    return "\n".join(lines)


class UsbViewWindow(QMainWindow):
    """Main window: tree on the left, details on the right."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("usbview — USB bus viewer")
        self.setGeometry(100, 100, 1200, 700)

        self._topology = Topology()
        self._selected_device = None
        # Names of the tree branches the user has collapsed.
        self._collapsed: set[str] = set()

        # Create tabbed interface
        self._tab_widget = QTabWidget()

        # Tab 1: Tree view (existing)
        tree_widget = QWidget()
        tree_layout = QVBoxLayout(tree_widget)
        tree_layout.setContentsMargins(0, 0, 0, 0)

        self._tree = QTreeWidget()
        self._tree.setColumnCount(1)
        self._tree.setHeaderHidden(True)
        self._tree.setRootIsDecorated(True)
        self._tree.setIndentation(24)
        self._tree.setIconSize(QSize(20, 20))
        tree_layout.addWidget(self._tree)

        # Tab 2: Graph view (new)
        self._graph_view = TopologyGraphView()
        self._graph_view.device_clicked.connect(self._on_graph_clicked)

        # Add tabs
        self._tab_widget.addTab(tree_widget, "Tree View")
        self._tab_widget.addTab(self._graph_view, "Graph View")

        # Create a splitter for the tree and details
        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._tab_widget)

        # Details panel
        self._detail_pane = DetailPane()
        splitter.addWidget(self._detail_pane)
        splitter.setSizes([500, 700])

        self.setCentralWidget(splitter)

        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage("Scanning...")

        self._tree.itemSelectionChanged.connect(self._on_selection_changed)

        # Scan first: the topology must appear even when live updates
        # are unavailable.
        self._scan()

        # Start the inotify watcher for live topology updates. A
        # failure here must not cost us the initial scan.
        self._watch_thread = None
        try:
            self._watcher = UsbWatcher("/sys/bus/usb/devices")
            self._watch_thread = _WatcherThread(self._watcher)
            self._watch_thread.changed.connect(self._scan)
            self._watch_thread.start()
        except OSError as e:
            self._watcher = None
            self._status_bar.showMessage(f"Live updates unavailable: {e}")

        # Periodic safety net: inotify on sysfs does not reliably
        # deliver hotplug events, so rescan every 2 seconds anyway.
        # _update_tree preserves the user's selection across the
        # rebuild, so this does not cause the thrashing that made the
        # old unconditional emit unusable.
        self._rescan_timer = QTimer(self)
        self._rescan_timer.setInterval(2000)
        self._rescan_timer.timeout.connect(self._scan)
        self._rescan_timer.start()

    def _scan(self) -> None:
        """Scan sysfs and update the tree."""
        try:
            self._topology = scan_devices(Path("/sys/bus/usb/devices"))
            self._update_tree()
            self._status_bar.showMessage(
                f"{len(self._topology.devices)} devices · "
                f"{len(self._topology.orphans)} orphans"
            )
        except Exception as e:
            self._status_bar.showMessage(f"Scan failed: {e}")

    def _update_tree(self) -> None:
        """Rebuild the tree from the current topology."""
        # Remember what was selected so a rescan does not lose the
        # user's place (FR5: live updates must not disturb the view).
        previously = None
        current = self._tree.currentItem()
        if current is not None:
            previously = current.data(0, Qt.UserRole)

        # Likewise remember collapsed branches (FR4).
        for item in self._tree.findItems("", Qt.MatchContains | Qt.MatchRecursive):
            name = item.data(0, Qt.UserRole)
            if item.isExpanded() or not item.childCount():
                self._collapsed.discard(name)
            else:
                self._collapsed.add(name)

        self._tree.clear()
        items: dict[str, QTreeWidgetItem] = {}

        # Create all items first so parents exist before children.
        order = self._topology.walk()
        for name in order:
            dev = self._topology.devices[name]
            item = QTreeWidgetItem()
            item.setText(0, _node_label(dev))
            item.setToolTip(0, _node_tooltip(dev))
            # Root hubs (usb1, usb2, etc.) are the motherboard's USB
            # controllers, not regular devices. Use the router icon to
            # represent "infrastructure" — the router metaphor works
            # even though these aren't network routers.
            if name.startswith("usb"):
                item.setIcon(0, iconset.infrastructure_icon())
            else:
                item.setIcon(0, _kind_icon(dev.kind))
            item.setData(0, Qt.UserRole, name)
            items[name] = item

        for name in order:
            dev = self._topology.devices[name]
            parent = dev.parent
            if parent is not None and parent in items:
                items[parent].addChild(items[name])
            else:
                self._tree.addTopLevelItem(items[name])

        self._tree.expandAll()

        # Restore the selection if the device is still present.
        if previously is not None and previously in self._topology.devices:
            item = items.get(previously)
            if item is not None:
                self._tree.setCurrentItem(item)

        # Collapse last: selecting an item expands its ancestors.
        for name in self._collapsed:
            if name in items:
                items[name].setExpanded(False)

        # Update the graph view
        if hasattr(self, '_graph_view'):
            self._graph_view.build_topology(self._topology)

    def _on_selection_changed(self) -> None:
        """Update the details pane and the graph highlight.

        The tree is the single source of truth for what is selected:
        clicking a graph node selects it in the tree, and this method
        puts the ring on the matching graph card. Selecting in the tree
        therefore lights up the graph too, and both views can never
        disagree about which device is selected.
        """
        items = self._tree.selectedItems()
        if not items:
            self._detail_pane.set_device(None)
            self._graph_view.set_selected(None)
            return

        name = items[0].data(0, Qt.UserRole)
        if name in self._topology.devices:
            self._selected_device = self._topology.devices[name]
            self._detail_pane.set_device(self._selected_device)
            # Light up the same device in the graph view.
            self._graph_view.set_selected(name)

    def _on_graph_clicked(self, name: str) -> None:
        """A graph node was clicked: select it in the tree and show details."""
        if name not in self._topology.devices:
            return
        # Find and select the matching tree item.
        for i in range(self._tree.topLevelItemCount()):
            item = self._tree.topLevelItem(i)
            found = self._find_tree_item(item, name)
            if found is not None:
                self._tree.setCurrentItem(found)
                return

    @staticmethod
    def _find_tree_item(item, name: str):
        if item.data(0, Qt.UserRole) == name:
            return item
        for i in range(item.childCount()):
            found = UsbViewWindow._find_tree_item(item.child(i), name)
            if found is not None:
                return found
        return None

    def closeEvent(self, event) -> None:
        """Stop the watcher thread and the rescan timer."""
        if getattr(self, "_rescan_timer", None) is not None:
            self._rescan_timer.stop()
        if getattr(self, "_watch_thread", None) is not None:
            self._watch_thread.stop()
        if getattr(self, "_watcher", None) is not None:
            self._watcher.close()
        super().closeEvent(event)


class _WatcherThread(QThread):
    """Background thread that watches for USB topology changes."""

    changed = Signal()

    def __init__(self, watcher: UsbWatcher, parent=None):
        super().__init__(parent)
        self._watcher = watcher
        self._running = True

    def run(self):
        """Run the watcher loop in a background thread.

        Only emit when inotify actually reported a change: emitting on
        every poll timeout made the main window rebuild the tree once
        per second, which discarded the user's selection.
        """
        while self._running:
            changed = self._watcher.poll(timeout=0.5)
            if not self._running:
                break
            if changed:
                self.changed.emit()

    def stop(self):
        """Stop the watcher thread."""
        self._running = False
        self.wait()


def run() -> None:
    """Run the usbview application."""
    app = QApplication(sys.argv)
    window = UsbViewWindow()
    window.show()
    sys.exit(app.exec())