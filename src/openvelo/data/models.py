"""Data models — Ride and Sample dataclasses."""

from dataclasses import dataclass, field


@dataclass
class RideSample:
    """One second of ride data."""

    timestamp: float
    elapsed_sec: int
    power: int
    heart_rate: int
    cadence: int
    speed_kmh: float
    grade_pct: float
    target_power: int

    def as_tuple(self) -> tuple:
        return (
            self.timestamp,
            self.elapsed_sec,
            self.power,
            self.heart_rate,
            self.cadence,
            self.speed_kmh,
            self.grade_pct,
            self.target_power,
        )


@dataclass
class Ride:
    """Summary of a completed ride."""

    id: int | None = None
    started_at: float = 0.0
    duration_sec: int = 0
    tss: float = 0.0
    avg_power: int = 0
    norm_power: int = 0
    avg_hr: int = 0
    max_hr: int = 0
    avg_cadence: int = 0
    distance_km: float = 0.0
    workout_name: str = ""
    device_ids: str = ""  # comma-separated device addresses
    samples: list[RideSample] = field(default_factory=list)

    @property
    def duration_str(self) -> str:
        h, rem = divmod(self.duration_sec, 3600)
        m, s = divmod(rem, 60)
        if h > 0:
            return f"{h}:{m:02d}:{s:02d}"
        return f"{m}:{s:02d}"
