"""
Main application coordinator for PhantomScript — Phase 2+3.

Creates all components, wires signals, and provides a system-tray icon.
Now uses OverlayManager for multi-panel synchronised scrolling.
"""

from __future__ import annotations

import logging

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .config import Config
from .hotkey_manager import HotkeyManager
from .i18n import set_language, t
from .overlay_manager import OverlayManager
from .overlay_window import MODE_EDIT, MODE_OVERLAY
from .scroll_engine import ScrollEngine
from .settings_window import SettingsWindow

log = logging.getLogger(__name__)


class PhantomApp:
    """Top-level controller that owns all PhantomScript components."""

    def __init__(self, app: QApplication):
        self._qapp = app
        self._qapp.setQuitOnLastWindowClosed(False)
        self._qapp.setStyle("Fusion")

        # --- Config -------------------------------------------------------
        self._config = Config("config.json")
        set_language(self._config.get("language", "en"))

        # --- Core ---------------------------------------------------------
        self._engine = ScrollEngine(
            initial_speed=self._config.get("scroll_speed", 30),
        )
        self._manager = OverlayManager(self._config, self._engine)
        self._hotkeys = HotkeyManager()
        self._settings = SettingsWindow(self._config)

        # --- Pre-load panel texts into settings ---------------------------
        self._sync_panel_texts_to_settings()

        # --- Wiring -------------------------------------------------------
        self._wire_engine()
        self._wire_hotkeys()
        self._wire_settings()
        self._wire_manager()

        # --- System tray --------------------------------------------------
        self._build_tray()

        # --- Register hotkeys from config ---------------------------------
        self._hotkeys.register(self._config.hotkeys)

        # --- Show windows -------------------------------------------------
        self._settings.show()
        log.info("PhantomScript started (%d panel(s)).", self._manager.panel_count)

    # ==================================================================
    # Pre-load helpers
    # ==================================================================

    def _sync_panel_texts_to_settings(self):
        """Push initial panel texts from config into the settings UI."""
        panels_cfg = self._config.get("panels", [])
        for i, pcfg in enumerate(panels_cfg):
            text = pcfg.get("text", "")
            if text:
                self._settings.set_panel_text(i, text)

    # ==================================================================
    # Engine ↔ UI
    # ==================================================================

    def _wire_engine(self):
        self._engine.state_changed.connect(self._settings.update_play_state)
        self._engine.speed_changed.connect(self._settings.update_speed_display)

    # ==================================================================
    # Hotkeys → actions
    # ==================================================================

    def _wire_hotkeys(self):
        hk = self._hotkeys
        hk.play_pause.connect(self._on_play_pause)
        hk.speed_up.connect(self._on_speed_up)
        hk.speed_down.connect(self._on_speed_down)
        hk.nudge_up.connect(self._on_nudge_up)
        hk.nudge_down.connect(self._on_nudge_down)
        hk.toggle_mode.connect(self._on_toggle_mode)
        hk.paste_text.connect(self._on_paste_text)
        hk.reset_scroll.connect(self._on_reset)

    # ==================================================================
    # Settings → components
    # ==================================================================

    def _wire_settings(self):
        sw = self._settings

        # Per-panel text
        sw.panel_text_changed.connect(self._on_panel_text)
        sw.panel_add_requested.connect(self._on_add_panel)
        sw.panel_remove_requested.connect(self._on_remove_panel)

        # Shared visuals → OverlayManager broadcasts to all panels
        sw.font_changed.connect(self._manager.set_font)
        sw.font_changed.connect(lambda f, s: (self._config.set("font_family", f), self._config.set("font_size", s)))
        
        sw.text_color_changed.connect(self._manager.set_text_color)
        sw.text_color_changed.connect(lambda c: self._config.set("text_color", c))
        
        sw.karaoke_color_changed.connect(self._manager.set_karaoke_color)
        sw.karaoke_color_changed.connect(lambda c: self._config.set("karaoke_color", c))
        
        sw.stroke_color_changed.connect(self._manager.set_stroke_color)
        sw.stroke_color_changed.connect(lambda c: self._config.set("stroke_color", c))

        sw.stroke_width_changed.connect(self._manager.set_stroke_width)
        sw.stroke_width_changed.connect(lambda w: self._config.set("stroke_width", w))

        sw.karaoke_toggled.connect(self._manager.set_karaoke_enabled)
        sw.karaoke_toggled.connect(lambda e: self._config.set("karaoke_enabled", e))
        
        sw.bg_opacity_changed.connect(self._manager.set_bg_opacity)
        sw.bg_opacity_changed.connect(lambda o: self._config.set("bg_opacity_overlay", o))
        
        sw.text_opacity_changed.connect(self._manager.set_text_opacity)
        sw.text_opacity_changed.connect(lambda o: self._config.set("text_opacity", o))
        
        sw.speed_changed.connect(self._engine.set_speed)
        sw.speed_changed.connect(lambda s: self._config.set("scroll_speed", s))

        # Actions
        sw.play_pause_requested.connect(self._on_play_pause)
        sw.toggle_requested.connect(self._on_toggle_mode)
        sw.reset_requested.connect(self._on_reset)
        sw.quit_requested.connect(self._quit)

        # Hotkeys
        sw.hotkeys_apply_requested.connect(self._on_hotkeys_apply)

        # Config I/O
        sw.config_export_requested.connect(self._on_config_export)
        sw.config_import_requested.connect(self._on_config_import)

    # ==================================================================
    # Manager signals
    # ==================================================================

    def _wire_manager(self):
        pass  # Currently manager events handled inline

    # ==================================================================
    # Action handlers
    # ==================================================================

    def _on_play_pause(self):
        self._engine.toggle()
        playing = self._engine.is_playing
        status = t("status_playing") if playing else t("status_paused")
        self._settings.update_status(f"{status}  •  {t('status_speed')}: {int(self._engine.speed)} px/s")

    def _on_speed_up(self):
        self._engine.adjust_speed(self._config.get("speed_step", 5))
        self._settings.update_status(f"{t('status_speed')}: {int(self._engine.speed)} px/s")

    def _on_speed_down(self):
        self._engine.adjust_speed(-self._config.get("speed_step", 5))
        self._settings.update_status(f"{t('status_speed')}: {int(self._engine.speed)} px/s")

    def _on_nudge_up(self):
        self._engine.nudge(-self._config.get("nudge_step", 50))

    def _on_nudge_down(self):
        self._engine.nudge(self._config.get("nudge_step", 50))

    def _on_toggle_mode(self):
        self._manager.toggle_mode()
        overlay = (self._manager.mode == MODE_OVERLAY)
        status = t("status_overlay") if overlay else t("status_edit")
        self._settings.update_status(status)

    def _on_paste_text(self):
        cb = QApplication.clipboard()
        if cb and cb.text():
            idx = self._settings._current_panel_index
            self._settings.set_panel_text(idx, cb.text())
            self._settings.update_status(
                t("status_pasted") + str(idx+1)
            )

    def _on_reset(self):
        self._engine.reset()
        self._settings.update_status(t("status_reset"))

    # -- Panel management --

    def _on_panel_text(self, index: int, text: str):
        self._manager.set_text(index, text)

    def _on_add_panel(self):
        idx = self._manager.add_panel()
        self._settings.notify_panel_added(idx)
        self._settings.update_status(t('panel_added') + str(idx+1))

    def _on_remove_panel(self, index: int):
        if self._manager.remove_panel(index):
            self._settings.notify_panel_removed(index)
            self._settings.update_status(t("panel_removed"))

    # -- Hotkeys reconfiguration --

    def _on_hotkeys_apply(self, new_hotkeys: dict[str, str]):
        self._config.hotkeys = new_hotkeys
        self._hotkeys.unregister_all()
        self._hotkeys.register(new_hotkeys)
        self._config.save()
        log.info("Hotkeys re-registered: %s", new_hotkeys)

    # -- Config I/O --

    def _on_config_export(self, path: str):
        try:
            self._manager.save_to_config()
            self._config.export_to(path)
            log.info("Config exported to %s", path)
        except Exception:
            log.exception("Config export failed")
            self._settings.update_status("❌ Ошибка экспорта")

    def _on_config_import(self, path: str):
        try:
            self._config.import_from(path)
            self._settings.reload_from_config()
            # Re-register hotkeys
            self._hotkeys.unregister_all()
            self._hotkeys.register(self._config.hotkeys)
            # Update engine speed
            self._engine.set_speed(self._config.get("scroll_speed", 30))
            self._settings.update_status("📂 Настройки импортированы (перезапустите для панелей)")
            self._config.save()
            log.info("Config imported from %s", path)
        except Exception:
            log.exception("Config import failed")
            self._settings.update_status("❌ Ошибка импорта")

    # ==================================================================
    # System tray
    # ==================================================================

    def _build_tray(self):
        self._tray = QSystemTrayIcon(self._make_tray_icon(), self._qapp)
        self._tray.setToolTip("PhantomScript")

        self._tray_menu = QMenu()
        self._tray_menu.setStyleSheet(
            "QMenu{background:#1a1a28;color:#e0e0e8;border:1px solid #2a2a3e;}"
            "QMenu::item:selected{background:#3d3d6b;}"
        )

        settings_action = self._tray_menu.addAction(t("tray_settings"))
        settings_action.triggered.connect(self._settings.showNormal)
        settings_action.triggered.connect(self._settings.activateWindow)

        play_action = self._tray_menu.addAction(t("tray_play"))
        play_action.triggered.connect(self._on_play_pause)

        toggle_action = self._tray_menu.addAction(t("tray_toggle"))
        toggle_action.triggered.connect(self._on_toggle_mode)

        self._tray_menu.addSeparator()
        quit_action = self._tray_menu.addAction(t("tray_quit"))
        quit_action.triggered.connect(self._quit)

        self._tray.setContextMenu(self._tray_menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _show_settings(self):
        self._settings.show()
        self._settings.raise_()
        self._settings.activateWindow()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_settings()

    def _quit(self):
        self._hotkeys.unregister_all()
        self._engine.pause()
        self._manager.save_to_config()
        self._config.save()
        self._manager.close_all()
        self._tray.hide()
        self._qapp.quit()

    # ------------------------------------------------------------------

    @staticmethod
    def _make_tray_icon() -> QIcon:
        sz = 64
        pm = QPixmap(sz, sz)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(QColor("#5b5bd6"))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(4, 4, sz - 8, sz - 8)
        p.setPen(QColor("#ffffff"))
        f = p.font()
        f.setPixelSize(36)
        f.setBold(True)
        p.setFont(f)
        p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, "P")
        p.end()
        return QIcon(pm)
