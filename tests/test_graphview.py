"""Tests for the interactive graph view (graphview.py).

Hit-testing is covered explicitly: a click on a node must resolve to
the device the node stands for. These run headless via the offscreen
Qt platform, so they need no display.
"""

from pathlib import Path

import pytest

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


def test_builds_from_a_real_scan(qapp):
    """The live topology must render without error."""
    devices_dir = Path("/sys/bus/usb/devices")
    if not devices_dir.exists():
        pytest.skip("no sysfs on this host")
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(scan_devices(devices_dir))
    assert len(view._hit_boxes) > 0