"""Workout selection screen — choose Free Ride, GPX route, or Intervals."""

from textual.app import ComposeResult
from textual.containers import Center, Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Static


class WorkoutSelectScreen(Screen):
    """Pick workout type: Free Ride, GPX route, or structured intervals."""

    BINDINGS = [
        ("escape", "pop_screen", "Back"),
    ]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with Center():
            with Vertical(id="workout-select-container"):
                yield Static("CHOOSE RIDE TYPE", classes="section-title")
                yield Label("")

                # --- Free Ride ---
                with Vertical(id="option-free-ride", classes="workout-option"):
                    yield Static("🚲  Free Ride", classes="option-title")
                    yield Static(
                        "Just ride. No targets, no route. Full dashboard with live metrics.",
                        classes="option-desc",
                    )
                    yield Button("Start Free Ride", id="btn-free-ride", variant="success")

                yield Label("")

                # --- GPX Route ---
                with Vertical(id="option-gpx", classes="workout-option"):
                    yield Static("🗺️  GPX Route", classes="option-title")
                    yield Static(
                        "Load a .gpx file and ride the elevation profile. "
                        "Virtual gradient sent to your trainer.",
                        classes="option-desc",
                    )
                    yield Button("Load GPX File", id="btn-gpx", variant="primary")

                yield Label("")

                # --- Intervals ---
                with Vertical(id="option-intervals", classes="workout-option"):
                    yield Static("📋  Intervals", classes="option-title")
                    yield Static(
                        "Structured workout with target power per segment. "
                        "Pick a saved workout or load a new one.",
                        classes="option-desc",
                    )
                    yield Button("Choose Workout", id="btn-intervals", variant="primary")

        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle workout type selection."""
        btn_id = event.button.id

        if btn_id == "btn-free-ride":
            self._start_free_ride()

        elif btn_id == "btn-gpx":
            self._prompt_gpx_path()

        elif btn_id == "btn-intervals":
            self._show_interval_picker()

    def _start_free_ride(self) -> None:
        """Launch dashboard in free-ride mode."""
        from openvelo.screens.dashboard import DashboardScreen

        # TODO: set dashboard mode to free-ride
        self.app.push_screen(DashboardScreen())

    def _prompt_gpx_path(self) -> None:
        """Show dialog to enter GPX file path."""
        from openvelo.widgets.file_picker import FilePathDialog

        def on_path(path: str | None) -> None:
            if path:
                # TODO: validate GPX, load into engine, launch dashboard in sim mode
                self.notify(f"GPX loaded: {path}", title="GPX Route")

        self.app.push_screen(FilePathDialog("Enter GPX file path:", on_path))

    def _show_interval_picker(self) -> None:
        """Show list of saved workouts + option to load from path."""
        # TODO: real interval picker screen with list of JSON workouts
        from openvelo.widgets.file_picker import FilePathDialog

        def on_path(path: str | None) -> None:
            if path:
                self.notify(f"Workout loaded: {path}", title="Intervals")

        self.notify(
            "Interval browser coming soon. Loading from file for now.",
            title="Intervals",
            timeout=3,
        )
        self.app.push_screen(
            FilePathDialog("Enter workout JSON path:", on_path)
        )


# Import Label here to avoid circular imports
from textual.widgets import Label
