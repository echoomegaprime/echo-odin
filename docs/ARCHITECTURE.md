# Odin SCPM — Architecture

Components, data flow, and the contracts between them. Everything runs
on QUENCH (Windows, Python 3.14.7) in the build folder
`D:\ECHO_OMEGA_PRIME\01_WORKSPACES\odin-review\`.

## Components

| Component | File | Role |
|---|---|---|
| Model core | `odin_scpm.py` | Jason's theory as pure functions (see THEORY.md). Jason's original is frozen as `odin_scpm_0_yrhk.py`. |
| Feeds wrapper | `odin_feeds.py` | Pulls every live input; returns `(value, provenance)` tuples; any failure returns `None` — nothing is ever fabricated. |
| Prediction engine | `odin_engine.py` | Assembles the current picture from the feeds, runs the model over the five zones, prints the forward picture. Modes: `once` (one pass) and `serve [interval_seconds]` (resident loop). |
| USGS integration | `odin_usgs.py` | Queries the USGS FDSN event service; tags quakes with nearest zone and distance; judges near-zone quakes against live predictions into the ledger. |
| State writer | `odin_state.py` | Writes `odin-state.json` in the shared contract shape, atomically (temp file + replace), on every engine/monitor tick. The score block comes from the scoring loop itself. |
| Scoring loop | `odin_score.py` | Parses the historical dataset, applies its rules exactly, writes the score report. |
| Monitor service | `odin_monitor.py` | Resident 300 s tick: feeds → engine → alerts → state. Runs as scheduled task `OdinMonitor`. |
| API | `odin_api.py` | FastAPI + uvicorn on port 8977. Re-reads the state file on every request. Runs as scheduled task `OdinApi`. |
| God's-eye page | `odin-gods-eye.html` | Single self-contained page served at the API root; renders one `ODIN_DATA` object shaped to mirror the engine output. |
| API descriptor | `odin-api.json` | Machine-readable service description for other AIs. |

## Watch zones

Defined in `odin_engine.py` (`ZONES`); latitude/longitude anchor each
zone's saturation feed, and longitude drives the axis verdict.

| Zone | Lat | Lon |
|---|---|---|
| Vanuatu | −13.9 | 167.1 |
| Japan Izu/Bonin | 30.5 | 140.8 |
| NZ Hikurangi | −37.6 | 178.3 |
| Midland | 32.0 | −102.1 |
| California target | 40.2 | −121.4 |

## Live feeds

All feeds are wrapped by `odin_feeds.py` (20 s timeout, exactly one
retry, provenance on every value: source, URL, the data's own
observation timestamp, fetch time).

| Input | Source | Notes |
|---|---|---|
| GOES X-ray flux and flares | NOAA SWPC `services.swpc.noaa.gov` — `xrays-6-hour.json`, `xrays-7-day.json`, `xray-flares-latest.json` | Latest flux, peak flux over a window, latest flare event (peak flux, class, begin/max/end). |
| Solar wind density and speed | NOAA SWPC RTSW `rtsw_wind_1m.json` | 1-minute cadence. SWPC's older plasma product files return HTTP 404 — that path is retired; the wrapper uses RTSW, which names the reporting spacecraft per row. |
| Planetary Kp | NOAA SWPC `noaa-planetary-k-index.json` | Latest official 3-hour Kp. |
| Zone saturation | Open-Meteo forecast API (`api.open-meteo.com/v1/forecast`) | Hourly precipitation and soil moisture (0–1 cm, 1–3 cm). First-pass conversion: θ = mean of the two layers; saturation = clamp01(θ / 0.45 + 0.02 × precipitation_mm). An hour with no soil data is `None`. |
| Earthquake catalog | USGS FDSN event service (`earthquake.usgs.gov/fdsnws/event/1/query`) | Used by the feeds wrapper for scoring windows and by `odin_usgs.py` for the live picture. An empty list is a successful answer. |
| Schumann resonance | Tomsk State University SOS70 charts (`sos70.ru/provider.php?file=srf.jpg`, `sra.jpg`, `srq.jpg`) | No numeric feed exists: `odin_schumann.py` reads modes 1–4 off the chart images (trace colour, axis labels, printed dates) into `schumann-history.json`, refreshed in the background every 15 minutes. Feeds the Schumann gauge only — never the model. |

## Data flow

```text
GOES / RTSW / Kp (SWPC) ─┐
Open-Meteo saturation ───┤
                         ▼
              odin_feeds.py ──► odin_engine.py ──► odin_scpm.py
