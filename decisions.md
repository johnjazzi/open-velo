# OpenVelo — Architecture Decisions

Living document. Decisions made here, not in chat log. Update as we go.

---

## 1. Language & Build System

| Option | Pros | Cons |
|--------|------|------|
| **Rust** (already decided in main.md) | Fast, safe, single binary, good async, strong BT/GPX crates | Steeper learning curve, compile times |
| Python | Faster dev, rich ecosystem | Runtime deps, performance, packaging pain |

**Decision:** Python

**Why:** John doesnt know rust



---

## 2. TUI Framework

| Option | Pros | Cons |
|--------|------|------|
| **Textual** | Built on Rich, CSS-like layouts, reactive data binding, async native, huge widget library, 25K+ stars, active dev | Newer than urwid, requires terminal with true color |
| Rich (Live display) | Beautiful rendering, same ecosystem | Not a full TUI — no input handling, no layout system |
| urwid | Battle-tested, many existing apps | Ugly defaults, event-loop not async, stale feel |
| pytermgui | Box-model layouts, mouse support | Stalled project, smaller community |
| npyscreen | Works everywhere | Looks like 1990s DOS, no modern features |

**Decision:** Textual. CSS-like grid/dock layout perfect for 3-pane dashboard.
Reactive attributes make live-updating watts/HR/cadence clean — update data store,
widgets auto-rerender. Built on Rich so tables, progress bars, panels look great
out of the box. Async-native (asyncio) — pairs naturally with bleak for BLE.

**Key widgets we'll use:**
- `DataTable` — device list, interval history
- `ProgressBar` — workout progress, interval countdown
- `Static` / `Label` — real-time metrics (watts, HR, cadence)
- `Header` / `Footer` — status bar, keybinding hints
- Custom widgets for power curve chart, elevation profile (extend `Widget`)

**Layout:** CSS grid with `grid-columns: 1fr 2fr 1fr;` for 3-pane default.
Bottom bar via `grid-rows: 1fr auto;`.


---

## 3. Bluetooth Device Integration

### 3a. Bluetooth Stack

| Option | Pros | Cons |
|--------|------|------|
| **bleak** | Pure Python, cross-platform (Linux/macOS/Windows), async-native, active, most popular Python BLE lib | Requires BlueZ on Linux, CoreBluetooth on macOS |
| pygatt | Older, wraps gatttool | gatttool deprecated, less reliable |
| bluepy | C extension, Linux-only | No macOS, abandoned |
| Calling system bluetoothctl | Works if bluetoothctl works | Fragile, not cross-platform, no async |

**Decision:** bleak. Cross-platform, asyncio-native (pairs with Textual), handles
scanning/connect/notify/read/write. FTMS is BLE standard — bleak handles it fine.

**Fallback:** If Classic Bluetooth needed later, PyBluez (unmaintained but
functional for RFCOMM). Low probability — all modern trainers use BLE FTMS.

### 3b. Device Types & GATT Profiles

Devices to support:
- **Smart trainers** — FTMS (Fitness Machine Service) — 0x1826
  - Provides: power, speed, cadence, resistance level, incline
  - Control: target power, target resistance, simulation mode
- **Power meters** — Cycling Power Service — 0x1818
- **Heart rate monitors** — Heart Rate Service — 0x180D
- **Cadence sensors** — Cycling Speed and Cadence Service — 0x1816

Wont support: 
- **Speed sensors** — too difficult to try and guess wheel speed to trainer to power. in a world of $200 power meter its just not there


### 3c. ANT+ Support

ANT+ needs USB dongle. Most serious cyclists have ANT+ devices.

**Decision:** Defer. BLE first. ANT+ as separate feature flag later. Garmin USB-mux dongle is common.

---

## 4. GPX Route Parsing

| Option | Pros | Cons |
|--------|------|------|
| **gpxpy** | Pure Python, handles GPX 1.0/1.1, tracks/routes/waypoints, well maintained | Slightly slower than C/Rust parsers (irrelevant for our scale) |
| Custom parser | Full control | Waste of time, GPX is a standard |

**Decision:** `gpxpy` library. Parse GPX 1.0/1.1, extract track points →
elevation/distance arrays → virtual gradient.

**Gradient simulation math:**
```
grade(%) = (elevation_delta / horizontal_distance) * 100
```
Map grade to FTMS simulation parameters (wind resistance + grade resistance).

---

## 5. Workout Engine

### 5a. Workout Format

**Decision:** JSON (as stated in main.md). Schema TBD.

Example structure:
```json
{
  "name": "2x20 Threshold",
  "ftp_percent": true,
  "segments": [
    {"type": "warmup", "duration_sec": 600, "power": 0.55},
    {"type": "steady", "duration_sec": 1200, "power": 0.95},
    {"type": "recovery", "duration_sec": 300, "power": 0.55},
    {"type": "steady", "duration_sec": 1200, "power": 0.95},
    {"type": "cooldown", "duration_sec": 600, "power": 0.50}
  ]
}
```

