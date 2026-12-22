"""Main window tests."""

from test_graphview import _device as device

from usbview.model import Topology


def test_collapsed_branch_survives_a_rescan(qapp, monkeypatch):
    from usbview import app

    topo = Topology(devices={
        "usb1": device("usb1", None),
        "1-1": device("1-1", "usb1"),
        "1-1.1": device("1-1.1", "1-1"),
    })
    monkeypatch.setattr(app, "scan_devices", lambda _path: topo)
    window = app.UsbViewWindow()
    window._rescan_timer.stop()
    window.show()
    try:
        root = window._tree.topLevelItem(0)
        # Select a device inside the branch, then collapse the branch.
        window._tree.setCurrentItem(root.child(0).child(0))
        root.child(0).setExpanded(False)

        window._scan()
        window._scan()

        hub = window._tree.topLevelItem(0).child(0)
        assert not hub.isExpanded()
        assert window._tree.currentItem().text(0).startswith("1-1.1")

        hub.setExpanded(True)
        window._scan()
        assert window._tree.topLevelItem(0).child(0).isExpanded()
    finally:
        window.close()
