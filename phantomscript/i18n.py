"""
Internationalisation (i18n) for PhantomScript.
"""

from __future__ import annotations

# Dictionary mapping string keys to {"en": "...", "ru": "..."}
_STRINGS: dict[str, dict[str, str]] = {
    "app_subtitle": {"en": "Floating teleprompter overlay", "ru": "Плавающий телесуфлёр поверх окон"},

    "tab_text": {"en": "📝  Text", "ru": "📝  Текст"},
    "tab_appearance": {"en": "🎨  Appearance", "ru": "🎨  Оформление"},
    "tab_hotkeys": {"en": "⌨  Hotkeys", "ru": "⌨  Горячие клавиши"},

    "lbl_panel": {"en": "Panel:", "ru": "Панель:"},
    "btn_add_panel": {"en": "＋  Add", "ru": "＋  Добавить"},
    "btn_remove_panel_tooltip": {"en": "Delete current panel", "ru": "Удалить текущую панель"},

    "text_placeholder": {
        "en": "Paste text here...\n\nEach line will be displayed as a separate line in the overlay.\nUse multiple panels for parallel display\n(e.g., original + translation).",
        "ru": "Вставьте текст сюда...\n\nКаждая строка будет отображаться как отдельная строка в оверлее.\nИспользуйте несколько панелей для параллельного отображения\n(например, оригинал + перевод).",
    },
    "overlay_placeholder": {
        "en": "Paste text via the Settings window\nor press Ctrl+Shift+V",
        "ru": "Вставьте текст через окно настроек\nили нажмите Ctrl+Shift+V",
    },

    "btn_paste": {"en": "📋  Paste from clipboard", "ru": "📋  Вставить из буфера"},
    "btn_clear": {"en": "🗑  Clear", "ru": "🗑  Очистить"},

    "group_font": {"en": "Font & Size", "ru": "Шрифт и размер"},
    "lbl_family": {"en": "Font:", "ru": "Шрифт:"},
    "lbl_size": {"en": "Size:", "ru": "Размер:"},
    "group_colors": {"en": "Colors & Karaoke", "ru": "Цвета и Караоке"},
    "btn_color_text": {"en": "Text Color", "ru": "Цвет текста"},
    "btn_color_karaoke": {"en": "Karaoke Color", "ru": "Цвет караоке"},
    "chk_karaoke": {"en": "Enable Karaoke Effect", "ru": "Включить эффект караоке"},
    "group_stroke": {"en": "Text Stroke", "ru": "Обводка текста"},
    "btn_color_stroke": {"en": "Stroke Color", "ru": "Цвет обводки"},
    "lbl_stroke_width": {"en": "Width:", "ru": "Толщина:"},
    "group_opacity_speed": {"en": "Opacity & Speed", "ru": "Прозрачность и Скорость"},
    "lbl_text_opacity": {"en": "Text Opacity:", "ru": "Непрозрачность текста:"},
    "lbl_bg_opacity": {"en": "Background Opacity:", "ru": "Непрозрачность фона:"},
    "lbl_scroll_speed": {"en": "Scroll Speed:", "ru": "Скорость скролла:"},

    "hotkeys_info": {
        "en": "Click a field and press a key or mouse combo (Esc / Backspace to clear).\nClick «Apply» to register new hotkeys.",
        "ru": "Кликните в поле и нажмите клавишу или кнопку мыши (Esc / Backspace — очистить).\nНажмите «Применить» для перерегистрации хоткеев.",
    },
    "placeholder_unbound": {"en": "not bound", "ru": "не назначено"},
    "btn_apply_hotkeys": {"en": "✔  Apply Hotkeys", "ru": "✔  Применить горячие клавиши"},
    "lbl_action": {"en": "Action", "ru": "Действие"},
    "lbl_primary": {"en": "Primary", "ru": "Основная"},
    "lbl_alternate": {"en": "Alternative", "ru": "Альтернативная"},

    "btn_start": {"en": "▶  Start", "ru": "▶  Старт"},
    "btn_pause": {"en": "⏸  Pause", "ru": "⏸  Пауза"},
    "btn_toggle_overlay": {"en": "👁  Overlay Mode", "ru": "👁  Режим оверлея"},
    "btn_reset": {"en": "⏮  Reset", "ru": "⏮  Сброс"},
    "btn_reverse": {"en": "⏪  Reverse", "ru": "⏪  Реверс"},
    "btn_reverse_off": {"en": "⏩  Forward", "ru": "⏩  Вперёд"},
    "status_reverse_on": {"en": "⏪ Reverse scroll", "ru": "⏪ Обратный скролл"},
    "status_reverse_off": {"en": "⏩ Forward scroll", "ru": "⏩ Прямой скролл"},

    "btn_export": {"en": "💾  Export Config", "ru": "💾  Экспорт настроек"},
    "btn_import": {"en": "📂  Import Config", "ru": "📂  Импорт настроек"},

    "status_ready": {"en": "Ready  •  Ctrl+Shift+O — toggle overlay", "ru": "Готово  •  Ctrl+Shift+O — переключить оверлей"},
    "status_overlay": {"en": "👁 Overlay  •  Ctrl+Shift+O — back", "ru": "👁 Оверлей  •  Ctrl+Shift+O — обратно"},
    "status_edit": {"en": "✏️ Edit Mode", "ru": "✏️ Режим редактирования"},
    "status_hotkeys_applied": {"en": "⌨  Hotkeys updated", "ru": "⌨  Горячие клавиши обновлены"},
    "status_export": {"en": "💾  Exported → ", "ru": "💾  Экспортировано → "},
    "status_import": {"en": "📂  Imported ← ", "ru": "📂  Импортировано ← "},
    "status_import_err": {"en": "❌ Import failed", "ru": "❌ Ошибка импорта"},
    "status_export_err": {"en": "❌ Export failed", "ru": "❌ Ошибка экспорта"},
    "status_pasted": {"en": "📋 Pasted text → Panel ", "ru": "📋 Вставлен текст → Панель "},
    "status_reset": {"en": "⏮ Scroll reset to top", "ru": "⏮ Скролл сброшен в начало"},
    "status_speed": {"en": "Speed: ", "ru": "Скорость: "},
    "status_playing": {"en": "▶ Playing", "ru": "▶ Воспроизведение"},
    "status_paused": {"en": "⏸ Paused", "ru": "⏸ Пауза"},

    "dialog_export": {"en": "Export Settings", "ru": "Экспорт настроек"},
    "dialog_import": {"en": "Import Settings", "ru": "Импорт настроек"},
    "dialog_color_text": {"en": "Text Color", "ru": "Цвет текста"},
    "dialog_color_karaoke": {"en": "Karaoke Color", "ru": "Цвет караоке"},

    "panel_name": {"en": "Panel", "ru": "Панель"},
    "panel_added": {"en": "＋ Added Panel ", "ru": "＋ Добавлена Панель "},
    "panel_removed": {"en": "✕ Panel removed", "ru": "✕ Панель удалена"},

    "tray_settings": {"en": "⚙  Settings", "ru": "⚙  Настройки"},
    "tray_toggle": {"en": "👁  Toggle Overlay", "ru": "👁  Переключить оверлей"},
    "tray_play": {"en": "▶  Play / Pause", "ru": "▶  Старт / Пауза"},
    "tray_quit": {"en": "✖  Quit", "ru": "✖  Выход"},

    "lang_toggle": {"en": "🌐 English", "ru": "🌐 Русский"},
}