### 5b. Modes

- **ERG mode:** Trainer enforces target wattage. Resistance auto-adjusts regardless of cadence. Need FTMS "Target Power" characteristic.
- **Sim mode:** Resistance based on virtual gradient. Rider's power = speed. Need FTMS "Simulation" characteristic.
- **Free ride:** No target. Just display metrics. Trainer control with simple virtual gears. I dont think we can use zwift virtual gear thing. but we can mock it with gradients

**Decision:** All three. ERG is core. Sim is GPX route mode. Free ride is dashboard-only.

### 5c. Virtual Shifting

Some trainers (Zwift Hub, JetBlack Volt) support virtual shifting via FTMS. No physical shifter needed — app changes "virtual gear" which adjusts resistance.

**Decision:** Support FTMS Indoor Bike Data characteristic (0x2AD2) for virtual gear display. Virtual shifting as stretch goal.

---

## 6. Data Storage

### 6a. Workout History

**Decision:** SQLite via `aiosqlite` (async wrapper around stdlib sqlite3).
Lightweight, zero config, embedded. Textual is async — using aiosqlite avoids
blocking the UI thread on writes.

Schema:
- rides table: timestamp, duration, tss, avg_power, norm_power, device_ids, workout_ref
- ride_data table: per-second samples (power, hr, cadence, speed, grade, gear)

### 6b. Configuration

**Decision:** JSON file `~/.config/open-velo/config.json`. Directly editable.
stdlib `json` module — no extra dependency.

Config keys (from main.md):
- ftp: number
- ftp_zones: array of boundaries (or percentages)
- dashboard_layout: string (default "3-pane", maybe tbd)
- strava_api: { client_id, client_secret, access_token, refresh_token }
- data_dir: path string, default `~/.local/share/open-velo/`
- devices: { paired: [{ name, address, type }] }

---

## 7. Strava Integration

**Decision:** Strava API v3. OAuth2 flow.

Need:
- `POST /oauth/token` — auth flow
- `POST /uploads` — upload .fit or .tcx file
- `GET /athlete` — verify

**Format choice:** Export rides as .tcx (XML via stdlib `xml.etree.ElementTree`)
or .fit via `fit-tool` Python library. TCX is simpler, no binary dependency.
Leaning TCX for MVP, FIT later.

**Rate limiting:** Strava has 100 requests/15min, 1000/day. We'll make ~1 request per ride upload. Fine.

---

## 8. Cross-Platform Strategy

### 8a. Platform Support
| Platform | Priority | Notes |
|----------|----------|-------|
| **Linux (Alpine)** | P1 | Primary dev target (postmarketOS) |
| **Linux (Arch)** | P1 | Most riders on Arch |
| **Linux (Ubuntu/Debian)** | P1 | Most common desktop Linux |
| **macOS** | P2 | Need BT permissions, brew formula |
| **Raspberry Pi** | P2 | ARM64 target, keep deps light |

### 8b. Bluetooth Permission Layer

- **Linux:** BlueZ + bleak. May need user in `lp` group or CAP_NET_ADMIN for BLE scanning.
  `bluetoothd` must be running.
- **macOS:** Need entitlements for Bluetooth. Notarization for distribution.

**Decision:** Document per-platform setup in install guide. No special handling in code beyond error messages.

### 8c. Distribution

- **pip:** `pip install openvelo` (PyPI package)
- **pipx:** `pipx install openvelo` (isolated, recommended for CLI/TUI apps)
- **Arch:** PKGBUILD pulling from PyPI
- **Alpine:** APKBUILD pulling from PyPI
- **Ubuntu/Debian:** .deb wrapping pipx install
- **macOS:** Homebrew formula pulling from PyPI
- **Universal:** `curl | bash` installs pipx + openvelo

Python packaging via `pyproject.toml` (setuptools or hatchling). Entry point:
`openvelo` CLI command.

---

## 9. Application Architecture

### 9a. High-Level Structure

