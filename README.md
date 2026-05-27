# OpenVelo

> Virtual cycling in your terminal. No subscriptions, no AI, no nonsense.

OpenVelo is an open-source TUI for indoor cycling. Connect your smart trainer,
power meter, heart rate monitor, and cadence sensor over Bluetooth LE. Ride
structured workouts, simulate real-world routes from GPX files, or just free-ride
with a live dashboard. Built with [Textual](https://textual.textualize.io/) for a
rich terminal experience.

Zwift sucks. TrainerRoad is not worth $200. we can do this better. OpenVelo will not give you a 400W FTP but it will make you feel like you do. My goal with this project is to get you working out with any device. even a Rasberry Pi. We live in the vibecode era. everyone is in there terminals why shouldnt your workout be there too?

TODO write in rust

---

## Features

- **Structured workouts** — JSON-based workout files. ERG mode, interval
  targets as %FTP or absolute watts. 5 pre-built workouts included.
- **GPX route simulation** — Load a `.gpx` file, ride the elevation profile.
  Virtual gradient fed to your trainer in sim mode.
- **Bluetooth LE** — Connects to FTMS smart trainers, power meters, heart rate
  monitors, and cadence sensors. Cross-platform via [bleak](https://github.com/hbldh/bleak).
- **Live dashboard** — 3-pane layout: workout progress, real-time metrics
  (watts, HR, cadence), overall stats with power curve and time-in-zones.
- **Strava upload** — Push completed rides to Strava via API.
- **Local history** — Ride data stored in SQLite. Browse past rides, review stats.
- **Configurable** — FTP, zones, dashboard layout, paired devices. All in a
  single JSON file at `~/.config/open-velo/config.json`.
- **Runs anywhere** — Linux (Alpine, Arch, Ubuntu), macOS. Even a Raspberry Pi.

---

## Install

### pipx (recommended)

```bash
pipx install openvelo
```

### pip

```bash
pip install openvelo
```

### From source

```bash
git clone https://github.com/openvelo/open-velo.git
cd open-velo
pip install -e .
```

### Platform-specific

```bash
# macOS
brew install openvelo

# Arch Linux (AUR)
yay -S openvelo

# Alpine Linux
apk add openvelo
```

> **Bluetooth setup:** On Linux, your user must be in the `lp` group or have
> `CAP_NET_ADMIN`. `bluetoothd` must be running. On macOS, grant Bluetooth
> permissions when prompted.

---

## Quick Start

```bash
# 1. Launch OpenVelo
openvelo

# 2. First run walks you through:
#    - Set your FTP
#    - Scan and pair Bluetooth devices
#    - Pick a pre-built workout or free-ride
#
# 3. Ride.
#
# 4. After the ride: review stats, upload to Strava (if configured).
```

---

## Configuration

Config lives at `~/.config/open-velo/config.json`:

```json
{
  "ftp": 250,
  "ftp_zones": [0.55, 0.75, 0.90, 1.05, 1.20, 1.50],
  "data_dir": "~/.local/share/open-velo",
  "dashboard_layout": "default",
  "strava": {
    "client_id": "",
    "client_secret": "",
    "access_token": "",
    "refresh_token": ""
  },
  "devices": {
    "paired": []
  }
}
```

Edit directly or use the built-in config screen (`Ctrl+C` from main menu).

---

## Dashboard Layout

```
┌─────────────────────┬───────────────────────────────┬─────────────────────┐
│  WORKOUT INFO       │       CURRENT EFFORT          │   OVERALL STATS     │
│                     │                               │                     │
│  Time: 23:45        │        245 W                  │  Z1 ████░░░  12min  │
│  Remaining: 36:15   │      (3s avg)                 │  Z2 ██████░░ 22min  │
│  Time of day: 08:14 │                               │  Z3 ███░░░░░  8min  │
│                     │   ♥ 152 bpm    Z3             │                     │
│  Next interval:     │                               │  Avg: 231 W         │
│  5min @ 275W (Z4)   │   ⟳ 88 rpm                    │  NP:  248 W         │
│                     │                               │  Peak 1m:  312 W    │
│  Prev interval:     │                               │  Peak 5m:  285 W    │
│  Target 250W        │                               │  Peak 20m: 252 W    │
│  Avg 248W / NP 251W │                               │                     │
├─────────────────────┴───────────────────────────────┴─────────────────────┤
│ ████████████████░░░░░░░░░░░░░░░░░░░░░░░░ 42%  ▲  ╱╲    ╱╲                │
│ Progress / Elevation profile                           ╱  ╲╱╱  ╲───        │
└───────────────────────────────────────────────────────────────────────────┘
```

---

## Supported Devices

| Device Type | Standard | GATT Service |
|-------------|----------|--------------|
| Smart trainer | FTMS | `0x1826` |
| Power meter | Cycling Power | `0x1818` |
| Heart rate monitor | Heart Rate | `0x180D` |
| Cadence sensor | Cycling Speed & Cadence | `0x1816` |

Tested trainers: Wahoo KICKR, Elite Direto, Tacx Neo, JetBlack Volt, Zwift Hub.

ANT+ support planned but not yet implemented.

---

## Workout Format

Workouts are JSON files. Percentages are relative to your FTP.

```json
{
  "name": "2x20 Threshold",
  "description": "Two 20-minute threshold efforts",
  "segments": [
    { "type": "warmup",    "duration_sec": 600,  "power": 0.55 },
    { "type": "steady",    "duration_sec": 1200, "power": 0.95 },
    { "type": "recovery",  "duration_sec": 300,  "power": 0.55 },
    { "type": "steady",    "duration_sec": 1200, "power": 0.95 },
    { "type": "cooldown",  "duration_sec": 600,  "power": 0.50 }
  ]
}
```

Pre-built workouts live in `/usr/share/openvelo/workouts/`. Add your own in
`~/.config/open-velo/workouts/`.

---

## Development

```bash
git clone https://github.com/openvelo/open-velo.git
cd open-velo
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Requires Python 3.11+.

### Tech Stack

| Concern | Library |
|---------|---------|
| TUI | [Textual](https://textual.textualize.io/) |
| Bluetooth LE | [bleak](https://github.com/hbldh/bleak) |
| GPX parsing | [gpxpy](https://github.com/tkrajina/gpxpy) |
| Database | SQLite via [aiosqlite](https://github.com/omnilib/aiosqlite) |
| HTTP (Strava) | [httpx](https://www.python-httpx.org/) |
| Config model | [Pydantic](https://docs.pydantic.dev/) |

See [decisions.md](decisions.md) for full architecture decisions.

---

## License

[GPL-3.0](LICENSE)

---

*Ride on.*
