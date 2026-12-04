"""
Overlay window for PhantomScript.

Renders scrolling text with QPainter.  Supports two modes:
  • EDIT    — frameless window with visible border/backdrop, draggable & resizable.
  • OVERLAY — frameless, always-on-top, transparent background,
              click-through (mouse events pass to windows below).

Optimised for 120 FPS scrolling via:
  • Native C++ word-wrapping (QTextLayout)
  • O(1) visible-line range culling
  • HiDPI-aware bounded LRU QImage line cache with premultiplied karaoke blending
"""

from __future__ import annotations

import math
import sys
from collections import OrderedDict

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
    QTextLayout,
    QTextOption,
)
from PyQt6.QtWidgets import QWidget

from .i18n import t

# Windows-only: click-through via extended window styles
if sys.platform == "win32":
    import win32api
    import win32con


# ======================================================================
# Constants
# ======================================================================

MODE_EDIT    = "edit"
MODE_OVERLAY = "overlay"

_PADDING = 24             # px left/right text padding
_LINE_SPACING = 1.6       # multiplier on font height
_FADE_ZONE = 60.0         # px height of top/bottom fade gradient
_KARAOKE_GLOW_LINES = 2   # lines around centre that transition colour
_MAX_CACHED_LINES = 128   # bounded LRU capacity for rendered line images


