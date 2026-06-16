"""
Global hotkey manager for PhantomScript.

Uses `pynput` for keyboard hotkeys (layout-independent via vk codes) 
and `mouse` for mouse/wheel hotkeys. Bridges background threads to the main 
thread via QTimer.singleShot(0, …).
"""

from __future__ import annotations

import logging

from PyQt6.QtCore import QObject, QTimer, pyqtSignal

log = logging.getLogger(__name__)

try:
    from pynput import keyboard as _kb
    _KB_AVAILABLE = True
except ImportError:
    _KB_AVAILABLE = False
    log.warning("'pynput' package not found — global hotkeys disabled.")

try:
    import mouse as _mouse
    _MOUSE_AVAILABLE = True
except ImportError:
    _MOUSE_AVAILABLE = False
    log.warning("'mouse' package not found — mouse hotkeys disabled.")


class HotkeyManager(QObject):
    """Registers global hotkeys and emits Qt signals on activation."""

    # Signals — one per action
    play_pause   = pyqtSignal()
    speed_up     = pyqtSignal()
    speed_down   = pyqtSignal()
    nudge_up     = pyqtSignal()
    nudge_down   = pyqtSignal()
    toggle_mode  = pyqtSignal()
    paste_text   = pyqtSignal()
    reset_scroll = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._registered_mouse: list[object] = []
        self._enabled = True
        
        self._listener = None
        self._current_modifiers = set()
        self._bindings: dict[tuple[frozenset[str], int], pyqtSignal] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def register(self, hotkeys_config: dict[str, str | list[str]]):
        """Register hotkeys from a {action: key_combo} dict."""
        self.unregister_all()

        signal_map: dict[str, pyqtSignal] = {
            "play_pause":   self.play_pause,
            "speed_up":     self.speed_up,
            "speed_down":   self.speed_down,
            "nudge_up":     self.nudge_up,
            "nudge_down":   self.nudge_down,
            "toggle_mode":  self.toggle_mode,
            "paste_text":   self.paste_text,
            "reset_scroll": self.reset_scroll,
        }

        for action, combos in hotkeys_config.items():
            signal = signal_map.get(action)
            if signal is None or not combos:
                continue
            
            if isinstance(combos, str):
                combos = [combos]

            for key_combo in combos:
                if not key_combo:
                    continue
                key_combo = key_combo.lower()
                try:
                    emitter = self._make_emitter(signal)
                    
                    if "mouse_" in key_combo or "wheel_" in key_combo:
                        if not _MOUSE_AVAILABLE:
                            continue
                        parts = key_combo.split("+")
                        req_mods = set(p for p in parts if p not in ("wheel_up", "wheel_down", "mouse_middle", "mouse_right", "mouse_x", "mouse_x2"))
                        action_part = parts[-1]
                        
                        def _make_mouse_cb(emit_func, required_mods):
                            def _cb(e=None):
                                if required_mods.issubset(self._current_modifiers):
                                    emit_func()
                            return _cb
                            
                        cb = _make_mouse_cb(emitter, req_mods)

                        if action_part == "wheel_up":
                            hid = _mouse.on_wheel(lambda e, f=cb: f() if getattr(e, 'delta', 0) > 0 else None)
                        elif action_part == "wheel_down":
                            hid = _mouse.on_wheel(lambda e, f=cb: f() if getattr(e, 'delta', 0) < 0 else None)
                        elif action_part.startswith("mouse_"):
                            btn = action_part.split("_")[1]
                            hid = _mouse.on_button(cb, buttons=[btn], types=['down'])
                        self._registered_mouse.append(hid)
                        log.info("Registered mouse hotkey: %s → %s", key_combo, action)
                        
                    else:
                        if not _KB_AVAILABLE:
                            continue
                        
                        parts = key_combo.split("+")
                        mods = set()
                        vk = None
                        
                        for p in parts:
                            if p in ("ctrl", "alt", "shift", "win"):
                                mods.add(p)
                            else:
                                if p == "space": vk = 0x20
                                elif p == "enter": vk = 0x0D
                                elif p == "up": vk = 0x26
                                elif p == "down": vk = 0x28
                                elif p == "left": vk = 0x25
                                elif p == "right": vk = 0x27
                                elif p.startswith("f") and p[1:].isdigit():
                                    vk = 0x6F + int(p[1:])  # F1 is 0x70
                                else:
                                    kc = _kb.KeyCode.from_char(p)
                                    if kc is not None and kc.vk is not None:
                                        vk = kc.vk
                                    else:
                                        # fallback heuristic for letters/numbers
                                        if len(p) == 1:
                                            vk = ord(p.upper())
                        
                        if vk is not None:
                            key_sig = (frozenset(mods), vk)
                            self._bindings[key_sig] = signal
                            log.info("Registered pynput hotkey: %s → %s (VK: %s)", key_combo, action, vk)
                            
                except Exception:
                    log.exception("Failed to register hotkey '%s' for %s", key_combo, action)

        if self._bindings and _KB_AVAILABLE:
            self._listener = _kb.Listener(on_press=self._on_press, on_release=self._on_release)
            self._listener.start()

    def unregister_all(self):
        """Remove all registered hotkeys."""
        if self._listener is not None:
            self._listener.stop()
            self._listener = None
            
        self._bindings.clear()
        self._current_modifiers.clear()
            
        if _MOUSE_AVAILABLE:
            for hid in self._registered_mouse:
                try:
                    _mouse.unhook(hid)
                except Exception:
                    pass
        self._registered_mouse.clear()

    def set_enabled(self, enabled: bool):
        """Temporarily suppress signal emission without removing hooks."""
        self._enabled = enabled

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _make_emitter(self, signal):
        """Return a callable that safely emits *signal* on the GUI thread."""
        def _callback():
            if self._enabled or signal == self.toggle_mode:
                QTimer.singleShot(0, lambda: signal.emit())
        return _callback

    def _on_press(self, key):
        # Update modifiers
        if key in (_kb.Key.ctrl_l, _kb.Key.ctrl_r):
            self._current_modifiers.add("ctrl")
        elif key in (_kb.Key.alt_l, _kb.Key.alt_r, _kb.Key.alt_gr):
            self._current_modifiers.add("alt")
        elif key in (_kb.Key.shift_l, _kb.Key.shift_r):
            self._current_modifiers.add("shift")
        elif key in (_kb.Key.cmd, _kb.Key.cmd_l, _kb.Key.cmd_r):
            self._current_modifiers.add("win")
            
        vk = getattr(key, 'vk', None)
        if vk is None and hasattr(key, 'value'):
            vk = getattr(key.value, 'vk', None)
            
        if vk is not None:
            sig = (frozenset(self._current_modifiers), vk)
            if sig in self._bindings:
                signal = self._bindings[sig]
                if self._enabled or signal == self.toggle_mode:
                    QTimer.singleShot(0, lambda s=signal: s.emit())

    def _on_release(self, key):
        if key in (_kb.Key.ctrl_l, _kb.Key.ctrl_r):
            self._current_modifiers.discard("ctrl")
        elif key in (_kb.Key.alt_l, _kb.Key.alt_r, _kb.Key.alt_gr):
            self._current_modifiers.discard("alt")
        elif key in (_kb.Key.shift_l, _kb.Key.shift_r):
            self._current_modifiers.discard("shift")
        elif key in (_kb.Key.cmd, _kb.Key.cmd_l, _kb.Key.cmd_r):
            self._current_modifiers.discard("win")
