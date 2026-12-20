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
from PySide6.QtCore import Qt, QPointF, QRectF, QSize, Signal

from . import icons as iconset
from .model import speed_colour, speed_label, usb_type_label

# ---------------------------------------------------------------------------
# Layout constants
# ---------------------------------------------------------------------------

NODE_W = 200
NODE_H = 48
H_GAP = 90  # horizontal gap between a node and its children
V_GAP = 14  # vertical gap between sibling subtrees


def _elide(fm: QFontMetricsF, text: str, width: float) -> str:
    return fm.elidedText(text, Qt.ElideRight, width)


# Icon gutter inside the card: the icon sits left of the text.
ICON_SIZE = 20
ICON_MARGIN = 10
ICON_GAP = 8


class NodeItem(QGraphicsItem):
    """A rounded card showing one device.

    The left accent bar is the link speed, using the same colour as the
    details-pane speed badge. The icon is the device kind, the same icon
    the tree view shows for the same device.
    """

    def __init__(self, name: str, dev, is_root: bool = False):
        super().__init__()
        self._name = name
        self._dev = dev
        self._rect = QRectF(0, 0, NODE_W, NODE_H)

        # Accent = link speed, so the colour means the same thing here
        # as it does in the details pane.
        self._accent = QColor(speed_colour(dev.speed))

        # Icon = device kind, matching the tree view.
        self._icon_stem = ("router" if is_root
                           else iconset.stem_for(dev.kind))

        title = dev.product or name
        sub = dev.name
        label = speed_label(dev.speed)
        if label:
            sub = f"{dev.name} · {label}"
        self._title = title
        self._sub = sub
        self._type = usb_type_label(dev.usb_type)
        # Whether this node is the selected device. Selection is set by
        # the window, so clicking a graph node and picking a tree row
        # light up the same node.
        self._selected = False

        self._title_font = QFont()
        self._title_font.setPointSize(10)
        self._title_font.setBold(True)
        self._sub_font = QFont()
        self._sub_font.setPointSize(8)

    def boundingRect(self) -> QRectF:
        return self._rect

    def set_selected(self, selected: bool) -> None:
        """Show or hide the selection ring, repainting only on change."""
        if self._selected != selected:
            self._selected = selected
            self.update()

    def paint(self, painter, option, widget=None):
        from PySide6.QtWidgets import QApplication

        pal = QApplication.palette()
        window = pal.color(pal.ColorRole.Window)
        text = pal.color(pal.ColorRole.WindowText)

        # Card body: contrast against the window behind it.
        if window.lightness() < 160:
            bg = window.lighter(160)
            border = window.lighter(240)
        else:
            bg = window.darker(130)
            border = window.darker(180)

        painter.setPen(QPen(border, 1.5))
        painter.setBrush(bg)
        painter.drawRoundedRect(self._rect, 8, 8)

        # Speed accent strip on the left edge.
        painter.setPen(Qt.NoPen)
        painter.setBrush(self._accent)
        painter.drawRoundedRect(QRectF(0, 0, 5, NODE_H), 2, 2)

        # Selection ring, drawn over the card border but under the
        # text, so the label stays readable. It reuses the accent
        # colour: the ring means "this is the selected device", not
        # "this is a particular speed".
        if self._selected:
            ring = QColor(self._accent)
            ring = ring.lighter(120) if window.lightness() < 160 \
                else ring.darker(110)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(QPen(ring, 2.5))
            painter.drawRoundedRect(self._rect.adjusted(1.25, 1.25,
                                                       -1.25, -1.25), 8, 8)

        # Kind icon, vertically centred in the gutter. Rendered in the
        # theme's text colour so the glyph stays legible on a dark
        # theme, where the black originals would vanish.
        x_icon = 5 + ICON_MARGIN
        y_icon = (NODE_H - ICON_SIZE) / 2
        glyph = _tinted_icon(self._icon_stem, ICON_SIZE, text)
        if not glyph.isNull():
            painter.drawPixmap(int(x_icon), int(y_icon), glyph)

        # Text, right of the icon gutter.
        x = x_icon + ICON_SIZE + ICON_GAP
        w = NODE_W - x - 8
        painter.setPen(text)
        fm_t = QFontMetricsF(self._title_font)
        fm_s = QFontMetricsF(self._sub_font)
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


