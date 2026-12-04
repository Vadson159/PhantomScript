"""
Configuration management for PhantomScript.
Handles loading, saving, import/export, and default values via JSON.
"""

from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .utils import get_app_dir

DEFAULT_CONFIG: dict[str, Any] = {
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
        "play_pause":     ["space", "mouse_middle"],
        "speed_up":       ["ctrl+up", "wheel_up"],
        "speed_down":     ["ctrl+down", "wheel_down"],
        "nudge_up":       ["ctrl+shift+up", ""],
        "nudge_down":     ["ctrl+shift+down", ""],
        "toggle_mode":    ["ctrl+shift+o", "mouse_x"],
        "paste_text":     ["ctrl+shift+v", ""],
        "reset_scroll":   ["ctrl+shift+r", "mouse_x2"],
        "reverse_scroll": ["", ""],
    },
    "panels": [
        {
            "name": "Panel 1",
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
    """Application configuration with atomic JSON persistence."""

    def __init__(self, config_path: str | Path | None = None):
        if config_path is None:
            config_path = get_app_dir() / "config.json"
        self._path = Path(config_path)
        self._data: dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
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
                if isinstance(loaded, dict):
                    loaded.pop("window_geometry", None)  # legacy single-panel key
                    self._deep_update(self._data, loaded)
            except (json.JSONDecodeError, OSError):
                pass

    def save(self):
        """Atomically save current configuration to JSON file."""
        self._atomic_write(self._path, self._data)

    # ------------------------------------------------------------------
    # Import / Export
    # ------------------------------------------------------------------

    def export_to(self, dest_path: str | Path):
        """Export current config to an external JSON file."""
        self._atomic_write(Path(dest_path), self._data)

    def import_from(self, src_path: str | Path):
        """Import config from an external JSON file (replaces current)."""
        src = Path(src_path)
        with open(src, "r", encoding="utf-8") as fh:
            loaded = json.load(fh)
        if not isinstance(loaded, dict):
            raise ValueError("Invalid configuration JSON root: expected object")
        loaded.pop("window_geometry", None)
        self._data = copy.deepcopy(DEFAULT_CONFIG)
        self._deep_update(self._data, loaded)

    # ------------------------------------------------------------------
    # Access
    # ------------------------------------------------------------------

    def get(self, key: str, default: Any = None) -> Any:
        """Get a top-level config value."""
        return self._data.get(key, default)

    def set(self, key: str, value: Any):
        """Set a top-level config value."""
        self._data[key] = value

    @property
    def hotkeys(self) -> dict[str, str | list[str]]:
        return self._data.get("hotkeys", {})

    @hotkeys.setter
    def hotkeys(self, value: dict[str, str | list[str]]):
        self._data["hotkeys"] = value

    @property
    def data(self) -> dict[str, Any]:
        return self._data

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _atomic_write(dest: Path, payload: dict[str, Any]):
        dest.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(dest.parent), prefix=".cfg_", suffix=".tmp", text=True
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, indent=2, ensure_ascii=False)
            os.replace(tmp_name, dest)
        except Exception:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise

    @staticmethod
    def _deep_update(base: dict[str, Any], update: dict[str, Any]):
        for key, value in update.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                Config._deep_update(base[key], value)
            else:
                base[key] = value
