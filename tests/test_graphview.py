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


def test_rescan_timer_is_created_and_started(qapp):
    """The periodic rescan safety net must exist and be running.

    inotify on sysfs does not deliver hotplug events, so a periodic
    rescan is the only thing that notices a newly plugged device.
    """
    from usbview.app import UsbViewWindow

    window = UsbViewWindow()
    try:
        assert hasattr(window, "_rescan_timer"), "no rescan timer"
        assert window._rescan_timer.isActive(), "rescan timer not running"
        assert window._rescan_timer.interval() > 0
    finally:
        window._rescan_timer.stop()
        window.close()


def test_rescan_preserves_the_selection(qapp):
    """A periodic rescan must not lose the user's selection (FR5)."""
    from usbview.app import UsbViewWindow

    window = UsbViewWindow()
    try:
        first = window._tree.topLevelItem(0)
        window._tree.setCurrentItem(first)
        name = first.text(0)

        # Several more rebuilds, as the timer would cause.
        for _ in range(3):
            window._scan()
            qapp.processEvents()

        current = window._tree.currentItem()
        assert current is not None, "selection was lost across a rescan"
        assert current.text(0) == name, "selection changed to a different device"
    finally:
        window._rescan_timer.stop()
        window.close()


def test_selection_lights_exactly_one_card(qapp):
    """Selecting a device puts the ring on that card and only that one."""
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())

    for target in ("usb1", "1-3", "1-9.1"):
        view.set_selected(target)
        lit = [n for n, i in view._nodes.items() if i._selected]
        assert lit == [target], (target, lit)

    view.set_selected(None)
    assert not [n for n, i in view._nodes.items() if i._selected]


def test_selecting_an_unknown_device_is_ignored(qapp):
    """A name the view does not know must not clear a valid selection."""
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())
    view.set_selected("1-9.1")

    view.set_selected("no-such-device")
    assert view.selected_device() == "1-9.1"
    assert [n for n, i in view._nodes.items() if i._selected] == ["1-9.1"]


def test_rescan_keeps_the_selection_ring(qapp):
    """A live rescan must not lose the selection (FR5)."""
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())
    view.set_selected("1-9.1")

    # The device is still present after the rescan.
    view.build_topology(_sample_topology())
    assert view.selected_device() == "1-9.1"
    assert [n for n, i in view._nodes.items() if i._selected] == ["1-9.1"]


def test_rescan_clears_the_selection_when_the_device_is_gone(qapp):
    """An unplugged device must not leave a ring pointing at nothing."""
    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())
    view.set_selected("1-9.1")

    # Only the root hub is left: 1-9.1 was unplugged.
    only_root = Topology()
    only_root.devices["usb1"] = _device("usb1", None)
    view.build_topology(only_root)

    assert view.selected_device() is None
    assert not [n for n, i in view._nodes.items() if i._selected]


def test_accent_colour_comes_from_the_speed(qapp):
    """The accent bar encodes link speed, not device kind.

    It must match the details-pane speed badge, so the same speed
    reads as the same colour in both places.
    """
    from usbview.model import speed_colour

    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())

    for item in view.scene().items():
        if not hasattr(item, "_accent"):
            continue
        assert item._accent.name() == speed_colour(item._dev.speed)


def test_nodes_get_the_kind_icon(qapp):
    """A node shows the same icon the tree shows for that device."""
    from usbview import icons as iconset

    view = TopologyGraphView()
    view.resize(800, 600)
    view.show()
    qapp.processEvents()
    view.build_topology(_sample_topology())

    nodes = [i for i in view.scene().items() if hasattr(i, "_icon_stem")]
    assert nodes, "no nodes were built"
    for item in nodes:
        expected = ("router" if item._name.startswith("usb")
                    else iconset.stem_for(item._dev.kind))
        assert item._icon_stem == expected, item._name


def test_every_bundled_icon_renders(qapp):
    """A missing icon file would leave a node without a glyph."""
    from usbview import icons as iconset
    from PySide6.QtCore import QSize

    for kind in ("hub", "keyboard", "mouse", "HID input device", "wireless",
                 "audio", "mass storage", "image", "vendor-specific", None):
        pm = iconset.kind_icon(kind).pixmap(QSize(20, 20))
        assert not pm.isNull(), f"no icon for kind {kind!r}"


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