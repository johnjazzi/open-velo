"""FTMS control loop — coordinates workout engine and trainer commands."""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from openvelo.devices.registry import DeviceRegistry
from openvelo.devices.trainer import TrainerClient
from openvelo.engine.physics import RiderParams, speed_from_power
from openvelo.engine.workout import WorkoutEngine, WorkoutState

logger = logging.getLogger(__name__)


class RideMode(str, Enum):
    FREE_RIDE = "free_ride"
    ERG = "erg"
    SIMULATION = "simulation"


@dataclass
class RideSample:
    """A single second of ride data for recording."""

    timestamp: float = 0.0
    elapsed_sec: int = 0
    power: int = 0
    heart_rate: int = 0
    cadence: int = 0
    speed_kmh: float = 0.0
    grade_pct: float = 0.0
    target_power: int = 0


class FTMSController:
    """Coordinates workout engine with trainer BLE commands.

    Ticks once per second:
    1. Advances workout state
    2. Sends FTMS commands based on mode
    3. Reads latest sensor data
    4. Records ride sample
    """

    def __init__(self, ftp: int = 200):
        self.engine = WorkoutEngine(ftp=ftp)
        self.rider = RiderParams(ftp=ftp)
        self.mode: RideMode = RideMode.FREE_RIDE
        self._running = False
        self._tick_task: asyncio.Task | None = None

        # Current values (updated each tick from device data)
        self.current_power: int = 0
        self.current_hr: int = 0
        self.current_cadence: int = 0
        self.current_speed_kmh: float = 0.0
        self.current_grade_pct: float = 0.0

        # GPX route (for simulation mode)
        self.gpx_grades: list[float] = []  # grade % per meter
        self.gpx_distance_m: float = 0.0  # total distance traveled
        self.gpx_position: int = 0  # index into gpx_grades

        # Ride recording
        self.samples: list[RideSample] = field(default_factory=list)
        self.ride_start_time: float = 0.0

        # Callbacks
        self.on_tick: callable | None = None  # called each second with RideSample

    @property
    def trainer(self) -> Optional[TrainerClient]:
        registry = DeviceRegistry()
        return registry.trainer

    @property
    def running(self) -> bool:
        return self._running

    # --- lifecycle ---

    async def start_ride(self, mode: RideMode = RideMode.FREE_RIDE) -> None:
        """Start the ride loop."""
        self.mode = mode
        self._running = True
        self.ride_start_time = time.time()
        self.samples = []
        self.gpx_distance_m = 0.0
        self.gpx_position = 0

        # Start the trainer if connected
        trainer = self.trainer
        if trainer and trainer.connected:
            await trainer.start()

        # Start workout engine
        self.engine.start()

        # Begin tick loop
        self._tick_task = asyncio.create_task(self._tick_loop())

    async def stop_ride(self) -> None:
        """Stop the ride loop."""
        self._running = False
        if self._tick_task:
            self._tick_task.cancel()
            try:
                await self._tick_task
            except asyncio.CancelledError:
                pass

        # Stop trainer
        trainer = self.trainer
        if trainer and trainer.connected:
            await trainer.stop()

        self.engine.pause()

    async def pause_ride(self) -> None:
        """Pause the ride (pause trainer + engine)."""
        self._running = False
        if self._tick_task:
            self._tick_task.cancel()

        trainer = self.trainer
        if trainer and trainer.connected:
            await trainer.stop()

        self.engine.pause()

    async def resume_ride(self) -> None:
        """Resume a paused ride."""
        self._running = True

        trainer = self.trainer
        if trainer and trainer.connected:
            await trainer.start()

        self.engine.start()
        self._tick_task = asyncio.create_task(self._tick_loop())

    # --- GPX ---

    def load_gpx_grades(self, grades: list[float]) -> None:
        """Load grade percentages from a GPX route.

        grades[i] = grade % at meter i along the route.
        """
        self.gpx_grades = grades
        self.gpx_position = 0
        self.gpx_distance_m = 0.0

    # --- tick loop ---

    async def _tick_loop(self) -> None:
        """Main control loop — ticks once per second."""
        while self._running:
            tick_start = time.time()

            try:
                await self._tick()
            except Exception as e:
                logger.error(f"Tick error: {e}")

            # Maintain ~1 second interval
            elapsed = time.time() - tick_start
            sleep_time = max(0, 1.0 - elapsed)
            await asyncio.sleep(sleep_time)

    async def _tick(self) -> None:
        """Single tick: read data, advance engine, send commands, record."""
        trainer = self.trainer

        # 1. Read latest sensor data
        if trainer and trainer.connected:
            data = trainer.data
            self.current_power = data.instantaneous_power
            self.current_cadence = data.instantaneous_cadence
            self.current_hr = data.heart_rate
        else:
            # Use other sensors if no trainer
            registry = DeviceRegistry()
            if registry.power_meter:
                self.current_power = registry.power_meter.data.instantaneous_power
            if registry.hr:
                self.current_hr = registry.hr.data.heart_rate
            if registry.cadence:
                self.current_cadence = registry.cadence.data.instant_cadence

        # 2. Advance workout engine
        self.engine.tick()

        # 3. Send FTMS commands based on mode
        if trainer and trainer.connected:
            await self._send_control()

        # 4. Calculate virtual speed
        self._update_speed()

        # 5. Record sample
        sample = RideSample(
            timestamp=time.time(),
            elapsed_sec=self.engine.elapsed_total_sec,
            power=self.current_power,
            heart_rate=self.current_hr,
            cadence=self.current_cadence,
            speed_kmh=self.current_speed_kmh,
            grade_pct=self.current_grade_pct,
            target_power=self.engine.target_power,
        )
        self.samples.append(sample)

        # Fire callback
        if self.on_tick:
            self.on_tick(sample)

    async def _send_control(self) -> None:
        """Send appropriate FTMS command based on ride mode."""
        trainer = self.trainer
        if not trainer or not trainer.connected:
            return

        if self.mode == RideMode.ERG:
            target = self.engine.target_power
            if target > 0:
                await trainer.set_target_power(target)

        elif self.mode == RideMode.SIMULATION:
            # Update grade from GPX data
            if self.gpx_grades and self.gpx_position < len(self.gpx_grades):
                self.current_grade_pct = self.gpx_grades[self.gpx_position]
                # Advance position by speed in meters per tick
                speed_ms = self.current_speed_kmh / 3.6
                self.gpx_distance_m += speed_ms
                self.gpx_position = int(self.gpx_distance_m)
            await trainer.set_simulation_mode(self.current_grade_pct)

        elif self.mode == RideMode.FREE_RIDE:
            # Free ride — no commands, just display. Trainer in basic
            # resistance mode (user shifts virtually or adjusts manually).
            pass

    def _update_speed(self) -> None:
        """Calculate virtual speed from current power and grade."""
        power = self.current_power
        grade = self.current_grade_pct

        if self.mode == RideMode.SIMULATION:
            # Virtual speed from physics
            speed_ms = speed_from_power(power, grade, self.rider)
            self.current_speed_kmh = speed_ms * 3.6
        else:
            # Free ride / ERG: get speed from trainer data (if available)
            trainer = self.trainer
            if trainer and trainer.connected:
                self.current_speed_kmh = trainer.data.instantaneous_speed
            else:
                # Estimate from power
                speed_ms = speed_from_power(power, 0.0, self.rider)
                self.current_speed_kmh = speed_ms * 3.6
