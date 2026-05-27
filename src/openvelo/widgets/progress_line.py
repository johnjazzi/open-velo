"""Progress line widget — workout progress bar with segment markers."""

from textual.containers import Vertical
from textual.reactive import reactive
from textual.widgets import Static


class ProgressLine(Vertical):
    """Bottom progress bar showing ride progress with segment markers."""

    progress: reactive[float] = reactive(0.0)  # 0.0–1.0
    segment_boundaries: reactive[list[float]] = reactive(list)  # positions of segment starts
    elapsed_str: reactive[str] = reactive("00:00")
    remaining_str: reactive[str] = reactive("--:--")
    current_label: reactive[str] = reactive("")

    def compose(self) -> None:
        yield Static("", id="progress-line")

    def watch_progress(self, _: float) -> None:
        self._render()

    def watch_segment_boundaries(self, _: list[float]) -> None:
        self._render()

    def watch_elapsed_str(self, _: str) -> None:
        self._render()

    def watch_remaining_str(self, _: str) -> None:
        self._render()

    def _render(self) -> None:
        line = self.query_one("#progress-line", Static)
        width = 50  # bar width

        # Build the progress bar
        filled = int(self.progress * width)
        filled = max(0, min(width, filled))
        empty = width - filled

        bar = "[green]" + "█" * filled + "[/]" + "[#2e4057]" + "░" * empty + "[/]"

        # Add segment markers
        if self.segment_boundaries:
            # Can't easily overlay on Rich markup, use simple approach
            pass

        # Time info
        time_str = f"{self.elapsed_str} / {self.remaining_str}"
        label = f"  {self.current_label}" if self.current_label else ""

        line.update(f"{bar}  {time_str}{label}")
