# usbview

A graphical USB bus topology viewer for Linux, built with Qt (PySide6).

Shows the live USB device tree (root hubs, hubs and devices) as a tree and as
a graph, with per-device details. It only reads sysfs: no root, no libusb, and
no control over devices.

Disclaimer: the code was written by Qwen4 35b a3b, as a harness/model test.

## Requirements

- Linux
- Python 3.10 or newer
- [uv](https://docs.astral.sh/uv/)
- A graphical session (X11 or Wayland)

PySide6 is installed by uv, but Qt also needs some system libraries. Desktop
distributions usually have them. On a minimal Debian 12 system (under WSL2),
these were missing:

```sh
sudo apt install libgl1 libegl1 libdbus-1-3 libxkbcommon0 libxkbcommon-x11-0 \
  libx11-xcb1 libxcb-cursor0 libxcb-icccm4 libxcb-image0 libxcb-keysyms1 \
  libxcb-randr0 libxcb-render0 libxcb-render-util0 libxcb-shape0 libxcb-shm0 \
  libxcb-sync1 libxcb-util1 libxcb-xfixes0 libxcb-xkb1 \
  libwayland-client0 libwayland-cursor0
```

Under WSL2, expect to see only the virtual root hubs unless you attach USB
devices to the VM, for example with
[usbipd-win](https://github.com/dorssel/usbipd-win).

## Run

From a checkout:

```sh
uv run usbview
```

Or install it as a standalone command:

```sh
uv tool install .
usbview
```

## Using it

The window has two views on the left and a details pane on the right.
Selecting a device in either view selects it in both.

### Tree View

Each row shows the sysfs name (such as `1-9.1`), product string, negotiated
speed and USB version, where available. Hover over a row for a tooltip with
more attributes.

### Graph View

A left-to-right diagram with one card per device. The stripe on the left of
each card is colour-coded by link speed. Drag to pan and use the mouse wheel
to zoom. The graph fits itself to the window until you pan or zoom.

### Details pane

Shows what sysfs reports for the selected device: connection (sysfs name),
product, manufacturer, VID:PID, serial, USB spec version, class, maximum
requested power, driver, authorization status, and whether the device can be
removed from the machine. Rows with no data are left out.

### Icons

| Device | Icon |
|---|---|
| Root hub (`usbN`) | router |
| Hub | USB port |
| Keyboard, other HID input devices | keyboard |
| Mouse | mouse |
| Wireless | Wi-Fi |
| Audio | speaker |
| Mass storage, imaging | database |
| Anything else | USB |

The icon comes from the device's interface classes. The product string is
always shown as the device reports it.

### Live updates

The device list is rescanned every 2 seconds, and also when inotify reports a
change in sysfs. The status bar shows the device count and the number of
orphans (devices whose parent hub is missing).

## Development

```sh
uv sync
QT_QPA_PLATFORM=offscreen uv run pytest
```

The system libraries listed above are needed to run the whole test suite.

Source is in `src/usbview/`:

| Module | Contents |
|---|---|
| `app.py` | Main window, tree view, rescan wiring |
| `graphview.py` | Graph view |
| `detailpane.py` | Details pane |
| `topology.py` | sysfs scan (no Qt) |
| `model.py` | Device model and derived values (no Qt) |
| `watcher.py` | inotify watcher |
| `icons.py` | Device kind to icon mapping |
| `diff.py` | Snapshot diffing, currently used only by tests |

[SPEC.md](SPEC.md) is the original design document. The application does not
implement all of it.

## License

[Apache 2.0](LICENSE). The bundled icons are from
[Material Design Icons](https://pictogrammers.com/library/mdi/).
