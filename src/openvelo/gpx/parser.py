"""GPX route parser — extracts elevation profile and grade data.

Converts GPX track points into a per-meter grade array suitable for
FTMS simulation mode.
"""

import logging
import math
from dataclasses import dataclass
from pathlib import Path

import gpxpy

logger = logging.getLogger(__name__)


@dataclass
class RouteProfile:
    """Parsed GPX route data."""

    name: str = ""
    total_distance_km: float = 0.0
    total_elevation_gain: float = 0.0
    total_elevation_loss: float = 0.0
    min_elevation: float = 0.0
    max_elevation: float = 0.0

    # Per-meter data
    elevations: list[float] = None  # elevation[m] at each meter
    grades: list[float] = None  # grade[%] at each meter

    # Raw track points (for display)
    track_elevations: list[float] = None  # elevation of each raw point
    track_distances: list[float] = None  # cumulative distance at each point

    def __post_init__(self):
        if self.elevations is None:
            self.elevations = []
        if self.grades is None:
            self.grades = []
        if self.track_elevations is None:
            self.track_elevations = []
        if self.track_distances is None:
            self.track_distances = []


class GpxParser:
    """Parse GPX files into RouteProfile with per-meter grade data."""

    @staticmethod
    def parse(path: str | Path) -> RouteProfile:
        """Parse a GPX file and return a RouteProfile.

        Args:
            path: Path to .gpx file

        Returns:
            RouteProfile with elevation and grade arrays

        Raises:
            FileNotFoundError: If path doesn't exist
            ValueError: If GPX has no usable track data
        """
        gpx_path = Path(path).expanduser()
        if not gpx_path.exists():
            raise FileNotFoundError(f"GPX file not found: {gpx_path}")

        raw = gpx_path.read_text()
        gpx = gpxpy.parse(raw)
        return GpxParser._extract_profile(gpx, gpx_path.name)

    @staticmethod
    def _extract_profile(gpx, name: str) -> RouteProfile:
        """Extract elevation and distance from parsed GPX object."""
        # Collect all track points
        points = []
        for track in gpx.tracks:
            for segment in track.segments:
                for point in segment.points:
                    if point.elevation is not None:
                        points.append(point)

        if len(points) < 2:
            raise ValueError("GPX file has no usable track data (need ≥2 points with elevation)")

        # Calculate cumulative distances
        distances = [0.0]
        elevations = [points[0].elevation]

        total_up = 0.0
        total_down = 0.0

        for i in range(1, len(points)):
            prev = points[i - 1]
            curr = points[i]

            # Haversine distance in meters
            dist = _haversine(prev.latitude, prev.longitude, curr.latitude, curr.longitude)
            distances.append(distances[-1] + dist)

            elev = curr.elevation
            elevations.append(elev)

            # Track elevation gain/loss
            delta = elev - prev.elevation
            if delta > 0:
                total_up += delta
            else:
                total_down += abs(delta)

        total_dist = distances[-1]
        total_dist_km = total_dist / 1000.0

        if total_dist < 2:
            raise ValueError(f"Route too short: {total_dist:.1f}m (need ≥2m)")

        # Interpolate to per-meter resolution
        per_meter_elevs, per_meter_grades = _interpolate_per_meter(
            distances, elevations, int(total_dist)
        )

        profile = RouteProfile(
            name=name,
            total_distance_km=total_dist_km,
            total_elevation_gain=total_up,
            total_elevation_loss=total_down,
            min_elevation=min(elevations),
            max_elevation=max(elevations),
            elevations=per_meter_elevs,
            grades=per_meter_grades,
            track_elevations=elevations,
            track_distances=distances,
        )

        logger.info(
            f"Loaded GPX: {total_dist_km:.1f}km, "
            f"+{total_up:.0f}m / -{total_down:.0f}m elevation"
        )
        return profile


def _haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate distance in meters between two GPS coordinates."""
    R = 6371000  # Earth radius in meters

    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return R * c


def _interpolate_per_meter(
    distances: list[float],
    elevations: list[float],
    total_meters: int,
) -> tuple[list[float], list[float]]:
    """Interpolate elevation and grade to per-meter resolution.

    Args:
        distances: Cumulative distance in meters at each raw point
        elevations: Elevation at each raw point
        total_meters: Total route length in meters (ceil)

    Returns:
        (elevations_per_meter, grades_per_meter) — both length total_meters
    """
    if total_meters < 1:
        return [], []

    per_meter_elev = [0.0] * total_meters
    per_meter_grade = [0.0] * total_meters

    # For each meter, find the segment it falls in and interpolate
    point_idx = 0
    for meter in range(total_meters):
        # Advance point_idx until distances[point_idx+1] > meter
        while point_idx + 1 < len(distances) and distances[point_idx + 1] <= meter:
            point_idx += 1

        if point_idx + 1 >= len(distances):
            # Past the last point — use last known elevation, 0 grade
            per_meter_elev[meter] = elevations[-1]
            per_meter_grade[meter] = 0.0
            continue

        # Interpolate between point_idx and point_idx + 1
        d0 = distances[point_idx]
        d1 = distances[point_idx + 1]
        seg_len = d1 - d0

        if seg_len < 0.01:
            per_meter_elev[meter] = elevations[point_idx]
            per_meter_grade[meter] = 0.0
        else:
            frac = (meter - d0) / seg_len
            elev = elevations[point_idx] + frac * (elevations[point_idx + 1] - elevations[point_idx])
            per_meter_elev[meter] = elev

            # Grade = elevation delta over horizontal distance
            elev_delta = elevations[point_idx + 1] - elevations[point_idx]
            grade = (elev_delta / seg_len) * 100.0 if seg_len > 0 else 0.0
            per_meter_grade[meter] = grade

    return per_meter_elev, per_meter_grade
