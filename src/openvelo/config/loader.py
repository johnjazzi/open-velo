"""Configuration loader — read/write ~/.config/open-velo/config.json."""

import json
from pathlib import Path

from openvelo.config.defaults import DEFAULT_CONFIG
from openvelo.config.models import OpenVeloConfig


CONFIG_DIR = Path.home() / ".config" / "open-velo"
CONFIG_PATH = CONFIG_DIR / "config.json"


def load_config() -> OpenVeloConfig:
    """Load config from disk, creating default if missing.

    Returns validated OpenVeloConfig. Creates config directory
    and writes default config on first run.
    """
    if CONFIG_PATH.exists():
        try:
            raw = json.loads(CONFIG_PATH.read_text())
            return OpenVeloConfig(**raw)
        except (json.JSONDecodeError, ValueError) as e:
            # Corrupt config — warn and fall through to default
            import sys

            print(f"Warning: invalid config at {CONFIG_PATH}: {e}", file=sys.stderr)
            print("Using defaults. Backing up corrupt config.", file=sys.stderr)
            _backup_corrupt()

    # First run or corrupt — create default
    config = OpenVeloConfig(**DEFAULT_CONFIG)
    save_config(config)
    return config


def save_config(config: OpenVeloConfig) -> None:
    """Write config to disk."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    raw = config.model_dump()
    CONFIG_PATH.write_text(_pretty_json(raw))


def _backup_corrupt() -> None:
    """Move corrupt config to .bak."""
    if CONFIG_PATH.exists():
        bak = CONFIG_PATH.with_suffix(".json.bak")
        CONFIG_PATH.rename(bak)


def _pretty_json(data: dict) -> str:
    """Serialize with indentation and trailing newline."""
    return json.dumps(data, indent=2) + "\n"
