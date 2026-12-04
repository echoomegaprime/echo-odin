# Odin API — Endpoint Reference

The Odin API serves the live Odin state over plain HTTP JSON, so any
AI or app can ask Odin what the Sun is doing, which zones are loaded,
what USGS has recorded, and how the model's score stands — without
touching the files themselves.

- **Implementation:** `odin_api.py` — FastAPI + uvicorn on QUENCH's
  Python 3.14.7. Nothing was pip-installed to build it.
- **Runs as:** scheduled task `OdinApi` on QUENCH (logon trigger).
- **Descriptor:** `odin-api.json` in the build folder / repo root.
- **Auth:** none. Every endpoint is a plain GET.

## Base URLs

| From | URL |
|---|---|
| LAN | `http://192.168.1.211:8977` |
| Tailscale | `http://100.74.111.86:8977` |
| On QUENCH | `http://127.0.0.1:8977` |

## How the API reads state

The API re-reads `odin-state.json` on **every request** and keeps the
last known good state in memory. It never crashes on a missing or bad
state file:

- State file missing and never loaded → data endpoints return a
  **503** JSON; `/health` keeps answering.
- State file missing but a good state was loaded earlier → the last
  known state is served.
- Unknown path → **404** JSON (`not_found`).
- Unknown zone name → **404** JSON (`zone_not_found`).

## Endpoints

### `GET /`

The God's-eye page (`odin-gods-eye.html`) if present, else a JSON
service summary.

### `GET /health`

Service health and the freshness of the state being served.

| Field | Meaning |
|---|---|
| `ok` | Service is up |
| state present | Whether a state document is loaded |
| `state_age_seconds` | Age of the loaded state |
| `state_stale` | True when the state is older than **900 seconds** — treat the numbers as the last known picture, not the current one |
| `state_sample` | True when the state is the marked sample the API was first verified with, not live monitor output |

### `GET /status`

The full state document, exactly as written in `odin-state.json`:

```json
{
  "updated_utc": "ISO-8601 UTC timestamp",
  "sun": {
    "goes_flux": 0.0,
    "flare_class": "B8.5",
    "flare_24h_peak": "C8.9",
    "density": 2.7,
    "speed_km_s": 610,
    "kp": 2.33,
    "polar_absorption_share": 0.667
  },
  "zones": [
    {
      "name": "California target",
      "lat": 40.2, "lon": -121.4,
      "load": null,
      "saturation": 0.70,
      "saturation_24h_max": 0.78,
      "status": "dissipating",
      "verdict_odin": null
    }
  ],
  "usgs": {
    "quakes_24h_m5plus": [],
    "quakes_7d_m5plus_count": 53,
    "near_zone_24h": []
  },
  "score": { "hits": 2, "total": 10, "accuracy": 0.2 },
  "alerts": []
}
```

(Values above are the live readings from the verification runs of
2026-12-04 ~05:22Z, shown as a shape example — current values will
differ.)

### `GET /sun`

The `sun` section only: GOES flux, current flare class, 24-hour flare
peak class, solar wind density (protons/cm³) and speed (km/s), Kp,
and the polar absorption share (0–1).

### `GET /zones`

All tracked zones, each with `name`, `lat`, `lon`, `load`,
`saturation`, `saturation_24h_max`, `status`, and `verdict_odin`
(Direct, Grid, or Ghost when the zone is charging; `null` while it is
dissipating).

### `GET /zones/{name}`

One zone by name, **case-insensitive** (e.g. `/zones/midland`,
`/zones/NZ Hikurangi`). Matches whatever names the live state
carries. A name Odin does not track returns a JSON 404
(`zone_not_found`).

### `GET /flares`

Current flare class, GOES flux, the 24-hour peak flare, and alerts
filtered to flare events.

### `GET /usgs`

The `usgs` section: M5+ quakes worldwide in the last 24 hours, the
7-day M5+ count, and quakes near tracked zones in the last 24 hours.
Each quake is `{mag, place, time_utc, lat, lon, nearest_zone,
distance_km}`.

### `GET /predictions`

The per-zone prediction view: `status`, `load`, `verdict_odin`,
current `saturation`, and `saturation_24h_max` for each zone.

### `GET /score`

The scoring loop's record: `{hits, total, accuracy}` — currently
`{2, 10, 0.2}` from the historical record (see docs/SCORING.md).

## Honest-data rules for callers

- Check `/health` first. If `state_sample` is true, you are reading
  the verification sample, not live output. If `state_stale` is true,
  the monitor has not written in over 15 minutes.
- A zone `load` of `null` means **unknown**, not zero.
- A zone `verdict_odin` of `null` means the zone is dissipating and
  the model issued no verdict — not that the zone is safe.
- Saturation is a 0–1 scale; **0.8 is the full-release line**.

## Example requests

```bash
curl http://192.168.1.211:8977/health
curl http://192.168.1.211:8977/sun
curl "http://100.74.111.86:8977/zones/NZ Hikurangi"
```

```powershell
Invoke-RestMethod http://192.168.1.211:8977/score
```

## Stopping and restarting

On QUENCH: `schtasks /end /tn OdinApi` stops the API;
`schtasks /run /tn OdinApi` starts it. The task runs
`start-odin-api.cmd`, which launches `odin_api.py` with the full
Python path (the `py` launcher on QUENCH is broken — never use it).
The API log is `odin-api.log` in the build folder.
