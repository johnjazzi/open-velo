"""BLE device scanner — discovers cycling devices via bleak."""

import asyncio
import logging
from dataclasses import dataclass, field

from bleak import BleakScanner

logger = logging.getLogger(__name__)

# GATT service UUIDs for cycling devices
FTMS_SERVICE_UUID = "00001826-0000-1000-8000-00805f9b34fb"
CYCLING_POWER_SERVICE_UUID = "00001818-0000-1000-8000-00805f9b34fb"
HEART_RATE_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
CSC_SERVICE_UUID = "00001816-0000-1000-8000-00805f9b34fb"

SERVICE_UUIDS = [
    FTMS_SERVICE_UUID,
    CYCLING_POWER_SERVICE_UUID,
    HEART_RATE_SERVICE_UUID,
    CSC_SERVICE_UUID,
]

SERVICE_NAMES: dict[str, str] = {
    FTMS_SERVICE_UUID: "trainer",
    CYCLING_POWER_SERVICE_UUID: "power_meter",
    HEART_RATE_SERVICE_UUID: "hr",
    CSC_SERVICE_UUID: "cadence",
}


@dataclass
class DiscoveredDevice:
    """A BLE device found during scanning."""

    name: str
    address: str
    device_type: str  # "trainer", "power_meter", "hr", "cadence"
    rssi: int = 0

    @property
    def type_label(self) -> str:
        labels = {
            "trainer": "Smart Trainer",
            "power_meter": "Power Meter",
            "hr": "Heart Rate",
            "cadence": "Cadence",
        }
        return labels.get(self.device_type, self.device_type)


async def scan_devices(timeout: float = 5.0) -> list[DiscoveredDevice]:
    """Scan for BLE cycling devices.

    Returns list of DiscoveredDevice sorted by signal strength (RSSI).
    Filters to only devices advertising cycling-related services.
    """
    found: dict[str, DiscoveredDevice] = {}

    def _callback(device, advertisement_data):
        # Check if device advertises any cycling service
        uuids = set(advertisement_data.service_uuids or [])
        for svc_uuid, dev_type in SERVICE_NAMES.items():
            if svc_uuid in uuids:
                name = device.name or device.address
                # Keep strongest RSSI for each unique device
                rssi = advertisement_data.rssi or 0
                key = f"{device.address}:{dev_type}"
                if key not in found or rssi > found[key].rssi:
                    found[key] = DiscoveredDevice(
                        name=name,
                        address=device.address,
                        device_type=dev_type,
                        rssi=rssi,
                    )
                break

    scanner = BleakScanner(detection_callback=_callback, service_uuids=SERVICE_UUIDS)

    try:
        await scanner.start()
        await asyncio.sleep(timeout)
        await scanner.stop()
    except Exception as e:
        logger.error(f"BLE scan failed: {e}")
        # Return empty list on scan failure (no BT adapter, etc.)
        return []

    # Sort by signal strength (strongest first)
    devices = sorted(found.values(), key=lambda d: d.rssi, reverse=True)
    logger.info(f"Scan found {len(devices)} cycling devices")
    return devices
