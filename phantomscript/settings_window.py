"""
Settings window for PhantomScript.

Tabbed UI providing:
  Tab «Text»       — multi-panel management, debounced editor, paste/clear
  Tab «Appearance» — font, colours, stroke, opacity, speed
  Tab «Hotkeys»    — layout-independent keyboard & mouse hotkey bindings
Bottom bar         — playback/mode controls, live language switch, import/export
"""

from __future__ import annotations

from PyQt6.QtCore import QTimer, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFontDatabase
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QSlider,
    QSpinBox,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .hotkey_input import HotkeyInput
from .i18n import HOTKEY_LABELS, get_language, set_language, t, t_hk

# ======================================================================
# Dark-theme stylesheet
# ======================================================================

_DARK_QSS = """
QMainWindow, QWidget {
    background-color: #12121a;
    color: #e0e0e8;
    font-family: 'Segoe UI', sans-serif;
    font-size: 13px;
}
QTabWidget::pane {
    border: 1px solid #2a2a3e;
    border-radius: 6px;
    background: #14141e;
    padding: 6px;
}
QTabBar::tab {
    background: #1a1a28;
    border: 1px solid #2a2a3e;
    border-bottom: none;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    padding: 8px 20px;
    margin-right: 2px;
    color: #8b8ba0;
    font-weight: 500;
}
QTabBar::tab:selected {
    background: #14141e;
    color: #c0c0ff;
    font-weight: 600;
    border-bottom: 2px solid #5b5bd6;
}
QTabBar::tab:hover:!selected {
    background: #1e1e30;
    color: #b0b0cc;
}
QGroupBox {
    border: 1px solid #2a2a3e;
    border-radius: 8px;
    margin-top: 14px;
    padding: 14px 10px 10px 10px;
    font-weight: 600;
    font-size: 13px;
    color: #b0b0cc;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
}
QPlainTextEdit {
    background-color: #1a1a28;
    border: 1px solid #2a2a3e;
    border-radius: 6px;
    color: #e0e0e8;
    font-family: 'Consolas', 'Cascadia Code', monospace;
    font-size: 14px;
    padding: 8px;
    selection-background-color: #3d3d6b;
}
QPlainTextEdit:focus { border-color: #5b5bd6; }
QPushButton {
    background-color: #22223a;
    border: 1px solid #333355;
    border-radius: 6px;
    padding: 7px 18px;
    color: #d0d0e8;
    font-weight: 500;
}
QPushButton:hover { background-color: #2d2d50; border-color: #5b5bd6; }
QPushButton:pressed { background-color: #3d3d6b; }
QPushButton#btnAccent {
    background-color: #5b5bd6; color: #fff; font-weight: 600;
    border: none; padding: 9px 22px; font-size: 14px;
}
QPushButton#btnAccent:hover { background-color: #6e6ee6; }
QPushButton#btnGreen {
    background-color: #2e7d32; color: #fff; font-weight: 600;
    border: none; padding: 9px 22px; font-size: 14px;
}
QPushButton#btnGreen:hover { background-color: #388e3c; }
QPushButton#btnDanger {
    background-color: #c62828; color: #fff; font-weight: 600;
    border: none; padding: 9px 18px;
}
QPushButton#btnDanger:hover { background-color: #e53935; }
QSlider::groove:horizontal {
    height: 6px; background: #22223a; border-radius: 3px;
}
QSlider::handle:horizontal {
    width: 16px; height: 16px; margin: -5px 0;
    background: #5b5bd6; border-radius: 8px;
}
QSlider::handle:horizontal:hover { background: #6e6ee6; }
QSlider::sub-page:horizontal { background: #3d3d6b; border-radius: 3px; }
QSpinBox, QComboBox {
    background-color: #1a1a28; border: 1px solid #2a2a3e;
    border-radius: 5px; padding: 4px 8px; color: #e0e0e8; min-height: 24px;
}
QSpinBox:focus, QComboBox:focus { border-color: #5b5bd6; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView {
    background-color: #1a1a28; border: 1px solid #2a2a3e;
    color: #e0e0e8; selection-background-color: #3d3d6b;
}
QCheckBox { spacing: 8px; color: #d0d0e8; }
QCheckBox::indicator {
    width: 18px; height: 18px; border: 2px solid #333355;
    border-radius: 4px; background: #1a1a28;
}
QCheckBox::indicator:checked { background: #5b5bd6; border-color: #5b5bd6; }
QLineEdit {
    background-color: #1a1a28; border: 1px solid #2a2a3e;
    border-radius: 5px; padding: 5px 8px; color: #e0e0e8;
}
QLineEdit:focus { border-color: #5b5bd6; }
QStatusBar {
    background: #0e0e16; color: #7a7a9e; font-size: 12px;
    border-top: 1px solid #1e1e2e;
}
"""


