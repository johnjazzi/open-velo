"""OpenVelo main application."""

from pathlib import Path

from textual.app import App, CSSPathType
from textual.binding import Binding

from openvelo.config.loader import load_config
from openvelo.config.models import OpenVeloConfig
from openvelo.screens.config import SettingsScreen
from openvelo.screens.dashboard import DashboardScreen
from openvelo.screens.device_setup import DeviceSetupScreen
from openvelo.screens.main_menu import MainMenuScreen
from openvelo.screens.post_ride import PostRideScreen
from openvelo.screens.workout_select import WorkoutSelectScreen


class OpenVeloApp(App):
    """Main OpenVelo TUI application."""

    CSS_PATH: CSSPathType = Path(__file__).parent / "app.tcss"

    BINDINGS = [
        Binding("q", "quit", "Quit", priority=True),
        Binding("m", "push_screen('main_menu')", "Menu"),
        Binding("d", "push_screen('dashboard')", "Dashboard"),
        Binding("w", "push_screen('workout_select')", "Workouts"),
        Binding("b", "push_screen('device_setup')", "Devices"),
        Binding("s", "push_screen('settings')", "Settings"),
    ]

    SCREENS = {
        "main_menu": MainMenuScreen,
        "dashboard": DashboardScreen,
        "device_setup": DeviceSetupScreen,
        "workout_select": WorkoutSelectScreen,
        "settings": SettingsScreen,
        "post_ride": PostRideScreen,
    }

    def on_mount(self) -> None:
        """Load config and start at the main menu."""
        self.config: OpenVeloConfig = load_config()
        self.push_screen("main_menu")
