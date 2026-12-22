"""Kind-to-icon mapping, shared by the tree and the graph view.

Icons are Material Design Icons (Apache 2.0,
https://pictogrammers.com/library/mdi/), bundled as SVG files next to
this module.

The mapping lives here rather than in either view so the two cannot
drift apart: the tree and the graph show the same device as the same
kind.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QIcon

_ICON_DIR = Path(__file__).parent / "icons"

# Device kind -> icon file stem.
_KIND_ICONS = {
    "hub": "usb-port",
    "keyboard": "keyboard",
    "mouse": "mouse",
    "HID input device": "keyboard",
    "HID interface": "keyboard",
    "wireless": "wifi",
    "audio": "speaker",
    "mass storage": "database",
    "image": "database",
}

# "vendor-specific" has no reliable meaning: it only says "no
# recognised interface class". It gets the generic USB icon rather than
# implying a device type it does not know about.
_DEFAULT_ICON = "usb"

# Root hubs (usb1, usb2, ...) are the motherboard's USB controllers,
# not ordinary devices. The router icon stands for "infrastructure".
INFRASTRUCTURE_ICON = "router"


def stem_for(kind: str | None) -> str:
    """The icon file stem for a device kind, or the generic USB one."""
    return _KIND_ICONS.get(kind, _DEFAULT_ICON) if kind else _DEFAULT_ICON


def kind_icon(kind: str | None) -> QIcon:
    """Return the icon for a device kind, or the generic USB icon."""
    return icon(stem_for(kind))


def icon(stem: str) -> QIcon:
    """Load a bundled icon by file stem, or an empty icon if missing."""
    svg = _ICON_DIR / f"{stem}.svg"
    if svg.exists():
        return QIcon(str(svg))
    return QIcon()


def infrastructure_icon() -> QIcon:
    """The icon for a root hub / motherboard controller."""
    return icon(INFRASTRUCTURE_ICON)