# Tinted glyphs, keyed by (icon stem, pixel size, colour name). Keyed
# on the stem rather than on a QPixmap identity: a recycled pixmap id
# would silently return the wrong cached image.
_GLYPH_CACHE: dict[tuple, object] = {}


def _tinted_icon(stem: str, size: int, colour: QColor):
    """A monochrome glyph in `colour`, cached per (stem, size, colour).

    The bundled icons are single-colour glyphs. Painting them in the
    theme's text colour keeps them legible on a dark theme, where the
    black originals would vanish.
    """
    from PySide6.QtGui import QPixmap

    key = (stem, size, colour.name())
    hit = _GLYPH_CACHE.get(key)
    if hit is not None:
        return hit

    icon = iconset.icon(stem)
    src = icon.pixmap(QSize(size, size))
    if src.isNull():
        _GLYPH_CACHE[key] = src
        return src

    out = QPixmap(src.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.setCompositionMode(QPainter.CompositionMode_Source)
    p.drawPixmap(0, 0, src)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    p.fillRect(out.rect(), colour)
    p.end()

    _GLYPH_CACHE[key] = out
    return out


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
        # name -> the card drawn for it, so a selection can be lit up.
        self._nodes: dict[str, NodeItem] = {}
        # Which device is selected, if any. Kept so a rescan can put the
        # highlight back on the same device instead of losing it.
        self._selected_name: str | None = None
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
        self._nodes = {}
        if not topology or not topology.devices:
            # Nothing is drawn, so nothing can be selected either.
            self._selected_name = None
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
            # A "usbN" node is a motherboard controller, not a device.
            item = NodeItem(name, dev, is_root=name.startswith("usb"))
            item.setPos(pos)
            # Nodes must be on top of the edges and selectable.
            item.setZValue(1)
            item.setFlags(QGraphicsItem.ItemIsSelectable)
            item.setData(0, name)
            self._scene.addItem(item)
            self._nodes[name] = item
            # Record an explicit hit box: itemAt() depends on the view's
            # transform state and misses nodes, so we do our own test.
            self._hit_boxes.append((QRectF(pos.x(), pos.y(), NODE_W, NODE_H), name))

        # A rescan rebuilt the scene from scratch. Put the selection
        # ring back if that device is still plugged in; a device that
        # is gone is genuinely gone, so the selection goes with it.
        # (This differs from set_selected(), which ignores a name it
        # cannot honour: a rescan is an authoritative topology change,
        # not a stale request.)
        if self._selected_name is not None \
                and self._selected_name not in self._nodes:
            self._selected_name = None
        self.set_selected(self._selected_name)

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

    # -- selection ----------------------------------------------------------

    def set_selected(self, name: str | None) -> None:
        """Highlight the card for `name`, clearing every other card.

        `None` clears the highlight. A name that is not in the current
        topology is ignored: the request cannot be honoured, and the
        highlight that is already on screen is still correct, so it is
        left alone rather than cleared on our best guess.
        """
        if name is not None and name not in self._nodes:
            return
        self._selected_name = name
        for node_name, item in self._nodes.items():
            item.set_selected(node_name == name)

    def selected_device(self) -> str | None:
        """The device the highlight is currently on, if any."""
        return self._selected_name

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            name = self._node_at(event.position().toPoint())
            if name is not None:
                # Light the card up now, rather than waiting for the
                # click to travel to the tree and back.
                self.set_selected(name)
                self.device_clicked.emit(name)
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        # Dragging the view counts as the user taking control of it.
        if event.buttons() and not self._user_moved_view:
            self._user_moved_view = True
        super().mouseMoveEvent(event)