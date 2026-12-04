"""
Custom QLineEdit widget to capture global keyboard and mouse hotkey combinations.
Uses native Windows virtual-key codes when available so shortcuts remain
layout-independent (e.g. Ctrl+Shift+O works identically on EN and RU layouts).
"""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLineEdit

# Layout-independent Windows Virtual-Key (VK) ↔ canonical name tables
VK_TO_NAME: dict[int, str] = {
    0x20: "space",
    0x0D: "enter",
    0x09: "tab",
    0x26: "up",
    0x28: "down",
    0x25: "left",
    0x27: "right",
    0x21: "pageup",
    0x22: "pagedown",
    0x24: "home",
    0x23: "end",
    0x2D: "insert",
    # OEM punctuation keys (physical US positions across layouts)
    0xBA: ";",
    0xBB: "=",
    0xBC: ",",
    0xBD: "-",
    0xBE: ".",
    0xBF: "/",
    0xC0: "`",
    0xDB: "[",
    0xDC: "\\",
    0xDD: "]",
    0xDE: "'",
    # Numpad operators
    0x6A: "num*",
    0x6B: "num+",
    0x6D: "num-",
    0x6E: "num.",
    0x6F: "num/",
}

# Populate A–Z (0x41–0x5A), 0–9 (0x30–0x39), F1–F24 (0x70–0x87), Numpad 0–9 (0x60–0x69)
for _vk in range(0x41, 0x5B):
    VK_TO_NAME[_vk] = chr(_vk).lower()
for _vk in range(0x30, 0x3A):
    VK_TO_NAME[_vk] = chr(_vk)
for _i in range(1, 25):
    VK_TO_NAME[0x6F + _i] = f"f{_i}"
for _i in range(10):
    VK_TO_NAME[0x60 + _i] = f"num{_i}"

NAME_TO_VK: dict[str, int] = {name: vk for vk, name in VK_TO_NAME.items()}

# Modifier-only virtual keys to ignore as standalone triggers
_MODIFIER_VKS = frozenset({
    0x10, 0x11, 0x12,              # VK_SHIFT, VK_CONTROL, VK_MENU
    0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5,  # Left/Right Shift, Ctrl, Alt
    0x5B, 0x5C,                    # Left/Right Win
})

_MODIFIER_QT_KEYS = frozenset({
    Qt.Key.Key_Shift,
    Qt.Key.Key_Control,
    Qt.Key.Key_Alt,
    Qt.Key.Key_AltGr,
    Qt.Key.Key_Meta,
})

_QT_KEY_FALLBACK: dict[Qt.Key, str] = {
    Qt.Key.Key_Space:    "space",
    Qt.Key.Key_Return:   "enter",
    Qt.Key.Key_Enter:    "enter",
    Qt.Key.Key_Up:       "up",
    Qt.Key.Key_Down:     "down",
    Qt.Key.Key_Left:     "left",
    Qt.Key.Key_Right:    "right",
    Qt.Key.Key_PageUp:   "pageup",
    Qt.Key.Key_PageDown: "pagedown",
    Qt.Key.Key_Home:     "home",
    Qt.Key.Key_End:      "end",
    Qt.Key.Key_Insert:   "insert",
}


class HotkeyInput(QLineEdit):
    """Custom QLineEdit to capture keyboard and mouse combos."""

    _active_recorders: int = 0

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)

    @classmethod
    def is_recording(cls) -> bool:
        """Return True while any HotkeyInput currently holds keyboard focus."""
        return cls._active_recorders > 0

    def focusInEvent(self, event):                     # noqa: N802
        HotkeyInput._active_recorders += 1
        super().focusInEvent(event)

    def focusOutEvent(self, event):                    # noqa: N802
        HotkeyInput._active_recorders = max(0, HotkeyInput._active_recorders - 1)
        super().focusOutEvent(event)

    @staticmethod
    def _extract_modifiers(mods: Qt.KeyboardModifier, include_win: bool = True) -> list[str]:
        parts: list[str] = []
        if mods & Qt.KeyboardModifier.ControlModifier:
            parts.append("ctrl")
        if mods & Qt.KeyboardModifier.AltModifier:
            parts.append("alt")
        if mods & Qt.KeyboardModifier.ShiftModifier:
            parts.append("shift")
        if include_win and (mods & Qt.KeyboardModifier.MetaModifier):
            parts.append("win")
        return parts

    def keyPressEvent(self, event):                    # noqa: N802
        key = event.key()
        vk = event.nativeVirtualKey()

        if key in _MODIFIER_QT_KEYS or vk in _MODIFIER_VKS:
            return  # Wait for a non-modifier trigger key

        if key in (Qt.Key.Key_Escape, Qt.Key.Key_Backspace, Qt.Key.Key_Delete) or vk in (0x1B, 0x08, 0x2E):
            self.setText("")
            self.clearFocus()
            return

        # Prefer layout-independent Win32 VK lookup first
        key_str = VK_TO_NAME.get(vk, "")
        if not key_str:
            if key in _QT_KEY_FALLBACK:
                key_str = _QT_KEY_FALLBACK[Qt.Key(key)]
            elif Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
                key_str = chr(key).lower()
            elif Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
                key_str = chr(key)
            elif Qt.Key.Key_F1 <= key <= Qt.Key.Key_F24:
                key_str = f"f{key - Qt.Key.Key_F1 + 1}"
            else:
                ts = event.text().strip()
                if ts and ts.isprintable():
                    key_str = ts.lower()
                else:
                    return

        parts = self._extract_modifiers(event.modifiers(), include_win=True)
        parts.append(key_str)
        self.setText("+".join(parts))
        self.clearFocus()

    def mousePressEvent(self, event):                  # noqa: N802
        btn = event.button()
        if btn == Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        btn_map = {
            Qt.MouseButton.MiddleButton: "mouse_middle",
            Qt.MouseButton.RightButton:  "mouse_right",
            Qt.MouseButton.XButton1:     "mouse_x",
            Qt.MouseButton.XButton2:     "mouse_x2",
        }
        btn_str = btn_map.get(btn, "")
        if btn_str:
            parts = self._extract_modifiers(event.modifiers(), include_win=True)
            parts.append(btn_str)
            self.setText("+".join(parts))
            self.clearFocus()

    def wheelEvent(self, event):                       # noqa: N802
        if not self.hasFocus():
            super().wheelEvent(event)
            return

        dy = event.angleDelta().y()
        if dy > 0:
            btn_str = "wheel_up"
        elif dy < 0:
            btn_str = "wheel_down"
        else:
            return

        parts = self._extract_modifiers(event.modifiers(), include_win=True)
        parts.append(btn_str)
        self.setText("+".join(parts))
        self.clearFocus()
