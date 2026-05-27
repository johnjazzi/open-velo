"""Ride history — save and query rides."""

import logging
import math
from pathlib import Path

import aiosqlite

from openvelo.data.models import Ride, RideSample

logger = logging.getLogger(__name__)


async def save_ride(db: aiosqlite.Connection, ride: Ride) -> int:
    """Save a ride and all its samples to the database.

    Returns the ride's new ID.
    """
    cursor = await db.execute(
        """INSERT INTO rides
           (started_at, duration_sec, tss, avg_power, norm_power,
            avg_hr, max_hr, avg_cadence, distance_km,
            workout_name, device_ids)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            ride.started_at,
            ride.duration_sec,
            ride.tss,
            ride.avg_power,
            ride.norm_power,
            ride.avg_hr,
            ride.max_hr,
            ride.avg_cadence,
            ride.distance_km,
            ride.workout_name,
            ride.device_ids,
        ),
    )
    ride_id = cursor.lastrowid

    # Batch insert samples
    if ride.samples:
        sample_rows = [
            (ride_id,) + s.as_tuple() for s in ride.samples
        ]
        await db.executemany(
            """INSERT INTO ride_samples
               (ride_id, timestamp, elapsed_sec, power, heart_rate,
                cadence, speed_kmh, grade_pct, target_power)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            sample_rows,
        )

    await db.commit()
    logger.info(f"Saved ride {ride_id}: {ride.workout_name} ({ride.duration_str})")
    return ride_id


async def load_rides(db: aiosqlite.Connection, limit: int = 20) -> list[Ride]:
    """Load recent rides (without samples)."""
    cursor = await db.execute(
        """SELECT id, started_at, duration_sec, tss, avg_power, norm_power,
                  avg_hr, max_hr, avg_cadence, distance_km,
                  workout_name, device_ids
           FROM rides
           ORDER BY started_at DESC
           LIMIT ?""",
        (limit,),
    )
    rows = await cursor.fetchall()
    return [_row_to_ride(row) for row in rows]


async def load_ride_samples(
    db: aiosqlite.Connection, ride_id: int
) -> list[RideSample]:
    """Load all samples for a ride."""
    cursor = await db.execute(
        """SELECT timestamp, elapsed_sec, power, heart_rate, cadence,
                  speed_kmh, grade_pct, target_power
           FROM ride_samples
           WHERE ride_id = ?
           ORDER BY elapsed_sec""",
        (ride_id,),
    )
    rows = await cursor.fetchall()
    return [
        RideSample(
            timestamp=row["timestamp"],
            elapsed_sec=row["elapsed_sec"],
            power=row["power"],
            heart_rate=row["heart_rate"],
            cadence=row["cadence"],
            speed_kmh=row["speed_kmh"],
            grade_pct=row["grade_pct"],
            target_power=row["target_power"],
        )
        for row in rows
    ]


async def delete_ride(db: aiosqlite.Connection, ride_id: int) -> None:
    """Delete a ride and its samples (cascade)."""
    await db.execute("DELETE FROM rides WHERE id = ?", (ride_id,))
    await db.commit()
    logger.info(f"Deleted ride {ride_id}")


def _row_to_ride(row: aiosqlite.Row) -> Ride:
    return Ride(
        id=row["id"],
        started_at=row["started_at"],
        duration_sec=row["duration_sec"],
        tss=row["tss"],
        avg_power=row["avg_power"],
        norm_power=row["norm_power"],
        avg_hr=row["avg_hr"],
        max_hr=row["max_hr"],
        avg_cadence=row["avg_cadence"],
        distance_km=row["distance_km"],
        workout_name=row["workout_name"],
        device_ids=row["device_ids"],
    )


def compute_ride_stats(ride: Ride) -> Ride:
    """Calculate TSS, avg/NP, etc. from samples. Mutates ride in place."""
    if not ride.samples:
        return ride

    powers = [s.power for s in ride.samples]
    hrs = [s.heart_rate for s in ride.samples if s.heart_rate > 0]
    cadences = [s.cadence for s in ride.samples if s.cadence > 0]

    ride.avg_power = int(sum(powers) / len(powers)) if powers else 0
    ride.norm_power = int(_normalized_power(powers)) if powers else 0
    ride.avg_hr = int(sum(hrs) / len(hrs)) if hrs else 0
    ride.max_hr = max(hrs) if hrs else 0
    ride.avg_cadence = int(sum(cadences) / len(cadences)) if cadences else 0
    ride.duration_sec = len(powers)

    # Distance: sum of speed (km/h) * (1/3600) hours per second
    ride.distance_km = sum(s.speed_kmh for s in ride.samples) / 3600.0

    # TSS = ((sec * NP * IF) / (FTP * 3600)) * 100
    # IF = NP / FTP  →  TSS = (sec * NP²) / (FTP² * 36)
    # Simplified without FTP stored on ride (use 200 default)
    if ride.norm_power > 0:
        ftp = 200  # TODO: get from config
        intensity = ride.norm_power / ftp
        ride.tss = (ride.duration_sec * ride.norm_power * intensity) / (ftp * 36)

    return ride


def _normalized_power(powers: list[int], window: int = 30) -> float:
    """Calculate Normalized Power (30s rolling average ^4 → avg → ^0.25).

    Standard TrainingPeaks algorithm.
    """
    if not powers:
        return 0.0

    # Compute 30-second rolling averages
    rolling_avgs = []
    for i in range(len(powers)):
        end = min(i + window, len(powers))
        window_slice = powers[i:end]
        if window_slice:
            rolling_avgs.append(sum(window_slice) / len(window_slice))

    if not rolling_avgs:
        return 0.0

    # Average of 4th powers, then 4th root
    mean_fourth = sum(a ** 4 for a in rolling_avgs) / len(rolling_avgs)
    return mean_fourth ** 0.25