USGS FDSN ──► odin_usgs.py ──►        │                 (model)
                         │            ▼
                         │     odin_state.py ──► odin-state.json
                         │            ▲
              odin_monitor.py (300 s tick, alerts)
                                      │
              odin_api.py :8977 ── reads state per request
                    ├──► JSON endpoints (docs/API.md)
                    └──► odin-gods-eye.html at /
USGS FDSN ──► odin_score.py ──► score report (historical record)
```

The monitor and the engine both write state through the same writer.
The monitor's writer read-merge-writes: an existing `usgs` section is
preserved verbatim (the USGS integration owns it), and an existing
`score` section is preserved unless a newer engine run supplies one.
Monitor bookkeeping (seen flares, previous peaks and saturations)
lives in `odin-monitor-internal.json`, outside the shared contract.

## The state contract — `odin-state.json`

One document, written atomically, consumed by the API and the page:

| Key | Shape |
|---|---|
| `updated_utc` | ISO-8601 UTC timestamp of the write |
| `sun` | `goes_flux` (number), `flare_class` (string), `flare_24h_peak` (string), `density` (protons/cm³), `speed_km_s`, `kp`, `polar_absorption_share` (0–1) |
| `zones` | Array of `{name, lat, lon, load (number or null), saturation (0–1), saturation_24h_max (0–1), status, verdict_odin}` |
| `usgs` | `{quakes_24h_m5plus: [...], quakes_7d_m5plus_count, near_zone_24h: [...]}` — each quake `{mag, place, time_utc, lat, lon, nearest_zone, distance_km}` |
| `score` | `{hits, total, accuracy}` |
| `alerts` | Array of alert strings (the 10 most recent) |
| `schumann` | `null` until there is a reading, else the Schumann gauge: `{measure, label, unit, value, observed_at, age_minutes, stale, window_hours, window_points, window_low, window_median, window_high, percentile (0–100), reading ("sun-facing side" / "between" / "poles"), rule, feeds_model: false, source, subsolar_point, sun_facing_zones}` |

Contract rules for consumers:

- State older than **900 seconds** is stale — `/health` flags it.
- A zone `load` of `null` means **unknown**, not zero.
- A dissipating zone carries no verdict: `verdict_odin` is `null`
  until a zone is charging.
- If the state file is missing or unreadable, the API serves its last
  known good state, or a 503 JSON if none was ever loaded.

## The live ledger

`odin_usgs.match_ledger` judges every near-zone quake (any size,
within 500 km of a zone, deduplicated by USGS event id) against the
model's live prediction for that zone and appends one line per quake
to `odin-live-ledger.jsonl`: **hit** (quake inside the predicted
release window), **miss** (a live prediction existed and the quake
fell outside it), or **no_prediction** (the zone had no live
prediction). The window follows the dataset's Dec 3 rule — anchor
(flare peak time, else tick time) plus the model's lag, ±60 minutes —
unless the model itself produced a discharge window, which is then
used. The rule used is written on each ledger line. On the first live
runs (2026-12-04 ~05:22Z) all 74 near-zone quakes recorded
`no_prediction`: density was 2.7, every zone was dissipating, and the
model honestly had nothing on the books to judge.

## The Schumann gauge (2026-12-05)

Bob's rule: the lower the Schumann resonance, the more direct the hit
the sun-facing side of Earth takes; the higher it is, the more the
poles absorb. The gauge reads beside the model and is never fed into
it: the model's own polar/ground split (`polar_share`, from Kp) is
untouched and printed above the gauge.

- The reading is Tomsk's mode 1 frequency by default
  (`ODIN_SCHUMANN_MEASURE` picks another mode or the amplitude or Q).
- The needle is the newest reading's place among the last 72 hours of
  readings (0–100). The bottom third reads `sun-facing side`, the top
  third `poles`.
- The gauge lists the watch zones in daylight at that moment (from the
  subsolar point), so "the sun-facing side" names real places.
- Every alert event in `odin-alerts.jsonl` carries the reading at that
  moment. For any earlier time, `odin_schumann.schumann_at(t)` returns
  the stored reading nearest `t` (within 15 minutes). The ledger and
  the backtests can be read against the gauge without re-reading
  charts.

To check against real events: published ELF measurements report the
opposite sign for frequency. Solar X-ray bursts, which ionise the sunlit
side, raised the first-mode frequency. Solar proton events, absorbed over
the poles, lowered it by about 0.15 Hz. Sources: Roldugin et al., Ann.
Geophys. 17 (1999) and JGR 106 (2001), Kola Peninsula; Sátori et al.,
Surv. Geophys. 37 (2016). The stored history is what lets the rule be
checked against real flares and proton events.

## Services on QUENCH

| Task | Launcher | Runtime |
|---|---|---|
| `OdinMonitor` | `run_odin_monitor.cmd` | Logon trigger, interactive session; `odin_monitor.py` at the default 300 s tick; output appends to `odin-monitor.log`. |
| `OdinApi` | `start-odin-api.cmd` | Logon trigger, interactive session; `odin_api.py` on 0.0.0.0:8977; log `odin-api.log`. |

Both launchers call the full interpreter path
`C:\Program Files\Python314\python.exe` — the QUENCH `py` launcher is
broken and must never be used. Both services survive SSH disconnects.
Operational detail: docs/OPERATIONS.md.

## API surface

Nine JSON endpoints plus the page at `/`: `/health`, `/status`,
`/sun`, `/zones`, `/zones/{name}`, `/flares`, `/usgs`,
`/predictions`, `/score`. Full reference: docs/API.md.

## SDK capabilities

Twelve Echo SDK capabilities are registered in the fleet registry
(`arcanum_sdk.sdk_capabilities` on FORGE) under the family
`echo.odin.*` — registration report
`odin-sdk-caps-report-2026-12-03.md` in the QUENCH build folder; the
registry was backed up before the insert
(`sdk_capabilities_bak_odin_20261203`). All twelve are HTTP-backed,
target the Odin API at its Tailscale base
`http://100.74.111.86:8977` (the LAN address is not reachable from
FORGE), and are read-only under the family scope `odin.read`. Bob
approved the `odin.read` grant to the bridge key and it is being
applied; once applied, any fleet key holding `odin.read` (or an
`odin.*` prefix grant) can invoke the family through the governed
gate. The raw HTTP API and its descriptor (`odin-api.json`,
summarized in `README-API.md`) remain the other documented route.

