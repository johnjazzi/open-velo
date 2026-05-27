"""Cycling Power Service client — reads power data from power meters."""

import logging
import struct
from dataclasses import dataclass

from bleak import BleakClient
from bleak.exc import BleakError

logger = logging.getLogger(__name__)

CPS_SERVICE_UUID = "00001818-0000-1000-8000-00805f9b34fb"
CPS_MEASUREMENT_UUID = "00002a63-0000-1000-8000-00805f9b34fb"
CPS_FEATURE_UUID = "00002a65-0000-1000-8000-00805f9b34fb"
CPS_SENSOR_LOCATION_UUID = "00002a5d-0000-1000-8000-00805f9b34fb"


@dataclass
class PowerData:
    """Parsed Cycling Power Measurement."""

    instantaneous_power: int = 0  # watts
    accumulated_torque: int = 0  # newton-meter-seconds
    pedal_power_balance: int | None = None  # 0–100 (left %), None if not present
    accumulated_energy: int = 0  # kilojoules (optional)


class PowerMeterClient:
    """Manages a Cycling Power Service (CPS) connection."""

    def __init__(self, address: str, name: str = ""):
        self.address = address
        self.name = name
        self._client: BleakClient | None = None
        self._connected = False

        self.data = PowerData()
        self.on_data: callable | None = None
        self.on_disconnect: callable | None = None

    @property
    def connected(self) -> bool:
        return self._connected

    async def connect(self) -> bool:
        """Connect and subscribe to power measurements."""
        try:
            self._client = BleakClient(
                self.address,
                disconnected_callback=self._on_disconnected,
            )
            await self._client.connect()
            self._connected = True
            logger.info(f"Connected to power meter: {self.name}")

            await self._client.start_notify(
                CPS_MEASUREMENT_UUID, self._on_measurement
            )
            return True
        except BleakError as e:
            logger.error(f"Failed to connect power meter: {e}")
            self._connected = False
            return False

    async def disconnect(self) -> None:
        """Disconnect."""
        if self._client and self._connected:
            try:
                await self._client.disconnect()
            except Exception:
                pass
        self._connected = False

    def _on_measurement(self, _sender: int, data: bytearray) -> None:
        """Parse Cycling Power Measurement."""
        parsed = _parse_power(bytes(data))
        self.data = parsed
        if self.on_data:
            self.on_data(parsed)

    def _on_disconnected(self, client: BleakClient) -> None:
        self._connected = False
        logger.warning(f"Power meter disconnected: {self.name}")
        if self.on_disconnect:
            self.on_disconnect()


def _parse_power(data: bytes) -> PowerData:
    """Parse Cycling Power Measurement characteristic."""
    result = PowerData()
    offset = 0

    flags = struct.unpack_from("<H", data, offset)[0]
    offset += 2

    # Instantaneous Power (sint16, watts)
    if offset + 2 <= len(data):
        result.instantaneous_power = struct.unpack_from("<h", data, offset)[0]
        offset += 2

    # Pedal Power Balance (bit 0 of flags)
    if flags & 0x01 and offset + 1 <= len(data):
        result.pedal_power_balance = data[offset]
        offset += 1

    # Accumulated Torque (bit 2, uint16)
    if flags & 0x04 and offset + 2 <= len(data):
        result.accumulated_torque = struct.unpack_from("<H", data, offset)[0]
        offset += 2

    # Accumulated Energy (bit 3, uint16, kilojoules)
    if flags & 0x08 and offset + 2 <= len(data):
        result.accumulated_energy = struct.unpack_from("<H", data, offset)[0]
        offset += 2

    return result
