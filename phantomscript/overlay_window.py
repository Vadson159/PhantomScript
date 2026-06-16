"""
Overlay window for PhantomScript.

Renders scrolling text with QPainter.  Supports two modes:
  • EDIT    — normal window with title bar, opaque background, draggable.
  • OVERLAY — frameless, always-on-top, transparent background,
              click-through (mouse events pass to windows below).

Karaoke effect highlights the line nearest to the viewport centre.
Top/bottom edges fade text out for a polished teleprompter look.
"""

from __future__ import annotations

import sys

from PyQt6.QtCore import Qt, QRectF, pyqtSignal
from PyQt6.QtGui import (
    QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen,
)
from PyQt6.QtWidgets import QWidget, QSizeGrip

from .utils import hex_to_qcolor, interpolate_color

# Windows-only: click-through via extended window styles
if sys.platform == "win32":
    import win32api
    import win32con


# ======================================================================
# Constants
# ======================================================================

MODE_EDIT    = "edit"
MODE_OVERLAY = "overlay"

_PADDING = 24            # px left/right text padding
_LINE_SPACING = 1.6      # multiplier on font height
_FADE_ZONE = 60          # px height of top/bottom fade gradient
_KARAOKE_GLOW_LINES = 2  # lines around centre that transition colour


class OverlayWindow(QWidget):
    """Single teleprompter pane that can switch between edit and overlay."""

    mode_changed = pyqtSignal(str)

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self._cfg = config
        self._mode = MODE_EDIT

        # Text data
        self._text = ""
        self._lines: list[str] = []
        self._wrapped_lines: list[str] = []
        self._scroll_offset = 0.0
        self._total_height = 0.0

        # Appearance (from config)
        self._font = QFont(
            config.get("font_family", "Segoe UI"),
            config.get("font_size", 28),
        )
        self._font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        self._text_color   = QColor(config.get("text_color", "#FFFFFF"))
        self._text_opacity = config.get("text_opacity", 1.0)
        self._bg_color     = QColor(config.get("bg_color", "#000000"))
        self._bg_opacity_edit    = config.get("bg_opacity_edit", 0.85)
        self._bg_opacity_overlay = config.get("bg_opacity_overlay", 0.0)
        self._karaoke_on   = config.get("karaoke_enabled", True)
        self._karaoke_color = QColor(config.get("karaoke_color", "#FFD700"))
        self._stroke_color = QColor(config.get("stroke_color", "#000000"))
        self._stroke_width = config.get("stroke_width", 2)

        # Drag state (edit mode only)
        self._drag_pos = None
        self._resizing = False
        self.setMouseTracking(True)  # Needed for hover cursor updates

        # Window basics
        self.setWindowTitle("PhantomScript")
        self.setMinimumSize(300, 150)
        geom = config.get("window_geometry", {})
        self.setGeometry(
            geom.get("x", 200), geom.get("y", 200),
            geom.get("width", 700), geom.get("height", 400),
        )
        self._apply_edit_mode()

    # ==================================================================
    # Text
    # ==================================================================

    def set_text(self, text: str):
        self._text = text
        self._lines = text.splitlines() if text else []
        self._recalc_height()
        self.update()

    def get_text(self) -> str:
        return self._text

    def _recalc_height(self):
        w = self.width()
        max_w = w - 2 * _PADDING
        if max_w < 50:
            max_w = 50
        fm = QFontMetricsF(self._font)
        
        wrapped_lines = []
        for line in self._lines:
            if not line.strip():
                wrapped_lines.append("")
                continue
            if fm.horizontalAdvance(line) <= max_w:
                wrapped_lines.append(line)
            else:
                words = line.split(' ')
                current_line = ""
                for word in words:
                    test_line = current_line + " " + word if current_line else word
                    if fm.horizontalAdvance(test_line) <= max_w:
                        current_line = test_line
                    else:
                        if current_line:
                            wrapped_lines.append(current_line)
                            current_line = ""
                        
                        # Handle long word that exceeds max_w
                        while word and fm.horizontalAdvance(word) > max_w:
                            part = ""
                            for i in range(1, len(word) + 1):
                                if fm.horizontalAdvance(word[:i]) > max_w:
                                    part = word[:i-1]
                                    if not part:
                                        part = word[:1]
                                    break
                            if not part:
                                part = word
                            wrapped_lines.append(part)
                            word = word[len(part):]
                        current_line = word
                if current_line:
                    wrapped_lines.append(current_line)
        self._wrapped_lines = wrapped_lines
        line_h = fm.height() * _LINE_SPACING
        self._total_height = line_h * len(self._wrapped_lines)

    def get_total_height(self) -> float:
        return self._total_height

    # ==================================================================
    # Scroll offset
    # ==================================================================

    def set_scroll_offset(self, offset: float):
        self._scroll_offset = offset
        self.update()

    # ==================================================================
    # Mode switching
    # ==================================================================

    @property
    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: str):
        if mode == self._mode:
            return
        self._mode = mode
        if mode == MODE_OVERLAY:
            self._apply_overlay_mode()
        else:
            self._apply_edit_mode()
        self.mode_changed.emit(mode)

    def toggle_mode(self):
        self.set_mode(MODE_OVERLAY if self._mode == MODE_EDIT else MODE_EDIT)

    # ------------------------------------------------------------------

    def _apply_edit_mode(self):
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )

        if sys.platform == "win32":
            self.show()  # need valid HWND first
            hwnd = int(self.winId())
            style = win32api.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            style &= ~win32con.WS_EX_TRANSPARENT
            style |= win32con.WS_EX_LAYERED
            win32api.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)

        self.show()
        self.activateWindow()

    def _apply_overlay_mode(self):
        self._save_geometry()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.show()

        if sys.platform == "win32":
            hwnd = int(self.winId())
            style = win32api.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            style |= win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT
            win32api.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)

    # ==================================================================
    # Painting
    # ==================================================================

    def paintEvent(self, event):                       # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        w, h = self.width(), self.height()

        # --- background ---------------------------------------------------
        if self._mode == MODE_EDIT:
            bg = QColor(self._bg_color)
            bg.setAlphaF(self._bg_opacity_edit)
            if self._bg_opacity_edit > 0:
                painter.fillRect(0, 0, w, h, bg)
            # Draw subtle border so window edges are visible, linked to bg opacity
            border_alpha = int(180 * self._bg_opacity_edit)
            if border_alpha > 0:
                painter.setPen(QPen(QColor(100, 100, 150, max(20, border_alpha)), 2))
                painter.drawRect(1, 1, w - 2, h - 2)
        elif self._bg_opacity_overlay > 0:
            bg = QColor(self._bg_color)
            bg.setAlphaF(self._bg_opacity_overlay)
            painter.fillRect(0, 0, w, h, bg)

        # --- placeholder when empty --------------------------------------
        if not self._lines:
            if self._mode == MODE_EDIT:
                painter.setFont(self._font)
                painter.setPen(QColor(120, 120, 140, 180))
                painter.drawText(
                    QRectF(0, 0, w, h),
                    Qt.AlignmentFlag.AlignCenter,
                    "Вставьте текст через окно настроек\n"
                    "или нажмите Ctrl+Shift+V",
                )
            painter.end()
            return

        # --- text rendering -----------------------------------------------
        painter.setFont(self._font)
        fm = QFontMetricsF(self._font)
        line_h = fm.height() * _LINE_SPACING
        centre_y = h / 2.0

        y_start = _PADDING - self._scroll_offset

        for idx, line_text in enumerate(self._wrapped_lines):
            y = y_start + idx * line_h

            # cull off-screen lines
            if y + line_h < -line_h:
                continue
            if y > h + line_h:
                break

            # -- karaoke colour selection --
            color = self._line_color(y, line_h, centre_y)

            # -- top/bottom fade --
            alpha = self._edge_fade_alpha(y, line_h, h)
            color.setAlphaF(color.alphaF() * alpha)

            if self._stroke_width > 0:
                path = QPainterPath()
                # Compute baseline exactly how Qt aligns Text when using AlignVCenter
                # Y is the bounding box top. The vertical center of bounding box is y + line_h/2.
                # Ascent is fm.ascent(). 
                baseline = y + (line_h - fm.height()) / 2.0 + fm.ascent()
                path.addText(_PADDING, baseline, self._font, line_text)
                
                stroke_color = QColor(self._stroke_color)
                stroke_color.setAlphaF(stroke_color.alphaF() * alpha)
                stroke_pen = QPen(stroke_color, self._stroke_width)
                stroke_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                painter.setPen(stroke_pen)
                painter.drawPath(path)
                painter.fillPath(path, color)
            else:
                painter.setPen(color)
                painter.drawText(
                    QRectF(_PADDING, y, w - 2 * _PADDING, line_h),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    line_text,
                )

        # --- centre-line indicator (edit mode only) -----------------------
        if self._karaoke_on and self._mode == MODE_EDIT:
            c = QColor(self._karaoke_color)
            c.setAlphaF(0.25)
            painter.setPen(QPen(c, 1, Qt.PenStyle.DashLine))
            painter.drawLine(0, int(centre_y), w, int(centre_y))

        # --- custom resize grip (edit mode only) --------------------------
        if self._mode == MODE_EDIT:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(120, 120, 150, 180))
            from PyQt6.QtGui import QPolygonF
            from PyQt6.QtCore import QPointF
            poly = QPolygonF([QPointF(w - 14, h), QPointF(w, h - 14), QPointF(w, h)])
            painter.drawPolygon(poly)

        painter.end()

    # ------------------------------------------------------------------
    # Colour helpers
    # ------------------------------------------------------------------

    def _line_color(self, y: float, line_h: float, centre_y: float) -> QColor:
        """Return the colour for a line at vertical position *y*."""
        if not self._karaoke_on:
            c = QColor(self._text_color)
            c.setAlphaF(self._text_opacity)
            return c

        line_mid = y + line_h / 2.0
        dist = abs(line_mid - centre_y)

        if dist < line_h * 0.5:
            # Centre line — full karaoke
            c = QColor(self._karaoke_color)
            c.setAlphaF(self._text_opacity)
            return c
        elif dist < line_h * (_KARAOKE_GLOW_LINES + 0.5):
            # Transition zone
            t = (dist - line_h * 0.5) / (line_h * _KARAOKE_GLOW_LINES)
            kc = hex_to_qcolor(self._karaoke_color.name(), self._text_opacity)
            tc = hex_to_qcolor(self._text_color.name(), self._text_opacity * 0.65)
            return interpolate_color(kc, tc, t)
        else:
            c = QColor(self._text_color)
            c.setAlphaF(self._text_opacity * 0.55)
            return c

    @staticmethod
    def _edge_fade_alpha(y: float, line_h: float, viewport_h: float) -> float:
        """Compute opacity multiplier for top/bottom edge fade."""
        line_mid = y + line_h / 2.0
        # top fade
        if line_mid < _FADE_ZONE:
            return max(0.0, line_mid / _FADE_ZONE)
        # bottom fade
        if line_mid > viewport_h - _FADE_ZONE:
            return max(0.0, (viewport_h - line_mid) / _FADE_ZONE)
        return 1.0

    # ==================================================================
    # Dragging and Resizing (edit mode)
    # ==================================================================

    def _in_resize_zone(self, pos) -> bool:
        return pos.x() >= self.width() - 20 and pos.y() >= self.height() - 20

    def mousePressEvent(self, event):                  # noqa: N802
        if self._mode == MODE_EDIT and event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            if self._in_resize_zone(pos):
                self._resizing = True
                self._drag_pos = event.globalPosition().toPoint()
            else:
                self._resizing = False
                self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):                   # noqa: N802
        if self._mode == MODE_EDIT:
            pos = event.position().toPoint()
            if not self._resizing and event.buttons() == Qt.MouseButton.NoButton:
                if self._in_resize_zone(pos):
                    self.setCursor(Qt.CursorShape.SizeFDiagCursor)
                else:
                    self.unsetCursor()
        
        if self._drag_pos is not None and event.buttons() & Qt.MouseButton.LeftButton:
            if getattr(self, '_resizing', False):
                diff = event.globalPosition().toPoint() - self._drag_pos
                self._drag_pos = event.globalPosition().toPoint()
                new_w = max(self.minimumWidth(), self.width() + diff.x())
                new_h = max(self.minimumHeight(), self.height() + diff.y())
                self.resize(new_w, new_h)
            else:
                self.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):                # noqa: N802
        self._drag_pos = None
        self._resizing = False
        super().mouseReleaseEvent(event)

    def resizeEvent(self, event):                      # noqa: N802
        super().resizeEvent(event)
        self._recalc_height()

    # ==================================================================
    # Property setters (called from settings window)
    # ==================================================================

    def set_font(self, family: str, size: int):
        self._font = QFont(family, size)
        self._font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        self._recalc_height()
        self.update()

    def set_text_color(self, hex_str: str):
        self._text_color = QColor(hex_str)
        self.update()

    def set_karaoke_color(self, hex_str: str):
        self._karaoke_color = QColor(hex_str)
        self.update()

    def set_karaoke_enabled(self, enabled: bool):
        self._karaoke_on = enabled
        self.update()

    def set_bg_opacity(self, opacity: float):
        self._bg_opacity_overlay = opacity
        self._bg_opacity_edit = opacity
        self.update()

    def set_text_opacity(self, opacity: float):
        self._text_opacity = opacity
        self.update()

    def set_stroke_color(self, hex_str: str):
        self._stroke_color = QColor(hex_str)
        self.update()

    def set_stroke_width(self, width: int):
        self._stroke_width = width
        self.update()

    # ==================================================================
    # Geometry persistence
    # ==================================================================

    def _save_geometry(self):
        g = self.geometry()
        self._cfg.set("window_geometry", {
            "x": g.x(), "y": g.y(),
            "width": g.width(), "height": g.height(),
        })

    def closeEvent(self, event):                       # noqa: N802
        self._save_geometry()
        super().closeEvent(event)
