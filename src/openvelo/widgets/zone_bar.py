"""Time-in-zones bar widget — visual breakdown of ride intensity."""

from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Label, Static


ZONE_COLORS = [
    "#576574",  # Z0 (no data / below Z1)
    "#8395a7",  # Z1 — Active Recovery
    "#54a0ff",  # Z2 — Endurance
    "#2ecc71",  # Z3 — Tempo
    "#feca57",  # Z4 — Threshold
    "#ff6b6b",  # Z5 — VO2max
    "#ff0000",  # Z6 — Anaerobic
    "#ff00ff",  # Z7 — Neuromuscular
]

ZONE_NAMES = ["--", "Z1", "Z2", "Z3", "Z4", "Z5", "Z6", "Z7"]


class ZoneBar(Vertical):
    """Horizontal bar showing time spent in each power zone."""

    zone_seconds: reactive[list[int]] = reactive(list)
    zone_labels: list[str] = None

    def __init__(self, ftp_zones: list[float] | None = None):
        super().__init__()
        self.ftp_zones = ftp_zones or [0.55, 0.75, 0.90, 1.05, 1.20, 1.50]
        self.zone_seconds = [0] * (len(self.ftp_zones) + 2)  # Z0–Z7

    def compose(self) -> None:
        yield Static("TIME IN ZONES", classes="section-title")
        yield Static("", id="zone-bar-visual")
        yield Label("", id="zone-bar-labels")

    def add_power(self, power_watts: int, ftp: int) -> None:
        """Record 1 second at a given power, update zone timers."""
        if ftp <= 0:
            return
        pct = power_watts / ftp

        # Find zone index
        zone = 1  # default Z1
        for i, boundary in enumerate(self.ftp_zones):
            if pct >= boundary:
                zone = i + 2
        zone = min(zone, len(self.zone_seconds) - 1)

        seconds = list(self.zone_seconds)
        seconds[zone] += 1
        self.zone_seconds = seconds

    def watch_zone_seconds(self, seconds: list[int]) -> None:
        """Render the zone bar when data changes."""
        total = sum(seconds)
        if total == 0:
            self.query_one("#zone-bar-visual", Static).update("")
            self.query_one("#zone-bar-labels", Label).update("No data yet")
            return

        bar = self.query_one("#zone-bar-visual", Static)
        labels = self.query_one("#zone-bar-labels", Label)

        # Build a colored bar using Rich markup
        width = 30  # characters for the bar
        parts = []
        label_parts = []

        for i, sec in enumerate(seconds):
            if sec == 0:
                continue
            pct = sec / total
            chars = max(1, int(pct * width))
            color = ZONE_COLORS[min(i, len(ZONE_COLORS) - 1)]
            parts.append(f"[{color}]{'█' * chars}[/]")

            mins = sec // 60
            secs = sec % 60
            label_parts.append(f"[{color}]{ZONE_NAMES[i]}: {mins}:{secs:02d}[/]")

        bar.update("".join(parts))
        labels.update("  ".join(label_parts))
