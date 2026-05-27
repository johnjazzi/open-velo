"""Workout state machine — loads, tracks, and advances workout segments."""

import json
import logging
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class SegmentType(str, Enum):
    WARMUP = "warmup"
    STEADY = "steady"
    INTERVAL = "interval"
    RECOVERY = "recovery"
    COOLDOWN = "cooldown"
    FREERIDE = "freeride"
    RAMP = "ramp"


class WorkoutState(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    PAUSED = "paused"
    FINISHED = "finished"


@dataclass
class WorkoutSegment:
    """A single segment within a workout."""

    type: SegmentType = SegmentType.STEADY
    duration_sec: int = 0
    power: float = 0.0  # absolute watts or %FTP (0.0–2.0)
    cadence: int = 0  # target cadence, 0 = no target
    ftp_percent: bool = True  # True = power is %FTP, False = absolute watts

    @property
    def display_name(self) -> str:
        names = {
            SegmentType.WARMUP: "Warmup",
            SegmentType.STEADY: "Steady",
            SegmentType.INTERVAL: "Interval",
            SegmentType.RECOVERY: "Recovery",
            SegmentType.COOLDOWN: "Cooldown",
            SegmentType.FREERIDE: "Free Ride",
            SegmentType.RAMP: "Ramp",
        }
        return names.get(self.type, self.type.value)


@dataclass
class Workout:
    """A complete structured workout."""

    name: str = "Untitled"
    description: str = ""
    segments: list[WorkoutSegment] = field(default_factory=list)

    @property
    def total_duration_sec(self) -> int:
        return sum(s.duration_sec for s in self.segments)

    @property
    def segment_count(self) -> int:
        return len(self.segments)


class WorkoutEngine:
    """Manages workout progression — which segment, target power, timing."""

    def __init__(self, ftp: int = 200):
        self.ftp = ftp
        self.workout: Workout | None = None

        # State
        self.state: WorkoutState = WorkoutState.IDLE
        self.current_segment_idx: int = 0
        self.elapsed_total_sec: int = 0
        self.elapsed_segment_sec: int = 0
        self.paused_at_sec: int = 0

        # Callbacks
        self.on_segment_change: callable | None = None  # (old_idx, new_idx, segment)
        self.on_finish: callable | None = None
        self.on_state_change: callable | None = None  # (new_state)

    # --- loading ---

    def load_workout(self, path: str | Path) -> Workout:
        """Load a workout from a JSON file."""
        raw = json.loads(Path(path).read_text())
        return self._parse_workout(raw)

    def set_workout(self, workout: Workout) -> None:
        """Set the active workout."""
        self.workout = workout
        self.reset()

    def set_freeride(self) -> None:
        """Set free-ride mode (no segments, just data display)."""
        self.workout = Workout(
            name="Free Ride",
            segments=[WorkoutSegment(type=SegmentType.FREERIDE, duration_sec=0, power=0)],
        )
        self.reset()

    # --- control ---

    def start(self) -> None:
        """Start or resume the workout."""
        if self.state == WorkoutState.IDLE:
            self._set_state(WorkoutState.RUNNING)
        elif self.state == WorkoutState.PAUSED:
            self._set_state(WorkoutState.RUNNING)

    def pause(self) -> None:
        """Pause the workout."""
        if self.state == WorkoutState.RUNNING:
            self._set_state(WorkoutState.PAUSED)

    def reset(self) -> None:
        """Reset to beginning of workout."""
        self.current_segment_idx = 0
        self.elapsed_total_sec = 0
        self.elapsed_segment_sec = 0
        self._set_state(WorkoutState.IDLE)

    def tick(self) -> None:
        """Advance the workout by 1 second. Called once per second."""
        if self.state != WorkoutState.RUNNING:
            return

        if not self.workout or not self.workout.segments:
            return

        self.elapsed_total_sec += 1
        self.elapsed_segment_sec += 1

        # Check if current segment is done
        segment = self.current_segment
        if segment and segment.duration_sec > 0:
            if self.elapsed_segment_sec >= segment.duration_sec:
                self._advance_segment()

        # Check if workout is done
        if self.current_segment_idx >= len(self.workout.segments):
            self._set_state(WorkoutState.FINISHED)
            if self.on_finish:
                self.on_finish()

    # --- target values ---

    @property
    def current_segment(self) -> WorkoutSegment | None:
        if not self.workout or self.current_segment_idx >= len(self.workout.segments):
            return None
        return self.workout.segments[self.current_segment_idx]

    @property
    def target_power(self) -> int:
        """Current target power in absolute watts."""
        seg = self.current_segment
        if not seg:
            return 0
        if seg.ftp_percent:
            return int(seg.power * self.ftp)
        return int(seg.power)

    @property
    def target_cadence(self) -> int:
        """Current target cadence, or 0 if none."""
        seg = self.current_segment
        return seg.cadence if seg else 0

    @property
    def progress_fraction(self) -> float:
        """Fraction of total workout complete (0.0–1.0)."""
        if not self.workout or self.workout.total_duration_sec == 0:
            return 0.0
        return min(1.0, self.elapsed_total_sec / self.workout.total_duration_sec)

    @property
    def segment_progress_fraction(self) -> float:
        """Fraction of current segment complete (0.0–1.0)."""
        seg = self.current_segment
        if not seg or seg.duration_sec == 0:
            return 0.0
        return min(1.0, self.elapsed_segment_sec / seg.duration_sec)

    @property
    def remaining_segments(self) -> list[WorkoutSegment]:
        """List of upcoming segments (not including current)."""
        if not self.workout:
            return []
        return self.workout.segments[self.current_segment_idx + 1 :]

    @property
    def previous_segments(self) -> list[WorkoutSegment]:
        """List of completed segments."""
        if not self.workout:
            return []
        return self.workout.segments[: self.current_segment_idx]

    # --- private ---

    def _advance_segment(self) -> None:
        """Move to the next segment."""
        old_idx = self.current_segment_idx
        self.current_segment_idx += 1
        self.elapsed_segment_sec = 0

        new_seg = self.current_segment
        if new_seg and self.on_segment_change:
            self.on_segment_change(old_idx, self.current_segment_idx, new_seg)
        logger.info(
            f"Segment {old_idx} → {self.current_segment_idx}: "
            f"{new_seg.display_name if new_seg else 'Finished'}"
        )

    def _set_state(self, state: WorkoutState) -> None:
        old = self.state
        self.state = state
        if old != state and self.on_state_change:
            self.on_state_change(state)

    def _parse_workout(self, raw: dict) -> Workout:
        """Parse a workout dict into Workout + segments."""
        segments = []
        for seg_data in raw.get("segments", []):
            ftp_pct = seg_data.get("ftp_percent", raw.get("ftp_percent", True))
            segments.append(
                WorkoutSegment(
                    type=SegmentType(seg_data.get("type", "steady")),
                    duration_sec=seg_data.get("duration_sec", 0),
                    power=seg_data.get("power", 0.0),
                    cadence=seg_data.get("cadence", 0),
                    ftp_percent=ftp_pct,
                )
            )
        return Workout(
            name=raw.get("name", "Untitled"),
            description=raw.get("description", ""),
            segments=segments,
        )
