# usbview — graphical USB bus viewer for Linux

A GUI utility that renders the live USB device tree as a navigable diagram,
showing controller → root hub → hub → device topology with per-device detail.
Positioned as a friendlier, KDE-native replacement for `lsusb -t` and the
unmaintained GTK `usbview`.

## 1. Goals

- G1. Show the complete USB topology as a tree: root hubs, hubs, devices.
- G2. Show per-device detail: vendor, product, VID:PID, speed, class,
      driver, bus, device number, power, USB version, serial.
- G3. Stay live: reflect plug/unplug without user action.
- G4. Require no root and no libusb — read sysfs only.
- G5. Look like a Qt/KDE application, not a foreign toolkit.
- G6. Be installable as a self-contained app via `uv`/`pipx` conventions,
      with configuration stored outside the install tree.
- G7. Tree panel on the left, details pane on the right. Tree nodes carry
      brief identifying labels (hub, mouse, etc.) plus quick indicators:
      negotiated speed, USB type, and fixed/removable status.
- G8. Distinguish internal (on-board, `fixed`) from external (`removable`)
      devices, and show `unknown` honestly when sysfs cannot tell.
- G9. Show USB type (1.1 / 2.0 / 3.x) as a badge, derived from `speed`
      and root-hub `bcdUSB`.
- G10. Provide a graphical rendering of the tree, not just a text list.
- G11. Each node shows two independent things:
      (a) a derived icon/glyph for the device kind (hub, keyboard, mouse,
          audio, wireless, storage, …), from the interface class/subclass/
          protocol triplet, with a generic glyph when no rule matches;
      (b) the product name as the displayed string, verbatim.
      The triplet never replaces the product name (see the USB Receiver
      case: triplet says HID, product says receiver).

## 2. Non-goals

- N1. No USB device control (no reset, unbind, authorization, or driver
      binding). Read-only inspection.
- N2. No raw descriptor parsing beyond what sysfs already exposes.
      sysfs is the single source of truth.
- N3. No cross-platform support beyond Linux. sysfs is a Linux interface.
- N4. No packet capture or throughput monitoring. That is a different tool
      (`usbmon`, `Wireshark`); out of scope.
- N5. No claim of true "internal vs external" detection. sysfs exposes no
      such attribute; only the `removable` flag is available. The UI shows
      `fixed` / `removable` / `unknown`, nothing more.
- N6. No inference of device kind beyond what the interface class triplet
      supports. An unrecognised triplet shows the generic glyph plus the
      product name verbatim — never a fabricated kind, and the product
      name is never overwritten by a derived kind.

## 3. Data source

### 3.1 Verified facts about the host

Confirmed on the development machine (Ubuntu 26.10, kernel with 4 xHCI
buses) rather than assumed:

| Observation | Consequence for the design |
|---|---|
| `/sys/bus/usb/devices/` holds 37 entries: 16 devices, 21 interfaces | Interfaces must be filtered out, not rendered |
| Interface names contain a colon (`1-3:1.0`) | Colon presence is the device/interface discriminator |
| `1-3:1.0` has **no `busnum`** attribute | A second, independent validity check |
| No `1-0` directory exists, though `1-0:1.0` does | Cannot rely on `1-0` as a hub |
| `usb1`…`usb4` exist as root-hub entries | Root hubs are addressable by `busnum` |
| All 16 device names resolved to an existing parent directory | The forest is closed; no orphan handling in v1 |
| inotify on `/sys/bus/usb/devices` succeeds unprivileged | Live refresh needs no root |

### 3.2 Naming scheme

```
usbN          root hub of bus N          (N == busnum)
N-x           device on bus N, port x    (top level)
N-x.y        device behind hub N-x, port y
N-x.y.z      deeper nesting             (arbitrary depth)
N-x:iface    interface of device N-x    ← not a device, excluded
```

### 3.3 Parent derivation

```
name contains ':'          → not a device, skip
name starts "usb"         → root hub; parent is none
otherwise                  → strip the last ".segment";
                             if the result has no '.', parent is "usb{busnum}"
```

Every parent is looked up, not assumed to exist. A name whose derived parent
is absent is recorded as an orphan and rendered as a detached node, so a
mid-scan unplug degrades visibly instead of crashing or silently dropping
a subtree.

### 3.4 Attributes read per device

All are optional; a missing attribute yields "unknown", never an error.

