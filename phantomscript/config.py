"""
Configuration management for PhantomScript.
Handles loading, saving, import/export, and default values via JSON.
"""

import json
import shutil
from pathlib import Path

DEFAULT_CONFIG = {
    "language": "en",
    "font_family": "Segoe UI",
    "font_size": 28,
    "text_color": "#FFFFFF",
    "text_opacity": 1.0,
    "stroke_color": "#000000",
    "stroke_width": 2,
    "bg_color": "#000000",
    "bg_opacity_edit": 0.85,
    "bg_opacity_overlay": 0.0,
    "scroll_speed": 30,       # pixels per second
    "speed_step": 5,           # px/sec per speed_up/down press
    "nudge_step": 50,          # px per nudge press
    "karaoke_enabled": True,
    "karaoke_color": "#FFD700",
    "hotkeys": {
        "play_pause":   ["space", "mouse_middle"],
        "speed_up":     ["ctrl+up", "wheel_up"],
        "speed_down":   ["ctrl+down", "wheel_down"],
        "nudge_up":     ["ctrl+shift+up", ""],
        "nudge_down":   ["ctrl+shift+down", ""],
        "toggle_mode":  ["ctrl+shift+o", "mouse_x"],
        "paste_text":   ["ctrl+shift+v", ""],
        "reset_scroll": ["ctrl+shift+r", "mouse_x2"],
    },
    "panels": [
        {
            "name": "Панель 1",
            "text": "",
            "geometry": {"x": 200, "y": 200, "width": 700, "height": 400},
        },
    ],
    "settings_geometry": {
        "x": 50,
        "y": 100,
        "width": 580,
        "height": 780,
    },
}

class Config:
    """Application configuration with JSON persistence."""

    def __init__(self, config_path=None):
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config.json"
        self._path = Path(config_path)
        self._data: dict = {}
        self._deep_copy_into(self._data, DEFAULT_CONFIG)
        self.load()

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def load(self):
        """Load configuration from JSON file, merging with defaults."""
        if self._path.exists():
            try:
                with open(self._path, "r", encoding="utf-8") as fh:
                    loaded = json.load(fh)
                self._deep_update(self._data, loaded)
            except (json.JSONDecodeError, IOError, OSError):
                pass

    def save(self):
        """Save current configuration to JSON file."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w", encoding="utf-8") as fh:
            json.dump(self._data, fh, indent=2, ensure_ascii=False)

    # ------------------------------------------------------------------
    # Import / Export
    # ------------------------------------------------------------------

    def export_to(self, dest_path: str | Path):
        """Export current config to an external JSON file."""
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with open(dest, "w", encoding="utf-8") as fh:
            json.dump(self._data, fh, indent=2, ensure_ascii=False)

    def import_from(self, src_path: str | Path):
        """Import config from an external JSON file (replaces current)."""
        src = Path(src_path)
        with open(src, "r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        # Reset to defaults then merge imported
        self._data.clear()
        self._deep_copy_into(self._data, DEFAULT_CONFIG)
        self._deep_update(self._data, loaded)

    # ------------------------------------------------------------------
    # Access
    # ------------------------------------------------------------------

    def get(self, key, default=None):
        """Get a top-level config value."""
        return self._data.get(key, default)

    def set(self, key, value):
        """Set a top-level config value."""
        self._data[key] = value

    @property
    def hotkeys(self) -> dict[str, str]:
        return self._data.get("hotkeys", {})

    @hotkeys.setter
    def hotkeys(self, value: dict[str, str]):
        self._data["hotkeys"] = value

    @property
    def data(self) -> dict:
        return self._data

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _deep_update(base: dict, update: dict):
        for key, value in update.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                Config._deep_update(base[key], value)
            else:
                base[key] = value

    @staticmethod
    def _deep_copy_into(target: dict, source: dict):
        for key, value in source.items():
            if isinstance(value, dict):
                target[key] = {}
                Config._deep_copy_into(target[key], value)
            elif isinstance(value, list):
                target[key] = json.loads(json.dumps(value))  # deep copy
            else:
                target[key] = value
