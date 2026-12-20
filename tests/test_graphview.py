"""Tests for the interactive graph view (graphview.py).

Hit-testing is covered explicitly: a click on a node must resolve to
the device the node stands for. These run headless via the offscreen
Qt platform, so they need no display.
"""

from pathlib import Path

import pytest
from PySide6.QtCore import Qt

from usbview.graphview import TopologyGraphView, NODE_W, NODE_H
from usbview.model import Topology, UsbDevice
from usbview.topology import scan_devices


def _device(name, parent=None, product=None, kind=None, speed=None):
    return UsbDevice(
        name=name, parent=parent, busnum=None, product=product,
        manufacturer=None, id_vendor=None, id_product=None,
        speed=speed, bcd_usb=None, device_class=None,
        device_subclass=None, device_protocol=None, max_power=None,
        devnum=None, removable=None, port=None, driver=None,
        authorized=None, serial=None, usb_type=None, kind=kind,
    )


def _sample_topology():
    topo = Topology()
    for name, parent in [
        ("usb1", None), ("1-3", "usb1"), ("1-6", "usb1"),
        ("1-9", "usb1"), ("1-9.1", "1-9"),
        ("usb2", None), ("2-1", "usb2"),
    ]:
        topo.devices[name] = _device(name, parent)
    return topo


def test_hit_boxes_record_every_node(qapp):
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())
    assert len(view._hit_boxes) == len(_sample_topology().devices)


def test_click_resolves_to_the_device_underneath(qapp):
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    topo = _sample_topology()
    view.build_topology(topo)

    fired = []
    view.device_clicked.connect(fired.append)

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QMouseEvent

    for rect, name in view._hit_boxes:
        centre = rect.center()
        vp = view.mapFromScene(centre)
        fired.clear()
        event = QMouseEvent(
            QMouseEvent.MouseButtonPress, vp,
            Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
        )
        view.mousePressEvent(event)
        assert fired == [name], f"click on {name!r} gave {fired}"


def _wheel(view, dy):
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QWheelEvent

    view.wheelEvent(QWheelEvent(
        QPoint(10, 10), QPoint(10, 10), QPoint(0, 0), QPoint(0, dy),
        Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False,
    ))


def test_zoom_never_goes_degenerate(qapp):
    """A trackpad flick must not collapse or invert the view.

    A linear zoom step used to reach a factor of zero on large
    angleDelta values, which made the scene vanish.
    """
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()

    for dy in (120, 1200, 3000, -120, -1200, -3000, -99999):
        before = view.transform().m11()
        _wheel(view, dy)
        after = view.transform().m11()
        # The scale must stay positive and bounded in one step.
        assert after > 0, f"scale collapsed at dy={dy}"
        assert after / before <= 2.001, f"scale exploded at dy={dy}"


def test_empty_topology_clears_hit_boxes(qapp):
    """Stale hit boxes would answer clicks on devices that are gone."""
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())
    assert view._hit_boxes

    view.build_topology(None)
    assert view._hit_boxes == []

    view.build_topology(Topology())
    assert view._hit_boxes == []


def test_rescan_preserves_a_viewport_the_user_moved(qapp):
    """A live rescan must not yank the view back to fit-all (FR5)."""
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())

    # The user takes control of the viewport.
    _wheel(view, 120)
    moved = view.transform().m11()

    # A rescan arrives with a different topology.
    wider = Topology()
    for name, parent in [("usb1", None), ("1-3", "usb1"),
                         ("1-9", "usb1"), ("1-9.1", "1-9")]:
        wider.devices[name] = _device(name, parent)
    view.build_topology(wider)

    assert view.transform().m11() == pytest.approx(moved)