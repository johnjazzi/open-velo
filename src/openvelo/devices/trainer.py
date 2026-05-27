"""FTMS smart trainer client — BLE connection, data, and control."""

import asyncio
import logging
import struct
from dataclasses import dataclass, field
from enum import IntEnum

from bleak import BleakClient
from bleak.exc import BleakError

logger = logging.getLogger(__name__)

# FTMS GATT UUIDs
FTMS_SERVICE_UUID = "00001826-0000-1000-8000-00805f9b34fb"
FTMS_FEATURE_UUID = "00002acc-0000-1000-8000-00805f9b34fb"
FTMS_INDOOR_BIKE_DATA_UUID = "00002ad2-0000-1000-8000-00805f9b34fb"
FTMS_STATUS_UUID = "00002ada-0000-1000-8000-00805f9b34fb"
FTMS_CONTROL_POINT_UUID = "00002ad9-0000-1000-8000-00805f9b34fb"
FTMS_SUPPORTED_POWER_UUID = "00002ad8-0000-1000-8000-00805f9b34fb"
FTMS_SUPPORTED_RESISTANCE_UUID = "00002ad6-0000-1000-8000-00805f9b34fb"


class ControlOpCode(IntEnum):
    REQUEST_CONTROL = 0x00
    RESET = 0x01
    SET_TARGET_RESISTANCE = 0x04
    SET_TARGET_POWER = 0x05
    START_RESUME = 0x07
    STOP_PAUSE = 0x08
    SET_INDOOR_BIKE_SIMULATION = 0x11


class TrainerStatus(IntEnum):
    """Fitness Machine Status values."""

    RESET = 0x00
    READY = 0x01
    IN_USE = 0x02
    FINISHED_PAUSED = 0x04


@dataclass
class BikeData:
    """Parsed Indoor Bike Data from FTMS notification."""

    # Flags from the first 2 bytes determine which fields are present
    instantaneous_speed: float = 0.0  # km/h
    average_speed: float = 0.0
    instantaneous_cadence: int = 0  # rpm (0.5 rpm resolution)
    average_cadence: int = 0
    total_distance: int = 0  # meters
    resistance_level: int = 0
    instantaneous_power: int = 0  # watts
    average_power: int = 0
    total_energy: int = 0  # kcal
    heart_rate: int = 0  # bpm (if trainer provides HR)
    elapsed_time: int = 0  # seconds