class OverlayWindow(QWidget):
    """Single teleprompter pane that can switch between edit and overlay."""

    mode_changed   = pyqtSignal(str)
    height_changed = pyqtSignal()
    geometry_edited = pyqtSignal()

    def __init__(
        self,
        config,
        panel_cfg: dict | None = None,
        initial_mode: str = MODE_EDIT,
        parent=None,
    ):
        super().__init__(parent)
        self._cfg = config
        self._mode = initial_mode

        # Text & layout state
        self._text = ""
        self._lines: list[str] = []
        self._wrapped_lines: list[str] = []
        self._scroll_offset = 0.0
        self._total_height = 0.0
        self._last_wrap_width = -1

        # Appearance (from config)
        self._font = QFont(
            config.get("font_family", "Segoe UI"),
            config.get("font_size", 28),
        )
        self._font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        self._fm = QFontMetricsF(self._font)
        self._line_h = self._fm.height() * _LINE_SPACING

        self._text_color         = QColor(config.get("text_color", "#FFFFFF"))
        self._text_opacity       = float(config.get("text_opacity", 1.0))
        self._bg_color           = QColor(config.get("bg_color", "#000000"))
        self._bg_opacity_edit    = float(config.get("bg_opacity_edit", 0.85))
        self._bg_opacity_overlay = float(config.get("bg_opacity_overlay", 0.0))
        self._karaoke_on         = bool(config.get("karaoke_enabled", True))
        self._karaoke_color      = QColor(config.get("karaoke_color", "#FFD700"))
        self._stroke_color       = QColor(config.get("stroke_color", "#000000"))
        self._stroke_width       = int(config.get("stroke_width", 2))

        # Bounded LRU cache: line_text -> (base_or_normal_img, karaoke_img_or_None)
        self._line_cache: OrderedDict[str, tuple[QImage, QImage | None]] = OrderedDict()
        self._scratch_blend: QImage | None = None
        self._cache_signature: tuple | None = None

        # Drag / resize state (edit mode only)
        self._drag_pos = None
        self._resizing = False
        self.setMouseTracking(True)

        # Window basics & initial geometry (before showing to avoid double layout)
        self.setWindowTitle("PhantomScript")
        self.setMinimumSize(300, 150)

        geom = (panel_cfg or {}).get("geometry", {})
        self.setGeometry(
            geom.get("x", 200),
            geom.get("y", 200),
            geom.get("width", 700),
            geom.get("height", 400),
        )

        init_text = (panel_cfg or {}).get("text", "")
        if init_text:
            self._text = init_text
            self._lines = init_text.splitlines()
        self._recalc_height()

        if self._mode == MODE_OVERLAY:
            self._apply_overlay_mode()
        else:
            self._apply_edit_mode()

    # ==================================================================
    # Text & fast native layout
    # ==================================================================

    def set_text(self, text: str):
        if text == self._text:
            return
        self._text = text
        self._lines = text.splitlines() if text else []
        self._recalc_height()
        self.update()

    def get_text(self) -> str:
        return self._text

    def _recalc_height(self):
        w = self.width()
        self._last_wrap_width = w
        max_w = max(50.0, float(w - 2 * _PADDING))
        fm = self._fm

        opt = QTextOption(Qt.AlignmentFlag.AlignLeft)
        opt.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)

        wrapped_lines: list[str] = []
        for line in self._lines:
            if not line.strip():
                wrapped_lines.append("")
                continue
            if "\t" not in line and fm.horizontalAdvance(line) <= max_w:
                wrapped_lines.append(line)
                continue

            layout = QTextLayout(line, self._font)
            layout.setTextOption(opt)
            layout.beginLayout()
            while True:
                tl = layout.createLine()
                if not tl.isValid():
                    break
                tl.setLineWidth(max_w)
                start = tl.textStart()
                length = tl.textLength()
                wrapped_lines.append(line[start : start + length].rstrip(" "))
            layout.endLayout()

        self._wrapped_lines = wrapped_lines
        old_h = self._total_height
        self._total_height = self._line_h * len(self._wrapped_lines)
        if abs(self._total_height - old_h) > 1e-4:
            self.height_changed.emit()

    def get_total_height(self) -> float:
        return self._total_height

    # ==================================================================
    # Scroll offset
    # ==================================================================

    def set_scroll_offset(self, offset: float):
        if abs(offset - self._scroll_offset) < 1e-4:
            return
        self._scroll_offset = offset
        if self.isVisible():
            self.repaint()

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

    def _apply_edit_mode(self):
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.show()

        if sys.platform == "win32":
            hwnd = int(self.winId())
            style = win32api.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            style &= ~win32con.WS_EX_TRANSPARENT
            style |= win32con.WS_EX_LAYERED
            win32api.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)

        self.activateWindow()

    def _apply_overlay_mode(self):
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.show()

        if sys.platform == "win32":
            hwnd = int(self.winId())
            style = win32api.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            style |= win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT
            win32api.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, style)

    # ==================================================================
    # Cached line rendering & Painting
    # ==================================================================

    def _invalidate_cache(self):
        self._line_cache.clear()
        self._scratch_blend = None
        self._cache_signature = None

    def _ensure_cache_valid(self, w: int, dpr: float):
        sig = (
            w,
            round(dpr, 4),
            self._font.family(),
            self._font.pointSize(),
            self._karaoke_on,
            self._text_color.rgba(),
            self._karaoke_color.rgba(),
            round(self._text_opacity, 4),
            self._stroke_color.rgba(),
            self._stroke_width,
        )
        if sig != self._cache_signature:
            self._line_cache.clear()
            self._scratch_blend = None
            self._cache_signature = sig

    def _render_single_img(
        self,
        phys_w: int,
        phys_h: int,
        dpr: float,
        w: int,
        pad_extra: int,
        line_text: str,
        path: QPainterPath | None,
        fill_color: QColor,
        stroke_pen: QPen | None,
    ) -> QImage:
        img = QImage(phys_w, phys_h, QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(0)

        lp = QPainter(img)
        lp.setRenderHint(QPainter.RenderHint.Antialiasing)
        lp.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        if path is not None and stroke_pen is not None:
            lp.setPen(stroke_pen)
            lp.drawPath(path)
            lp.fillPath(path, fill_color)
        else:
            lp.setFont(self._font)
            lp.setPen(fill_color)
            lp.drawText(
                QRectF(_PADDING, pad_extra, w - 2 * _PADDING, self._line_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                line_text,
            )
        lp.end()
        return img

    def _get_cached_line(
        self,
        line_text: str,
        w: int,
        dpr: float,
        pad_extra: int,
        phys_w: int,
        phys_h: int,
    ) -> tuple[QImage, QImage | None]:
        cached = self._line_cache.get(line_text)
        if cached is not None:
            self._line_cache.move_to_end(line_text)
            return cached

        path: QPainterPath | None = None
        stroke_pen: QPen | None = None
        if self._stroke_width > 0:
            path = QPainterPath()
            baseline = pad_extra + (self._line_h - self._fm.height()) * 0.5 + self._fm.ascent()
            path.addText(_PADDING, baseline, self._font, line_text)
            stroke_pen = QPen(self._stroke_color, self._stroke_width)
            stroke_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

        if self._karaoke_on:
            base_fill = QColor(self._text_color)
            base_fill.setAlphaF(self._text_opacity * 0.55)
            kara_fill = QColor(self._karaoke_color)
            kara_fill.setAlphaF(self._text_opacity)

            img_base = self._render_single_img(
                phys_w, phys_h, dpr, w, pad_extra, line_text, path, base_fill, stroke_pen
            )
            img_kara = self._render_single_img(
                phys_w, phys_h, dpr, w, pad_extra, line_text, path, kara_fill, stroke_pen
            )
            entry: tuple[QImage, QImage | None] = (img_base, img_kara)
        else:
            norm_fill = QColor(self._text_color)
            norm_fill.setAlphaF(self._text_opacity)
            img_norm = self._render_single_img(
                phys_w, phys_h, dpr, w, pad_extra, line_text, path, norm_fill, stroke_pen
            )
            entry = (img_norm, None)

        self._line_cache[line_text] = entry
        if len(self._line_cache) > _MAX_CACHED_LINES:
            self._line_cache.popitem(last=False)
        return entry

    def paintEvent(self, event):                       # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        w, h = self.width(), self.height()

        # --- background ---------------------------------------------------
        if self._mode == MODE_EDIT:
            bg = QColor(self._bg_color)
            # Keep >= 1/255 alpha in Edit Mode so WS_EX_LAYERED stays mouse-draggable at 0%
            bg.setAlphaF(max(self._bg_opacity_edit, 1.0 / 255.0))
            painter.fillRect(0, 0, w, h, bg)

            border_alpha = max(80, int(180 * self._bg_opacity_edit))
            painter.setPen(QPen(QColor(100, 100, 150, border_alpha), 2))
            painter.drawRect(1, 1, w - 2, h - 2)
        elif self._bg_opacity_overlay > 0.0:
            bg = QColor(self._bg_color)
            bg.setAlphaF(self._bg_opacity_overlay)
            painter.fillRect(0, 0, w, h, bg)

        # --- placeholder when empty --------------------------------------
        if not self._wrapped_lines:
            if self._mode == MODE_EDIT:
                painter.setFont(self._font)
                painter.setPen(QColor(120, 120, 140, 180))
                painter.drawText(
                    QRectF(_PADDING, 0, max(50, w - 2 * _PADDING), h),
                    Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                    t("overlay_placeholder"),
                )
                self._draw_resize_grip(painter, w, h)
            painter.end()
            return

        # --- O(1) visible-line range & cached blitting --------------------
        dpr = self.devicePixelRatioF()
        self._ensure_cache_valid(w, dpr)

        line_h = self._line_h
        centre_y = h * 0.5
        y_start = _PADDING - self._scroll_offset
        pad_extra = max(12, self._stroke_width + 6)
        line_img_h = int(math.ceil(line_h)) + 2 * pad_extra
        phys_w = max(1, math.ceil(w * dpr))
        phys_h = max(1, math.ceil(line_img_h * dpr))

        total_lines = len(self._wrapped_lines)
        first_idx = max(0, int((-line_h - y_start) // line_h))
        last_idx = min(total_lines, int((h + line_h - y_start) // line_h) + 1)

        half_lh = line_h * 0.5
        glow_span = line_h * _KARAOKE_GLOW_LINES
        glow_outer = half_lh + glow_span

        for idx in range(first_idx, last_idx):
            line_text = self._wrapped_lines[idx]
            if not line_text:
                continue

            y = y_start + idx * line_h
            alpha = self._edge_fade_alpha(y, line_h, h)
            if alpha <= 0.002:
                continue

            img_base, img_kara = self._get_cached_line(
                line_text, w, dpr, pad_extra, phys_w, phys_h
            )

            if alpha < 0.999:
                painter.setOpacity(alpha)

            draw_y = y - pad_extra
            if not self._karaoke_on or img_kara is None:
                painter.drawImage(QPointF(0.0, draw_y), img_base)
            else:
                dist = abs((y + half_lh) - centre_y)
                if dist < half_lh:
                    painter.drawImage(QPointF(0.0, draw_y), img_kara)
                elif dist >= glow_outer:
                    painter.drawImage(QPointF(0.0, draw_y), img_base)
                else:
                    blend_t = (dist - half_lh) / glow_span
                    if (
                        self._scratch_blend is None
                        or self._scratch_blend.width() != phys_w
                        or self._scratch_blend.height() != phys_h
                    ):
                        self._scratch_blend = QImage(
                            phys_w, phys_h, QImage.Format.Format_ARGB32_Premultiplied
                        )
                        self._scratch_blend.setDevicePixelRatio(dpr)

                    self._scratch_blend.fill(0)
                    bp = QPainter(self._scratch_blend)
                    bp.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
                    bp.setOpacity(1.0 - blend_t)
                    bp.drawImage(0, 0, img_kara)
                    bp.setOpacity(blend_t)
                    bp.drawImage(0, 0, img_base)
                    bp.end()

                    painter.drawImage(QPointF(0.0, draw_y), self._scratch_blend)

            if alpha < 0.999:
                painter.setOpacity(1.0)

        # --- edit-mode guides & resize grip -------------------------------
        if self._mode == MODE_EDIT:
            if self._karaoke_on:
                c = QColor(self._karaoke_color)
                c.setAlphaF(0.25)
                painter.setPen(QPen(c, 1, Qt.PenStyle.DashLine))
                painter.drawLine(0, int(centre_y), w, int(centre_y))
            self._draw_resize_grip(painter, w, h)

        painter.end()

    @staticmethod
    def _draw_resize_grip(painter: QPainter, w: int, h: int):
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(120, 120, 150, 180))
        poly = QPolygonF([QPointF(w - 14, h), QPointF(w, h - 14), QPointF(w, h)])
        painter.drawPolygon(poly)

    @staticmethod
    def _edge_fade_alpha(y: float, line_h: float, viewport_h: float) -> float:
        """Compute opacity multiplier for top/bottom edge fade."""
        line_mid = y + line_h * 0.5
        if line_mid < _FADE_ZONE:
            return max(0.0, line_mid / _FADE_ZONE)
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
            if self._resizing:
                diff = event.globalPosition().toPoint() - self._drag_pos
                self._drag_pos = event.globalPosition().toPoint()
                new_w = max(self.minimumWidth(), self.width() + diff.x())
                new_h = max(self.minimumHeight(), self.height() + diff.y())
                self.resize(new_w, new_h)
            else:
                self.move(event.globalPosition().toPoint() - self._drag_pos)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):                # noqa: N802
        if self._drag_pos is not None:
            self._drag_pos = None
            self._resizing = False
            self.geometry_edited.emit()
        super().mouseReleaseEvent(event)

    def resizeEvent(self, event):                      # noqa: N802
        super().resizeEvent(event)
        if self.width() != self._last_wrap_width:
            self._recalc_height()

    # ==================================================================
    # Property setters (called from settings window / manager)
    # ==================================================================

    def set_font(self, family: str, size: int):
        if self._font.family() == family and self._font.pointSize() == size:
            return
        self._font = QFont(family, size)
        self._font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        self._fm = QFontMetricsF(self._font)
        self._line_h = self._fm.height() * _LINE_SPACING
        self._invalidate_cache()
        self._recalc_height()
        self.update()

    def set_text_color(self, hex_str: str):
        c = QColor(hex_str)
        if c != self._text_color:
            self._text_color = c
            self._invalidate_cache()
            self.update()

    def set_karaoke_color(self, hex_str: str):
        c = QColor(hex_str)
        if c != self._karaoke_color:
            self._karaoke_color = c
            self._invalidate_cache()
            self.update()

    def set_karaoke_enabled(self, enabled: bool):
        if self._karaoke_on != enabled:
            self._karaoke_on = enabled
            self._invalidate_cache()
            self.update()

    def set_bg_opacity(self, opacity: float):
        self._bg_opacity_overlay = opacity
        self._bg_opacity_edit = opacity
        self.update()

    def set_text_opacity(self, opacity: float):
        if abs(self._text_opacity - opacity) > 1e-4:
            self._text_opacity = opacity
            self._invalidate_cache()
            self.update()

    def set_stroke_color(self, hex_str: str):
        c = QColor(hex_str)
        if c != self._stroke_color:
            self._stroke_color = c
            self._invalidate_cache()
            self.update()

    def set_stroke_width(self, width: int):
        if self._stroke_width != width:
            self._stroke_width = width
            self._invalidate_cache()
            self.update()