| sysfs attribute | Shown as |
|---|---|
| `product` | primary label |
| `manufacturer` | secondary label |
| `idVendor`, `idProduct` | `VID:PID`, e.g. `046d:c52b` |
| `speed` | negotiated rate in Mbit/s |
| `bcdUSB` / `version` | USB protocol version |
| `bDeviceClass`, `bDeviceSubClass`, `bDeviceProtocol` | class, decoded |
| interface `bInterfaceClass`, `bInterfaceSubClass`, `bInterfaceProtocol` | device kind, decoded |
| `bMaxPower` | power request, e.g. `100mA` |
| `busnum`, `devnum` | bus and device number |
| `removable` | `fixed` (internal) / `removable` (external) / `unknown` |
| `port` (hubs only) | port this hub occupies upstream |
| `driver` symlink | bound kernel driver |
| `authorized` | authorization state |
| `serial` | serial number, when present |

### 3.5 Derived indicators (computed, not raw attributes)

**USB type badge** — derived from the negotiated `speed`, or from root-hub
`bcdUSB` when no device speed is present:

| `speed` (Mbit/s) | Label |
|---|---|
| `1.5` | USB 1.1 (Low) |
| `12` | USB 1.1 (Full) |
| `480` | USB 2.0 |
| `5000` | USB 3.0 |
| `10000` | USB 3.1 |
| `20000` | USB 3.2 |

**Internal/external indicator** — from the `removable` attribute only:
- `fixed` → on-board / internal
- `removable` → external
- `unknown` → "unknown" (honest; no inference is attempted)

Verified on this host: all three values occur in the wild, so the UI must
handle `unknown` gracefully and not guess.

**Device kind** — derived from the interface class/subclass/protocol
triplet, falling back to the product name when no rule matches.

| Interface class (sub, proto) | Kind |
|---|---|
| `03/01/01` + `03/01/02` | keyboard (HID keyboard + boot protocol) |
| `03/01/01` only | HID input device |
| `03/00/00` | HID interface |
| `09/xx/xx` | hub |
| `e0/01/01` | wireless (Bluetooth) |
| `0e/xx/xx` | audio |
| `08/xx/xx` | mass storage |
| `06/xx/xx` | image (scanner/camera) |
| `ff/ff/ff` | vendor-specific |
| no match | product name, verbatim |

Verified on this host: `1-9.1` is a "USB Receiver" with interfaces
`03/01/01` + `03/01/02` (HID triplet) yet the product name says receiver.
This is why the two are kept separate: the triplet only selects the icon;
the product name is always the displayed string. The icon never overwrites
the name.

## 4. Functional requirements

- FR1. On launch, scan sysfs and render the full tree.
- FR2. Each root hub is a separate tree. Buses are shown side by side or
        stacked, per user setting.
- FR3. Selecting a node shows its full attribute set in a detail pane.
- FR4. Collapsing a hub hides its subtree; expansion state survives a refresh.
- FR5. Reflect inotify-driven changes within 1 s of the kernel event.
- FR6. A change that removes a subtree also removes it from the view.
- FR7. Show which bus a device is on, even when several buses are visible.
- FR8. Expose speed visually — a 480M device on a 10000M bus is a diagnostic
        signal, and the diagram must make that obvious.
- FR9. Work with no USB device plugged in; an empty tree is a valid state.
- FR10. Report sysfs unreadability (permissions, non-Linux host) as a
          clear message, not a traceback.
- FR11. Tree nodes carry a brief identifying label (e.g. "hub", "mouse",
          product name) — enough to tell what is what at a glance.
- FR12. Each node shows a quick speed indicator and a USB type badge
          (1.1 / 2.0 / 3.x), derived per SPEC §3.5.
- FR13. Each node shows a fixed/removable/unknown indicator from the
          `removable` attribute. `unknown` is shown as "unknown" — no
          inference is attempted (N5).
- FR14. The graphical tree rendering is the primary view; a text list is
          secondary. The two must stay in sync on selection.
- FR15. Each node shows a device-kind icon (hub, keyboard, mouse, audio,
          wireless, storage, …) derived from the interface triplet per
          SPEC §3.5, plus the product name as the text label. An
          unrecognised triplet shows the generic glyph with the product
          name; the product name is never replaced by a derived kind.
- FR16. Each node shows the requested power (`bMaxPower`), labelled
          "requested" — sysfs exposes the requested current, not the
          measured draw, and the label must say so. Hubs and root hubs
          report 0mA (they are externally powered); this is shown as-is,
          not hidden.

## 12. Power semantics (honest limits)