class TrainerClient:
    """Manages a single FTMS trainer connection."""

    def __init__(self, address: str, name: str = ""):
        self.address = address
        self.name = name
        self._client: BleakClient | None = None
        self._connected = False
        self._control_acquired = False

        # Latest data
        self.data = BikeData()
        self.status = TrainerStatus.RESET

        # Callbacks
        self.on_data: callable | None = None  # called with BikeData
        self.on_disconnect: callable | None = None

        # Supported ranges
        self.min_power: int = 0
        self.max_power: int = 400
        self.min_resistance: int = 0
        self.max_resistance: int = 100

    @property
    def connected(self) -> bool:
        return self._connected

    async def connect(self) -> bool:
        """Connect to the trainer and set up notifications."""
        try:
            self._client = BleakClient(
                self.address,
                disconnected_callback=self._on_disconnected,
            )
            await self._client.connect()
            self._connected = True
            logger.info(f"Connected to trainer: {self.name} ({self.address})")

            # Discover services
            await self._read_supported_ranges()

            # Subscribe to Indoor Bike Data
            await self._client.start_notify(
                FTMS_INDOOR_BIKE_DATA_UUID, self._on_bike_data
            )

            # Subscribe to Fitness Machine Status
            try:
                await self._client.start_notify(
                    FTMS_STATUS_UUID, self._on_status
                )
            except BleakError:
                logger.warning("Trainer does not support status notifications")

            # Request control
            await self._request_control()

            return True
        except BleakError as e:
            logger.error(f"Failed to connect trainer: {e}")
            self._connected = False
            return False

    async def disconnect(self) -> None:
        """Disconnect from the trainer."""
        if self._client and self._connected:
            try:
                await self._client.disconnect()
            except Exception:
                pass
        self._connected = False
        self._control_acquired = False

    async def set_target_power(self, watts: int) -> None:
        """Set ERG mode target power (watts)."""
        if not self._control_acquired:
            logger.warning("Cannot set target power — control not acquired")
            return
        watts = max(self.min_power, min(watts, self.max_power))
        payload = struct.pack("<Bh", ControlOpCode.SET_TARGET_POWER, watts)
        await self._write_control(payload)
        logger.debug(f"Set target power: {watts}W")

    async def set_target_resistance(self, level: int) -> None:
        """Set target resistance level (0–100 typically)."""
        if not self._control_acquired:
            logger.warning("Cannot set resistance — control not acquired")
            return
        level = max(self.min_resistance, min(level, self.max_resistance))
        payload = struct.pack(
            "<BB",
            ControlOpCode.SET_TARGET_RESISTANCE,
            level,
        )
        await self._write_control(payload)

    async def set_simulation_mode(self, grade: float, wind_speed: float = 0.0) -> None:
        """Set simulation mode with grade (%) and wind speed (m/s)."""
        if not self._control_acquired:
            logger.warning("Cannot set simulation — control not acquired")
            return
        # Grade in 0.01% resolution, wind speed in 0.001 m/s resolution
        grade_int = int(grade * 100)
        wind_int = int(wind_speed * 1000)
        payload = struct.pack(
            "<Bhhb",
            ControlOpCode.SET_INDOOR_BIKE_SIMULATION,
            wind_int,
            grade_int,
            0x00,  # rolling resistance coefficient (0.004 * 10000)
        )
        await self._write_control(payload)

    async def start(self) -> None:
        """Start/resume the trainer."""
        payload = struct.pack("<BB", ControlOpCode.START_RESUME, 0x00)
        await self._write_control(payload)

    async def stop(self) -> None:
        """Stop/pause the trainer."""
        payload = struct.pack("<BB", ControlOpCode.STOP_PAUSE, 0x00)
        await self._write_control(payload)

    # --- private ---

    async def _request_control(self) -> None:
        """Request control of the fitness machine."""
        payload = struct.pack("<B", ControlOpCode.REQUEST_CONTROL)
        try:
            await self._write_control(payload)
            self._control_acquired = True
            logger.info("Trainer control acquired")
        except BleakError as e:
            logger.error(f"Failed to acquire trainer control: {e}")

    async def _write_control(self, payload: bytes) -> None:
        """Write to the Fitness Machine Control Point."""
        if self._client and self._connected:
            await self._client.write_gatt_char(
                FTMS_CONTROL_POINT_UUID, payload, response=True
            )

    async def _read_supported_ranges(self) -> None:
        """Read supported power and resistance ranges."""
        try:
            data = await self._client.read_gatt_char(FTMS_SUPPORTED_POWER_UUID)
            if data and len(data) >= 4:
                self.min_power, self.max_power = struct.unpack("<hh", data[:4])
                logger.info(f"Trainer power range: {self.min_power}–{self.max_power}W")
        except BleakError:
            logger.debug("Trainer does not expose power range characteristic")

        try:
            data = await self._client.read_gatt_char(FTMS_SUPPORTED_RESISTANCE_UUID)
            if data and len(data) >= 4:
                self.min_resistance, self.max_resistance = struct.unpack("<hh", data[:4])
                logger.info(
                    f"Trainer resistance range: {self.min_resistance}–{self.max_resistance}"
                )
        except BleakError:
            logger.debug("Trainer does not expose resistance range characteristic")

    def _on_bike_data(self, _sender: int, data: bytearray) -> None:
        """Parse Indoor Bike Data notification."""
        self.data = _parse_bike_data(bytes(data))
        if self.on_data:
            self.on_data(self.data)

    def _on_status(self, _sender: int, data: bytearray) -> None:
        """Parse Fitness Machine Status notification."""
        if len(data) >= 1:
            try:
                self.status = TrainerStatus(data[0])
            except ValueError:
                logger.debug(f"Unknown trainer status: {data[0]:#x}")

    def _on_disconnected(self, client: BleakClient) -> None:
        """Handle unexpected disconnect."""
        self._connected = False
        self._control_acquired = False
        logger.warning(f"Trainer disconnected: {self.name}")
        if self.on_disconnect:
            self.on_disconnect()


