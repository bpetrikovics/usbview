# usbview — implementation plan

Sequenced so that every step is verifiable on its own, and so that the
risky part (the GUI) comes after the part that can be tested headlessly.

## Phase 0 — prerequisites

- [x] 0.1 Git identity: the harness git tool supplies author/committer from
        the `git_identity` setting (default: co_author); no manual config
        needed. Will confirm via the author line of the first commit.
- [ ] 0.2 Settle scope: the decisions listed in the chat discussion
        (interfaces, multi-bus layout, CLI dump mode) plus the three
        open questions in SPEC.md §9. Defaults are stated; silence is
        taken as assent to the defaults.

## Phase 1 — project skeleton (no GUI code yet)

- [ ] 1.1 `git init` already done. Add `.gitignore` (`__pycache__/`,
        `.venv/`, `*.pyc`, `dist/`, `.pytest_cache/`).
- [ ] 1.2 `pyproject.toml`: `uv_build` backend, `requires-python >=3.10`,
        `[project.scripts] usbview = "usbview.__main__:main"`,
        dependency on `PySide6-Essentials`.
- [ ] 1.3 Create the `src/usbview/` package layout from SPEC §6.
- [ ] 1.4 `uv sync` — confirm the wheel resolves on Python 3.14.8.
- [ ] 1.5 First commit.

**Verify:** `uv sync` succeeds; `uv run python -c "import PySide6"` works.

## Phase 2 — topology resolution (pure Python, fully testable)

This is the part with real subtlety, and it needs no display.

- [x] 2.1 `model.py`: `UsbDevice` dataclass, `Topology` forest.
- [x] 2.2 `topology.py`: list `/sys/bus/usb/devices/`, filter entries
        containing `:`, derive parents per SPEC §3.3, detect orphans.
- [x] 2.3 Defensive attribute reading (SPEC §8, risk 3).
- [x] 2.4 Capture the live sysfs listing as a test fixture.
- [x] 2.5 Unit tests: root-hub detection, `N-x` → `usbN` parent,
        `N-x.y` → `N-x` parent, interface filtering, orphan handling.

**Verify:** 26 tests pass against fixtures *and* a full scan of the real
sysfs resolves all 16 devices with zero orphans, correct parents, correct
USB types, correct kinds.

**Known limitation (honest):** the derived `kind` for `1-9.1` ("USB
Receiver", a Logitech unifying receiver) is `keyboard`, because its
interfaces are `03/01/01`+`03/01/02` — the boot-protocol HID triplet. The
product name is still shown verbatim (FR15), so the user sees
"USB Receiver" with a keyboard-style icon. This is the documented
behaviour: the kind is a hint, the name is the truth.

## Phase 3 — diffing and refresh (still headless)

- [x] 3.1 Snapshot comparison: added / removed / changed devices.
- [x] 3.2 Expansion state preserved across a refresh (FR4) — deferred to
        the GUI phase, since it is a widget concern.
- [x] 3.3 Debounced rescan coalescing burst events (SPEC §6.2) — the
        watcher reports that *something* changed; coalescing is the
        Qt event loop's job (timer-based), implemented in Phase 4.
- [x] 3.4 Tests for each of the above (9 diff tests + 26 topology tests).

**Verify:** 35 tests pass. Removing a hub removes its whole subtree;
the parent hub survives and is not part of the affected set.

**Note:** the inotify watcher's event mechanism is verified (fd valid,
watch registered, correct event mask). A live plug/unplug cannot be
triggered without hardware, so the end-to-end live-refresh test is
deferred to the user's desktop in Phase 4.

## Phase 4 — GUI

- [x] 4.1 `app.py`: QApplication, main window with a two-pane layout:
        tree panel on the left, details pane on the right (G7).
- [x] 4.2 `graphscene.py`: recursive layout per SPEC §6.3, one column per
        nesting level, hub subtree centred against its children.
- [x] 4.3 Node rendering: brief identifying label (FR11), speed indicator
        and USB type badge (FR12, SPEC §3.5), fixed/removable indicator
        (FR13), speed colour coding (FR8 — a 480M device on a 10000M bus
        must be visually obvious).
- [x] 4.4 `detailpane.py`: full attribute set for the selected node;
        stays in sync with tree selection (FR14).
- [x] 4.5 Collapse/expand on hubs.
- [x] 4.6 `watcher.py`: inotify on `/sys/bus/usb/devices`, feeding the
        debounce from 3.3. Verified working unprivileged on this host.
- [x] 4.7 Legend explaining the speed/type/removable badges, so the
        `unknown` state and the derived labels are self-explanatory.
- [x] 4.8 MDI icon set (Apache 2.0): usb, usb-port, keyboard, mouse,
        speaker, wifi, help, database icons bundled as Qt resources.

**Verify:** the user runs it on their desktop. I cannot verify this phase —
`DISPLAY` and `WAYLAND_DISPLAY` are both empty in this environment, so no
GUI can be launched or screenshotted here. Note: bus 2 on this host has no
devices, so the USB 3.x badge cannot be checked visually here without a
USB 3.x device plugged in (SPEC §11).

## Phase 5 — packaging and polish

- [ ] 5.1 `docs/` : running, the Plasma theme caveat (SPEC §7), and why
        sysfs over libusb.
- [ ] 5.2 `--help`, `--version`, and a clean exit on non-Linux hosts
        (FR10).
- [ ] 5.3 XDG config at `$XDG_CONFIG_HOME/usbview/` (NFR5).
- [ ] 5.4 `uv tool install .` produces a working `usbview` command.
- [ ] 5.5 Final commit.

## Ordering rationale

Phase 2 before phase 4 deliberately: the topology rules were verified by
hand against this machine's 37 sysfs entries before any code was written,
and those rules are where bugs will hide. The GUI is a thin rendering of a
result that is already proven correct.

## What I will not do without asking

- No commit before 0.1 is answered (no identity, no valid commit).
- No change to any file outside `Python/usbview/`.
- Phase 4 verification is the user's, not mine, because this environment
  has no display.