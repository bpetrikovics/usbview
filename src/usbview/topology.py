"""Read the USB topology from /sys/bus/usb/devices/.

Pure Python, no Qt, no libusb: unit-testable without a display.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from .model import Topology, UsbDevice, derive_kind, derive_usb_type

# sysfs directory names that are NOT devices:
#   - contains a colon  -> interface (e.g. "1-3:1.0")
#   - starts with "usb" -> root hub (e.g. "usb1")
_INTERFACE_RE = re.compile(r":")
_ROOT_HUB_RE = re.compile(r"^usb\d+$")


def is_device_entry(name: str) -> bool:
    """True when a sysfs name is a device/hub, not an interface."""
    if _INTERFACE_RE.search(name):
        return False
    if _ROOT_HUB_RE.match(name):
        return True
    # "N-x" or "N-x.y.z" are devices
    return bool(re.match(r"^\d+-\d+(\.\d+)*$", name))


def parent_of(name: str, busnum: int | None) -> str | None:
    """Derive the parent device name per SPEC 3.3.

    "usbN"        -> None (it is a root hub)
    "N-x"        -> "usbN"          (top-level device on bus N)
    "N-x.y.z"    -> "N-x.y"         (child of the hub at N-x.y)
    """
    if _ROOT_HUB_RE.match(name):
        return None
    if "." in name:
        return name.rsplit(".", 1)[0]
    # Top-level device: parent is the root hub of its bus.
    if busnum is not None:
        return f"usb{busnum}"
    return None


def _read(path: Path) -> str | None:
    """Read a sysfs attribute, returning None when absent or unreadable."""
    try:
        value = path.read_text().strip()
    except (OSError, UnicodeDecodeError):
        return None
    return value if value else None


def _read_driver(dev_dir: Path, devices_dir: Path) -> str | None:
    """Bound kernel driver, from the first interface's driver symlink.

    The device-level driver symlink always points to "usb" (the USB
    core bus driver). The real function drivers (btusb, hub, usb-storage,
    xhci_hcd, r8152, ...) are bound at the interface level, at the
    sibling sysfs path "<dev>:<n>". Prefer that; fall back to the
    device-level driver when no interface driver is available.
    """
    # Look for interface entries "<name>:<n>" in the devices directory.
    prefix = dev_dir.name + ":"
    # Find the first interface with a driver link.
    for entry in sorted(os.listdir(devices_dir)):
        if not entry.startswith(prefix):
            continue
        # Check if it's an interface (has a colon after the prefix).
        if ":" in entry[len(prefix):]:
            continue
        iface_dir = devices_dir / entry
        link = iface_dir / "driver"
        try:
            return os.path.basename(os.readlink(link))
        except OSError:
            continue
    # Fallback: device-level driver (always "usb" for most devices).
    link = dev_dir / "driver"
    try:
        return os.path.basename(os.readlink(link))
    except OSError:
        return None


def _read_interfaces(dev_dir: Path) -> list[tuple[str, str, str]]:
    """Interface class triplets for a device, for kind derivation."""
    triplets: list[tuple[str, str, str]] = []
    for entry in sorted(os.listdir(dev_dir)):
        if not entry.startswith(("ep_",)):
            continue
    # Interfaces are sibling sysfs dirs "<dev>:<n>"; collect from the
    # parent listing instead of inside the device dir.
    return triplets


def scan_devices(devices_dir: Path) -> Topology:
    """Scan a sysfs devices directory and return the Topology."""
    topo = Topology()
    devices_dir = Path(devices_dir)

    if not devices_dir.is_dir():
        raise NotADirectoryError(f"not a sysfs devices dir: {devices_dir}")

    entries = sorted(os.listdir(devices_dir))

    # First pass: identify device entries and their raw attributes.
    raw: dict[str, dict[str, str | None]] = {}
    for name in entries:
        if not is_device_entry(name):
            continue
        dev_dir = devices_dir / name
        raw[name] = {
            "busnum": _read(dev_dir / "busnum"),
            "product": _read(dev_dir / "product"),
            "manufacturer": _read(dev_dir / "manufacturer"),
            "idVendor": _read(dev_dir / "idVendor"),
            "idProduct": _read(dev_dir / "idProduct"),
            "speed": _read(dev_dir / "speed"),
            "bcdUSB": _read(dev_dir / "bcdUSB"),
            "bDeviceClass": _read(dev_dir / "bDeviceClass"),
            "bDeviceSubClass": _read(dev_dir / "bDeviceSubClass"),
            "bDeviceProtocol": _read(dev_dir / "bDeviceProtocol"),
            "bMaxPower": _read(dev_dir / "bMaxPower"),
            "devnum": _read(dev_dir / "devnum"),
            "removable": _read(dev_dir / "removable"),
            "port": _read(dev_dir / "port"),
            "authorized": _read(dev_dir / "authorized"),
            "serial": _read(dev_dir / "serial"),
        }

    # Second pass: build devices, resolve parents, detect orphans.
    for name, attrs in raw.items():
        busnum = None
        if attrs["busnum"] is not None:
            try:
                busnum = int(attrs["busnum"])
            except ValueError:
                busnum = None

        parent = parent_of(name, busnum)
        if parent is not None and parent not in raw:
            # Parent missing: record as orphan, still keep the device.
            topo.orphans.append(name)

        speed = None
        if attrs["speed"] is not None:
            try:
                speed = float(attrs["speed"])
            except ValueError:
                speed = None

        devnum = None
        if attrs["devnum"] is not None:
            try:
                devnum = int(attrs["devnum"])
            except ValueError:
                devnum = None

        topo.devices[name] = UsbDevice(
            name=name,
            parent=parent,
            busnum=busnum,
            product=attrs["product"],
            manufacturer=attrs["manufacturer"],
            id_vendor=attrs["idVendor"],
            id_product=attrs["idProduct"],
            speed=speed,
            bcd_usb=attrs["bcdUSB"],
            device_class=attrs["bDeviceClass"],
            device_subclass=attrs["bDeviceSubClass"],
            device_protocol=attrs["bDeviceProtocol"],
            max_power=attrs["bMaxPower"],
            devnum=devnum,
            removable=attrs["removable"],
            port=attrs["port"],
            driver=_read_driver(devices_dir / name, devices_dir),
            authorized=attrs["authorized"],
            serial=attrs["serial"],
        )

    # Third pass: derived indicators.
    for name, dev in topo.devices.items():
        dev.usb_type = derive_usb_type(dev.speed, dev.bcd_usb)
        dev.kind = derive_kind(_interface_triplets(devices_dir, name))

    return topo


def _interface_triplets(devices_dir: Path, dev_name: str) -> list[tuple[str, str, str]]:
    """Collect interface class triplets for a device from sysfs."""
    triplets: list[tuple[str, str, str]] = []
    prefix = dev_name + ":"
    for entry in sorted(os.listdir(devices_dir)):
        if not entry.startswith(prefix):
            continue
        iface_dir = devices_dir / entry
        cls = _read(iface_dir / "bInterfaceClass")
        sub = _read(iface_dir / "bInterfaceSubClass")
        proto = _read(iface_dir / "bInterfaceProtocol")
        if cls is not None:
            triplets.append((cls, sub or "00", proto or "00"))
    return triplets