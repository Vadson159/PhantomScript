"""
Scroll engine for PhantomScript.

Drives smooth auto-scrolling via a high-frequency QTimer (≈60 FPS).
Uses delta-time accumulation for frame-rate-independent speed.
Supports instant manual nudge on top of auto-scroll.
"""

import time

from PyQt6.QtCore import Qt, QObject, QTimer, pyqtSignal

from .utils import clamp


class ScrollEngine(QObject):
    """Manages scroll offset with auto-scroll and manual nudge."""

    # Signals
    offset_changed = pyqtSignal(float)   # current offset in px
    state_changed  = pyqtSignal(bool)    # True = playing
    speed_changed  = pyqtSignal(float)   # current speed in px/sec

    # Limits
    MIN_SPEED = 1.0
    MAX_SPEED = 500.0
    TIMER_INTERVAL_MS = 16  # ≈60 FPS

    def __init__(self, initial_speed: float = 30.0, parent=None):
        super().__init__(parent)
        self._speed = clamp(initial_speed, self.MIN_SPEED, self.MAX_SPEED)
        self._offset = 0.0
        self._max_offset = 0.0
        self._playing = False
        self._last_tick: float | None = None

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.setInterval(self.TIMER_INTERVAL_MS)
        self._timer.timeout.connect(self._tick)

    # ------------------------------------------------------------------
    # Timer tick
    # ------------------------------------------------------------------

    def _tick(self):
        now = time.perf_counter()
        if self._last_tick is not None:
            dt = min(now - self._last_tick, 0.1)  # cap to avoid jumps
            self._offset += self._speed * dt
            self._clamp_offset()
            self.offset_changed.emit(self._offset)
        self._last_tick = now

    # ------------------------------------------------------------------
    # Playback controls
    # ------------------------------------------------------------------

    def play(self):
        if not self._playing:
            self._playing = True
            self._last_tick = None  # avoid initial jump
            self._timer.start()
            self.state_changed.emit(True)

    def pause(self):
        if self._playing:
            self._playing = False
            self._timer.stop()
            self._last_tick = None
            self.state_changed.emit(False)

    def toggle(self):
        self.pause() if self._playing else self.play()

    # ------------------------------------------------------------------
    # Speed
    # ------------------------------------------------------------------

    def set_speed(self, px_per_sec: float):
        self._speed = clamp(px_per_sec, self.MIN_SPEED, self.MAX_SPEED)
        self.speed_changed.emit(self._speed)

    def adjust_speed(self, delta: float):
        self.set_speed(self._speed + delta)

    @property
    def speed(self) -> float:
        return self._speed

    # ------------------------------------------------------------------
    # Offset
    # ------------------------------------------------------------------

    def nudge(self, delta_px: float):
        """Instant offset shift without stopping auto-scroll."""
        self._offset += delta_px
        self._clamp_offset()
        self.offset_changed.emit(self._offset)

    def set_offset(self, offset: float):
        self._offset = offset
        self._clamp_offset()
        self.offset_changed.emit(self._offset)

    def set_max_offset(self, max_offset: float):
        self._max_offset = max(0.0, max_offset)

    def reset(self):
        """Stop playback and rewind to start."""
        self.pause()
        self._offset = 0.0
        self.offset_changed.emit(self._offset)

    @property
    def offset(self) -> float:
        return self._offset

    @property
    def is_playing(self) -> bool:
        return self._playing

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _clamp_offset(self):
        self._offset = max(0.0, self._offset)
        if self._max_offset > 0:
            self._offset = min(self._offset, self._max_offset)
