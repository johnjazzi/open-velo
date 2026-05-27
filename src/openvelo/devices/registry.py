"""Device registry — singleton tracking connected BLE device clients."""

import logging
from dataclasses import dataclass, field
from typing import Optional

from openvelo.devices.cadence import CadenceClient
from openvelo.devices.heart_rate import HeartRateClient
from openvelo.devices.power_meter import PowerMeterClient
from openvelo.devices.trainer import TrainerClient

logger = logging.getLogger(__name__)


@dataclass
class DeviceInfo:
    """Stored info about a paired device."""

    name: str
    address: str
    device_type: str  # "trainer", "power_meter", "hr", "cadence"


class DeviceRegistry:
    """Singleton tracking connected devices and their data.

    Access from anywhere via `DeviceRegistry()` — always returns the
    same instance.
    """

    _instance: "DeviceRegistry | None" = None

    def __new__(cls) -> "DeviceRegistry":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._trainer: TrainerClient | None = None
            cls._instance._power_meter: PowerMeterClient | None = None
            cls._instance._hr: HeartRateClient | None = None
            cls._instance._cadence: CadenceClient | None = None
            cls._instance._devices: list[DeviceInfo] = []
        return cls._instance

    # --- connection checks ---

    @property
    def has_trainer(self) -> bool:
        return self._trainer is not None and self._trainer.connected

    @property
    def has_power_meter(self) -> bool:
        return self._power_meter is not None and self._power_meter.connected

    @property
    def has_hr(self) -> bool:
        return self._hr is not None and self._hr.connected

    @property
    def has_cadence(self) -> bool:
        return self._cadence is not None and self._cadence.connected

    @property
    def any_connected(self) -> bool:
        return self.has_trainer or self.has_power_meter or self.has_hr or self.has_cadence

    # --- device clients ---

    @property
    def trainer(self) -> TrainerClient | None:
        return self._trainer

    @property
    def power_meter(self) -> PowerMeterClient | None:
        return self._power_meter

    @property
    def hr(self) -> HeartRateClient | None:
        return self._hr

    @property
    def cadence(self) -> CadenceClient | None:
        return self._cadence

    # --- paired devices (persisted to config) ---

    @property
    def paired_devices(self) -> list[DeviceInfo]:
        return self._devices

    def add_paired(self, device: DeviceInfo) -> None:
        """Record a paired device for future auto-connect."""
        # Avoid duplicates
        existing = [d for d in self._devices if d.address == device.address and d.device_type == device.device_type]
        if not existing:
            self._devices.append(device)

    def remove_paired(self, address: str) -> None:
        """Remove all paired devices with this address."""
        self._devices = [d for d in self._devices if d.address != address]

    def clear_paired(self) -> None:
        self._devices.clear()

    # --- connect / disconnect ---

    async def connect_trainer(self, address: str, name: str = "") -> bool:
        """Connect to a trainer and register it."""
        client = TrainerClient(address, name)
        ok = await client.connect()
        if ok:
            self._trainer = client
            self.add_paired(DeviceInfo(name=name, address=address, device_type="trainer"))
        return ok

    async def connect_power_meter(self, address: str, name: str = "") -> bool:
        """Connect to a power meter and register it."""
        client = PowerMeterClient(address, name)
        ok = await client.connect()
        if ok:
            self._power_meter = client
            self.add_paired(DeviceInfo(name=name, address=address, device_type="power_meter"))
        return ok

    async def connect_hr(self, address: str, name: str = "") -> bool:
        """Connect to a heart rate monitor and register it."""
        client = HeartRateClient(address, name)
        ok = await client.connect()
        if ok:
            self._hr = client
            self.add_paired(DeviceInfo(name=name, address=address, device_type="hr"))
        return ok

    async def connect_cadence(self, address: str, name: str = "") -> bool:
        """Connect to a cadence sensor and register it."""
        client = CadenceClient(address, name)
        ok = await client.connect()
        if ok:
            self._cadence = client
            self.add_paired(DeviceInfo(name=name, address=address, device_type="cadence"))
        return ok

    async def disconnect_all(self) -> None:
        """Disconnect all devices."""
        for client in [self._trainer, self._power_meter, self._hr, self._cadence]:
            if client:
                try:
                    await client.disconnect()
                except Exception:
                    pass
        self._trainer = None
        self._power_meter = None
        self._hr = None
        self._cadence = None
