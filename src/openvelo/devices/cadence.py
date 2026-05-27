"""Cycling Speed and Cadence Service client — cadence-only (no speed)."""

import logging
import struct
from dataclasses import dataclass

from bleak import BleakClient
from bleak.exc import BleakError

logger = logging.getLogger(__name__)

CSC_SERVICE_UUID = "00001816-0000-1000-8000-00805f9b34fb"
CSC_MEASUREMENT_UUID = "00002a5b-0000-1000-8000-00805f9b34fb"
CSC_FEATURE_UUID = "00002a5c-0000-1000-8000-00805f9b34fb"


@dataclass
class CadenceData:
    """Parsed CSC Measurement — cadence only."""

    cumulative_crank_revolutions: int = 0
    last_crank_event_time: int = 0  # 1/1024 second units
    instant_cadence: int = 0  # calculated rpm


class CadenceClient:
    """Manages a CSC connection — cadence sensor only."""

    def __init__(self, address: str, name: str = ""):
        self.address = address
        self.name = name
        self._client: BleakClient | None = None
        self._connected = False
        self._prev_revolutions = 0
        self._prev_time = 0

        self.data = CadenceData()
        self.on_data: callable | None = None
        self.on_disconnect: callable | None = None

    @property
    def connected(self) -> bool:
        return self._connected

    async def connect(self) -> bool:
        """Connect and subscribe to CSC measurements."""
        try:
            self._client = BleakClient(
                self.address,
                disconnected_callback=self._on_disconnected,
            )
            await self._client.connect()
            self._connected = True
            logger.info(f"Connected to cadence sensor: {self.name}")

            await self._client.start_notify(
                CSC_MEASUREMENT_UUID, self._on_measurement
            )
            return True
        except BleakError as e:
            logger.error(f"Failed to connect cadence sensor: {e}")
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
        parsed = _parse_csc(bytes(data))
        # Calculate instant cadence from delta
        if (
            self._prev_time > 0
            and parsed.last_crank_event_time != self._prev_time
        ):
            delta_revs = parsed.cumulative_crank_revolutions - self._prev_revolutions
            delta_time = (parsed.last_crank_event_time - self._prev_time) / 1024.0
            if delta_time > 0:
                parsed.instant_cadence = int((delta_revs / delta_time) * 60)

        self._prev_revolutions = parsed.cumulative_crank_revolutions
        self._prev_time = parsed.last_crank_event_time

        self.data = parsed
        if self.on_data:
            self.on_data(parsed)

    def _on_disconnected(self, client: BleakClient) -> None:
        self._connected = False
        logger.warning(f"Cadence sensor disconnected: {self.name}")
        if self.on_disconnect:
            self.on_disconnect()


def _parse_csc(data: bytes) -> CadenceData:
    """Parse CSC Measurement characteristic — extract crank data (cadence)."""
    result = CadenceData()
    offset = 0

    flags = data[offset]
    offset += 1

    # Wheel revolution data (bit 0) — skip if present
    if flags & 0x01:
        if offset + 6 <= len(data):
            offset += 6  # uint32 revolutions + uint16 event time

    # Crank revolution data (bit 1)
    if flags & 0x02 and offset + 4 <= len(data):
        result.cumulative_crank_revolutions = struct.unpack_from("<H", data, offset)[0]
        offset += 2
        result.last_crank_event_time = struct.unpack_from("<H", data, offset)[0]
        offset += 2

    return result
