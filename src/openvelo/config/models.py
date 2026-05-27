"""Configuration model — pydantic schema for config.json."""

from pathlib import Path
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class StravaConfig(BaseModel):
    """Strava API credentials."""

    client_id: str = ""
    client_secret: str = ""
    access_token: str = ""
    refresh_token: str = ""


class PairedDevice(BaseModel):
    """A previously paired Bluetooth device."""

    name: str
    address: str  # MAC address
    device_type: str  # "trainer", "power_meter", "hr", "cadence"


class DevicesConfig(BaseModel):
    """Paired devices list."""

    paired: list[PairedDevice] = Field(default_factory=list)


class OpenVeloConfig(BaseModel):
    """Full OpenVelo configuration."""

    model_config = ConfigDict(validate_assignment=True)

    ftp: int = Field(default=200, ge=50, le=600, description="Functional Threshold Power in watts")
    ftp_zones: list[float] = Field(
        default=[0.55, 0.75, 0.90, 1.05, 1.20, 1.50],
        description="Zone boundaries as fractions of FTP (7 zones, 6 boundaries)",
    )
    dashboard_layout: str = Field(
        default="default",
        description="Dashboard layout preset: 'default', 'compact', 'minimal'",
    )
    data_dir: str = Field(
        default="~/.local/share/open-velo",
        description="Directory for ride history and app data",
    )
    strava: StravaConfig = Field(default_factory=StravaConfig)
    devices: DevicesConfig = Field(default_factory=DevicesConfig)

    @property
    def data_dir_expanded(self) -> Path:
        """Return data_dir with ~ expanded."""
        return Path(self.data_dir).expanduser()
