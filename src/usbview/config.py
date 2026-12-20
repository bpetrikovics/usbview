"""XDG configuration for usbview (NFR5)."""

from __future__ import annotations

import os
import json
from pathlib import Path


def config_dir() -> Path:
    """Return the XDG config directory for usbview."""
    xdg_config = os.environ.get("XDG_CONFIG_HOME", "")
    if not xdg_config:
        xdg_config = str(Path.home() / ".config")
    return Path(xdg_config) / "usbview"


def load_config() -> dict:
    """Load the config file, or return defaults."""
    cfg_path = config_dir() / "config.json"
    if cfg_path.exists():
        try:
            return json.loads(cfg_path.read_text())
        except (json.JSONDecodeError, OSError):
            pass
    return {
        "debounce_ms": 200,
        "max_debounce_ms": 1000,
        "show_legend": True,
    }


def save_config(cfg: dict) -> None:
    """Save the config file."""
    cfg_dir = config_dir()
    cfg_dir.mkdir(parents=True, exist_ok=True)
    cfg_path = cfg_dir / "config.json"
    cfg_path.write_text(json.dumps(cfg, indent=2))