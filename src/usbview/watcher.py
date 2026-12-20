"""inotify-based live refresh for the USB topology (SPEC 6.2, FR5).

Uses the kernel's inotify on /sys/bus/usb/devices/ so plug/unplug events
are reflected without polling. Verified working unprivileged on this host.
"""

from __future__ import annotations

import ctypes
import os
import select
from pathlib import Path

# inotify event masks
IN_CREATE = 0x00000100
IN_DELETE = 0x00000200
IN_ATTRIB = 0x00000008
IN_MOVED_FROM = 0x00000040
IN_MOVED_TO = 0x00000080

WATCH_MASK = IN_CREATE | IN_DELETE | IN_ATTRIB | IN_MOVED_FROM | IN_MOVED_TO

_DEVICES_DIR = "/sys/bus/usb/devices"


class UsbWatcher:
    """Watch /sys/bus/usb/devices for topology changes.

    Call ``poll(timeout)`` from the Qt event loop; it returns True when
    a change was seen, False on timeout. Coalescing is the caller's job
    (SPEC 6.2): the watcher only reports that *something* changed.
    """

    def __init__(self, devices_dir: str = _DEVICES_DIR):
        self._devices_dir = devices_dir
        self._libc = ctypes.CDLL("libc.so.6", use_errno=True)
        self._fd = self._libc.inotify_init1(os.O_RDONLY | os.O_CLOEXEC)
        if self._fd < 0:
            raise OSError(
                f"inotify_init1 failed: errno {ctypes.get_errno()}"
            )
        self._watch = self._libc.inotify_add_watch(
            self._fd, devices_dir.encode(), WATCH_MASK
        )
        if self._watch < 0:
            err = ctypes.get_errno()
            os.close(self._fd)
            raise OSError(f"inotify_add_watch failed on {devices_dir}: errno {err}")

    def fileno(self) -> int:
        return self._fd

    def poll(self, timeout: float = 0.0) -> bool:
        """Block up to ``timeout`` seconds; True when a change occurred."""
        ready, _, _ = select.select([self._fd], [], [], timeout)
        if not ready:
            return False
        # Drain the event queue; we only care that *something* changed.
        try:
            os.read(self._fd, 65536)
        except OSError:
            pass
        return True

    def close(self) -> None:
        if self._fd >= 0:
            os.close(self._fd)
            self._fd = -1

    def __enter__(self) -> "UsbWatcher":
        return self

    def __exit__(self, *exc) -> None:
        self.close()