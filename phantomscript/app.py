"""
Main application coordinator for PhantomScript.

Creates all components, wires signals, manages debounced auto-persistence,
synchronises hotkey activation with Edit/Overlay mode, and provides a
system-tray icon with live language updates.
"""

from __future__ import annotations

import logging
from pathlib import Path

from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from .config import Config
from .hotkey_manager import HotkeyManager
from .i18n import set_language, t
from .overlay_manager import OverlayManager
from .overlay_window import MODE_OVERLAY
from .scroll_engine import ScrollEngine
from .settings_window import SettingsWindow

log = logging.getLogger(__name__)


class PhantomApp:
    """Top-level controller that owns all PhantomScript components."""

    def __init__(self, app: QApplication):
        self._qapp = app
        self._qapp.setQuitOnLastWindowClosed(False)
        self._qapp.setStyle("Fusion")
        self._app_icon = self._make_tray_icon()
        self._qapp.setWindowIcon(self._app_icon)

        # --- Config -------------------------------------------------------
        self._config = Config()
        set_language(self._config.get("language", "en"))

        # Debounced auto-save timer (1.5 s after last edit/setting change)
        self._save_timer = QTimer()
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(1500)
        self._save_timer.timeout.connect(self._persist_state)

        # --- Core ---------------------------------------------------------
        self._engine = ScrollEngine(
            initial_speed=self._config.get("scroll_speed", 30),
        )
        self._manager = OverlayManager(self._config, self._engine)
        self._hotkeys = HotkeyManager()
        # Suppress gameplay/scroll hotkeys in Edit Mode (toggle_mode & paste_text remain active)
        self._hotkeys.set_enabled(self._manager.mode == MODE_OVERLAY)
        self._settings = SettingsWindow(self._config)

        # --- Wiring -------------------------------------------------------
        self._wire_engine()
        self._wire_hotkeys()
        self._wire_settings()
        self._wire_manager()

        # --- Show UI early, then tray & global hooks ----------------------
        self._settings.show()
        self._build_tray()
        self._hotkeys.register(self._config.hotkeys)
        log.info("PhantomScript started (%d panel(s)).", self._manager.panel_count)

    # ==================================================================
    # Persistence helper
    # ==================================================================

    def _schedule_save(self, *_args):
        self._save_timer.start()

    def _persist_state(self):
        try:
            self._settings.flush_pending_text()
            self._settings.save_geometry_to_config()
            self._manager.save_to_config()
            self._config.save()
        except Exception:
            log.exception("Failed to auto-save configuration")

    # ==================================================================
    # Engine ↔ UI
    # ==================================================================

    def _wire_engine(self):
        self._engine.state_changed.connect(self._settings.update_play_state)
        self._engine.speed_changed.connect(self._settings.update_speed_display)
        self._engine.speed_changed.connect(self._on_engine_speed_changed)
        self._engine.direction_changed.connect(self._settings.update_reverse_state)

    def _on_engine_speed_changed(self, speed: float):
        self._config.set("scroll_speed", speed)
        self._schedule_save()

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
        hk.reverse_scroll.connect(self._on_reverse)

    # ==================================================================
    # Settings → components
    # ==================================================================

    def _wire_settings(self):
        sw = self._settings

        # Per-panel text & lifecycle
        sw.panel_text_changed.connect(self._on_panel_text)
        sw.panel_add_requested.connect(self._on_add_panel)
        sw.panel_remove_requested.connect(self._on_remove_panel)

        # Shared visuals → OverlayManager broadcasts to all panels
        sw.font_changed.connect(self._on_font_changed)
        sw.text_color_changed.connect(self._on_text_color_changed)
        sw.karaoke_color_changed.connect(self._on_karaoke_color_changed)
        sw.stroke_color_changed.connect(self._on_stroke_color_changed)
        sw.stroke_width_changed.connect(self._on_stroke_width_changed)
        sw.karaoke_toggled.connect(self._on_karaoke_toggled)
        sw.bg_opacity_changed.connect(self._on_bg_opacity_changed)
        sw.text_opacity_changed.connect(self._on_text_opacity_changed)
        sw.speed_changed.connect(self._engine.set_speed)

        # Actions
        sw.play_pause_requested.connect(self._on_play_pause)
        sw.toggle_requested.connect(self._on_toggle_mode)
        sw.reverse_requested.connect(self._on_reverse)
        sw.reset_requested.connect(self._on_reset)
        sw.quit_requested.connect(self._quit)
        sw.language_changed.connect(self._on_language_changed)

        # Hotkeys & Config I/O
        sw.hotkeys_apply_requested.connect(self._on_hotkeys_apply)
        sw.config_export_requested.connect(self._on_config_export)
        sw.config_import_requested.connect(self._on_config_import)

    # ==================================================================
    # Manager signals
    # ==================================================================

    def _wire_manager(self):
        self._manager.mode_changed.connect(self._on_mode_changed)
        self._manager.panel_geometry_changed.connect(self._schedule_save)

    def _on_mode_changed(self, mode: str):
        self._hotkeys.set_enabled(mode == MODE_OVERLAY)

    # ==================================================================
    # Visual setting handlers
    # ==================================================================

    def _on_font_changed(self, family: str, size: int):
        self._manager.set_font(family, size)
        self._config.set("font_family", family)
        self._config.set("font_size", size)
        self._schedule_save()

    def _on_text_color_changed(self, color: str):
        self._manager.set_text_color(color)
        self._config.set("text_color", color)
        self._schedule_save()

    def _on_karaoke_color_changed(self, color: str):
        self._manager.set_karaoke_color(color)
        self._config.set("karaoke_color", color)
        self._schedule_save()

    def _on_stroke_color_changed(self, color: str):
        self._manager.set_stroke_color(color)
        self._config.set("stroke_color", color)
        self._schedule_save()

    def _on_stroke_width_changed(self, width: int):
        self._manager.set_stroke_width(width)
        self._config.set("stroke_width", width)
        self._schedule_save()

    def _on_karaoke_toggled(self, enabled: bool):
        self._manager.set_karaoke_enabled(enabled)
        self._config.set("karaoke_enabled", enabled)
        self._schedule_save()

    def _on_bg_opacity_changed(self, opacity: float):
        self._manager.set_bg_opacity(opacity)
        self._config.set("bg_opacity_overlay", opacity)
        self._schedule_save()

    def _on_text_opacity_changed(self, opacity: float):
        self._manager.set_text_opacity(opacity)
        self._config.set("text_opacity", opacity)
        self._schedule_save()

    # ==================================================================
    # Action handlers
    # ==================================================================

    def _on_play_pause(self):
        self._engine.toggle()
        playing = self._engine.is_playing
        status = t("status_playing") if playing else t("status_paused")
        self._settings.update_status(f"{status}  •  {t('status_speed')}{int(round(self._engine.speed))} px/s")

    def _on_speed_up(self):
        self._engine.adjust_speed(self._config.get("speed_step", 5))
        self._settings.update_status(f"{t('status_speed')}{int(round(self._engine.speed))} px/s")

    def _on_speed_down(self):
        self._engine.adjust_speed(-self._config.get("speed_step", 5))
        self._settings.update_status(f"{t('status_speed')}{int(round(self._engine.speed))} px/s")

    def _on_nudge_up(self):
        self._engine.nudge(-self._config.get("nudge_step", 50))

    def _on_nudge_down(self):
        self._engine.nudge(self._config.get("nudge_step", 50))

    def _on_toggle_mode(self):
        self._manager.toggle_mode()
        overlay = self._manager.mode == MODE_OVERLAY
        status = t("status_overlay") if overlay else t("status_edit")
        self._settings.update_status(status)

    def _on_paste_text(self):
        cb = QApplication.clipboard()
        if cb and cb.text():
            idx = self._settings.current_panel_index
            self._settings.set_panel_text(idx, cb.text())
            self._settings.update_status(f"{t('status_pasted')}{idx + 1}")

    def _on_reset(self):
        self._engine.reset()
        self._settings.update_status(t("status_reset"))

    def _on_reverse(self):
        self._engine.toggle_reverse()
        status = t("status_reverse_on") if self._engine.is_reversed else t("status_reverse_off")
        self._settings.update_status(status)

    def _on_language_changed(self, _lang: str):
        self._retranslate_tray()
        self._manager.refresh_overlays()
        self._schedule_save()

    # -- Panel management --

    def _on_panel_text(self, index: int, text: str):
        self._manager.set_text(index, text)
        self._schedule_save()

    def _on_add_panel(self):
        idx = self._manager.add_panel()
        self._settings.notify_panel_added(idx)
        self._settings.update_status(f"{t('panel_added')}{idx + 1}")
        self._schedule_save()

    def _on_remove_panel(self, index: int):
        if self._manager.remove_panel(index):
            self._settings.notify_panel_removed(index)
            self._settings.update_status(t("panel_removed"))
            self._schedule_save()

    # -- Hotkeys reconfiguration --

    def _on_hotkeys_apply(self, new_hotkeys: dict[str, list[str]]):
        self._config.hotkeys = new_hotkeys
        self._hotkeys.register(new_hotkeys)
        self._persist_state()
        log.info("Hotkeys re-registered: %s", new_hotkeys)

    # -- Config I/O --

    def _on_config_export(self, path: str):
        try:
            self._save_timer.stop()
            self._settings.flush_pending_text()
            self._settings.save_geometry_to_config()
            self._manager.save_to_config()
            self._config.export_to(path)
            self._settings.update_status(t("status_export") + Path(path).name)
            log.info("Config exported to %s", path)
        except Exception:
            log.exception("Config export failed")
            self._settings.update_status(t("status_export_err"))

    def _on_config_import(self, path: str):
        try:
            self._save_timer.stop()
            self._config.import_from(path)
            set_language(self._config.get("language", "en"))

            self._engine.reset()
            self._engine.set_speed(self._config.get("scroll_speed", 30))

            self._manager.reload_from_config()
            self._settings.reload_from_config()
            self._settings.retranslate_ui()
            self._retranslate_tray()

            self._hotkeys.register(self._config.hotkeys)
            self._config.save()

            self._settings.update_status(t("status_import") + Path(path).name)
            log.info("Config imported from %s", path)
        except Exception:
            log.exception("Config import failed")
            self._settings.update_status(t("status_import_err"))

    # ==================================================================
    # System tray
    # ==================================================================

    def _build_tray(self):
        self._tray = QSystemTrayIcon(self._app_icon, self._qapp)
        self._tray.setToolTip("PhantomScript")

        self._tray_menu = QMenu()
        self._tray_menu.setStyleSheet(
            "QMenu{background:#1a1a28;color:#e0e0e8;border:1px solid #2a2a3e;}"
            "QMenu::item:selected{background:#3d3d6b;}"
        )

        self._act_tray_settings = self._tray_menu.addAction(t("tray_settings"))
        self._act_tray_settings.triggered.connect(self._show_settings)

        self._act_tray_play = self._tray_menu.addAction(t("tray_play"))
        self._act_tray_play.triggered.connect(self._on_play_pause)

        self._act_tray_toggle = self._tray_menu.addAction(t("tray_toggle"))
        self._act_tray_toggle.triggered.connect(self._on_toggle_mode)

        self._tray_menu.addSeparator()
        self._act_tray_quit = self._tray_menu.addAction(t("tray_quit"))
        self._act_tray_quit.triggered.connect(self._quit)

        self._tray.setContextMenu(self._tray_menu)
        self._tray.activated.connect(self._on_tray_activated)
        self._tray.show()

    def _retranslate_tray(self):
        self._act_tray_settings.setText(t("tray_settings"))
        self._act_tray_play.setText(t("tray_play"))
        self._act_tray_toggle.setText(t("tray_toggle"))
        self._act_tray_quit.setText(t("tray_quit"))

    def _show_settings(self):
        self._settings.showNormal()
        self._settings.raise_()
        self._settings.activateWindow()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._show_settings()

    def _quit(self):
        self._save_timer.stop()
        self._hotkeys.unregister_all()
        self._engine.pause()
        self._persist_state()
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
