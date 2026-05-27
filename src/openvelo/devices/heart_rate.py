"""Heart Rate Service client."""

import logging
import struct
from dataclasses import dataclass

from bleak import BleakClient
from bleak.exc import BleakError

logger = logging.getLogger(__name__)

HRS_SERVICE_UUID = "0000180d-0000-1000-8000-00805f9b34fb"
HRS_MEASUREMENT_UUID = "00002a37-0000-1000-8000-00805f9b34fb"
HRS_BODY_SENSOR_LOCATION_UUID = "00002a38-0000-1000-8000-00805f9b34fb"


@dataclass
class HRData:
    """Parsed Heart Rate Measurement."""

    heart_rate: int = 0  # bpm
    rr_intervals: list[float] = None  # RR intervals in seconds (optional)

    def __post_init__(self):
        if self.rr_intervals is None:
            self.rr_intervals = []


class HeartRateClient:
    """Manages a Heart Rate Service (HRS) connection."""

    def __init__(self, address: str, name: str = ""):
        self.address = address
        self.name = name
        self._client: BleakClient | None = None
        self._connected = False

        self.data = HRData()
        self.on_data: callable | None = None
        self.on_disconnect: callable | None = None

    @property
    def connected(self) -> bool:
        return self._connected

    async def connect(self) -> bool:
        """Connect and subscribe to HR measurements."""
        try:
            self._client = BleakClient(
                self.address,
                disconnected_callback=self._on_disconnected,
            )
            await self._client.connect()
            self._connected = True
            logger.info(f"Connected to HR monitor: {self.name}")

            await self._client.start_notify(
                HRS_MEASUREMENT_UUID, self._on_measurement
            )
            return True
        except BleakError as e:
            logger.error(f"Failed to connect HR monitor: {e}")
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
        parsed = _parse_hr(bytes(data))
        self.data = parsed
        if self.on_data:
            self.on_data(parsed)

    def _on_disconnected(self, client: BleakClient) -> None:
        self._connected = False
        logger.warning(f"HR monitor disconnected: {self.name}")
        if self.on_disconnect:
            self.on_disconnect()


def _parse_hr(data: bytes) -> HRData:
    """Parse Heart Rate Measurement characteristic."""
    result = HRData()
    offset = 0

    flags = data[offset]
    offset += 1

    # HR value format: uint8 if bit 0 is 0, uint16 if bit 0 is 1
    hr_16bit = flags & 0x01
    if hr_16bit and offset + 2 <= len(data):
        result.heart_rate = struct.unpack_from("<H", data, offset)[0]
        offset += 2
    elif offset + 1 <= len(data):
        result.heart_rate = data[offset]
        offset += 1

    # RR intervals (bit 4)
    if flags & 0x10:
        rr = []
        while offset + 2 <= len(data):
            raw = struct.unpack_from("<H", data, offset)[0]
            rr.append(raw / 1024.0)  # Convert to seconds
            offset += 2
        result.rr_intervals = rr

    return result
