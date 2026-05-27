"""Configuration defaults."""

from typing import Any

DEFAULT_CONFIG: dict[str, Any] = {
    "ftp": 200,
    "ftp_zones": [0.55, 0.75, 0.90, 1.05, 1.20, 1.50],
    "dashboard_layout": "default",
    "data_dir": "~/.local/share/open-velo",
    "strava": {
        "client_id": "",
        "client_secret": "",
        "access_token": "",
        "refresh_token": "",
    },
    "devices": {
        "paired": [],
    },
}
