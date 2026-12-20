# usbview

A graphical USB bus topology viewer for Linux.

Renders the live USB device tree — controller, root hubs, hubs and devices —
as an interactive diagram, with per-device detail, speed, USB type and
fixed/removable indicators. Read-only, sysfs-only: no root, no libusb.

## Install

```sh
uv sync            # development
uv tool install .  # isolated install
```

## Run

```sh
uv run usbview
```

## Data source

`/sys/bus/usb/devices/` — the kernel's own view of the USB bus. The topology
is a strict forest (every device name resolves to an existing parent), so no
graph library is needed.