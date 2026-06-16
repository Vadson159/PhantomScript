from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLineEdit

class HotkeyInput(QLineEdit):
    """Custom QLineEdit to capture keyboard and mouse combos."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setReadOnly(True)

    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Shift, Qt.Key.Key_Control, Qt.Key.Key_Alt, Qt.Key.Key_Meta):
            return  # Wait for a real key
        
        mods = event.modifiers()
        parts = []
        if mods & Qt.KeyboardModifier.ControlModifier: parts.append("ctrl")
        if mods & Qt.KeyboardModifier.AltModifier: parts.append("alt")
        if mods & Qt.KeyboardModifier.ShiftModifier: parts.append("shift")
        if mods & Qt.KeyboardModifier.MetaModifier: parts.append("win")

        key_str = ""
        if key == Qt.Key.Key_Space:
            key_str = "space"
        elif key == Qt.Key.Key_Up:
            key_str = "up"
        elif key == Qt.Key.Key_Down:
            key_str = "down"
        elif key == Qt.Key.Key_Left:
            key_str = "left"
        elif key == Qt.Key.Key_Right:
            key_str = "right"
        elif key == Qt.Key.Key_Enter or key == Qt.Key.Key_Return:
            key_str = "enter"
        elif key == Qt.Key.Key_Escape:
            self.setText("")
            self.clearFocus()
            return
        elif Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
            key_str = chr(key).lower()
        elif Qt.Key.Key_0 <= key <= Qt.Key.Key_9:
            key_str = chr(key)
        elif Qt.Key.Key_F1 <= key <= Qt.Key.Key_F12:
            key_str = f"f{key - Qt.Key.Key_F1 + 1}"
        elif key == Qt.Key.Key_Backspace or key == Qt.Key.Key_Delete:
            self.setText("")
            self.clearFocus()
            return
        else:
            ts = event.text().strip()
            if ts:
                key_str = ts.lower()
            else:
                return # unknown

        parts.append(key_str)
        self.setText("+".join(parts))
        self.clearFocus()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        
        btn_str = ""
        if event.button() == Qt.MouseButton.MiddleButton:
            btn_str = "mouse_middle"
        elif event.button() == Qt.MouseButton.RightButton:
            btn_str = "mouse_right"
        elif event.button() == Qt.MouseButton.XButton1:
            btn_str = "mouse_x"
        elif event.button() == Qt.MouseButton.XButton2:
            btn_str = "mouse_x2"

        if btn_str:
            mods = event.modifiers()
            parts = []
            if mods & Qt.KeyboardModifier.ControlModifier: parts.append("ctrl")
            if mods & Qt.KeyboardModifier.AltModifier: parts.append("alt")
            if mods & Qt.KeyboardModifier.ShiftModifier: parts.append("shift")
            parts.append(btn_str)
            self.setText("+".join(parts))
            self.clearFocus()
            
    def wheelEvent(self, event):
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

        mods = event.modifiers()
        parts = []
        if mods & Qt.KeyboardModifier.ControlModifier: parts.append("ctrl")
        if mods & Qt.KeyboardModifier.AltModifier: parts.append("alt")
        if mods & Qt.KeyboardModifier.ShiftModifier: parts.append("shift")
        parts.append(btn_str)
        self.setText("+".join(parts))
        self.clearFocus()
