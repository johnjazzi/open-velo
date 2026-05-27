"""Elevation profile widget — GPX route elevation chart with position marker."""

from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Static


class ElevationChart(Vertical):
    """ASCII line chart showing elevation profile with position indicator."""

    elevations: reactive[list[float]] = reactive(list)  # elevation in meters
    position_idx: reactive[int] = reactive(0)  # current position index
    width: int = 60  # chart width in characters

    def compose(self) -> None:
        yield Static("", id="elevation-chart")

    def watch_elevations(self, elevations: list[float]) -> None:
        """Render or update the chart when data changes."""
        self._render()
        # Also update on position change
        self.watch_position_idx(self.position_idx)

    def watch_position_idx(self, idx: int) -> None:
        """Update position marker."""
        self._render()

    def _render(self) -> None:
        chart = self.query_one("#elevation-chart", Static)

        if not self.elevations or len(self.elevations) < 2:
            chart.update("")
            return

        elevations = self.elevations
        min_elev = min(elevations)
        max_elev = max(elevations)
        elev_range = max_elev - min_elev
        if elev_range == 0:
            elev_range = 1

        # Downsample to fit width
        n = len(elevations)
        step = max(1, n // self.width)
        sampled = []
        for i in range(0, n, step):
            chunk = elevations[i : i + step]
            sampled.append(sum(chunk) / len(chunk))
        sampled.append(elevations[-1])  # ensure last point included

        # Build string
        height = 8  # lines of chart
        chart_lines = [[" " for _ in range(len(sampled))] for _ in range(height)]

        for x, elev in enumerate(sampled):
            # Normalize elevation to 0..(height-1)
            y = int((elev - min_elev) / elev_range * (height - 1))
            y = max(0, min(height - 1, y))
            chart_lines[height - 1 - y][x] = "█"

        # Position marker
        pos = int(self.position_idx / step) if self.position_idx > 0 and step > 0 else 0
        for row in range(height):
            if 0 <= pos < len(sampled):
                chart_lines[row][pos] = "│"

        lines = []
        for row in chart_lines:
            lines.append("".join(row))

        # Add elevation legend
        lines.append(f"[dim]{min_elev:.0f}m{' ' * (len(sampled) - 8)}{max_elev:.0f}m[/]")

        chart.update("\n".join(lines))
