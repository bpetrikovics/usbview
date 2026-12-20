"""Entry point for the usbview command."""

from __future__ import annotations

import sys


def main() -> None:
    """Run the usbview GUI application."""
    from usbview.app import run
    run()


if __name__ == "__main__":
    main()