"""Interval table widget — upcoming intervals + previous vs target.

Shows:
- Upcoming intervals (next 3–4 segments)
- Completed interval with average/normalized vs target
"""

from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Label, Static


class IntervalTable(Vertical):
    """Displays upcoming intervals and previous interval results."""

    current_segment: reactive[str] = reactive("")
    upcoming: reactive[list[str]] = reactive(list)
    prev_actual: reactive[str] = reactive("")
    prev_target: reactive[str] = reactive("")

    def compose(self) -> None:
        yield Static("INTERVALS", classes="section-title")
        yield Label("Free Ride", id="interval-current")
        yield Label("", id="interval-upcoming-header")
        yield Label("", id="interval-upcoming")
        yield Label("", id="interval-prev")

    def watch_current_segment(self, name: str) -> None:
        self.query_one("#interval-current", Label).update(
            f"Now: {name}"
        )

    def watch_upcoming(self, segments: list[str]) -> None:
        header = self.query_one("#interval-upcoming-header", Label)
        upcoming = self.query_one("#interval-upcoming", Label)
        if segments:
            header.update("Upcoming:")
            upcoming.update("\n".join(f"  {s}" for s in segments[:4]))
        else:
            header.update("")
            upcoming.update("")

    def watch_prev_actual(self, text: str) -> None:
        prev = self.query_one("#interval-prev", Label)
        if text and self.prev_target:
            prev.update(f"Prev: {text} (target {self.prev_target})")
        elif text:
            prev.update(f"Prev: {text}")
