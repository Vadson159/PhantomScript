"""
Global hotkey manager for PhantomScript.

Uses `pynput` for layout-independent virtual-key hotkeys and a single unified
`mouse` hook for mouse buttons & wheel events. Queries real-time Win32 modifier
key states via `GetAsyncKeyState` so modifiers never get stuck across Alt+Tab,
lock screen, or UAC elevation boundaries.
"""

from __future__ import annotations

import ctypes
import logging
import sys
import time
from typing import Callable

from PyQt6.QtCore import QObject, pyqtSignal

from .hotkey_input import HotkeyInput, NAME_TO_VK

log = logging.getLogger(__name__)

try:
    from pynput import keyboard as _kb
    _KB_AVAILABLE = True
except ImportError:
    _kb = None
    _KB_AVAILABLE = False
    log.warning("'pynput' package not found — global hotkeys disabled.")

try:
    import mouse as _mouse
    _MOUSE_AVAILABLE = True
    _MoveEvent = _mouse.MoveEvent
    _WheelEvent = _mouse.WheelEvent
    _ButtonEvent = _mouse.ButtonEvent
except ImportError:
    _mouse = None
    _MOUSE_AVAILABLE = False
    _MoveEvent = None
    _WheelEvent = None
    _ButtonEvent = None
    log.warning("'mouse' package not found — mouse hotkeys disabled.")

_USER32 = ctypes.windll.user32 if sys.platform == "win32" else None
_EMPTY_MODS: frozenset[str] = frozenset()

_MOUSE_TOKENS = frozenset({
    "wheel_up", "wheel_down",
    "mouse_middle", "mouse_right", "mouse_x", "mouse_x2",
})
_MOD_TOKENS = frozenset({"ctrl", "alt", "shift", "win"})

# Actions that should repeat smoothly while key is held down
_REPEATABLE_ACTIONS = frozenset({"speed_up", "speed_down", "nudge_up", "nudge_down"})


