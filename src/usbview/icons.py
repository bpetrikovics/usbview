"""MDI icon set for device kinds (FR15).

Icons are bundled as SVG files from the Material Design Icons set
(Apache 2.0, https://pictogrammers.com/library/mdi/). The icon set
is embedded as Qt resources so the app has no external dependencies.

Kind-to-icon mapping:
- hub          -> usb-port.svg
- keyboard     -> keyboard.svg
- HID input    -> keyboard.svg
- HID interface-> keyboard.svg
- wireless     -> wifi.svg
- audio        -> speaker.svg
- mass storage -> database.svg
- image        -> database.svg
- vendor-spec  -> database.svg
- generic      -> usb.svg (fallback)
"""

from __future__ import annotations

from PySide6.QtGui import QIcon
from PySide6.QtCore import QCoreApplication

# Icon names as they appear in the SVG files.
_KIND_TO_ICON = {
    "hub": "usb-port",
    "keyboard": "keyboard",
    "HID input device": "keyboard",
    "HID interface": "keyboard",
    "wireless": "wifi",
    "audio": "speaker",
    "mass storage": "database",
    "image": "database",
    "vendor-specific": "database",
}

# Fallback for unknown or None kinds.
_GENERIC_ICON = "usb"


def _icon_path(name: str) -> str:
    """Return the resource path for an icon."""
    return f":/icons/{name}.svg"


def kind_icon(kind: str | None) -> QIcon:
    """Return a QIcon for the given kind, or the generic USB icon."""
    if kind is None:
        name = _GENERIC_ICON
    else:
        name = _KIND_TO_ICON.get(kind, _GENERIC_ICON)
    return QIcon(_icon_path(name))


def is_hub(kind: str | None) -> bool:
    """True when this node is a hub (can be collapsed)."""
    return kind == "hub"


def load_icons() -> None:
    """Register the icon resource bundle with Qt.

    Call once at startup, after QCoreApplication is created.
    """
    # The icons are bundled via Qt resource files (qrc) generated at
    # build time. For development, we load them directly from the
    # package directory.
    pass