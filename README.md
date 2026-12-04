# echo-odin — Odin Solar-Capacitor Projection Model (SCPM)

Bob's flare-quake build, enhanced 2026-12-03 from Jason's original
`odin_scpm_0_yrhk.py`:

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

Certification journey: `python -B scripts/certforge_journey.py`
runs the unit suite and exits nonzero on any failure.
