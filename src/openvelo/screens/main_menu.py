"""Main menu screen — device status + workout selection."""

from textual.app import ComposeResult
from textual.containers import Center, Horizontal, Vertical
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label, Static


class StatusIndicator(Static):
    """Green/red dot showing connection status."""

    connected: reactive[bool] = reactive(False)

    def render(self) -> str:
        dot = "●" if self.connected else "○"
        color = "green" if self.connected else "red"
        return f"[{color}]{dot}[/]"


class MainMenuScreen(Screen):
    """Start screen with device status and workout launcher."""

    BINDINGS = [
        ("c", "push_screen('device_setup')", "Connect Devices"),
        ("s", "push_screen('settings')", "Settings"),
        ("q", "quit", "Quit"),
    ]

    trainer_connected: reactive[bool] = reactive(False)
    power_meter_connected: reactive[bool] = reactive(False)
    hr_connected: reactive[bool] = reactive(False)
    cadence_connected: reactive[bool] = reactive(False)

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with Center():
            with Vertical(id="menu-container"):
                yield Static("OpenVelo", id="logo")
                yield Static("Virtual Cycling Terminal", id="subtitle")
                yield Label("")

                # Device status section
                yield Static("DEVICES", classes="section-title")

                with Horizontal(id="device-status"):
                    with Vertical(classes="device-item"):
                        yield StatusIndicator(id="trainer-indicator")
                        yield Label("Trainer", classes="device-label")
                    with Vertical(classes="device-item"):
                        yield StatusIndicator(id="power-indicator")
                        yield Label("Power", classes="device-label")
                    with Vertical(classes="device-item"):
                        yield StatusIndicator(id="hr-indicator")
                        yield Label("Heart Rate", classes="device-label")
                    with Vertical(classes="device-item"):
                        yield StatusIndicator(id="cadence-indicator")
                        yield Label("Cadence", classes="device-label")

                yield Label("")

                # Action buttons
                with Horizontal(id="menu-buttons"):
                    yield Button("Connect Devices", id="btn-connect", variant="primary")
                    yield Button("Start Workout", id="btn-workout", variant="success", disabled=True)

                yield Label("")
                yield Static(
                    "[dim]Keys:[/] [bold]c[/] Connect  [bold]s[/] Settings  [bold]q[/] Quit",
                    id="hint-text",
                )

        yield Footer()

    def on_mount(self) -> None:
        """Check device status on mount."""
        self._refresh_device_status()

    def _refresh_device_status(self) -> None:
        """Update device indicators and button states."""
        from openvelo.devices.registry import DeviceRegistry

        registry = DeviceRegistry()

        self.trainer_connected = registry.has_trainer
        self.power_meter_connected = registry.has_power_meter
        self.hr_connected = registry.has_hr
        self.cadence_connected = registry.has_cadence

        any_connected = any([
            self.trainer_connected,
            self.power_meter_connected,
            self.hr_connected,
            self.cadence_connected,
        ])

        btn_workout = self.query_one("#btn-workout", Button)
        btn_workout.disabled = not any_connected
        btn_connect = self.query_one("#btn-connect", Button)
        btn_connect.label = "Reconnect Devices" if any_connected else "Connect Devices"

    def watch_trainer_connected(self, connected: bool) -> None:
        self.query_one("#trainer-indicator", StatusIndicator).connected = connected

    def watch_power_meter_connected(self, connected: bool) -> None:
        self.query_one("#power-indicator", StatusIndicator).connected = connected

    def watch_hr_connected(self, connected: bool) -> None:
        self.query_one("#hr-indicator", StatusIndicator).connected = connected

    def watch_cadence_connected(self, connected: bool) -> None:
        self.query_one("#cadence-indicator", StatusIndicator).connected = connected

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        if event.button.id == "btn-connect":
            self.app.push_screen("device_setup", self._on_device_setup_done)
        elif event.button.id == "btn-workout":
            self.app.push_screen("workout_select")

    def _on_device_setup_done(self) -> None:
        """Callback after device setup screen closes."""
        self._refresh_device_status()
