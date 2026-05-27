"""Post-ride summary screen."""

from textual.app import ComposeResult
from textual.screen import Screen
from textual.widgets import Footer, Header, Label


class PostRideScreen(Screen):
    """Display ride summary and offer Strava upload."""

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Label("Post-Ride Summary — not yet implemented")
        yield Label("Press Escape to go back")
        yield Footer()
