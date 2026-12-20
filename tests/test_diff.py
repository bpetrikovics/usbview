"""Unit tests for the diff/refresh layer (SPEC 6.2, FR5, FR6)."""

from usbview.model import Topology, UsbDevice
from usbview.diff import affected_subtree, diff_snapshots


def _dev(name, parent=None, **kw):
    base = dict(
        name=name, parent=parent, busnum=None, product=None,
        manufacturer=None, id_vendor=None, id_product=None,
        speed=None, bcd_usb=None, device_class=None,
        device_subclass=None, device_protocol=None, max_power=None,
        devnum=None, removable=None, port=None, driver=None,
        authorized=None, serial=None,
    )
    base.update(kw)
    return UsbDevice(**base)


def _topo(*devs):
    t = Topology()
    for d in devs:
        t.devices[d.name] = d
    return t


# ---------------------------------------------------------------------------
# Added / removed detection
# ---------------------------------------------------------------------------

def test_added_device_detected():
    before = _topo(_dev("usb1"))
    after = _topo(_dev("usb1"), _dev("1-3", "usb1"))
    delta = diff_snapshots(before, after)
    assert delta.added == ["1-3"]
    assert delta.removed == []
    assert delta.changed == []


def test_removed_device_detected():
    before = _topo(_dev("usb1"), _dev("1-3", "usb1"))
    after = _topo(_dev("usb1"))
    delta = diff_snapshots(before, after)
    assert delta.removed == ["1-3"]
    assert delta.added == []


def test_no_change_is_empty_delta():
    before = _topo(_dev("usb1"), _dev("1-3", "usb1"))
    after = _topo(_dev("usb1"), _dev("1-3", "usb1"))
    delta = diff_snapshots(before, after)
    assert delta.is_empty()


# ---------------------------------------------------------------------------
# Changed detection
# ---------------------------------------------------------------------------

def test_changed_speed_detected():
    before = _topo(_dev("1-3", "usb1", speed=12))
    after = _topo(_dev("1-3", "usb1", speed=480))
    delta = diff_snapshots(before, after)
    assert delta.changed == ["1-3"]
    assert delta.added == [] and delta.removed == []


def test_changed_product_detected():
    before = _topo(_dev("1-3", "usb1", product="old"))
    after = _topo(_dev("1-3", "usb1", product="new"))
    delta = diff_snapshots(before, after)
    assert delta.changed == ["1-3"]


# ---------------------------------------------------------------------------
# Subtree removal (FR6): removing a hub removes its whole subtree
# ---------------------------------------------------------------------------

def test_removing_hub_affects_subtree():
    before = _topo(
        _dev("usb1"),
        _dev("1-9", "usb1"),
        _dev("1-9.1", "1-9"),
        _dev("1-9.4", "1-9"),
    )
    after = _topo(_dev("usb1"))
    delta = diff_snapshots(before, after)
    assert delta.removed == ["1-9", "1-9.1", "1-9.4"]
    affected = affected_subtree(delta, before)
    # Removing a hub removes its subtree; the parent hub (usb1) survives
    # and is not part of the affected set.
    assert affected == {"1-9", "1-9.1", "1-9.4"}


def test_changing_hub_marks_subtree_for_repaint():
    before = _topo(
        _dev("usb1"),
        _dev("1-9", "usb1", speed=12),
        _dev("1-9.1", "1-9"),
    )
    after = _topo(
        _dev("usb1"),
        _dev("1-9", "usb1", speed=480),
        _dev("1-9.1", "1-9"),
    )
    delta = diff_snapshots(before, after)
    assert delta.changed == ["1-9"]
    affected = affected_subtree(delta, before)
    assert "1-9.1" in affected  # subtree repainted even if unchanged


# ---------------------------------------------------------------------------
# Empty topology is valid (FR9)
# ---------------------------------------------------------------------------

def test_empty_to_empty_is_empty_delta():
    delta = diff_snapshots(Topology(), Topology())
    assert delta.is_empty()


def test_populated_to_empty_removes_everything():
    before = _topo(_dev("usb1"), _dev("1-3", "usb1"))
    after = Topology()
    delta = diff_snapshots(before, after)
    assert delta.removed == ["1-3", "usb1"]