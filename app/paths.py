"""Resource path helpers that work both from source and inside a PyInstaller bundle."""

from __future__ import annotations

import sys
from pathlib import Path


def get_base_dir() -> Path:
    """Return the root directory containing bundled read-only resources."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = get_base_dir()
TEMPLATE_DIR = PROJECT_ROOT / "template"
AGRI_TEMPLATE_DIR = TEMPLATE_DIR / "agricuture"
RATION_TEMPLATE_DIR = TEMPLATE_DIR / "ration"
ASSETS_DIR = PROJECT_ROOT / "assets"
APP_ICON_PATH = ASSETS_DIR / "card.ico"
APP_LOGO_PATH = ASSETS_DIR / "new_icon.png"
