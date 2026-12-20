"""Interactive graph view of the USB topology.

Renders the device forest as a left-to-right tree: each device is a
card, each bus a connection line. Palette-derived colours so the view
follows the system theme. Clicking a node selects that device.
"""

from __future__ import annotations

import math

from PySide6.QtWidgets import (
    QGraphicsView,
    QGraphicsScene,
    QGraphicsItem,
)
from PySide6.QtGui import QPainter, QColor, QPen, QFont, QFontMetricsF, QPainterPath
from PySide6.QtCore import Qt, QPointF, QRectF, Signal

# ---------------------------------------------------------------------------
# Layout constants
# ---------------------------------------------------------------------------

NODE_W = 200
NODE_H = 48
H_GAP = 90  # horizontal gap between a node and its children
V_GAP = 14  # vertical gap between sibling subtrees


def _elide(fm: QFontMetricsF, text: str, width: float) -> str:
    return fm.elidedText(text, Qt.ElideRight, width)


class NodeItem(QGraphicsItem):
    """A rounded card showing one device, with a kind accent colour."""

    def __init__(self, name: str, dev, accent: QColor):
        super().__init__()
        self._name = name
        self._dev = dev
        self._accent = accent
        self._rect = QRectF(0, 0, NODE_W, NODE_H)

        title = dev.product or name
        sub = dev.name
        if dev.speed is not None:
            if dev.speed >= 1000:
                speed = f"{dev.speed / 1000:g} Gbit/s"
            else:
                speed = f"{dev.speed:g} Mbit/s"
            sub = f"{dev.name} · {speed}"
        self._title = title
        self._sub = sub

        self._title_font = QFont()
        self._title_font.setPointSize(10)
        self._title_font.setBold(True)
        self._sub_font = QFont()
        self._sub_font.setPointSize(8)

    def boundingRect(self) -> QRectF:
        return self._rect

    def paint(self, painter, option, widget=None):
        from PySide6.QtWidgets import QApplication

        pal = QApplication.palette()
        window = pal.color(pal.ColorRole.Window)
        text = pal.color(pal.ColorRole.WindowText)

        # Card body: use a contrasting background that stands out
        # Detect dark theme by checking if window is darker than mid-gray
        is_dark = window.lightness() < 160  # More lenient threshold
        if is_dark:
            # Dark theme: use a noticeably lighter background
            bg = window.lighter(160)
            border = window.lighter(240)
        else:
            # Light theme: use a slightly darker background
            bg = window.darker(130)
            border = window.darker(180)
        
        painter.setPen(QPen(border, 1.5))
        painter.setBrush(bg)
        painter.drawRoundedRect(self._rect, 8, 8)

        # Kind accent strip on the left edge
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._accent)
        painter.drawRoundedRect(QRectF(0, 0, 5, NODE_H), 2, 2)

        # Text
        painter.setPen(text)
        fm_t = QFontMetricsF(self._title_font)
        fm_s = QFontMetricsF(self._sub_font)
        x = 14
        w = NODE_W - x - 8
        painter.setFont(self._title_font)
        painter.drawText(
            QRectF(x, 7, w, fm_t.height()),
            Qt.AlignLeft | Qt.AlignVCenter,
            _elide(fm_t, self._title, w),
        )
        painter.setFont(self._sub_font)
        painter.setPen(text.darker(130))
        painter.drawText(
            QRectF(x, 7 + fm_t.height(), w, fm_s.height()),
            Qt.AlignLeft | Qt.AlignVCenter,
            _elide(fm_s, self._sub, w),
        )


def _accent_for(name: str, dev, pal) -> QColor:
    """Accent colour for a node: blue for controllers, kind colour else."""
    if name.startswith("usb"):
        return QColor(66, 133, 244)  # blue: root hub / controller
    kind = dev.kind or ""
    if kind == "wireless":
        return QColor(52, 168, 83)
    if kind == "mass storage":
        return QColor(244, 180, 0)
    if kind in ("keyboard", "HID input device"):
        return QColor(66, 133, 244)
    if kind == "audio":
        return QColor(161, 102, 229)
    if kind == "image":
        return QColor(234, 67, 53)
    return pal.color(pal.ColorRole.Mid).darker(110)