# Hotkey Labels
HOTKEY_LABELS: dict[str, dict[str, str]] = {
    "play_pause":     {"en": "Play / Pause", "ru": "Старт / Пауза"},
    "speed_up":       {"en": "Speed Up", "ru": "Ускорить"},
    "speed_down":     {"en": "Speed Down", "ru": "Замедлить"},
    "nudge_up":       {"en": "Nudge ↑", "ru": "Подкрутить ↑"},
    "nudge_down":     {"en": "Nudge ↓", "ru": "Подкрутить ↓"},
    "toggle_mode":    {"en": "Toggle Mode", "ru": "Переключить режим"},
    "paste_text":     {"en": "Paste Text", "ru": "Вставить текст"},
    "reset_scroll":   {"en": "Reset Scroll", "ru": "Сброс скролла"},
    "reverse_scroll": {"en": "Reverse Scroll", "ru": "Реверс скролла"},
}

_current_lang = "en"


def get_language() -> str:
    """Return the active language code ('en' or 'ru')."""
    return _current_lang


def set_language(lang_code: str):
    global _current_lang
    if lang_code in ("en", "ru"):
        _current_lang = lang_code


def t(key: str) -> str:
    """Translate a general string key."""
    entry = _STRINGS.get(key)
    if entry is not None:
        return entry.get(_current_lang, entry["en"])
    return key


def t_hk(action: str) -> str:
    """Translate a hotkey action label."""
    entry = HOTKEY_LABELS.get(action)
    if entry is not None:
        return entry.get(_current_lang, entry["en"])
    return action
