# Odin-SCPM — Data-Feed API Wrapper Report

Built 2026-12-03 (smoke run 2026-12-04T00:21:31Z / Dec 3, 18:21 CT) by the feeds crew, on Bob's direct order.

## Deliverables

- Module: `~/workspace/odin-scpm/feeds/odin_feeds.py`
- Smoke script: `~/workspace/odin-scpm/feeds/smoke_feeds.py`
- Saved live smoke output: `~/workspace/odin-scpm/feeds/smoke-output-2026-12-03.txt`
- The model file `odin_scpm_0_yrhk.py` was read, not edited.

Wrapper discipline matches the model: every public function returns a
`(value, provenance)` tuple; provenance carries source, URL, the data's own
observation timestamp, and fetch time. Every request has a 20 s timeout and
exactly one retry. Any failure returns `None` — no function raises, and no
value is ever fabricated.

## Feeds: endpoint, what it returns, live smoke result

### 1. GOES X-ray flux — flare peak_flux (W/m², 0.1–0.8 nm)
- Endpoints:
  - `https://services.swpc.noaa.gov/json/goes/primary/xrays-6-hour.json` (latest flux)
  - `https://services.swpc.noaa.gov/json/goes/primary/xrays-7-day.json` (peak over window)
  - `https://services.swpc.noaa.gov/json/goes/primary/xray-flares-latest.json` (latest flare event)
- Returns: latest long-channel flux; peak flux over the last N hours with its
  timestamp; latest flare as `{peak_flux, class, begin_time, max_time, end_time}`.
- Live smoke: latest flux **6.087e-07 W/m²** (obs 2026-12-04T00:18:00Z);
  24 h peak **1.058e-05 W/m²** at 2026-12-03T05:20:00Z (an M1.1-class peak);
  latest flare **C1.4, peak_flux 1.408e-06 W/m²**, begin 2026-12-03T23:49Z,
  max 23:57Z, end 2026-12-04T00:03Z.
- Note: SWPC serves `max_xrlong` already in W/m² (verified against the class:
  1.408e-06 ↔ C1.4). An early draft of the wrapper mis-scaled it by 1e-6; the
  first smoke run caught the inconsistency and the shipped code is corrected.

### 2. Solar wind plasma — solar_density (protons/cm³) and speed
- Endpoint: `https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json`
  (SWPC real-time solar wind, 1-minute cadence).
- Returns: latest reading `{density, speed, temperature, spacecraft}` plus a
  recent-series function (oldest-first samples with timestamps).
- Live smoke: latest **density 3.02 protons/cm³, speed 394.92 km/s,
  temp 120,381 K, spacecraft ACE** (obs 2026-12-04T00:18:00Z); 6 h series =
  964 samples, density range 0.55–9.8.
- Source note: SWPC's older plasma product files
  (`products/solar-wind/plasma-6-hour.json`, `-1-day`, `-2-hour`, `-7-day`)
  all answer **HTTP 404** as of this run — that product path is retired.
  The wrapper therefore uses the RTSW wind product, which carries
  DSCOVR/ACE rows with the reporting spacecraft named per row (ACE was the
  reporting craft at smoke time).

### 3. Planetary K index — kp (0–9)
- Endpoint: `https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json`
- Returns: the latest official 3-hour Kp as a float, with its interval timestamp.
- Live smoke: **Kp 0.67** for the interval starting 2026-12-03T21:00:00Z.

### 4. Open-Meteo — per-zone saturation_now + saturation_forecast_24h
- Endpoint: `https://api.open-meteo.com/v1/forecast` with hourly
  `precipitation`, `soil_moisture_0_to_1cm`, `soil_moisture_1_to_3cm`
  (past_days=1, forecast_days=2, UTC).
- Returns: `{saturation_now, saturation_forecast_24h[24], latitude, longitude}`.
- First-pass conversion (documented in the module, Jason corrects):
  θ = mean of the two soil-moisture layers (m³/m³);
  saturation = clamp01(θ / 0.45 + 0.02 × precipitation_mm).
  An hour with no soil-moisture data yields None for that hour.
- Live smoke:
  - Midland TX (31.997, −102.077): saturation_now **0.512**; next 24 h range
    0.441–0.509, no hour ≥ 0.8.
  - Demo target (40.2, −121.4): saturation_now **0.742**; next 24 h range
    0.688–0.772, no hour ≥ 0.8.

### 5. USGS earthquake catalog — scoring-loop events
- Endpoint: `https://earthquake.usgs.gov/fdsnws/event/1/query` (FDSN, GeoJSON),
  filtered by lat/lon + maxradiuskm + time window + minmagnitude.
- Returns: list, oldest first, of `{id, time, magnitude, latitude, longitude,
  depth_km, place}`. An empty list is a successful answer, not a failure.
- Live smoke (last 7 days):
  - Demo target, r=300 km, M≥2.5: **8 events** — first M2.54 near Somes Bar, CA
    (2026-11-28), last M3.47 W of Petrolia, CA (2026-12-03T15:22Z).
  - Midland TX, r=200 km, M≥2.0: **23 events** — first M2.3 SSE of Midland
    (2026-11-27), last M3.0 SW of Jal, NM (2026-12-03T22:07Z).

## Integration check (wrapper → model, unmodified)

The smoke script fed the live values straight into `odin_scpm_0_yrhk.py`:
- Midland `forecast_release_window` → hours_until_full=None, mode="leak"
  (saturation never crosses 0.8 in the next 24 h — consistent with feed 4).
- `predict_activity` with the live C1.4 flare, live density and live Kp:
  poles absorb 83% (Kp 0.67 → 0.9 − 0.1×0.67), and both zones report
  "dissipating" because the live solar wind density (3.02) is below the
  model's charging threshold of 10 protons/cm³. That is the model's own
  rule (Jason's call, 2026-12-01) firing correctly on real data, not a
  wrapper failure.

## Failures / non-answering sources

- No feed in the shipped wrapper failed during the final smoke run — all
  five sources answered with real data.
- The only dead source found is SWPC's retired `products/solar-wind/plasma-*`
  product path (HTTP 404 on every variant probed); it is not used. The RTSW
  wind product replaces it (see feed 2).
- `telluric_mV_per_km` and `conductivity_S_per_m` remain None by design —
  no public live feed is wired for them yet, and the model accepts None.
