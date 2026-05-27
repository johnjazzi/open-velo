"""Strava upload — TCX export and activity upload."""

import logging
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx

from openvelo.data.models import Ride, RideSample

logger = logging.getLogger(__name__)

STRAVA_UPLOAD_URL = "https://www.strava.com/api/v3/uploads"
STRAVA_ACTIVITY_URL = "https://www.strava.com/api/v3/activities"


class StravaUploadError(Exception):
    """Strava upload error."""
    pass


async def upload_ride(
    ride: Ride,
    access_token: str,
    name: str | None = None,
    description: str = "",
    activity_type: str = "VirtualRide",
) -> dict:
    """Upload a ride to Strava as a TCX file.

    Args:
        ride: Completed ride with samples
        access_token: Valid Strava OAuth2 access token
        name: Activity name (defaults to ride.workout_name)
        description: Activity description
        activity_type: Strava activity type (VirtualRide, Ride)

    Returns:
        Strava API response JSON

    Raises:
        StravaUploadError: On upload or processing failure
    """
    if not ride.samples:
        raise StravaUploadError("No ride data to upload (empty sample list)")

    # Generate TCX file
    tcx_data = _generate_tcx(ride)

    # Write to temp file (Strava API requires multipart file upload)
    with NamedTemporaryFile(
        suffix=".tcx", prefix="openvelo_", delete=False
    ) as tmp:
        tmp.write(tcx_data.encode("utf-8"))
        tmp_path = tmp.name

    try:
        activity_name = name or ride.workout_name or "OpenVelo Ride"

        async with httpx.AsyncClient() as client:
            # Open the temp file for upload
            with open(tmp_path, "rb") as f:
                resp = await client.post(
                    STRAVA_UPLOAD_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                    files={"file": (Path(tmp_path).name, f, "application/xml")},
                    data={
                        "name": activity_name,
                        "description": description,
                        "data_type": "tcx",
                        "activity_type": activity_type,
                        "trainer": "true",
                    },
                    timeout=30.0,
                )

        if resp.status_code >= 400:
            error_msg = resp.json().get("error", resp.text)
            raise StravaUploadError(
                f"Upload failed ({resp.status_code}): {error_msg}"
            )

        result = resp.json()

        # If Strava is still processing, wait and check
        if result.get("status") == "processing":
            result = await _poll_upload_status(
                access_token, result["id"]
            )

        logger.info(
            f"Uploaded to Strava: {activity_name} "
            f"({ride.duration_str}, {ride.avg_power}W avg)"
        )
        return result

    finally:
        # Clean up temp file
        try:
            Path(tmp_path).unlink()
        except OSError:
            pass


async def _poll_upload_status(
    access_token: str, upload_id: int, max_wait: int = 30
) -> dict:
    """Poll Strava for upload completion status."""
    status_url = f"{STRAVA_UPLOAD_URL}/{upload_id}"

    start = time.time()
    while time.time() - start < max_wait:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                status_url,
                headers={"Authorization": f"Bearer {access_token}"},
                timeout=10.0,
            )

        if resp.status_code != 200:
            raise StravaUploadError(f"Status check failed: {resp.status_code}")

        result = resp.json()
        status = result.get("status")

        if status == "ready":
            return result
        elif status == "error":
            raise StravaUploadError(
                f"Strava processing error: {result.get('error', 'unknown')}"
            )

        logger.debug(f"Upload status: {status}, waiting...")
        time.sleep(2)

    raise StravaUploadError("Upload timed out waiting for Strava processing")


def generate_tcx_string(ride: Ride) -> str:
    """Generate a TCX XML string from a ride. Useful for local export."""
    return _generate_tcx(ride)


def _generate_tcx(ride: Ride) -> str:
    """Generate TCX XML from ride data.

    TCX format:
    <TrainingCenterDatabase>
      <Activities>
        <Activity Sport="Biking">
          <Id>...</Id>
          <Lap StartTime="...">
            <Track>
              <Trackpoint>
                <Time>...</Time>
                <HeartRateBpm><Value>...</Value></HeartRateBpm>
                <Cadence>...</Cadence>
                <Extensions>
                  <TPX xmlns="http://www.garmin.com/xmlschemas/ActivityExtension/v2">
                    <Watts>...</Watts>
                    <Speed>...</Speed>
                  </TPX>
                </Extensions>
              </Trackpoint>
            </Track>
          </Lap>
        </Activity>
      </Activities>
    </TrainingCenterDatabase>
    """
    ns_tpx = "http://www.garmin.com/xmlschemas/ActivityExtension/v2"

    # Root
    root = ET.Element("TrainingCenterDatabase")
    root.set(
        "xmlns",
        "http://www.garmin.com/xmlschemas/TrainingCenterDatabase/v2",
    )
    root.set("xmlns:tpx", ns_tpx)
    activities = ET.SubElement(root, "Activities")
    activity = ET.SubElement(activities, "Activity", Sport="Biking")

    # Activity ID
    start_dt = datetime.fromtimestamp(ride.started_at, tz=timezone.utc)
    activity_id = ET.SubElement(activity, "Id")
    activity_id.text = start_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    # Lap
    lap = ET.SubElement(activity, "Lap", StartTime=start_dt.strftime("%Y-%m-%dT%H:%M:%SZ"))
    ET.SubElement(lap, "TotalTimeSeconds").text = str(ride.duration_sec)
    ET.SubElement(lap, "DistanceMeters").text = str(round(ride.distance_km * 1000, 1))
    if ride.avg_hr > 0:
        ET.SubElement(lap, "AverageHeartRateBpm").text = str(ride.avg_hr)

    # Track
    track = ET.SubElement(lap, "Track")

    for sample in ride.samples:
        tp = ET.SubElement(track, "Trackpoint")

        # Time
        pt_time = datetime.fromtimestamp(sample.timestamp, tz=timezone.utc)
        ET.SubElement(tp, "Time").text = pt_time.strftime("%Y-%m-%dT%H:%M:%SZ")

        # Heart rate
        if sample.heart_rate > 0:
            hr = ET.SubElement(tp, "HeartRateBpm")
            ET.SubElement(hr, "Value").text = str(sample.heart_rate)

        # Cadence
        if sample.cadence > 0:
            ET.SubElement(tp, "Cadence").text = str(sample.cadence)

        # Power + Speed (Garmin extensions)
        ext = ET.SubElement(tp, "Extensions")
        tpx_el = ET.SubElement(ext, f"{{{ns_tpx}}}TPX")
        ET.SubElement(tpx_el, f"{{{ns_tpx}}}Watts").text = str(sample.power)

        if sample.speed_kmh > 0:
            ET.SubElement(tpx_el, f"{{{ns_tpx}}}Speed").text = str(sample.speed_kmh)

    # Pretty-print XML
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode", xml_declaration=True)
