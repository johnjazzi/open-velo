"""Main dashboard screen — 3-pane layout with live widgets."""

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Footer, Header, Label

from openvelo.widgets.cadence_display import CadenceDisplay
from openvelo.widgets.elevation_chart import ElevationChart
from openvelo.widgets.hr_display import HeartRateDisplay
from openvelo.widgets.interval_table import IntervalTable
from openvelo.widgets.power_curve import PowerCurve
from openvelo.widgets.power_display import PowerDisplay
from openvelo.widgets.progress_line import ProgressLine
from openvelo.widgets.zone_bar import ZoneBar


class DashboardScreen(Screen):
    """Main ride dashboard with 3 panes and progress bar.

    Left:   Workout info, intervals, elapsed/remaining time
    Center: Live power (with 3s avg), heart rate (with zone), cadence
    Right:  Overall stats — power curve, time in zones, avg/NP
    Bottom: Progress bar with segment markers
    """

    # Reactive values — widgets auto-update when these change
    power: reactive[int] = reactive(0)
    heart_rate: reactive[int] = reactive(0)
    cadence: reactive[int] = reactive(0)
    speed: reactive[float] = reactive(0.0)
    elapsed_sec: reactive[int] = reactive(0)
    remaining_sec: reactive[int] = reactive(0)
    progress_pct: reactive[float] = reactive(0.0)
    segment_name: reactive[str] = reactive("Free Ride")

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        # === LEFT PANE — Workout info ===
        with Vertical(id="pane-left"):
            yield Label("Free Ride", id="workout-name", classes="section-title")
            yield Label("")
            yield Label("", id="elapsed-display")
            yield Label("", id="remaining-display")
            yield Label("")
            yield IntervalTable(id="interval-table")

        # === CENTER PANE — Current effort ===
        with Vertical(id="pane-center"):
            yield PowerDisplay(id="power-display")
            yield HeartRateDisplay(id="hr-display")
            yield CadenceDisplay(id="cadence-display")

        # === RIGHT PANE — Overall stats ===
        with Vertical(id="pane-right"):
            yield PowerCurve(id="power-curve")
            yield ZoneBar(id="zone-bar")

        # === BOTTOM BAR ===
        yield ElevationChart(id="elevation-chart")
        yield ProgressLine(id="progress-line")

        yield Footer()

    def on_mount(self) -> None:
        """Set up a demo timer to show widget reactivity."""
        # In production, this would come from FTMSController.on_tick
        pass

    # --- Reactive watchers ---

    def watch_power(self, watts: int) -> None:
        disp = self.query_one("#power-display", PowerDisplay)
        disp.watts = watts

        curve = self.query_one("#power-curve", PowerCurve)
        curve.add_sample(watts)

        zones = self.query_one("#zone-bar", ZoneBar)
        zones.add_power(watts, 200)  # TODO: get FTP from config

    def watch_heart_rate(self, hr: int) -> None:
        self.query_one("#hr-display", HeartRateDisplay).hr = hr

    def watch_cadence(self, rpm: int) -> None:
        self.query_one("#cadence-display", CadenceDisplay).cadence = rpm

    def watch_elapsed_sec(self, sec: int) -> None:
        mins, secs = divmod(sec, 60)
        self.query_one("#elapsed-display", Label).update(f"Elapsed: {mins}:{secs:02d}")

    def watch_remaining_sec(self, sec: int) -> None:
        mins, secs = divmod(sec, 60)
        self.query_one("#remaining-display", Label).update(f"Remaining: {mins}:{secs:02d}")

    def watch_progress_pct(self, pct: float) -> None:
        line = self.query_one("#progress-line", ProgressLine)
        line.progress = pct
        line.elapsed_str = self._format_time(self.elapsed_sec)
        line.remaining_str = self._format_time(self.remaining_sec)

    def watch_segment_name(self, name: str) -> None:
        self.query_one("#workout-name", Label).update(name)
        self.query_one("#progress-line", ProgressLine).current_label = name

    @staticmethod
    def _format_time(sec: int) -> str:
        mins, s = divmod(sec, 60)
        return f"{mins}:{s:02d}"
