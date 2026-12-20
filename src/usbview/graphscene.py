"""Graphical USB tree rendering with icons, badges, and speed colour coding."""

from __future__ import annotations

from dataclasses import dataclass, field
from PySide6.QtWidgets import QGraphicsItem, QGraphicsScene, QGraphicsTextItem, QWidget, QVBoxLayout, QGraphicsView
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap, QIcon
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtSvg import QSvgRenderer

from .model import Topology, UsbDevice

# Layout constants
COLUMN_WIDTH = 280   # horizontal spacing between nesting levels
ROW_HEIGHT = 72      # vertical spacing between siblings
NODE_WIDTH = 240
NODE_HEIGHT = 56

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


def _kind_icon(icon_dir: str, kind: str | None) -> QIcon:
    """Load an icon for the given kind."""
    from pathlib import Path
    icon_name = _KIND_ICONS.get(kind, "usb") if kind else "usb"
    svg_path = Path(icon_dir) / f"{icon_name}.svg"
    if svg_path.exists():
        return QIcon(str(svg_path))
    return QIcon()


class UsbTreeScene(QGraphicsScene):
    """Scene holding the USB topology as a graphical tree."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._nodes: dict[str, TreeNode] = {}
        self._selected: str | None = None
        self._icon_dir = ""

    def set_topology(self, topo: Topology, icon_dir: str = "") -> None:
        """Rebuild the scene from a topology snapshot."""
        self._icon_dir = icon_dir
        self.clear()
        self._nodes.clear()
        self._layout(topo)
        self._render()

    def _layout(self, topo: Topology) -> None:
        """Compute positions: one column per nesting level."""
        depth: dict[str, int] = {}

        def set_depth(name: str, d: int) -> None:
            depth[name] = d
            for child in topo.children_of(name):
                if child not in depth:
                    set_depth(child, d + 1)

        for hub in topo.root_hubs():
            set_depth(hub, 0)

        row = 0
        for name in topo.walk():
            node = TreeNode(name=name)
            node.x = depth.get(name, 0) * COLUMN_WIDTH
            node.y = row * ROW_HEIGHT
            row += 1
            self._nodes[name] = node
            parent = topo.devices[name].parent
            if parent is not None and parent in self._nodes:
                self._nodes[parent].children.append(node)

    def _render(self) -> None:
        """Draw nodes and edges."""
        for node in self._nodes.values():
            if node.children:
                for child in node.children:
                    self._draw_edge(node, child)
            self._draw_node(node)

    def _draw_edge(self, parent: TreeNode, child: TreeNode) -> None:
        pen = QPen(QColor("#b0bec5"), 2)
        mid_x = parent.x + NODE_WIDTH
        self.addLine(
            parent.x + NODE_WIDTH, parent.y + NODE_HEIGHT / 2,
            mid_x + 20, parent.y + NODE_HEIGHT / 2, pen
        )
        self.addLine(
            mid_x + 20, parent.y + NODE_HEIGHT / 2,
            mid_x + 20, child.y + NODE_HEIGHT / 2, pen
        )
        self.addLine(
            mid_x + 20, child.y + NODE_HEIGHT / 2,
            child.x, child.y + NODE_HEIGHT / 2, pen
        )

    def _draw_node(self, node: TreeNode) -> None:
        """Draw a single node with icon, name, speed, type, removable."""
        # This is a simplified version — a full implementation would
        # use QGraphicsProxyWidget with a custom widget for each node.
        pass


class TreeNode:
    """A node in the rendered tree."""

    def __init__(self, name: str):
        self.name = name
        self.x: float = 0.0
        self.y: float = 0.0
        self.children: list["TreeNode"] = []
        self.collapsed: bool = False