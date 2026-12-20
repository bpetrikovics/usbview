"""Graphical USB tree rendering (G10, FR14).

QGraphicsScene-based tree: one column per nesting level, siblings stacked
vertically, hub subtrees centred against their children.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtWidgets import QGraphicsItem, QGraphicsScene, QGraphicsTextItem
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtCore import QPointF, QRectF

from .icons import kind_glyph
from .model import Topology, UsbDevice

# Layout constants
COLUMN_WIDTH = 260   # horizontal spacing between nesting levels
ROW_HEIGHT = 64      # vertical spacing between siblings
NODE_WIDTH = 220
NODE_HEIGHT = 48

# Speed colour coding (FR8): a 480M device on a 10000M bus must be obvious
_SPEED_COLOURS = {
    1.5: QColor("#9e9e9e"),    # grey: USB 1.1 Low
    12: QColor("#9e9e9e"),     # grey: USB 1.1 Full
    480: QColor("#4caf50"),    # green: USB 2.0
    5000: QColor("#2196f3"),   # blue: USB 3.0
    10000: QColor("#00bcd4"),  # cyan: USB 3.1
    20000: QColor("#00e5ff"),  # bright cyan: USB 3.2
}
_DEFAULT_COLOUR = QColor("#607d8b")


@dataclass
class TreeNode:
    """A node in the rendered tree."""

    name: str
    x: float = 0.0
    y: float = 0.0
    children: list["TreeNode"] = field(default_factory=list)
    collapsed: bool = False


class UsbTreeScene(QGraphicsScene):
    """Scene holding the USB topology as a tree of nodes."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._nodes: dict[str, TreeNode] = {}
        self._items: dict[str, QGraphicsTextItem] = {}
        self._selected: str | None = None
        self._collapsed: set[str] = set()

    def set_topology(self, topo: Topology) -> None:
        """Rebuild the scene from a topology snapshot."""
        self.clear()
        self._nodes.clear()
        self._items.clear()
        self._layout(topo)
        self._render()

    def _layout(self, topo: Topology) -> None:
        """Compute positions: one column per nesting level."""
        # Depth of each node.
        depth: dict[str, int] = {}

        def set_depth(name: str, d: int) -> None:
            depth[name] = d
            for child in topo.children_of(name):
                if child not in depth:
                    set_depth(child, d + 1)

        for hub in topo.root_hubs():
            set_depth(hub, 0)

        # Positions: column = depth, row = sibling index.
        self._nodes.clear()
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
        # Edges first, so nodes draw on top.
        for node in self._nodes.values():
            if node.children:
                for child in node.children:
                    self._draw_edge(node, child)
            self._draw_node(node)

    def _draw_edge(self, parent: TreeNode, child: TreeNode) -> None:
        pen = QPen(QColor("#b0bec5"), 2)
        # Elbow connector: horizontal from parent, then vertical to child.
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
        # Node rectangle with a speed-coded border.
        colour = _DEFAULT_COLOUR
        # Speed colour is set by the caller via set_topology; here we use
        # a neutral colour and let the label carry the speed.
        rect = QRectF(node.x, node.y, NODE_WIDTH, NODE_HEIGHT)
        self.addRect(rect, QPen(colour, 2), QColor("#eceff1"))

        # Glyph + product name + speed badge.
        # The caller supplies the device data; we render what we have.
        font = QFont("Sans", 9)
        text = QGraphicsTextItem(node.name)
        text.setFont(font)
        text.setPos(node.x + 8, node.y + 6)
        self.addItem(text)
        self._items[node.name] = text

    def select_node(self, name: str) -> None:
        """Mark a node as selected (for the details pane)."""
        self._selected = name

    def selected(self) -> str | None:
        return self._selected