# usbview

A graphical USB bus topology viewer for Linux.

Renders the live USB device tree — controller, root hubs, hubs and devices —
as an interactive diagram, with per-device detail, speed, USB type and
fixed/removable indicators. Read-only, sysfs-only: no root, no libusb.

Disclaimer: Code was written by Qwen4 35b a3b, as a harness/model test.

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

## What the UI shows

Each tree node displays:
- **Name** — the sysfs device name (e.g. `1-9.1`)
- **Product** — the device's product string (e.g. "USB Receiver")
- **Speed** — negotiated speed in Mbit/s (e.g. "480M")
- **Type** — USB type derived from speed (e.g. "USB 2.0")
- **Removable** — "fixed" or "removable" from sysfs

The icon is derived from the device's interface class triplets:
- Hub → usb-port icon
- Keyboard → keyboard icon
- Wireless → wifi icon
- Audio → speaker icon
- Storage → database icon
- Unknown → generic USB icon

The product name is always shown verbatim; the kind icon is a hint, not a
replacement for the product name.