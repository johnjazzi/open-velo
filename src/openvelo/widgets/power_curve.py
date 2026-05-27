"""Live power curve widget — best power across durations.

Displays best efforts: 1s, 5s, 10s, 30s, 1m, 5m, 20m.
"""

from collections import deque

from textual.containers import Vertical
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Static


DURATIONS = [
    (1, "1s"),
    (5, "5s"),
    (10, "10s"),
    (30, "30s"),
    (60, "1m"),
    (300, "5m"),
    (1200, "20m"),
]


class PowerCurve(Vertical):
    """Live power duration curve."""

    samples: reactive[list[int]] = reactive(list)

    def __init__(self):
        super().__init__()
        self._buffer: deque[int] = deque(maxlen=1200)  # ~20 min at 1s

    def compose(self) -> None:
        yield Static("POWER CURVE", classes="section-title")
        yield Static("", id="power-curve-chart")

    def add_sample(self, watts: int) -> None:
        """Record a power sample."""
        self._buffer.append(watts)
        self.samples = list(self._buffer)

    def watch_samples(self, samples: list[int]) -> None:
        """Render the power curve bar chart."""
        chart = self.query_one("#power-curve-chart", Static)

        if not samples:
            chart.update("No data yet")
            return

        max_power = max(samples) if samples else 1
        max_power = max(max_power, 1)

        lines = []
        for dur_sec, label in DURATIONS:
            if dur_sec > len(samples):
                best = 0
            else:
                best = _best_effort(samples, dur_sec)

            # Bar length proportional to power (max 30 chars)
            bar_len = max(1, int((best / max_power) * 25)) if max_power > 0 else 0

            # Color based on % of max
            pct = best / max_power if max_power > 0 else 0
            if pct > 0.9:
                color = "#ff6b6b"
            elif pct > 0.7:
                color = "#feca57"
            elif pct > 0.4:
                color = "#2ecc71"
            else:
                color = "#54a0ff"

            bar = "█" * bar_len
            lines.append(
                f"[{color}]{label:>4s} {bar}[/] [dim]{best:>4d}W[/]"
            )

        chart.update("\n".join(lines))

    def reset(self) -> None:
        """Clear the power curve."""
        self._buffer.clear()
        self.samples = []


def _best_effort(samples: list[int], duration_sec: int) -> int:
    """Find best average power over any contiguous window of duration_sec."""
    if duration_sec > len(samples) or duration_sec <= 0:
        return 0

    best = 0
    # Rolling window
    window_sum = sum(samples[:duration_sec])
    best = window_sum // duration_sec

    for i in range(duration_sec, len(samples)):
        window_sum += samples[i] - samples[i - duration_sec]
        avg = window_sum // duration_sec
        if avg > best:
            best = avg

    return best