Active (10): `echo.odin.health`, `echo.odin.status`, `echo.odin.sun`,
`echo.odin.zones`, `echo.odin.zone` (path parameter `{name}`),
`echo.odin.flares`, `echo.odin.usgs`, `echo.odin.predictions`,
`echo.odin.score`, `echo.odin.monitor_status` (monitor liveness read
through `/health` state freshness — the monitor rewrites the state
file every 5 minutes).

Registered deprecated — planned, not wired (1):
`echo.odin.engine_run`. The API is read-only today and has no run
endpoint, so there is nothing honest to wire; the spec carries the
intended future `POST /engine/run`. Predictions meanwhile refresh on
the monitor's 5-minute tick.

`echo.odin.godseye` points at the live God's Eye View front end
(next section).

## God's Eye View status

Two different things share the name; keep them separate:

- **Odin's own God's-eye page** (`odin-gods-eye.html`) is built and
  live: the API serves it at `/`. It renders the Odin and Thor
  corridors, zone pins pulsing with load, the polar split, a 42-day
  timeline scrubber, and the scoreboard, from an `ODIN_DATA` object
  mirroring the engine output. The copy in the certified repo
  snapshot is the first build (37 KB); the live copy on QUENCH was
  rebuilt afterward (261 KB, earlier build kept as
  `odin-gods-eye.html.bak-visuals`). Its Thor meridian (+29.5°) and Antarctic
  junction (−78.0°, 110.0°) are pinned (Bob, 2026-12-04) and flagged
  `confirmed=true`, drawn solid.
- **The external God's Eye View globe application** (the open-source
  3D-globe product) is installed and live on QUENCH: scheduled task
  `GodsEyeView`, port 4173 — Tailscale `http://100.74.111.86:4173`,
  LAN `http://192.168.1.211:4173` — screenshot-verified rendering the
  real globe. The Odin data pack generated by `odin_gev_bridge.py`
  (zones, axis corridors, live state) is installed in the app's
  `public/scene-assets/odin/` folder, so Odin's zones and state are
  piped into the globe (design: `odin-gev-bridge-design.md`; report:
  `odin-gev-bridge-report.md`).