class SettingsWindow(QMainWindow):
    """Settings / editor panel for PhantomScript (multi-panel version)."""

    # -- Per-panel signals --
    panel_text_changed     = pyqtSignal(int, str)   # (panel_index, text)
    panel_add_requested    = pyqtSignal()
    panel_remove_requested = pyqtSignal(int)

    # -- Shared visual signals --
    font_changed          = pyqtSignal(str, int)
    text_color_changed    = pyqtSignal(str)
    karaoke_color_changed = pyqtSignal(str)
    stroke_color_changed  = pyqtSignal(str)
    stroke_width_changed  = pyqtSignal(int)
    karaoke_toggled       = pyqtSignal(bool)
    bg_opacity_changed    = pyqtSignal(float)
    text_opacity_changed  = pyqtSignal(float)
    speed_changed         = pyqtSignal(float)

    # -- Actions --
    toggle_requested     = pyqtSignal()
    play_pause_requested = pyqtSignal()
    reset_requested      = pyqtSignal()
    reverse_requested    = pyqtSignal()
    quit_requested       = pyqtSignal()
    language_changed     = pyqtSignal(str)

    # -- Hotkeys --
    hotkeys_apply_requested = pyqtSignal(dict)  # {action: [combo1, combo2]}

    # -- Config I/O --
    config_import_requested = pyqtSignal(str)   # file path
    config_export_requested = pyqtSignal(str)   # file path

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self._cfg = config
        self._current_panel_index = 0
        self._panel_count = 1
        self._panel_texts: dict[int, str] = {}
        self._is_playing = False
        self._is_reversed = False
        self._fonts_loaded = False

        # Debounce timer for QPlainTextEdit keystrokes (80 ms)
        self._text_debounce = QTimer(self)
        self._text_debounce.setSingleShot(True)
        self._text_debounce.setInterval(80)
        self._text_debounce.timeout.connect(self._emit_current_text)

        self.setWindowTitle(t("tray_settings"))
        self.setMinimumSize(540, 660)

        # Restore geometry
        sg = config.get("settings_geometry", {})
        self.setGeometry(
            sg.get("x", 50),
            sg.get("y", 100),
            sg.get("width", 580),
            sg.get("height", 780),
        )

        self.setStyleSheet(_DARK_QSS)
        self._build_ui()
        self._load_from_config()
        self._connect_signals()

    # ==================================================================
    # UI construction
    # ==================================================================

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(14, 14, 14, 10)
        root.setSpacing(8)

        # ---- Header ----
        hdr = QLabel("👻 PhantomScript")
        hdr.setStyleSheet("font-size:22px;font-weight:700;color:#8b8bff;")
        self._lbl_subtitle = QLabel(t("app_subtitle"))
        self._lbl_subtitle.setStyleSheet("font-size:12px;color:#5a5a7e;margin-bottom:4px;")
        root.addWidget(hdr)
        root.addWidget(self._lbl_subtitle)

        # ---- Tabs ----
        self._tabs = QTabWidget()
        root.addWidget(self._tabs, stretch=1)

        self._tabs.addTab(self._build_text_tab(),    t("tab_text"))
        self._tabs.addTab(self._build_style_tab(),   t("tab_appearance"))
        self._tabs.addTab(self._build_hotkeys_tab(), t("tab_hotkeys"))

        # ---- Bottom action bar ----
        root.addLayout(self._build_action_bar())
        root.addLayout(self._build_io_bar())

        # ---- Status ----
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage(t("status_ready"))

    # ------------------------------------------------------------------
    # Tab 1 — Text (panel management)
    # ------------------------------------------------------------------

    def _build_text_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 10, 6, 6)

        panel_row = QHBoxLayout()
        self._lbl_panel = QLabel(t("lbl_panel"))
        panel_row.addWidget(self._lbl_panel)
        self._combo_panel = QComboBox()
        self._combo_panel.addItem(f"{t('panel_name')} 1")
        self._combo_panel.setMinimumWidth(160)
        panel_row.addWidget(self._combo_panel, stretch=1)

        self._btn_add_panel = QPushButton(t("btn_add_panel"))
        self._btn_remove_panel = QPushButton("✕")
        self._btn_remove_panel.setObjectName("btnDanger")
        self._btn_remove_panel.setFixedWidth(42)
        self._btn_remove_panel.setToolTip(t("btn_remove_panel_tooltip"))
        panel_row.addWidget(self._btn_add_panel)
        panel_row.addWidget(self._btn_remove_panel)
        lay.addLayout(panel_row)

        self._text_edit = QPlainTextEdit()
        self._text_edit.setPlaceholderText(t("text_placeholder"))
        lay.addWidget(self._text_edit, stretch=1)

        btn_row = QHBoxLayout()
        self._btn_paste = QPushButton(t("btn_paste"))
        self._btn_clear = QPushButton(t("btn_clear"))
        btn_row.addWidget(self._btn_paste)
        btn_row.addWidget(self._btn_clear)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        return w

    # ------------------------------------------------------------------
    # Tab 2 — Appearance
    # ------------------------------------------------------------------

    def _build_style_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 10, 6, 6)

        # Font (full system font database is loaded lazily when Appearance tab opens)
        self._grp_font = QGroupBox(t("group_font"))
        fl = QHBoxLayout(self._grp_font)
        self._combo_font = QComboBox()
        self._combo_font.addItem(self._cfg.get("font_family", "Segoe UI"))
        self._combo_font.setMaxVisibleItems(20)
        self._spin_size = QSpinBox()
        self._spin_size.setRange(8, 120)
        self._spin_size.setSuffix(" px")
        self._lbl_family = QLabel(t("lbl_family"))
        self._lbl_size = QLabel(t("lbl_size"))
        fl.addWidget(self._lbl_family)
        fl.addWidget(self._combo_font, stretch=1)
        fl.addWidget(self._lbl_size)
        fl.addWidget(self._spin_size)
        lay.addWidget(self._grp_font)

        # Colours
        self._grp_colors = QGroupBox(t("group_colors"))
        cl = QHBoxLayout(self._grp_colors)
        self._btn_text_color = QPushButton(t("btn_color_text"))
        self._btn_karaoke_color = QPushButton(t("btn_color_karaoke"))
        self._chk_karaoke = QCheckBox(t("chk_karaoke"))
        cl.addWidget(self._btn_text_color)
        cl.addWidget(self._btn_karaoke_color)
        cl.addWidget(self._chk_karaoke)
        cl.addStretch()
        lay.addWidget(self._grp_colors)

        # Stroke
        self._grp_stroke = QGroupBox(t("group_stroke"))
        strk_l = QHBoxLayout(self._grp_stroke)
        self._btn_stroke_color = QPushButton(t("btn_color_stroke"))
        self._lbl_stroke_width = QLabel(t("lbl_stroke_width"))
        self._spin_stroke_width = QSpinBox()
        self._spin_stroke_width.setRange(0, 10)
        self._spin_stroke_width.setSuffix(" px")
        strk_l.addWidget(self._btn_stroke_color)
        strk_l.addWidget(self._lbl_stroke_width)
        strk_l.addWidget(self._spin_stroke_width)
        strk_l.addStretch()
        lay.addWidget(self._grp_stroke)

        # Opacity & Speed
        self._grp_opacity_speed = QGroupBox(t("group_opacity_speed"))
        sl = QVBoxLayout(self._grp_opacity_speed)

        for attr, title_key, lo, hi in [
            ("_slider_text_opacity", "lbl_text_opacity", 10, 100),
            ("_slider_bg_opacity",   "lbl_bg_opacity",   0,  100),
            ("_slider_speed",        "lbl_scroll_speed", 1,  200),
        ]:
            row = QHBoxLayout()
            title_lbl = QLabel(t(title_key))
            row.addWidget(title_lbl)
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(lo, hi)
            val_lbl = QLabel()
            val_lbl.setMinimumWidth(55)
            row.addWidget(slider, stretch=1)
            row.addWidget(val_lbl)
            sl.addLayout(row)
            setattr(self, attr, slider)
            setattr(self, attr + "_lbl", val_lbl)
            setattr(self, attr + "_title", title_lbl)

        lay.addWidget(self._grp_opacity_speed)
        lay.addStretch()

        return w

    # ------------------------------------------------------------------
    # Tab 3 — Hotkeys
    # ------------------------------------------------------------------

    def _build_hotkeys_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(6, 10, 6, 6)

        self._lbl_hotkeys_info = QLabel(t("hotkeys_info"))
        self._lbl_hotkeys_info.setStyleSheet("color:#7a7a9e;font-size:12px;margin-bottom:8px;")
        self._lbl_hotkeys_info.setWordWrap(True)
        lay.addWidget(self._lbl_hotkeys_info)

        grid = QGridLayout()
        grid.setSpacing(8)
        self._hotkey_edits: dict[str, list[HotkeyInput]] = {}
        self._hotkey_row_labels: dict[str, QLabel] = {}

        self._lbl_hk_action = QLabel(t("lbl_action"))
        self._lbl_hk_primary = QLabel(t("lbl_primary"))
        self._lbl_hk_alternate = QLabel(t("lbl_alternate"))
        for lbl in (self._lbl_hk_action, self._lbl_hk_primary, self._lbl_hk_alternate):
            lbl.setStyleSheet("font-weight:bold;color:#b0b0cc;")

        grid.addWidget(self._lbl_hk_action, 0, 0)
        grid.addWidget(self._lbl_hk_primary, 0, 1)
        grid.addWidget(self._lbl_hk_alternate, 0, 2)

        for row, action in enumerate(HOTKEY_LABELS.keys(), start=1):
            lbl = QLabel(t_hk(action))
            lbl.setStyleSheet("font-weight:500;")
            self._hotkey_row_labels[action] = lbl

            edit1 = HotkeyInput()
            edit1.setPlaceholderText(t("placeholder_unbound"))

            edit2 = HotkeyInput()
            edit2.setPlaceholderText(t("placeholder_unbound"))

            grid.addWidget(lbl, row, 0)
            grid.addWidget(edit1, row, 1)
            grid.addWidget(edit2, row, 2)

            self._hotkey_edits[action] = [edit1, edit2]

        lay.addLayout(grid)

        self._btn_apply_hotkeys = QPushButton(t("btn_apply_hotkeys"))
        self._btn_apply_hotkeys.setObjectName("btnAccent")
        lay.addWidget(self._btn_apply_hotkeys)
        lay.addStretch()

        return w

    # ------------------------------------------------------------------
    # Bottom bars
    # ------------------------------------------------------------------

    def _build_action_bar(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self._btn_play = QPushButton(t("btn_start"))
        self._btn_play.setObjectName("btnGreen")
        self._btn_toggle = QPushButton(t("btn_toggle_overlay"))
        self._btn_toggle.setObjectName("btnAccent")
        self._btn_reverse = QPushButton(t("btn_reverse"))
        self._btn_reset = QPushButton(t("btn_reset"))
        row.addWidget(self._btn_play)
        row.addWidget(self._btn_toggle)
        row.addWidget(self._btn_reverse)
        row.addWidget(self._btn_reset)
        return row

    def _build_io_bar(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self._btn_lang = QPushButton(t("lang_toggle"))
        self._btn_export = QPushButton(t("btn_export"))
        self._btn_import = QPushButton(t("btn_import"))
        row.addWidget(self._btn_lang)
        row.addWidget(self._btn_export)
        row.addWidget(self._btn_import)
        row.addStretch()
        return row

    # ==================================================================
    # Load from config & Live retranslation
    # ==================================================================

    def _load_from_config(self):
        cfg = self._cfg

        # Block widget signals while populating values
        widgets_to_block = (
            self._combo_font,
            self._spin_size,
            self._spin_stroke_width,
            self._chk_karaoke,
            self._slider_text_opacity,
            self._slider_bg_opacity,
            self._slider_speed,
        )
        for w in widgets_to_block:
            w.blockSignals(True)

        try:
            family = cfg.get("font_family", "Segoe UI")
            idx = self._combo_font.findText(family)
            if idx < 0:
                self._combo_font.addItem(family)
                idx = self._combo_font.count() - 1
            self._combo_font.setCurrentIndex(idx)
            self._spin_size.setValue(int(cfg.get("font_size", 28)))

            self._cur_text_color = cfg.get("text_color", "#FFFFFF")
            self._cur_karaoke_color = cfg.get("karaoke_color", "#FFD700")
            self._cur_stroke_color = cfg.get("stroke_color", "#000000")
            self._apply_color_swatch(self._btn_text_color, self._cur_text_color)
            self._apply_color_swatch(self._btn_karaoke_color, self._cur_karaoke_color)
            self._apply_color_swatch(self._btn_stroke_color, self._cur_stroke_color)
            self._spin_stroke_width.setValue(int(cfg.get("stroke_width", 2)))
            self._chk_karaoke.setChecked(bool(cfg.get("karaoke_enabled", True)))

            self._slider_text_opacity.setValue(int(round(cfg.get("text_opacity", 1.0) * 100)))
            self._slider_bg_opacity.setValue(int(round(cfg.get("bg_opacity_overlay", 0.0) * 100)))
            self._slider_speed.setValue(int(round(cfg.get("scroll_speed", 30))))
        finally:
            for w in widgets_to_block:
                w.blockSignals(False)

        self._sync_slider_labels()

        # Hotkeys
        for action, edits in self._hotkey_edits.items():
            val = cfg.hotkeys.get(action, [])
            if isinstance(val, str):
                val = [val]
            edits[0].setText(val[0] if len(val) > 0 else "")
            edits[1].setText(val[1] if len(val) > 1 else "")

        # Panels & per-panel texts
        self._text_debounce.stop()
        panels = cfg.get("panels", [])
        self._panel_texts.clear()
        self._combo_panel.blockSignals(True)
        self._combo_panel.clear()
        for i, pcfg in enumerate(panels):
            self._combo_panel.addItem(f"{t('panel_name')} {i + 1}")
            self._panel_texts[i] = pcfg.get("text", "")
        if self._combo_panel.count() == 0:
            self._combo_panel.addItem(f"{t('panel_name')} 1")
            self._panel_texts[0] = ""
        self._current_panel_index = 0
        self._combo_panel.setCurrentIndex(0)
        self._combo_panel.blockSignals(False)
        self._panel_count = self._combo_panel.count()

        self._text_edit.blockSignals(True)
        self._text_edit.setPlainText(self._panel_texts.get(0, ""))
        self._text_edit.blockSignals(False)

    def retranslate_ui(self):
        """Update all visible UI labels immediately after a language switch."""
        self.setWindowTitle(t("tray_settings"))
        self._lbl_subtitle.setText(t("app_subtitle"))

        self._tabs.setTabText(0, t("tab_text"))
        self._tabs.setTabText(1, t("tab_appearance"))
        self._tabs.setTabText(2, t("tab_hotkeys"))

        # Tab 1
        self._lbl_panel.setText(t("lbl_panel"))
        self._btn_add_panel.setText(t("btn_add_panel"))
        self._btn_remove_panel.setToolTip(t("btn_remove_panel_tooltip"))
        self._text_edit.setPlaceholderText(t("text_placeholder"))
        self._btn_paste.setText(t("btn_paste"))
        self._btn_clear.setText(t("btn_clear"))
        for i in range(self._combo_panel.count()):
            self._combo_panel.setItemText(i, f"{t('panel_name')} {i + 1}")

        # Tab 2
        self._grp_font.setTitle(t("group_font"))
        self._lbl_family.setText(t("lbl_family"))
        self._lbl_size.setText(t("lbl_size"))
        self._grp_colors.setTitle(t("group_colors"))
        self._btn_text_color.setText(t("btn_color_text"))
        self._btn_karaoke_color.setText(t("btn_color_karaoke"))
        self._chk_karaoke.setText(t("chk_karaoke"))
        self._grp_stroke.setTitle(t("group_stroke"))
        self._btn_stroke_color.setText(t("btn_color_stroke"))
        self._lbl_stroke_width.setText(t("lbl_stroke_width"))
        self._grp_opacity_speed.setTitle(t("group_opacity_speed"))
        self._slider_text_opacity_title.setText(t("lbl_text_opacity"))
        self._slider_bg_opacity_title.setText(t("lbl_bg_opacity"))
        self._slider_speed_title.setText(t("lbl_scroll_speed"))

        # Tab 3
        self._lbl_hotkeys_info.setText(t("hotkeys_info"))
        self._lbl_hk_action.setText(t("lbl_action"))
        self._lbl_hk_primary.setText(t("lbl_primary"))
        self._lbl_hk_alternate.setText(t("lbl_alternate"))
        for action, lbl in self._hotkey_row_labels.items():
            lbl.setText(t_hk(action))
        for edits in self._hotkey_edits.values():
            for edit in edits:
                edit.setPlaceholderText(t("placeholder_unbound"))
        self._btn_apply_hotkeys.setText(t("btn_apply_hotkeys"))

        # Bottom bars
        self.update_play_state(self._is_playing)
        self._btn_toggle.setText(t("btn_toggle_overlay"))
        self.update_reverse_state(self._is_reversed)
        self._btn_reset.setText(t("btn_reset"))
        self._btn_lang.setText(t("lang_toggle"))
        self._btn_export.setText(t("btn_export"))
        self._btn_import.setText(t("btn_import"))
        self._status.showMessage(t("status_ready"))

    # ==================================================================
    # Internal wiring
    # ==================================================================

    def _connect_signals(self):
        self._tabs.currentChanged.connect(self._on_tab_changed)

        # Text tab
        self._combo_panel.currentIndexChanged.connect(self._on_panel_selected)
        self._btn_add_panel.clicked.connect(self._on_add_panel)
        self._btn_remove_panel.clicked.connect(self._on_remove_panel)
        self._text_edit.textChanged.connect(self._on_text_edited)
        self._btn_paste.clicked.connect(self._on_paste)
        self._btn_clear.clicked.connect(self._on_clear)

        # Style tab
        self._combo_font.currentTextChanged.connect(self._on_font_changed)
        self._spin_size.valueChanged.connect(self._on_font_changed)
        self._btn_text_color.clicked.connect(self._pick_text_color)
        self._btn_karaoke_color.clicked.connect(self._pick_karaoke_color)
        self._btn_stroke_color.clicked.connect(self._pick_stroke_color)
        self._spin_stroke_width.valueChanged.connect(self.stroke_width_changed.emit)
        self._chk_karaoke.toggled.connect(self.karaoke_toggled.emit)

        self._slider_text_opacity.valueChanged.connect(
            lambda v: (
                self._slider_text_opacity_lbl.setText(f"{v}%"),
                self.text_opacity_changed.emit(v / 100.0),
            )
        )
        self._slider_bg_opacity.valueChanged.connect(
            lambda v: (
                self._slider_bg_opacity_lbl.setText(f"{v}%"),
                self.bg_opacity_changed.emit(v / 100.0),
            )
        )
        self._slider_speed.valueChanged.connect(
            lambda v: (
                self._slider_speed_lbl.setText(f"{v} px/s"),
                self.speed_changed.emit(float(v)),
            )
        )

        # Hotkey tab
        self._btn_apply_hotkeys.clicked.connect(self._on_apply_hotkeys)

        # Actions
        self._btn_play.clicked.connect(self.play_pause_requested.emit)
        self._btn_toggle.clicked.connect(self.toggle_requested.emit)
        self._btn_reverse.clicked.connect(self.reverse_requested.emit)
        self._btn_reset.clicked.connect(self.reset_requested.emit)

        # I/O
        self._btn_lang.clicked.connect(self._on_lang_toggle)
        self._btn_export.clicked.connect(self._on_export)
        self._btn_import.clicked.connect(self._on_import)

    # ==================================================================
    # Panel management & debounced text sync
    # ==================================================================

    def flush_pending_text(self):
        """Immediately emit any pending debounced text edits."""
        if self._text_debounce.isActive():
            self._text_debounce.stop()
            self._emit_current_text()

    def _emit_current_text(self):
        idx = self._current_panel_index
        text = self._text_edit.toPlainText()
        self._panel_texts[idx] = text
        self.panel_text_changed.emit(idx, text)

    def _on_panel_selected(self, index: int):
        if index < 0:
            return
        self.flush_pending_text()
        self._panel_texts[self._current_panel_index] = self._text_edit.toPlainText()
        self._current_panel_index = index
        saved = self._panel_texts.get(index, "")
        self._text_edit.blockSignals(True)
        self._text_edit.setPlainText(saved)
        self._text_edit.blockSignals(False)

    def _on_add_panel(self):
        self.flush_pending_text()
        self.panel_add_requested.emit()

    def _on_remove_panel(self):
        self.flush_pending_text()
        idx = self._combo_panel.currentIndex()
        if idx >= 0:
            self.panel_remove_requested.emit(idx)

    def _on_text_edited(self):
        self._text_debounce.start()

    def _on_paste(self):
        cb = QApplication.clipboard()
        if cb and cb.text():
            self._text_debounce.stop()
            self._text_edit.blockSignals(True)
            self._text_edit.setPlainText(cb.text())
            self._text_edit.blockSignals(False)
            self._emit_current_text()

    def _on_clear(self):
        self._text_debounce.stop()
        self._text_edit.blockSignals(True)
        self._text_edit.clear()
        self._text_edit.blockSignals(False)
        self._emit_current_text()

    def notify_panel_added(self, index: int):
        name = f"{t('panel_name')} {index + 1}"
        self._panel_texts[index] = ""
        self._combo_panel.blockSignals(True)
        self._combo_panel.addItem(name)
        self._combo_panel.blockSignals(False)
        self._panel_count = self._combo_panel.count()
        self._combo_panel.setCurrentIndex(index)

    def notify_panel_removed(self, index: int):
        self._text_debounce.stop()
        self._panel_texts.pop(index, None)
        new_texts: dict[int, str] = {}
        for k, v in self._panel_texts.items():
            if k < index:
                new_texts[k] = v
            elif k > index:
                new_texts[k - 1] = v
        self._panel_texts = new_texts

        self._combo_panel.blockSignals(True)
        self._combo_panel.removeItem(index)
        self._panel_count = self._combo_panel.count()
        for i in range(self._panel_count):
            self._combo_panel.setItemText(i, f"{t('panel_name')} {i + 1}")
        new_idx = min(index, self._panel_count - 1)
        self._current_panel_index = new_idx
        self._combo_panel.setCurrentIndex(new_idx)
        self._combo_panel.blockSignals(False)

        saved = self._panel_texts.get(new_idx, "")
        self._text_edit.blockSignals(True)
        self._text_edit.setPlainText(saved)
        self._text_edit.blockSignals(False)

    # ==================================================================
    # Style slots
    # ==================================================================

    def _on_tab_changed(self, index: int):
        if index == 1 and not self._fonts_loaded:
            self._ensure_fonts_loaded()

    def _ensure_fonts_loaded(self):
        if self._fonts_loaded:
            return
        self._fonts_loaded = True
        current_family = self._combo_font.currentText() or self._cfg.get("font_family", "Segoe UI")
        self._combo_font.blockSignals(True)
        self._combo_font.clear()
        self._combo_font.addItems(QFontDatabase.families())
        idx = self._combo_font.findText(current_family)
        if idx >= 0:
            self._combo_font.setCurrentIndex(idx)
        elif current_family:
            self._combo_font.insertItem(0, current_family)
            self._combo_font.setCurrentIndex(0)
        self._combo_font.blockSignals(False)

    def _on_font_changed(self):
        self.font_changed.emit(self._combo_font.currentText(), self._spin_size.value())

    def _pick_text_color(self):
        c = QColorDialog.getColor(QColor(self._cur_text_color), self, t("dialog_color_text"))
        if c.isValid():
            self._cur_text_color = c.name()
            self._apply_color_swatch(self._btn_text_color, c.name())
            self.text_color_changed.emit(c.name())

    def _pick_karaoke_color(self):
        c = QColorDialog.getColor(QColor(self._cur_karaoke_color), self, t("dialog_color_karaoke"))
        if c.isValid():
            self._cur_karaoke_color = c.name()
            self._apply_color_swatch(self._btn_karaoke_color, c.name())
            self.karaoke_color_changed.emit(c.name())

    def _pick_stroke_color(self):
        c = QColorDialog.getColor(QColor(self._cur_stroke_color), self, t("btn_color_stroke"))
        if c.isValid():
            self._cur_stroke_color = c.name()
            self._apply_color_swatch(self._btn_stroke_color, c.name())
            self.stroke_color_changed.emit(c.name())

    # ==================================================================
    # Hotkey slots
    # ==================================================================

    def _on_apply_hotkeys(self):
        hk: dict[str, list[str]] = {}
        for action, edits in self._hotkey_edits.items():
            hk[action] = [val for edit in edits if (val := edit.text().strip())]
        self.hotkeys_apply_requested.emit(hk)
        self.update_status(t("status_hotkeys_applied"))

    # ==================================================================
    # Import / Export / Language
    # ==================================================================

    def _on_export(self):
        self.flush_pending_text()
        path, _ = QFileDialog.getSaveFileName(
            self,
            t("dialog_export"),
            "phantomscript_config.json",
            "JSON (*.json)",
        )
        if path:
            self.config_export_requested.emit(path)

    def _on_import(self):
        self.flush_pending_text()
        path, _ = QFileDialog.getOpenFileName(
            self,
            t("dialog_import"),
            "",
            "JSON (*.json)",
        )
        if path:
            self.config_import_requested.emit(path)

    def _on_lang_toggle(self):
        new_lang = "ru" if get_language() == "en" else "en"
        self._cfg.set("language", new_lang)
        set_language(new_lang)
        self.retranslate_ui()
        self.language_changed.emit(new_lang)

    # ==================================================================
    # Public helpers (called by app.py)
    # ==================================================================

    @property
    def current_panel_index(self) -> int:
        return self._current_panel_index

    def update_play_state(self, playing: bool):
        self._is_playing = playing
        if playing:
            self._btn_play.setText(t("btn_pause"))
            self._btn_play.setStyleSheet(
                "background:#c62828;color:#fff;font-weight:600;"
                "border:none;padding:9px 22px;font-size:14px;border-radius:6px;"
            )
        else:
            self._btn_play.setText(t("btn_start"))
            self._btn_play.setStyleSheet("")

    def update_speed_display(self, speed: float):
        val = int(round(speed))
        self._slider_speed.blockSignals(True)
        self._slider_speed.setValue(val)
        self._slider_speed.blockSignals(False)
        self._slider_speed_lbl.setText(f"{val} px/s")

    def update_status(self, msg: str):
        self._status.showMessage(msg)

    def update_reverse_state(self, reversed_: bool):
        """Update reverse button appearance based on state."""
        self._is_reversed = reversed_
        if reversed_:
            self._btn_reverse.setText(t("btn_reverse_off"))
            self._btn_reverse.setStyleSheet(
                "background:#c62828;color:#fff;font-weight:600;"
                "border:none;padding:7px 18px;font-size:13px;border-radius:6px;"
            )
        else:
            self._btn_reverse.setText(t("btn_reverse"))
            self._btn_reverse.setStyleSheet("")

    def set_panel_text(self, index: int, text: str):
        """Programmatically set text for a panel (e.g. from clipboard hotkey)."""
        self._text_debounce.stop()
        self._panel_texts[index] = text
        if index == self._current_panel_index:
            self._text_edit.blockSignals(True)
            self._text_edit.setPlainText(text)
            self._text_edit.blockSignals(False)
        self.panel_text_changed.emit(index, text)

    def reload_from_config(self):
        """Reload all UI fields from config (after import)."""
        self._load_from_config()

    # ==================================================================
    # Internal helpers
    # ==================================================================

    def _sync_slider_labels(self):
        self._slider_text_opacity_lbl.setText(f"{self._slider_text_opacity.value()}%")
        self._slider_bg_opacity_lbl.setText(f"{self._slider_bg_opacity.value()}%")
        self._slider_speed_lbl.setText(f"{self._slider_speed.value()} px/s")

    @staticmethod
    def _apply_color_swatch(btn: QPushButton, hex_color: str):
        btn.setStyleSheet(
            f"QPushButton {{"
            f"  border-left:14px solid {hex_color};"
            f"  padding:7px 18px 7px 28px;"
            f"  background:#22223a;"
            f"  border-top:1px solid #333355;"
            f"  border-right:1px solid #333355;"
            f"  border-bottom:1px solid #333355;"
            f"  border-radius:6px;color:#d0d0e8;}}"
            f"QPushButton:hover{{background:#2d2d50;}}"
        )

    # ==================================================================
    # Window lifecycle
    # ==================================================================

    def save_geometry_to_config(self):
        g = self.geometry()
        self._cfg.set("settings_geometry", {
            "x": g.x(),
            "y": g.y(),
            "width": g.width(),
            "height": g.height(),
        })

    def closeEvent(self, event):                       # noqa: N802
        self.flush_pending_text()
        self.save_geometry_to_config()
        self.hide()
        self.quit_requested.emit()
        event.accept()
