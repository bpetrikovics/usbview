"""Interactive graph view of the USB topology (Option 4: Hybrid).

Combines hierarchical tree layout with visual bus connections,
interactive nodes, and an info panel for selected devices.
"""

from __future__ import annotations

from PySide6.QtWidgets import (
    QGraphicsView,
    QGraphicsScene,
    QGraphicsItem,
    QGraphicsRectItem,
    QGraphicsEllipseItem,
    QGraphicsTextItem,
    QGraphicsLineItem,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QFrame,
)
from PySide6.QtGui import (
    QPainter,
    QColor,
    QPen,
    QBrush,
    QFont,
    QPolygonF,
    QPen,
)
from PySide6.QtCore import Qt, QPointF, QRectF
import math


class DeviceNode(QGraphicsRectItem):
    """A device node in the graph (rounded rectangle with device info)."""

    def __init__(self, device, x: float, y: float, width: float = 180, height: float = 60):
        super().__init__(0, 0, width, height)
        self.device = device
        self.setPos(x, y)

        # Style based on device type
        if device.name.startswith("usb"):
            # Root hub: hexagonal shape, blue
            self.setBrush(QBrush(QColor("#007acc")))
            self.setPen(QPen(QColor("#005a9e"), 2))
        elif device.kind == "wireless":
            self.setBrush(QBrush(QColor("#4caf50")))
            self.setPen(QPen(QColor("#388e3c"), 2))
        elif device.kind == "mass storage":
            self.setBrush(QBrush(QColor("#ff9800")))
            self.setPen(QPen(QColor("#f57c00"), 2))
        elif device.kind == "HID input device" or device.kind == "HID interface":
            self.setBrush(QBrush(QColor("#2196f3")))
            self.setPen(QPen(QColor("#1976d2"), 2))
        elif device.kind == "audio":
            self.setBrush(QBrush(QColor("#9c27b0")))
            self.setPen(QPen(QColor("#7b1fa2"), 2))
        else:
            # Default: gray
            self.setBrush(QBrush(QColor("#757575")))
            self.setPen(QPen(QColor("#616161"), 2))

        # Add device info text
        label = QGraphicsTextItem(self)
        if device.product:
            text = f"{device.name}\n{device.product}"
        else:
            text = device.name
        label.setPlainText(text)
        label.setDefaultTextColor(QColor("white"))
        label.setFont(QFont("Arial", 10, QFont.Bold))

        # Center the text
        text_rect = label.boundingRect()
        label.setPos(
            (width - text_rect.width()) / 2,
            (height - text_rect.height()) / 2
        )

        # Add speed info if available
        if device.speed is not None:
            speed_label = QGraphicsTextItem(self)
            if device.speed >= 1000:
                speed_text = f"{int(device.speed / 1000)} GBit"
            else:
                speed_text = f"{int(device.speed)} MBit"
            speed_label.setPlainText(speed_text)
            speed_label.setDefaultTextColor(QColor("white"))
            speed_label.setFont(QFont("Arial", 8))
            speed_label.setPos(10, height - 20)

    def mousePressEvent(self, event):
        """Handle click events for selection."""
        if event.button() == Qt.LeftButton:
            # Emit signal for selection
            if hasattr(self, 'scene') and self.scene():
                if hasattr(self.scene(), 'select_device'):
                    self.scene().select_device(self.device)
        super().mousePressEvent(event)


class BusConnection(QGraphicsLineItem):
    """A bus connection line with optional bus indicator."""

    def __init__(self, x1: float, y1: float, x2: float, y2: float, color: str = "#007acc"):
        super().__init__(x1, y1, x2, y2)
        self.setPen(QPen(QColor(color), 3))
        self.setZValue(-1)  # Draw behind nodes


class TopologyGraphScene(QGraphicsScene):
    """Scene for the topology graph with interactive features."""

    def __init__(self):
        super().__init__()
        self.selected_device = None
        self.device_nodes = {}  # Map device name to node

    def select_device(self, device):
        """Called when a device node is clicked."""
        self.selected_device = device
        # Emit signal for info panel update
        if hasattr(self, 'device_selected'):
            self.device_selected.emit(device)

    def add_device_node(self, device, x: float, y: float):
        """Add a device node at the specified position."""
        node = DeviceNode(device, x, y)
        self.addItem(node)
        self.device_nodes[device.name] = node
        return node

    def add_connection(self, x1: float, y1: float, x2: float, y2: float, color: str = "#007acc"):
        """Add a bus connection between two points."""
        connection = BusConnection(x1, y1, x2, y2, color)
        self.addItem(connection)
        return connection


class TopologyGraphView(QGraphicsView):
    """Interactive graph view of the USB topology."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = TopologyGraphScene()
        self.setScene(self.scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setZoomMode(QGraphicsView.OverrrideWheelZoom)

    def build_topology(self, topology):
        """Build the topology graph from the current topology."""
        self.scene.clear()
        self.scene.device_nodes.clear()

        if not topology or not topology.devices:
            return

        # Layout parameters
        node_width = 180
        node_height = 60
        horizontal_spacing = 200
        vertical_spacing = 100

        # Calculate positions (simple hierarchical layout)
        levels = {}  # Level -> list of devices
        for name, dev in topology.devices.items():
            # Determine level based on parent
            if dev.parent is None:
                level = 0
            else:
                # Find parent's level
                parent_level = 0
                if dev.parent in topology.devices:
                    parent = topology.devices[dev.parent]
                    # Recursively find parent's level
                    def get_level(device, visited=None):
                        if visited is None:
                            visited = set()
                        if device.name in visited:
                            return 0
                        visited.add(device.name)
                        if device.parent is None:
                            return 0
                        parent = topology.devices.get(device.parent)
                        if parent:
                            return 1 + get_level(parent, visited)
                        return 0
                    level = get_level(dev)
                else:
                    level = 0

            if level not in levels:
                levels[level] = []
            levels[level].append(dev)

        # Position devices
        y_offset = 50
        for level in sorted(levels.keys()):
            devices = levels[level]
            x_offset = 50 + (level * horizontal_spacing)

            for i, dev in enumerate(devices):
                x = x_offset
                y = y_offset + (i * (node_height + vertical_spacing))

                # Add node
                self.scene.add_device_node(dev, x, y)

                # Add connection to parent if exists
                if dev.parent and dev.parent in topology.devices:
                    parent = topology.devices[dev.parent]
                    if parent.name in self.scene.device_nodes:
                        parent_node = self.scene.device_nodes[parent.name]
                        child_node = self.scene.device_nodes[dev.name]

                        # Connect from parent's bottom to child's top
                        parent_x = parent_node.pos().x() + node_width / 2
                        parent_y = parent_node.pos().y() + node_height
                        child_x = child_node.pos().x() + node_width / 2
                        child_y = child_node.pos().y()

                        # Determine color based on parent's type
                        if parent.name.startswith("usb"):
                            color = "#007acc"  # Blue for root hubs
                        else:
                            color = "#999999"  # Gray for other connections

                        self.scene.add_connection(parent_x, parent_y, child_x, child_y, color)

            y_offset += (node_height + vertical_spacing) * len(devices)

        # Center the view
        if self.scene.items():
            self.fitInView(self.scene.itemsBoundingRect(), Qt.KeepAspectRatio)