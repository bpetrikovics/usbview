"""Documentation for usbview."""

# Running usbview

## From source

```sh
uv sync
uv run usbview
```

## As an installed tool

```sh
uv tool install .
usbview
```

## Configuration

Config lives at `$XDG_CONFIG_HOME/usbview/config.json`. Defaults:

```json
{
  "debounce_ms": 200,
  "max_debounce_ms": 1000,
  "show_legend": true
}
```

## Why sysfs, not libusb?

usbview reads `/sys/bus/usb/devices/` directly — no libusb, no root, no
packet capture. The kernel's own view of the USB bus is the most reliable
source, and it's available without any external dependencies.

## Plasma theme caveat

usbview uses PySide6 with bundled Qt 6.12, so it won't automatically
inherit the Plasma theme. If you want a themed look, set
`QT_QPA_PLATFORMTHEME=gtk3` or use a system Qt build.