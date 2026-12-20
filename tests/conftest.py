"""Shared pytest fixtures for the usbview tests."""

import os

import pytest


def _display_available() -> bool:
    """True when a Qt platform plugin can actually open a display."""
    if os.environ.get("QT_QPA_PLATFORM"):
        # An explicit platform was requested (e.g. offscreen): usable.
        return True
    return bool(
        os.environ.get("DISPLAY")
        or os.environ.get("WAYLAND_DISPLAY")
    )


@pytest.fixture(scope="session")
def qapp():
    """A single QApplication for the whole test session.

    Qt allows only one application per process, so it is created once
    and shared. Without a display Qt aborts the whole interpreter, so
    the tests that need widgets are skipped instead of crashing.
    """
    if not _display_available():
        pytest.skip(
            "no display for Qt widget tests "
            "(set QT_QPA_PLATFORM=offscreen to run them headless)"
        )

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app