- `bMaxPower` is the *requested* current from the bus, not a measurement.
  The UI labels it "requested", never "drawing" or "measured".
- Actual real-time current draw is not exposed by sysfs. It is out of
  scope (N4: no packet capture, no monitoring).
- Charging/actual power of a Thunderbolt- or PD-connected laptop is not a
  USB attribute and is out of scope. That is a power-delivery property,
  readable only from `/sys/class/power_supply/` on the device being
  charged, not from the USB bus.

## 5. Non-functional requirements

- NFR1. Python 3.10–3.15. PySide6-Essentials ships `cp310-abi3` wheels.
- NFR2. No root, no libusb, no `usb.ids` download. sysfs only.
- NFR3. Startup to first paint under 2 s with 40 devices.
- NFR4. Refresh cost independent of device count; a rescan is O(devices).
- NFR5. Configuration in `$XDG_CONFIG_HOME/usbview/`. Nothing is written
          inside the installation tree, so `pipx`/`uv tool` reinstall is safe.
- NFR6. Pure Python, no compiled extensions of our own.
- NFR7. Testable without a GUI: topology resolution is a pure function
          over a directory listing, and is unit-tested against fixtures.

## 6. Architecture

```
usbview/
├── pyproject.toml              # uv_build, [project.scripts] usbview
├── src/usbview/
│   ├── __main__.py             # python -m usbview
│   ├── app.py                  # QApplication, main window, wiring
│   ├── topology.py             # sysfs scan → Topology (pure, no Qt)
│   ├── model.py                # UsbDevice dataclass, forest, diffing
│   ├── graphscene.py           # QGraphicsScene, node/edge layout
│   ├── detailpane.py           # attribute inspector
│   ├── watcher.py              # inotify → refresh signal
│   └── config.py               # XDG config, refresh interval
├── tests/
│   ├── fixtures/               # captured sysfs listings
│   ├── test_topology.py
│   └── test_diff.py
└── docs/
```

### 6.1 Layering rule

`topology.py` and `model.py` import no Qt. They are pure and unit-testable.
`app.py` is the only module that knows about widgets. This is what makes
NFR7 achievable.

### 6.2 Refresh strategy

Coalesce inotify events: a burst of plug/unplug events triggers one rescan,
not one per event. Debounce window is configurable, default 200 ms, with a
hard cap of 1 s so a single event is never lost.

### 6.3 Layout

The topology is a forest by construction (verified: every device name
resolved to an existing parent). Therefore a recursive layout is used and
`networkx` is **not** a dependency. Each level of nesting is one horizontal
column; siblings are stacked vertically; a hub's subtree is centred against
its own children.

## 7. Installation

PySide6 is installed from PyPI into a `uv`-managed venv, not from apt:
`PySide6-Essentials` 6.12.1 provides QtCore/QtGui/QtWidgets as a
`cp310-abi3` manylinux wheel, which covers this host's Python 3.14.8 and
avoids the system-Qt coupling of the apt packages (6.11.2).

Trade-off accepted: the bundled Qt does not inherit the Plasma platform
theme automatically. Mitigation is documented in `docs/`, not silently
ignored.

## 8. Risks

| Risk | Mitigation |
|---|---|
| No display is reachable from this agent's shell (`DISPLAY` and `WAYLAND_DISPLAY` are both empty), so GUI code cannot be verified here | Build and unit-test the non-GUI layers here; the user runs the GUI on their own desktop |
| Kernel may not expose a `port` attribute for every hub | Treat as optional; omit the edge label rather than guessing |
| A device can vanish between listing and attribute read | Read each attribute defensively; a partially-read device is rendered as a stub, not an error |
| Qt version drift between dev and user | Pin PySide6 in `uv.lock` |

## 9. Decisions taken (scope agreed with user)

- Tree panel on the left, details pane on the right (G7).
- Tree nodes show brief identifying labels (hub, mouse, etc.).
- Speed, USB type, and fixed/removable are shown as quick indicators.
- A graphical tree rendering is required (G10), not just a text list.
- v1 scope excludes: device control, raw descriptor parsing beyond sysfs,
  drag-to-rearrange, and PNG/SVG export. These are deferred.

## 10. Decisions taken (continued)

- Orientation: left-to-right (agreed by user).

## 11. Note on this host

Bus 2 is a 10000M (USB 3.1) bus with zero devices on it — only the root hub
exists. The USB-3 badge and super-speed colour coding cannot be visually
verified here without a USB 3.x device plugged in. This is a limitation of
the test environment, not of the design.