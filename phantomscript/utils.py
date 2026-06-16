"""
Utility helpers for PhantomScript.
"""

from PyQt6.QtGui import QColor


def hex_to_qcolor(hex_str: str, alpha: float = 1.0) -> QColor:
    """Convert a hex color string to QColor with optional alpha."""
    color = QColor(hex_str)
    color.setAlphaF(alpha)
    return color


def interpolate_color(c1: QColor, c2: QColor, t: float) -> QColor:
    """Linearly interpolate between two QColors.  t=0 → c1, t=1 → c2."""
    t = max(0.0, min(1.0, t))
    r = c1.red()   + (c2.red()   - c1.red())   * t
    g = c1.green() + (c2.green() - c1.green()) * t
    b = c1.blue()  + (c2.blue()  - c1.blue())  * t
    a = c1.alphaF() + (c2.alphaF() - c1.alphaF()) * t
    color = QColor(int(r), int(g), int(b))
    color.setAlphaF(a)
    return color


def clamp(value, lo, hi):
    """Clamp a numeric value to [lo, hi]."""
    return max(lo, min(hi, value))
