"""
Scroll engine for PhantomScript.

Drives smooth auto-scrolling via a high-frequency QTimer (≈120 FPS).
Uses delta-time accumulation for frame-rate-independent speed.
Supports instant manual nudge on top of auto-scroll and skips redundant
signals when clamped at scroll boundaries.
"""

from __future__ import annotations

import time

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal

from .utils import clamp


class ScrollEngine(QObject):
    """Manages scroll offset with auto-scroll and manual nudge."""

    # Signals
    offset_changed    = pyqtSignal(float)   # current offset in px
    state_changed     = pyqtSignal(bool)    # True = playing
    speed_changed     = pyqtSignal(float)   # current speed in px/sec
    direction_changed = pyqtSignal(bool)    # True = reversed

    # Limits
    MIN_SPEED = 1.0
    MAX_SPEED = 500.0
    TIMER_INTERVAL_MS = 8  # ≈120 FPS for smooth subpixel scrolling

    def __init__(self, initial_speed: float = 30.0, parent=None):
        super().__init__(parent)
        self._speed = clamp(float(initial_speed), self.MIN_SPEED, self.MAX_SPEED)
        self._offset = 0.0
        self._max_offset = 0.0
        self._playing = False
        self._reversed = False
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
            dt = min(now - self._last_tick, 0.05)  # cap to avoid jumps
            direction = -1.0 if self._reversed else 1.0
            prev = self._offset
            self._offset = clamp(
                self._offset + self._speed * dt * direction,
                0.0,
                self._max_offset,
            )
            if abs(self._offset - prev) > 1e-5:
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
        new_speed = clamp(float(px_per_sec), self.MIN_SPEED, self.MAX_SPEED)
        if abs(new_speed - self._speed) > 1e-5:
            self._speed = new_speed
            self.speed_changed.emit(self._speed)

    def adjust_speed(self, delta: float):
        self.set_speed(self._speed + delta)

    @property
    def speed(self) -> float:
        return self._speed

    # ------------------------------------------------------------------
    # Direction (reverse)
    # ------------------------------------------------------------------

    def toggle_reverse(self):
        self.set_reversed(not self._reversed)

    def set_reversed(self, reversed_: bool):
        if self._reversed != reversed_:
            self._reversed = reversed_
            self.direction_changed.emit(self._reversed)

    @property
    def is_reversed(self) -> bool:
        return self._reversed

    # ------------------------------------------------------------------
    # Offset
    # ------------------------------------------------------------------

    def nudge(self, delta_px: float):
        """Instant offset shift without stopping auto-scroll."""
        self.set_offset(self._offset + delta_px)

    def set_offset(self, offset: float):
        clamped = clamp(offset, 0.0, self._max_offset)
        if abs(clamped - self._offset) > 1e-5:
            self._offset = clamped
            self.offset_changed.emit(self._offset)

    def set_max_offset(self, max_offset: float):
        self._max_offset = max(0.0, float(max_offset))
        if self._offset > self._max_offset:
            self._offset = self._max_offset
            self.offset_changed.emit(self._offset)

    def reset(self):
        """Stop playback and rewind to start."""
        self.pause()
        if self._offset != 0.0:
            self._offset = 0.0
        self.offset_changed.emit(0.0)

    @property
    def offset(self) -> float:
        return self._offset

    @property
    def is_playing(self) -> bool:
        return self._playing
