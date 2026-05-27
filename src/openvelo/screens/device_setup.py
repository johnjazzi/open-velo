"""Device setup screen — BLE scanning, device list, connect/disconnect."""

import asyncio
import logging

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.reactive import reactive
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label, Static

from openvelo.devices.registry import DeviceRegistry
from openvelo.devices.scanner import DiscoveredDevice, scan_devices

logger = logging.getLogger(__name__)


class DeviceSetupScreen(Screen):
    """Scan for and connect to Bluetooth cycling devices."""

    BINDINGS = [
        ("escape", "pop_screen", "Back"),
        ("r", "scan", "Scan"),
    ]

    scanning: reactive[bool] = reactive(False)
    devices: reactive[list[DiscoveredDevice]] = reactive(list, recompose=True)
    connected: reactive[list[str]] = reactive(list)  # list of addresses

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)

        with Vertical(id="device-container"):
            # Scan section
            with Horizontal(id="scan-header"):
                yield Static("BLUETOOTH DEVICES", classes="section-title")
                yield Button("Scan", id="btn-scan", variant="primary")

            # Status message
            yield Static(
                "Press Scan to search for devices. "
                "Make sure your trainer and sensors are awake.",
                id="scan-status",
            )

            # Connected devices
            yield Static("Connected", classes="section-title")
            yield Vertical(id="connected-list")

            # Discovered devices
            yield Static("Discovered", classes="section-title")
            yield VerticalScroll(id="device-list")

        yield Footer()

    def on_mount(self) -> None:
        """Refresh connected device list on mount."""
        self._refresh_connected()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        btn_id = event.button.id

        if btn_id == "btn-scan":
            self.run_worker(self._do_scan(), exclusive=True)

        elif btn_id and btn_id.startswith("connect-"):
            addr = btn_id.replace("connect-", "")
            self.run_worker(self._do_connect(addr))

        elif btn_id and btn_id.startswith("disconnect-"):
            addr = btn_id.replace("disconnect-", "")
            self.run_worker(self._do_disconnect(addr))

    def action_scan(self) -> None:
        """Keybinding: start scan."""
        self.run_worker(self._do_scan(), exclusive=True)

    async def _do_scan(self) -> None:
        """Run BLE scan and update device list."""
        self.scanning = True
        self.query_one("#btn-scan", Button).disabled = True
        self.query_one("#scan-status", Static).update("Scanning...")

        try:
            found = await scan_devices(timeout=5.0)
            self.devices = found
            count = len(found)
            self.query_one("#scan-status", Static).update(
                f"Found {count} device{'s' if count != 1 else ''}"
            )
        except Exception as e:
            logger.error(f"Scan error: {e}")
            self.query_one("#scan-status", Static).update(f"Scan failed: {e}")
        finally:
            self.scanning = False
            self.query_one("#btn-scan", Button).disabled = False

    async def _do_connect(self, address: str) -> None:
        """Connect to a discovered device."""
        registry = DeviceRegistry()

        # Find device info
        device = None
        for d in self.devices:
            if d.address == address:
                device = d
                break

        if not device:
            return

        self.query_one("#scan-status", Static).update(
            f"Connecting to {device.name}..."
        )

        ok = False
        if device.device_type == "trainer":
            ok = await registry.connect_trainer(address, device.name)
        elif device.device_type == "power_meter":
            ok = await registry.connect_power_meter(address, device.name)
        elif device.device_type == "hr":
            ok = await registry.connect_hr(address, device.name)
        elif device.device_type == "cadence":
            ok = await registry.connect_cadence(address, device.name)

        if ok:
            self.query_one("#scan-status", Static).update(
                f"Connected: {device.name}"
            )
        else:
            self.query_one("#scan-status", Static).update(
                f"Connection failed: {device.name}"
            )

        self._refresh_connected()
        self._refresh_device_list()

    async def _do_disconnect(self, address: str) -> None:
        """Disconnect a specific device."""
        registry = DeviceRegistry()
        # Disconnect matching client
        if registry.trainer and registry.trainer.address == address:
            await registry.trainer.disconnect()
            registry._trainer = None
        elif registry.power_meter and registry.power_meter.address == address:
            await registry.power_meter.disconnect()
            registry._power_meter = None
        elif registry.hr and registry.hr.address == address:
            await registry.hr.disconnect()
            registry._hr = None
        elif registry.cadence and registry.cadence.address == address:
            await registry.cadence.disconnect()
            registry._cadence = None

        registry.remove_paired(address)
        self._refresh_connected()
        self._refresh_device_list()

    def _refresh_connected(self) -> None:
        """Update the connected devices list."""
        registry = DeviceRegistry()

        connected_widget = self.query_one("#connected-list", Vertical)
        connected_widget.remove_children()

        if not registry.any_connected:
            connected_widget.mount(Label("No devices connected", classes="dim-text"))
            return

        for label, addr in self._get_connected_info():
            connected_widget.mount(
                Horizontal(
                    Label(f"● {label}", classes="connected-device"),
                    Button("Disconnect", id=f"disconnect-{addr}", variant="error"),
                    classes="device-row",
                )
            )

    def _refresh_device_list(self) -> None:
        """Rebuild the discovered device list, skipping connected ones."""
        registry = DeviceRegistry()
        connected_addrs = {addr for _, addr in self._get_connected_info()}

        device_list = self.query_one("#device-list", VerticalScroll)
        device_list.remove_children()

        for device in self.devices:
            if device.address in connected_addrs:
                continue
            device_list.mount(
                Horizontal(
                    Label(f"{device.type_label}: {device.name} ({device.rssi} dBm)"),
                    Button("Connect", id=f"connect-{device.address}", variant="success"),
                    classes="device-row",
                )
            )

    def _get_connected_info(self) -> list[tuple[str, str]]:
        """Return list of (label, address) for connected devices."""
        registry = DeviceRegistry()
        info = []
        if registry.trainer:
            info.append((f"Trainer: {registry.trainer.name}", registry.trainer.address))
        if registry.power_meter:
            info.append((f"Power: {registry.power_meter.name}", registry.power_meter.address))
        if registry.hr:
            info.append((f"HR: {registry.hr.name}", registry.hr.address))
        if registry.cadence:
            info.append((f"Cadence: {registry.cadence.name}", registry.cadence.address))
        return info

    def watch_devices(self, devices: list[DiscoveredDevice]) -> None:
        """When devices list changes, refresh the display."""
        self._refresh_device_list()