```
open-velo/
  src/openvelo/
    __init__.py
    __main__.py        — entry point: `python -m openvelo`
    app.py             — Textual App subclass, mode switching, screen management
    screens/
      __init__.py
      dashboard.py     — Main ride screen (3-pane + progress bar)
      device_setup.py  — BT scanning, pairing, connection management
      config.py        — Settings editor
      post_ride.py     — Ride summary, stats, Strava upload prompt
      workout_select.py — Browse/select workout or free ride
    widgets/
      __init__.py
      power_display.py  — Current watts with 3s rolling average
      hr_display.py     — Heart rate + zone indicator
      cadence_display.py
      interval_table.py  — Upcoming intervals, previous interval vs target
      zone_bar.py       — Time-in-zones breakdown
      power_curve.py    — Live power curve chart (custom widget)
      elevation_chart.py — GPX elevation profile with position marker
      progress_line.py  — Workout/ride progress bar
    engine/
      __init__.py
      workout.py       — Workout loader, segment state machine
      ftms.py          — FTMS trainer control (ERG, sim, resistance)
      physics.py       — Virtual speed calc from power + gradient
    devices/
      __init__.py
      scanner.py       — BLE device discovery via bleak
      trainer.py       — FTMS trainer connection + control
      power_meter.py   — Cycling Power Service
      heart_rate.py    — Heart Rate Service
      cadence.py       — Cadence sensor
      registry.py      — Active device tracking
    data/
      __init__.py
      database.py      — SQLite via aiosqlite
      models.py        — Ride, Sample dataclasses
      history.py       — Query/insert helpers
    config/
      __init__.py
      loader.py        — Load/save ~/.config/open-velo/config.json
      defaults.py      — Default config values
    strava/
      __init__.py
      auth.py          — OAuth2 flow
      upload.py        — Upload .tcx/.fit to Strava
    gpx/
      __init__.py
      parser.py        — GPX load via gpxpy, extract gradient array
```

### 9b. Event Loop

```
Textual App.run() → asyncio event loop
  ├─ Timer (1s) → engine tick → update reactive attributes → widgets auto-rerender
  ├─ BLE notifications (bleak) → push data into shared state → next tick picks up
  └─ Keybindings → mode changes → screen switches
```

Textual's reactive system: widgets declare `reactive` attributes. When data
changes, only affected widgets re-render. No manual `refresh()` calls needed.

Tick rate: 1 second for UI refresh. BLE notifications arrive asynchronously —
written to a thread-safe queue (or direct async callback), read on each tick.

### 9c. Async Runtime

**Decision:** asyncio (Python stdlib). Textual runs on asyncio. bleak is
async-native. aiosqlite is async. Single event loop, no mixing runtimes.
No need for trio/curio/custom loop.

---

## 10. Dashboard Layout (from main.md)

Default 3-pane layout confirmed:

**Left pane:** Workout info
- Current time, elapsed, time remaining, time of day
- Structured workout: upcoming intervals
- Average/normalized power vs target for previous intervals

**Center pane:** Current effort
- Watts (3s rolling average default)
- Heart rate (current + zone)
- Cadence

**Right pane:** Overall stats
- Time in zones
- Power curve (live updating)
- Average power, normalized power
- Peak 1min, 5min, 20min normalized power

**Bottom bar:** Progress bar
- Free ride: elapsed vs estimated duration
- GPX route: elevation profile with position marker

---

## 11. Configurable Dashboard (stretch)

Users should configure pane visibility, data fields, colors.

**Decision:** JSON config maps widget IDs to positions. Ship 3 default layouts. Power-user feature — secondary priority.

---

## 12. Pre-Built Workouts

5 pre-built workouts as stated in main.md:
1. 2x20 Threshold
2. VO2max intervals (5x5)
3. Sweet Spot (3x15)
4. Ramp test (FTP test)
5. Recovery / Endurance (Z2)

**Decision:** Ship as JSON files in `/usr/share/open-velo/workouts/` (or equivalent). User can add more.

---

## 13. Dependencies Rough List

```
# pyproject.toml dependencies
textual >= 1.0.0          # TUI framework
bleak >= 0.22.0           # Cross-platform BLE
aiosqlite >= 0.20.0       # Async SQLite
gpxpy >= 1.6.0            # GPX parsing
httpx >= 0.27.0           # HTTP client (Strava API, OAuth)
pydantic >= 2.0           # Data validation, settings model
python-dateutil >= 2.8    # Timezone-aware datetime (Strava needs UTC)

# stdlib (no install needed)
# asyncio, json, dataclasses, xml.etree.ElementTree, pathlib, sqlite3, argparse
```

Version pins TBD when we scaffold. Minimum Python: 3.11+ (Textual needs 3.8+,
but 3.11 has nice asyncio improvements and better error messages).

---

## 14. Open Questions

- [ ] TCX vs FIT for Strava export? TCX is XML via stdlib, no extra deps. FIT
  needs `fit-tool` or similar. Leaning TCX for MVP.
- [ ] ANT+ support? Python ANT+ is `python-ant` (wraps ANT+ USB stick).
  Deferred — BLE first.
- [ ] `.fit` file recording for local history? More portable than SQL, but SQL
  easier to query. Could do both: SQL for app, export .fit for archival.
- [ ] Textual on Ghostty? Textual uses ANSI escape codes — should work on any
  modern terminal with true color support. Test early.
- [ ] Wayland vs X11? Textual doesn't care — terminal handles rendering.
- [ ] PyInstaller for single-binary distribution? Possible on Linux/macOS.
  Would bundle Python + all deps into one executable. Makes install simpler
  than pipx for non-technical users.

---

*Last updated: 2026-05-26 — initial draft. Review and confirm section by section.*
