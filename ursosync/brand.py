"""Where the brand images live (toolkit independent). Artwork: (c) 2026 Ursus (@ursomics), not MIT-licensed."""

from __future__ import annotations

import os

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

BLUE = "#4B8BF5"        # ursoSYNC tool color (from the U-bear mark), readable on dark backgrounds
BLUE_DEEP = "#2E63CD"

# view -> icon name in assets/activity_icons (files: <name>_<state>_<24|48>.png, state = inactive/active/accent)
ACTIVITY_ICONS = {"backup": "sync", "targets": "computer", "schedule": "schedule", "settings": "settings"}


def asset(*parts: str) -> str:
    return os.path.join(ASSETS, *parts)


def activity_icon(name: str, state: str, size: int = 24) -> str:
    return asset("activity_icons", f"{name}_{state}_{size}.png")


def mark(big: bool = False) -> str:
    """The U-bear mark of ursoSYNC (transparent PNG)."""
    return asset("brand", "ursoSYNC-mark-1024.png" if big else "ursoSYNC-mark-256.png")
