"""Settings screen — edit configuration."""

from textual.app import ComposeResult
from textual.screen import Screen
from textual.widgets import Footer, Header, Label


class SettingsScreen(Screen):
    """Edit OpenVelo configuration."""

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        yield Label("Settings — not yet implemented")
        yield Label("Press Escape to go back")
        yield Footer()