class HotkeyManager(QObject):
    """Registers global hotkeys and emits Qt signals on activation."""

    # Signals — one per action
    play_pause     = pyqtSignal()
    speed_up       = pyqtSignal()
    speed_down     = pyqtSignal()
    nudge_up       = pyqtSignal()
    nudge_down     = pyqtSignal()
    toggle_mode    = pyqtSignal()
    paste_text     = pyqtSignal()
    reset_scroll   = pyqtSignal()
    reverse_scroll = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._enabled = True

        self._listener = None
        # vk -> list of (required_modifiers, action_name, signal, repeatable)
        self._bindings_by_vk: dict[int, list[tuple[frozenset[str], str, pyqtSignal, bool]]] = {}
        self._held_vks: dict[int, float] = {}
        self._fallback_modifiers: set[str] = set()

        # Unified mouse hook dispatch tables: list of (required_modifiers, callback)
        self._wheel_up_cbs: list[tuple[frozenset[str], Callable[[], None]]] = []
        self._wheel_down_cbs: list[tuple[frozenset[str], Callable[[], None]]] = []
        self._button_cbs: dict[str, list[tuple[frozenset[str], Callable[[], None]]]] = {}
        self._mouse_hook_ref = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def register(self, hotkeys_config: dict[str, str | list[str]]):
        """Register hotkeys from an {action: key_combo_or_list} dict."""
        self.unregister_all()

        signal_map: dict[str, pyqtSignal] = {
            "play_pause":     self.play_pause,
            "speed_up":       self.speed_up,
            "speed_down":     self.speed_down,
            "nudge_up":       self.nudge_up,
            "nudge_down":     self.nudge_down,
            "toggle_mode":    self.toggle_mode,
            "paste_text":     self.paste_text,
            "reset_scroll":   self.reset_scroll,
            "reverse_scroll": self.reverse_scroll,
        }

        need_fallback_kb_mods = False

        for action, combos in hotkeys_config.items():
            signal = signal_map.get(action)
            if signal is None or not combos:
                continue

            if isinstance(combos, str):
                combos = [combos]

            repeatable = action in _REPEATABLE_ACTIONS

            for raw_combo in combos:
                if not raw_combo:
                    continue
                key_combo = raw_combo.strip().lower()
                if not key_combo:
                    continue

                try:
                    parts = [p.strip() for p in key_combo.split("+") if p.strip()]
                    if not parts:
                        continue

                    if any(p in _MOUSE_TOKENS for p in parts):
                        if not _MOUSE_AVAILABLE:
                            continue
                        req_mods = frozenset(p for p in parts if p in _MOD_TOKENS)
                        if req_mods and _USER32 is None:
                            need_fallback_kb_mods = True
                        action_part = next((p for p in reversed(parts) if p in _MOUSE_TOKENS), "")
                        emitter = self._make_emitter(action, signal)

                        if action_part == "wheel_up":
                            self._wheel_up_cbs.append((req_mods, emitter))
                        elif action_part == "wheel_down":
                            self._wheel_down_cbs.append((req_mods, emitter))
                        elif action_part.startswith("mouse_"):
                            btn = action_part.split("_", 1)[1]
                            self._button_cbs.setdefault(btn, []).append((req_mods, emitter))
                        log.info("Registered mouse hotkey: %s → %s", key_combo, action)
                    else:
                        if not _KB_AVAILABLE:
                            continue
                        mods: set[str] = set()
                        vk: int | None = None
                        for p in parts:
                            if p in _MOD_TOKENS:
                                mods.add(p)
                            else:
                                vk = self._resolve_vk(p)
                        if vk is not None:
                            entry = (frozenset(mods), action, signal, repeatable)
                            self._bindings_by_vk.setdefault(vk, []).append(entry)
                            log.info("Registered keyboard hotkey: %s → %s (VK: 0x%02X)", key_combo, action, vk)
                except Exception:
                    log.exception("Failed to register hotkey '%s' for %s", key_combo, action)

        if (self._bindings_by_vk or need_fallback_kb_mods) and _KB_AVAILABLE:
            self._listener = _kb.Listener(
                on_press=self._on_press,
                on_release=self._on_release,
            )
            self._listener.start()

        if (self._wheel_up_cbs or self._wheel_down_cbs or self._button_cbs) and _MOUSE_AVAILABLE:
            self._mouse_hook_ref = self._on_mouse_event
            _mouse.hook(self._mouse_hook_ref)

    def unregister_all(self):
        """Remove all registered hotkeys and release OS hooks."""
        if self._listener is not None:
            try:
                self._listener.stop()
            except Exception:
                pass
            self._listener = None

        self._bindings_by_vk.clear()
        self._held_vks.clear()
        self._fallback_modifiers.clear()

        if _MOUSE_AVAILABLE and self._mouse_hook_ref is not None:
            try:
                _mouse.unhook(self._mouse_hook_ref)
            except Exception:
                pass
            self._mouse_hook_ref = None

        self._wheel_up_cbs.clear()
        self._wheel_down_cbs.clear()
        self._button_cbs.clear()

    def set_enabled(self, enabled: bool):
        """Enable or suppress gameplay/overlay hotkeys without removing hooks."""
        self._enabled = enabled

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_vk(token: str) -> int | None:
        vk = NAME_TO_VK.get(token)
        if vk is not None:
            return vk
        if _KB_AVAILABLE:
            kc = _kb.KeyCode.from_char(token)
            if kc is not None and kc.vk is not None:
                return kc.vk
        if len(token) == 1 and token.isascii():
            return ord(token.upper())
        return None

    def _get_active_modifiers(self) -> frozenset[str]:
        """Return currently held modifier keys directly from Win32 key state."""
        if _USER32 is not None:
            gaks = _USER32.GetAsyncKeyState
            c = bool(gaks(0x11) & 0x8000)
            a = bool(gaks(0x12) & 0x8000)
            s = bool(gaks(0x10) & 0x8000)
            w = bool((gaks(0x5B) | gaks(0x5C)) & 0x8000)
            if not (c or a or s or w):
                return _EMPTY_MODS
            mods: list[str] = []
            if c:
                mods.append("ctrl")
            if a:
                mods.append("alt")
            if s:
                mods.append("shift")
            if w:
                mods.append("win")
            return frozenset(mods)
        return frozenset(self._fallback_modifiers) if self._fallback_modifiers else _EMPTY_MODS

    def _make_emitter(self, action: str, signal: pyqtSignal) -> Callable[[], None]:
        """Return a thread-safe emitter closure (PyQt6 auto-queues cross-thread signals)."""
        def _callback():
            if HotkeyInput.is_recording():
                return
            if self._enabled or action in ("toggle_mode", "paste_text"):
                signal.emit()
        return _callback

    def _on_mouse_event(self, event):
        """Unified low-overhead mouse hook — ignores high-rate MoveEvent immediately."""
        cls = event.__class__
        if cls is _MoveEvent:
            return
        if cls is _WheelEvent:
            delta = event.delta
            cbs = self._wheel_up_cbs if delta > 0 else (self._wheel_down_cbs if delta < 0 else None)
            if cbs:
                mods = self._get_active_modifiers()
                for req_mods, emit_fn in cbs:
                    if req_mods == mods:
                        emit_fn()
        elif cls is _ButtonEvent:
            if event.event_type in ("down", "double"):
                cbs = self._button_cbs.get(event.button)
                if cbs:
                    mods = self._get_active_modifiers()
                    for req_mods, emit_fn in cbs:
                        if req_mods == mods:
                            emit_fn()

    @staticmethod
    def _extract_vk(key) -> int | None:
        vk = getattr(key, "vk", None)
        if vk is None:
            val = getattr(key, "value", None)
            if val is not None:
                vk = getattr(val, "vk", None)
        return vk

    def _on_press(self, key):
        if _USER32 is None:
            self._update_fallback_mods(key, pressed=True)

        vk = self._extract_vk(key)
        if vk is None:
            return

        entries = self._bindings_by_vk.get(vk)
        if not entries:
            return

        if HotkeyInput.is_recording():
            return

        now = time.monotonic()
        prev_time = self._held_vks.get(vk)
        is_repeat = prev_time is not None and (now - prev_time) < 1.2
        self._held_vks[vk] = now

        mods = self._get_active_modifiers()
        for req_mods, action, signal, repeatable in entries:
            if req_mods == mods:
                if is_repeat and not repeatable:
                    continue
                if self._enabled or action in ("toggle_mode", "paste_text"):
                    signal.emit()

    def _on_release(self, key):
        if _USER32 is None:
            self._update_fallback_mods(key, pressed=False)

        if self._held_vks:
            vk = self._extract_vk(key)
            if vk is not None:
                self._held_vks.pop(vk, None)

    def _update_fallback_mods(self, key, pressed: bool):
        op = self._fallback_modifiers.add if pressed else self._fallback_modifiers.discard
        if key in (_kb.Key.ctrl_l, _kb.Key.ctrl_r):
            op("ctrl")
        elif key in (_kb.Key.alt_l, _kb.Key.alt_r, _kb.Key.alt_gr):
            op("alt")
        elif key in (_kb.Key.shift_l, _kb.Key.shift_r):
            op("shift")
        elif key in (_kb.Key.cmd, _kb.Key.cmd_l, _kb.Key.cmd_r):
            op("win")
