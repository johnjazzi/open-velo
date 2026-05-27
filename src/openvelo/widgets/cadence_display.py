"""Cadence display widget."""

from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Label, Static


class CadenceDisplay(Vertical):
    """Cadence (RPM) display."""

    cadence: reactive[int] = reactive(0)
    target_cadence: reactive[int] = reactive(0)

    def compose(self) -> None:
        yield Static("CADENCE", classes="section-title")
        yield Label("0", id="cadence-big", classes="cadence-number")
        yield Label("rpm", id="cadence-unit")
        yield Label("", id="cadence-target")

    def watch_cadence(self, rpm: int) -> None:
        """Update cadence display."""
        big = self.query_one("#cadence-big", Label)
        big.update(str(rpm))

        target = self.query_one("#cadence-target", Label)
        if self.target_cadence > 0:
            delta = rpm - self.target_cadence
            sign = "+" if delta >= 0 else ""
            target.update(f"Target: {self.target_cadence} ({sign}{delta})")
        else:
            target.update("")

        # Color: green if on target (±5), yellow if close (±10), else dim
        if self.target_cadence > 0 and abs(rpm - self.target_cadence) <= 5:
            big.styles.color = "#2ecc71"
        elif self.target_cadence > 0 and abs(rpm - self.target_cadence) <= 10:
            big.styles.color = "#feca57"
        else:
            big.styles.color = "#c8d6e5"