class TopologyGraphView(QGraphicsView):
    """Left-to-right tree of the USB device forest."""

    device_clicked = Signal(str)  # emits the sysfs device name

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHint(QPainter.Antialiasing)
        self.setRenderHint(QPainter.TextAntialiasing)
        self.setDragMode(QGraphicsView.ScrollHandDrag)  # Allow dragging the view
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        # name -> the device this node stands for, for explicit hit tests.
        self._hit_boxes: list[tuple[QRectF, str]] = []
        # Whether the user has ever panned or zoomed. Once they have,
        # a rescan must not yank the view back to fit-all: their place
        # is theirs, not ours (FR5: live updates must not disturb the view).
        self._user_moved_view = False

    # -- zoom with the mouse wheel -----------------------------------------

    # Zoom per wheel notch, as a multiplier. Exponential rather than
    # linear so a high-resolution wheel or trackpad (which can report
    # many notches in a single event) stays smooth instead of flying
    # off, and so the factor can never reach zero or go negative.
    ZOOM_PER_NOTCH = 1.05
    ZOOM_MIN = 0.5  # most the view may shrink in one event
    ZOOM_MAX = 2.0  # most the view may grow in one event

    def wheelEvent(self, event):
        self._user_moved_view = True
        delta = event.angleDelta().y()
        if not delta:
            return
        # One notch is 120 units; scale the exponent to the notch count.
        notches = delta / 120.0
        factor = self.ZOOM_PER_NOTCH ** notches
        # Clamp: a flick can deliver dozens of notches at once.
        factor = max(self.ZOOM_MIN, min(self.ZOOM_MAX, factor))
        self.scale(factor, factor)

    # -- scene construction -------------------------------------------------

    def build_topology(self, topology) -> None:
        self._scene.clear()
        # Always drop the hit boxes, even when there is nothing to draw:
        # stale boxes would keep answering clicks on nodes that no
        # longer exist.
        self._hit_boxes = []
        if not topology or not topology.devices:
            return

        pal = self.palette()

        # Build the child map. A device whose parent is not in the
        # topology (or is missing) is treated as a root.
        children: dict[str | None, list[str]] = {}
        for name in topology.walk():
            dev = topology.devices[name]
            parent = dev.parent if dev.parent in topology.devices else None
            children.setdefault(parent, []).append(name)

        # Subtree height for every device, computed bottom-up by
        # processing the pre-order walk in reverse (children first).
        heights: dict[str, float] = {}
        for name in reversed(topology.walk()):
            kids = children.get(name, [])
            if not kids:
                heights[name] = NODE_H
            else:
                total = sum(heights[k] for k in kids) + V_GAP * (len(kids) - 1)
                heights[name] = max(NODE_H, total)

        # Position each node: x by depth, y centred within its subtree.
        positions: dict[str, QPointF] = {}

        def place(name: str, depth: int, y_top: float) -> None:
            positions[name] = QPointF(depth * (NODE_W + H_GAP), y_top)
            kids = children.get(name, [])
            if kids:
                # Centre the children block within this subtree's height.
                block = sum(heights[k] for k in kids) + V_GAP * (len(kids) - 1)
                y = y_top + (heights[name] - block) / 2
                for k in kids:
                    place(k, depth + 1, y)
                    y += heights[k] + V_GAP

        roots = children.get(None, [])
        y = 0.0
        for root in roots:
            place(root, 0, y)
            y += heights[root] + V_GAP * 2

        # Draw connections first and keep them behind the nodes, so a
        # click on a node never lands on an edge path instead.
        # Use a brighter line color for better contrast on dark themes.
        line_color = pal.color(pal.ColorRole.Mid)
        if line_color.lightness() < 128:
            line_color = line_color.lighter(200)  # Dark theme: use much lighter lines
        else:
            line_color = line_color.darker(120)   # Light theme: keep current behavior
        line_pen = QPen(line_color, 2.0)
        for root in roots:
            self._draw_edges(root, children, positions, line_pen)

        # Draw the nodes.
        self._hit_boxes = []
        for name, pos in positions.items():
            dev = topology.devices[name]
            item = NodeItem(name, dev, _accent_for(name, dev, pal))
            item.setPos(pos)
            # Nodes must be on top of the edges and selectable.
            item.setZValue(1)
            item.setFlags(QGraphicsItem.ItemIsSelectable)
            item.setData(0, name)
            self._scene.addItem(item)
            # Record an explicit hit box: itemAt() depends on the view's
            # transform state and misses nodes, so we do our own test.
            self._hit_boxes.append((QRectF(pos.x(), pos.y(), NODE_W, NODE_H), name))

        # Fit the whole graph into view, but only until the user has
        # moved it themselves. A rescan after that keeps their viewport.
        if not self._user_moved_view and not self._scene.itemsBoundingRect().isEmpty():
            self.fitInView(self._scene.itemsBoundingRect().adjusted(
                -20, -20, 20, 20), Qt.KeepAspectRatio)

    def _draw_edges(self, name, children, positions, line_pen) -> None:
        pos = positions[name]
        src = QPointF(pos.x() + NODE_W, pos.y() + NODE_H / 2)
        for kid in children.get(name, []):
            kpos = positions[kid]
            dst = QPointF(kpos.x(), kpos.y() + NODE_H / 2)
            # Orthogonal elbow: right, then down, then right.
            mid_x = (src.x() + dst.x()) / 2
            path = QPainterPath()
            path.moveTo(src)
            path.lineTo(QPointF(mid_x, src.y()))
            path.lineTo(QPointF(mid_x, dst.y()))
            path.lineTo(dst)
            self._scene.addPath(path, line_pen)
            self._draw_edges(kid, children, positions, line_pen)

    # -- selection ----------------------------------------------------------

    def _node_at(self, viewport_pos) -> str | None:
        """Which device node (if any) is under this viewport position?"""
        scene_pos = self.mapToScene(viewport_pos)
        # Last match wins: nodes drawn later sit on top.
        found = None
        for rect, name in self._hit_boxes:
            if rect.contains(scene_pos):
                found = name
        return found

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            name = self._node_at(event.position().toPoint())
            if name is not None:
                self.device_clicked.emit(name)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        # Dragging the view counts as the user taking control of it.
        if event.buttons() and not self._user_moved_view:
            self._user_moved_view = True
        super().mouseMoveEvent(event)