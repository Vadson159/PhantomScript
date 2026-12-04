"""
Overlay manager for PhantomScript.

Manages multiple OverlayWindow instances (panels) and keeps their scroll
positions synchronised through a shared ScrollEngine.  Visual settings
(font, colour, opacity, stroke) are applied to **all** panels simultaneously.
"""

from __future__ import annotations

import logging

from PyQt6.QtCore import QObject, pyqtSignal

from .i18n import t
from .overlay_window import MODE_EDIT, MODE_OVERLAY, OverlayWindow
from .scroll_engine import ScrollEngine

log = logging.getLogger(__name__)


class OverlayManager(QObject):
    """Creates, destroys, and synchronises overlay panels."""

    panel_count_changed    = pyqtSignal(int)   # new panel count
    mode_changed           = pyqtSignal(str)   # MODE_EDIT / MODE_OVERLAY
    panel_geometry_changed = pyqtSignal()      # emitted after drag/resize finishes

    def __init__(self, config, scroll_engine: ScrollEngine, parent=None):
        super().__init__(parent)
        self._cfg = config
        self._engine = scroll_engine
        self._panels: list[OverlayWindow] = []
        self._mode = MODE_EDIT

        self._bootstrap_panels()

    # ==================================================================
    # Panel creation / removal / reload
    # ==================================================================

    def _bootstrap_panels(self):
        panels_cfg = self._cfg.get("panels")
        if panels_cfg and isinstance(panels_cfg, list):
            for pcfg in panels_cfg:
                self._create_panel(pcfg)
        if not self._panels:
            self._create_panel(None)
        self._refresh_max_offset()

    def _create_panel(self, panel_cfg: dict | None) -> OverlayWindow:
        panel = OverlayWindow(
            self._cfg,
            panel_cfg=panel_cfg,
            initial_mode=self._mode,
        )
        panel.set_scroll_offset(self._engine.offset)

        self._engine.offset_changed.connect(panel.set_scroll_offset)
        panel.height_changed.connect(self._refresh_max_offset)
        panel.geometry_edited.connect(self.panel_geometry_changed.emit)

        self._panels.append(panel)
        return panel

    def _destroy_panel(self, panel: OverlayWindow):
        for sig, slot in (
            (self._engine.offset_changed, panel.set_scroll_offset),
            (panel.height_changed, self._refresh_max_offset),
            (panel.geometry_edited, self.panel_geometry_changed.emit),
        ):
            try:
                sig.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        panel.close()
        panel.deleteLater()

    def reload_from_config(self):
        """Rebuild all panels and apply visual settings from current config."""
        for p in self._panels:
            self._destroy_panel(p)
        self._panels.clear()
        self._bootstrap_panels()
        self.panel_count_changed.emit(len(self._panels))

    def add_panel(self) -> int:
        """Add a new panel positioned below the last one.  Returns its index."""
        new_cfg: dict | None = None
        if self._panels:
            last_g = self._panels[-1].geometry()
            new_cfg = {
                "geometry": {
                    "x": last_g.x(),
                    "y": last_g.y() + last_g.height() + 30,
                    "width": last_g.width(),
                    "height": last_g.height(),
                }
            }
        self._create_panel(new_cfg)
        idx = len(self._panels) - 1
        self._refresh_max_offset()
        self.panel_count_changed.emit(len(self._panels))
        log.info("Added panel #%d (total: %d)", idx, len(self._panels))
        return idx

    def remove_panel(self, index: int) -> bool:
        """Remove panel at *index*.  Refuses if only one panel remains."""
        if len(self._panels) <= 1 or not (0 <= index < len(self._panels)):
            return False

        panel = self._panels.pop(index)
        self._destroy_panel(panel)

        self._refresh_max_offset()
        self.panel_count_changed.emit(len(self._panels))
        log.info("Removed panel #%d (total: %d)", index, len(self._panels))
        return True

    # ==================================================================
    # Accessors
    # ==================================================================

    def get_panel(self, index: int) -> OverlayWindow | None:
        return self._panels[index] if 0 <= index < len(self._panels) else None

    @property
    def panel_count(self) -> int:
        return len(self._panels)

    @property
    def panels(self) -> list[OverlayWindow]:
        return list(self._panels)

    def set_text(self, index: int, text: str):
        p = self.get_panel(index)
        if p:
            p.set_text(text)
            self._refresh_max_offset()

    def get_text(self, index: int) -> str:
        p = self.get_panel(index)
        return p.get_text() if p else ""

    def refresh_overlays(self):
        """Repaint all panels (e.g. after language change)."""
        for p in self._panels:
            p.update()

    # ==================================================================
    # Mode switching (all panels at once)
    # ==================================================================

    def toggle_mode(self):
        self._mode = MODE_OVERLAY if self._mode == MODE_EDIT else MODE_EDIT
        for p in self._panels:
            p.set_mode(self._mode)
        self.mode_changed.emit(self._mode)

    @property
    def mode(self) -> str:
        return self._mode

    # ==================================================================
    # Visual settings — broadcast to every panel
    # ==================================================================

    def set_font(self, family: str, size: int):
        for p in self._panels:
            p.set_font(family, size)
        self._refresh_max_offset()

    def set_text_color(self, hex_str: str):
        for p in self._panels:
            p.set_text_color(hex_str)

    def set_karaoke_color(self, hex_str: str):
        for p in self._panels:
            p.set_karaoke_color(hex_str)

    def set_karaoke_enabled(self, enabled: bool):
        for p in self._panels:
            p.set_karaoke_enabled(enabled)

    def set_bg_opacity(self, opacity: float):
        for p in self._panels:
            p.set_bg_opacity(opacity)

    def set_text_opacity(self, opacity: float):
        for p in self._panels:
            p.set_text_opacity(opacity)

    def set_stroke_color(self, hex_str: str):
        for p in self._panels:
            p.set_stroke_color(hex_str)

    def set_stroke_width(self, width: int):
        for p in self._panels:
            p.set_stroke_width(width)

    # ==================================================================
    # Scroll sync helpers
    # ==================================================================

    def _refresh_max_offset(self):
        """Set engine max_offset to the tallest panel's height."""
        if not self._panels:
            self._engine.set_max_offset(0.0)
            return
        max_h = max(p.get_total_height() for p in self._panels)
        self._engine.set_max_offset(max_h)

    # ==================================================================
    # Persistence
    # ==================================================================

    def save_to_config(self):
        """Serialise every panel's text and geometry into the config."""
        data = []
        panel_prefix = t("panel_name")
        for i, panel in enumerate(self._panels):
            g = panel.geometry()
            data.append({
                "name": f"{panel_prefix} {i + 1}",
                "text": panel.get_text(),
                "geometry": {
                    "x": g.x(),
                    "y": g.y(),
                    "width": g.width(),
                    "height": g.height(),
                },
            })
        self._cfg.set("panels", data)

    def close_all(self):
        for p in self._panels:
            p.close()
