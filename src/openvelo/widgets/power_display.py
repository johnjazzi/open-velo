"""Power display widget — large wattage number with 3s rolling average."""

from collections import deque

from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Label, Static


class PowerDisplay(Vertical):
    """Large power display: current watts + 3s rolling average."""

    watts: reactive[int] = reactive(0)

    def __init__(self) -> None:
        super().__init__()
        self._history: deque[int] = deque(maxlen=3)

    def compose(self) -> None:
        yield Static("POWER", classes="section-title")
        yield Label("0", id="power-big", classes="power-number")
        yield Label("w", id="power-unit")
        yield Label("3s avg: 0 W", id="power-3s")

    def watch_watts(self, watts: int) -> None:
        """Update display when watts changes."""
        self._history.append(watts)
        avg = int(sum(self._history) / len(self._history)) if self._history else 0

        big = self.query_one("#power-big", Label)
        big.update(str(watts))

        # Color-code power zone (rough visual feedback)
        # These are %FTP estimates, actual zones from config would be better
        if watts < 100:
            big.styles.color = "#8395a7"  # gray — very low
        elif watts < 180:
            big.styles.color = "#54a0ff"  # blue — endurance
        elif watts < 240:
            big.styles.color = "#2ecc71"  # green — tempo
        elif watts < 280:
            big.styles.color = "#feca57"  # yellow — threshold
        elif watts < 350:
            big.styles.color = "#ff6b6b"  # red — VO2max
        else:
            big.styles.color = "#ff0000"  # bright red — anaerobic/neuromuscular

        avg_label = self.query_one("#power-3s", Label)
        avg_label.update(f"3s avg: {avg} W")
