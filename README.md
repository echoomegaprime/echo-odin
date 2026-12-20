![Odin SCPM](assets/odin-hero.png)

# Odin SCPM — Solar-Capacitor Projection Model

A solar flare / solar wind charging model of earthquake prediction, scored
continuously against live USGS data.

## Live ODINTHOR

[Earth](https://odinthor.echo-op.com/globe/) · [Solar System](https://odinthor.echo-op.com/globe/solar/) · [Safety Desk](https://odinthor.echo-op.com/globe/watch/#protect) · [Research](https://odinthor.echo-op.com/globe/watch/#experiment)

The original earthquake model is experimental. For emergency decisions, follow official warnings. The [December 20 release notes](docs/ODINTHOR-2026-12-20.md) cover data sources, operating limits, verification and deployment.

See [background alert setup and private group instructions](docs/DEVICE-DELIVERY.md) before enrolling a device.

## Credits

**Jason Bell — Coding Innovator and Designer.** Jason Bell authored the original
Odin SCPM model (`odin_scpm_0_yrhk.py`) and the theory it implements.

**Echo — Builder and Finisher.** Echo built out and finished the program:
the fixed model core, the resident prediction engine, the scoring loop,
the live feeds, the monitor service, the API, and the God's-eye interface.

See `CREDITS.md` for the full credits.

## What it is

Odin SCPM models the ground as a dry capacitor. A solar flare delivers
charge; solar wind density carries it to the ground along preferred
corridors; dry ground stores the charge for up to 42 days; and the charge
releases when ground saturation completes the circuit. The program runs
this model live — solar feeds in, per-zone predictions out — and scores
every prediction against the real earthquake record, so the model's
accuracy is measured, not assumed.

The system watches five zones: Vanuatu, Japan Izu/Bonin, NZ Hikurangi,
Midland (Texas), and a California target.

## The theory in brief

![Dry-capacitor model](assets/dry-capacitor-diagram.png)

- **Charging.** Below a solar wind density of 10 protons/cm³ the ground
  dissipates charge and nothing is stored. At or above it, the charging
  lag is `1450 / density` minutes.
- **The split.** The poles absorb a Kp-dependent share of the incoming
  energy (90% at Kp 0, falling 10 points per Kp step); the ground takes
  the rest. Flare strength is measured in M1.0 units.
- **Storage.** Dry ground banks charge for up to 42 days; ground
  absorption (telluric current × conductivity) shortens the lag.
- **Release.** At saturation 0.8 the circuit completes and the whole
  charge goes at once — a cliff, by design. Below it, charge leaks at a
  rate graded by saturation.
- **Where.** Zones are judged against the Odin axis (meridian −120.5°)
  and, separately, the Thor axis: Direct within 1.2°, Grid within 10°,
  Ghost beyond.

Full treatment: [docs/THEORY.md](docs/THEORY.md).

## System overview

![System architecture](assets/architecture-diagram.png)

Live feeds (NOAA SWPC, Open-Meteo, USGS) drive the prediction engine,
which runs the model over the five zones every 5 minutes under the
monitor service. Each tick writes one shared state file; the API serves
that state to any caller, the God's-eye page renders it, and the scoring
loop and live ledger grade predictions against what USGS records.

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Quickstart

```bash
# Unit tests — 31 tests, all passing
python -m pytest test_odin_scpm.py
# (equivalently: python -B scripts/certforge_journey.py)

# Model demo — Jason Bell's built-in case
python odin_scpm.py

# One live prediction pass over all five zones
python odin_engine.py

# Scoring loop against the staged historical record
python odin_score.py
```

## Live deployment

Odin runs live on QUENCH as two scheduled tasks:

| Service | Task | What it does |
|---|---|---|
| Monitor | `OdinMonitor` | Ticks every 300 s: pulls feeds, runs the engine, fires alerts, writes `odin-state.json` |
| API | `OdinApi` | FastAPI service on port 8977 serving the live state as JSON |

Base URLs: LAN `http://192.168.1.211:8977` · Tailscale
`http://100.74.111.86:8977` · on QUENCH `http://127.0.0.1:8977`.
The API root serves the God's-eye page. Key endpoints: `/health`,
`/status`, `/sun`, `/zones`, `/flares`, `/usgs`, `/predictions`,
`/score`. Full reference: [docs/API.md](docs/API.md). Day-to-day
running: [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Scoring — the honest number

Scored under the dataset's own rules (flare-first; a hit needs M5+ and a
landing inside lag ±60 minutes), the model scores **2 hits out of 10**
logged M5.0+ quakes — 20%. Both hits are the NZ Hikurangi pair of
2026-11-26. Most misses are structural: 7 of 10 quakes landed hours
after their last density crossing, outside every lag window the model
can produce, but inside the 42-day storage hold — which points at
saturation-gated release as the first tuning knob. The full per-quake
table, sensitivity analysis, and knob-by-knob observations are in
[docs/SCORING.md](docs/SCORING.md). The number is published because the
scoring loop exists to move it with evidence, not by feel.

## Project status

- **Build:** complete. Model core fixed and covered by 31 passing unit
  tests; engine, live USGS integration, monitor service, API, and
  God's-eye interface all running live on QUENCH (2026-12-03).
- **Certification:** CertForge run `cert_cb6b10983c0e312b2642d8fd84e99d39fe368107`
  completed with a signed, independently verified verdict — 11 of 12
  mandatory rules passed, including the 31-test journey in the pinned
  sandbox. Release verdict: **NOT_READY**, on one ground only: the
  release-strict policy requires a signed production end-to-end
  attestation from a live production deployment, and none has been
  collected yet. Verdict expires 2026-12-11.
- **SDK capabilities:** Twelve Echo SDK capabilities are registered
  under `echo.odin.*` (registration report
  `odin-sdk-caps-report-2026-12-03.md`). Ten are active — health,
  status, sun, zones, zone, flares, usgs, predictions, score,
  monitor_status — all read-only under the family scope `odin.read`;
  Bob approved the `odin.read` grant and it is being applied.
  `echo.odin.engine_run` is registered deprecated as planned-not-wired
  (the API has no run endpoint yet), and `echo.odin.godseye` points at
  the live God's Eye View below.
- **God's Eye View:** The external God's Eye View globe application is
  live on QUENCH (scheduled task `GodsEyeView`, port 4173; Tailscale
  `http://100.74.111.86:4173`, LAN `http://192.168.1.211:4173`) with the
  Odin data pack installed in its `public/scene-assets/odin/` folder.
  Odin's own God's-eye page also remains live at the API root.
- **Roadmap:** saturation-gated release tuning (the knob the record
  points at); pinning the Thor meridian and the Antarctic junction
  point (currently unset by design — no coordinates invented);
  production deployment and attestation, then re-submission of the
  certified commit for PRODUCTION_READY.

## File map

| File | Role |
|---|---|
| `odin_scpm_0_yrhk.py` | Jason Bell's original model — frozen, untouched |
| `odin_scpm.py` | Fixed model core (verdict step codes, graded leak, base_constant fix) |
| `test_odin_scpm.py` | 31 unit tests for the fixed core |
| `odin_feeds.py` | Live feed wrapper — GOES, RTSW solar wind, Kp, Open-Meteo saturation, USGS |
| `odin_engine.py` | Resident prediction engine (`once` and `serve` modes) |
| `odin_usgs.py` | Live USGS integration and the prediction ledger |
| `odin_state.py` | Writes `odin-state.json` in the shared contract shape |
| `odin_score.py` | Scoring loop against the historical record |
| `odin_monitor.py` | Monitor service — ticks, alerts, state writes |
| `odin_api.py` | HTTP API (FastAPI, port 8977) |
| `odin-gods-eye.html` | God's-eye interface, served at the API root |
| `odin-api.json` | Machine-readable API descriptor for other AIs |
| `README-API.md` | Plain-language API guide |
| `odin-data-2026-12-03.md` | Staged historical dataset (Jason Bell's record) |
| `score-report-2026-12-03.md` | Scoring report generated by the loop |
| `CREDITS.md` | Full credits |
| `docs/` | Theory, architecture, API, scoring, operations |

Note: the certified repository snapshot is commit
`de9911fb7e4668c71c1071a9ef42fdce6ffe320f`. The live QUENCH deployment
additionally runs `odin_usgs.py`, `odin_state.py`, `odin_monitor.py`,
and `odin_api.py`, which were built after that snapshot.

## Documentation

- [docs/THEORY.md](docs/THEORY.md) — the model, layer by layer
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — components, data flow, state contract
- [docs/API.md](docs/API.md) — full endpoint reference
- [docs/SCORING.md](docs/SCORING.md) — rules, results, sensitivity, tuning observations
- [docs/OPERATIONS.md](docs/OPERATIONS.md) — running the system day to day

## License

No license is recorded for this project. Licensing is the owner's to
set; nothing in this repository should be read as granting one.
