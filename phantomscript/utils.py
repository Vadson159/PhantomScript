"""
Utility helpers for PhantomScript.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtGui import QColor


def get_app_dir() -> Path:
    """Return the application root directory (works both from source and PyInstaller exe)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def hex_to_qcolor(hex_str: str, alpha: float = 1.0) -> QColor:
    """Convert a hex color string to QColor with optional alpha."""
    color = QColor(hex_str)
    color.setAlphaF(max(0.0, min(1.0, alpha)))
    return color


def interpolate_color(c1: QColor, c2: QColor, t: float) -> QColor:
    """Linearly interpolate between two QColors.  t=0 → c1, t=1 → c2."""
    if t <= 0.0:
        return QColor(c1)
    if t >= 1.0:
        return QColor(c2)
    r = round(c1.red() + (c2.red() - c1.red()) * t)
    g = round(c1.green() + (c2.green() - c1.green()) * t)
    b = round(c1.blue() + (c2.blue() - c1.blue()) * t)
    a = round(c1.alpha() + (c2.alpha() - c1.alpha()) * t)
    return QColor(r, g, b, a)


def clamp(value: float, lo: float, hi: float) -> float:
    """Clamp a numeric value to [lo, hi]."""
    return lo if value < lo else (hi if value > hi else value)
