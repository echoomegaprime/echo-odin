# Odin SCPM — Solar-Capacitor Projection Model

Odin SCPM is a solar flare / solar wind charging model of earthquake
prediction. It treats the ground as a dry capacitor: solar wind density
charges zones along the Odin axis corridor, charge is stored in the ground
for up to 42 days, and release is predicted from saturation, ground
absorption, and flare timing. Every prediction is scored against live USGS
earthquake data by the built-in scoring loop, so the model's accuracy is
measured, not assumed.

## Credits

**Jason — Coding Innovator and Designer.** Jason authored the original
Odin SCPM model (`odin_scpm_0_yrhk.py`) and the theory it implements.

**Echo — Builder and Finisher.** Echo built out and finished the program:
the fixed model core, the resident prediction engine, the scoring loop,
the live feeds, the monitor service, the API, and the God's-eye interface.

See `CREDITS.md` for the full credits.

## Contents

- `odin_scpm_0_yrhk.py` — Jason's original model, frozen and untouched
- `odin_scpm.py` — fixed model core (base_constant flows through the
  ground path, wet-release cliff at saturation 0.8 by design with a
  graded leak below it, verdict discipline, separate Odin and Thor axes)
- `test_odin_scpm.py` — 31 unit tests for the fixed core
- `odin_engine.py` — resident prediction engine
- `odin_score.py` — scoring loop against the historical record
- `odin_feeds.py` — live feed wrapper (GOES, RTSW solar wind, Kp,
  Open-Meteo saturation, USGS)
- `odin-gods-eye.html` — God's-eye interface
- `score-report-2026-12-03.md` — scoring report
- `core-build-report-2026-12-03.md`, `gui-build-report-2026-12-03.md`,
  `feeds-wrapper-report-2026-12-03.md` — build reports
- `odin-data-2026-12-03.md` — staged historical dataset (Jason's record)

## How to run

- Tests: `python -m pytest test_odin_scpm.py` (31 tests), or the
  certification journey `python -B scripts/certforge_journey.py`, which
  runs the unit suite and exits nonzero on any failure.
- Model demo: `python odin_scpm.py` runs the model's built-in demo case.
- Engine: `python odin_engine.py` runs the prediction engine against the
  live feeds; `python odin_score.py` re-runs the scoring loop against
  the staged historical record.
- Live deployment (QUENCH build folder): the monitor service ticks every
  5 minutes writing live state, and the API serves it on port 8977
  (`/status`, `/sun`, `/zones`, `/flares`, `/usgs`,
  `/predictions`, `/score`); the API root serves the God's-eye page
  (`odin-gods-eye.html`).