def _parse_bike_data(data: bytes) -> BikeData:
    """Parse Indoor Bike Data per FTMS spec.

    Flags field determines which values are present.
    Bit 0: More Data (if set, another packet follows in this notification)
    Bit 1: Average Speed present
    Bit 2: Instantaneous Cadence present
    Bit 3: Average Cadence present
    Bit 4: Total Distance present
    Bit 5: Resistance Level present
    Bit 6: Instantaneous Power present
    Bit 7: Average Power present
    Bit 8: Expended Energy present (total + per hour + instant)
    Bit 9: Heart Rate present
    Bit 10: Metabolic Equivalent present
    Bit 11: Elapsed Time present
    Bit 12: Remaining Time present
    Bit 13: Movement Direction present
    """
    result = BikeData()
    offset = 0

    flags = struct.unpack_from("<H", data, offset)[0]
    offset += 2

    # Instantaneous Speed (always present, uint16, 0.01 km/h)
    if offset + 2 <= len(data):
        result.instantaneous_speed = struct.unpack_from("<H", data, offset)[0] / 100.0
        offset += 2

    # Average Speed (bit 1)
    if flags & (1 << 1) and offset + 2 <= len(data):
        result.average_speed = struct.unpack_from("<H", data, offset)[0] / 100.0
        offset += 2

    # Instantaneous Cadence (bit 2, uint16, 0.5 rpm)
    if flags & (1 << 2) and offset + 2 <= len(data):
        raw = struct.unpack_from("<H", data, offset)[0]
        result.instantaneous_cadence = int(raw * 0.5)
        offset += 2

    # Average Cadence (bit 3)
    if flags & (1 << 3) and offset + 2 <= len(data):
        raw = struct.unpack_from("<H", data, offset)[0]
        result.average_cadence = int(raw * 0.5)
        offset += 2

    # Total Distance (bit 4, uint24, meters)
    if flags & (1 << 4) and offset + 3 <= len(data):
        result.total_distance = (
            data[offset] | (data[offset + 1] << 8) | (data[offset + 2] << 16)
        )
        offset += 3

    # Resistance Level (bit 5, sint16)
    if flags & (1 << 5) and offset + 2 <= len(data):
        result.resistance_level = struct.unpack_from("<h", data, offset)[0]
        offset += 2

    # Instantaneous Power (bit 6, sint16, watts)
    if flags & (1 << 6) and offset + 2 <= len(data):
        result.instantaneous_power = struct.unpack_from("<h", data, offset)[0]
        offset += 2

    # Average Power (bit 7, sint16)
    if flags & (1 << 7) and offset + 2 <= len(data):
        result.average_power = struct.unpack_from("<h", data, offset)[0]
        offset += 2

    # Expended Energy (bit 8, three uint16 fields)
    if flags & (1 << 8) and offset + 6 <= len(data):
        total, per_hour, instant = struct.unpack_from("<HHH", data, offset)
        result.total_energy = total
        offset += 6

    # Heart Rate (bit 9, uint8)
    if flags & (1 << 9) and offset + 1 <= len(data):
        result.heart_rate = data[offset]
        offset += 1

    # Elapsed Time (bit 11, uint16, seconds)
    if flags & (1 << 11) and offset + 2 <= len(data):
        result.elapsed_time = struct.unpack_from("<H", data, offset)[0]
        offset += 2

    return result
