"""Unit tests for the pure-Python topology layer (SPEC 3.3, 3.5)."""

import pytest

from usbview.model import derive_kind, derive_usb_type
from usbview.topology import is_device_entry, parent_of

from fixtures.live_sysfs import (
    DEVICE_ENTRIES,
    INTERFACE_ENTRIES,
    PARENT_CASES,
)


# ---------------------------------------------------------------------------
# Entry classification (SPEC 3.2): colon = interface, "usbN" = root hub
# ---------------------------------------------------------------------------

def test_interface_entries_are_not_devices():
    for name in INTERFACE_ENTRIES:
        assert not is_device_entry(name), name


def test_device_entries_are_devices():
    for name in DEVICE_ENTRIES:
        assert is_device_entry(name), name


# ---------------------------------------------------------------------------
# Parent derivation (SPEC 3.3)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,busnum,expected", PARENT_CASES)
def test_parent_derivation(name, busnum, expected):
    assert parent_of(name, busnum) == expected


def test_root_hub_has_no_parent():
    assert parent_of("usb1", 1) is None
    assert parent_of("usb4", 4) is None


def test_top_level_device_parent_is_root_hub():
    assert parent_of("1-3", 1) == "usb1"
    assert parent_of("3-3", 3) == "usb3"


def test_child_of_hub_parent_is_hub():
    assert parent_of("1-9.1", None) == "1-9"
    assert parent_of("4-3.2", None) == "4-3"


def test_top_level_device_without_busnum_has_no_parent():
    # Cannot place a top-level device without knowing its bus.
    assert parent_of("1-3", None) is None


# ---------------------------------------------------------------------------
# Derived USB type (SPEC 3.5)
# ---------------------------------------------------------------------------

def test_usb_type_from_speed():
    assert derive_usb_type(1.5, None) == "USB 1.1 (Low)"
    assert derive_usb_type(12, None) == "USB 1.1 (Full)"
    assert derive_usb_type(480, None) == "USB 2.0"
    assert derive_usb_type(5000, None) == "USB 3.0"
    assert derive_usb_type(10000, None) == "USB 3.1"
    assert derive_usb_type(20000, None) == "USB 3.2"


def test_usb_type_from_bcd_usb_when_no_speed():
    assert derive_usb_type(None, "0x0300") == "USB 3.0"
    assert derive_usb_type(None, "0x0310") == "USB 3.1"
    assert derive_usb_type(None, "0x0200") == "USB 2.0"


def test_usb_type_unknown_speed_is_none():
    assert derive_usb_type(999, None) is None
    assert derive_usb_type(None, None) is None


# ---------------------------------------------------------------------------
# Derived device kind (SPEC 3.5, FR15)
# ---------------------------------------------------------------------------

def test_kind_hub():
    assert derive_kind([("09", "00", "00")]) == "hub"


def test_kind_wireless():
    assert derive_kind([("e0", "01", "01")]) == "wireless"


def test_kind_keyboard():
    assert derive_kind([("03", "01", "01"), ("03", "01", "02")]) == "keyboard"


def test_kind_mouse():
    assert derive_kind([("03", "01", "02")]) == "mouse"


def test_kind_hid_input():
    assert derive_kind([("03", "00", "00")]) == "HID input device"


def test_kind_audio():
    assert derive_kind([("0e", "01", "00")]) == "audio"


def test_kind_mass_storage():
    assert derive_kind([("08", "06", "50")]) == "mass storage"


def test_kind_does_not_depend_on_interface_order():
    # A keyboard whose vendor-specific interface happens to be
    # reported first must still be a keyboard, not "vendor-specific".
    keyboard = [("03", "01", "01")]
    vendor = [("ff", "00", "00")]
    assert derive_kind(keyboard + vendor) == "keyboard"
    assert derive_kind(vendor + keyboard) == "keyboard"


def test_kind_prefers_the_most_specific_match():
    # Whichever order sysfs reports them in, the specific kind wins.
    assert derive_kind([("09", "00", "00"), ("08", "06", "50")]) == "hub"
    assert derive_kind([("08", "06", "50"), ("09", "00", "00")]) == "hub"


def test_kind_vendor_specific_is_last_resort():
    # "vendor-specific" only stands when nothing else matched.
    assert derive_kind([("ff", "00", "00")]) == "vendor-specific"
    assert derive_kind([("aa", "bb", "cc"), ("ff", "00", "00")]) \
        == "vendor-specific"


def test_speed_label_matches_between_panes():
    from usbview.model import speed_label
    # Both panes render the same speed the same way.
    assert speed_label(480) == "480 Mbit/s"
    assert speed_label(5000) == "5 Gbit/s"
    assert speed_label(10000) == "10 Gbit/s"
    # An off-table speed still renders rather than being dropped.
    assert speed_label(110) == "110 Mbit/s"
    assert speed_label(None) is None


def test_generation_label_is_none_for_unknown_speed():
    # The details pane used to print "USB unknown generation".
    from usbview.detailpane import _generation_label
    assert _generation_label(480) == "USB 2.0 High-Speed"
    assert _generation_label(110) is None
    assert _generation_label(None) is None

def test_usb_spec_is_read_from_the_version_attribute(tmp_path):
    from usbview.topology import scan_devices

    (tmp_path / "usb1").mkdir()
    (tmp_path / "usb1" / "version").write_text(" 3.20\n")

    dev = scan_devices(tmp_path).devices["usb1"]

    assert dev.bcd_usb == "3.20"
    assert dev.usb_type == "USB 3.2"
