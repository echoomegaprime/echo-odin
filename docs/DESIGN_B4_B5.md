# Design: B4 (speed-based delay) and B5 (geomagnetic drivers)

**Status: designs only. Neither has been run.** Both are scored with the B1 harness (`odin_scoring/`, rules in `docs/PREREG_B1_B2.md`), on the B2-cleaned inputs. The model in `odin_scpm.py` is not changed. Each arm is a separate alarm generator that the harness scores beside the unchanged rule.

Background and sources are in `docs/ACCURACY_RESEARCH.md` (PR #14):

- findings F3, F4 and F6;
- plans P4 and P5.

## 0. Order of runs and attribution

Each step changes one thing, so every score difference has one cause.

1. **B1 baseline** for the unchanged model, recorded in `results/b1/` and `docs/SCORING_B1.md`.
2. **Input-error fixes** on their own branches: the GOES class scale and the telluric reference. Then the B1 harness is rerun. Neither fix changes an alarm window with the engine's current inputs (section 5 of `SCORING_B1.md`), so the expected change is zero. The rerun records that.
3. **B2 input hygiene**, recorded in `results/b2/`.
4. **B4**, which changes only the delay.
5. **B5**, which changes only the trigger.

## 1. What B2 means for B4 and B5

On the cleaned record of the active spacecraft, SOLAR-1 never had a sustained 15-minute median at or above 10 between 2026-11-20 21:00 and 2026-12-09 07:00. So no arm that keeps the density ≥ 10 trigger fires in period D (Jason's dataset) or period L (the live ledger).

The consequences:

- B4 and the density arm of B5 can be tested only on the 12-month archive (stage 3).
- In periods D and L they are reported as "no alarms, untestable". They are not scored as zero skill.

## 2. Shared rules (both designs)

- **Targets, zones, bins and references.** Exactly as in B1: five zones, 500 km radius, Mc floors, 60-minute bins, Poisson and temporal ETAS references fitted on the training window.
- **Archive period.** For stage 3 the references are refitted with the training window moved to end at the archive start. The archive is never in its own training data.
- **Alarm window.** For a trigger at minute t with delay L, the window is [t + L − 60 min, t + L + 60 min], clipped at t.
  - Prospective windows only.
  - Back-to-back triggers merge, as in B1.
- **Probability wrapper.** As in B1: λ = λ_ETAS · (1 + (G − 1) f).
  - The gain G of each new arm is fitted by maximum likelihood on the calibration half of the archive (2025-12-05 → 2026-06-04).
  - It is then frozen and scored on the evaluation half (2026-06-05 → 2026-12-04) and on any live period.
  - For the unchanged rule, G_prereg = 0.848 is kept, as in B1.
- **Headline.** Information gain (IG) per earthquake over ETAS (Rhoades et al. 2011), with a paired t-test, pooled over zones, on full targets. Also reported:
  - declustered and M5+ target sets;
  - the Molchan point with its binomial p;
  - the Bernoulli log-likelihood.
- **Inputs.**
  - B2-cleaned active-spacecraft solar wind: SOLAR-1 from 2026-06-30, DSCOVR before that.
  - The same validity rules (sweep or record validity, Hampel ±7 min with k = 3, 15-minute median from ≥ 8 valid minutes).
  - DSCOVR comes from the NCEI f1m/m1m files, using quality 0 only. Its documentation is read before use.
- **Instrument offset.** DSCOVR and SOLAR-1 read density differently. The Dec 5 12-month backtest found medians of 6.6 and 3.2 per cm³. Every density-based result is therefore reported split at 2026-06-30, as well as pooled.
- **Reproducibility.**
  - Every download goes through `catalog.Cache`, with its URL, retrieval time and SHA-256 in the manifest.
  - The Dec 5 backtest's script and inputs are not in this repository. Stage 3 rebuilds its inputs through the cache rather than copying them.
- **Docs first.** Before any arm uses a product, its current documentation is read and cited in the run's manifest note. These products are:
  - SOLAR-1 magnetometer L2;
  - DSCOVR f1m/m1m;
  - GFZ or SWPC Kp;
  - INTERMAGNET 1-minute data;
  - the SWPC geoelectric field.

  If a product has no archive for a period, that arm is reported "untestable for that period". No substitute is used.

## 3. B4: speed-based L1 delay

**Change (in the arm only).** Replace the lag `1450 / density` with the solar-wind travel time from L1:

  L = D / v, where D = 1.5 × 10⁶ km (nominal L1 distance) and v is the 15-minute median of valid proton speed at the trigger minute.

Examples: 83 min at 300 km/s, 62.5 min at 400 km/s, 31 min at 800 km/s. The trigger stays density ≥ 10 (sustained, B2-cleaned), so only the delay differs from the unchanged rule.

**One optional ground delay δ.** The pre-registered grid is δ ∈ {0, 30, 60, 120} min, and the lag becomes L = D/v + δ.

- δ is chosen by the best Bernoulli log-likelihood over ETAS on the calibration half only.
- It is then frozen.
- δ = 0 is the default arm. The fitted δ is a second arm and is labelled as fitted.

**Code to add, tests first.** `odin_scoring/arms.py`:

- `l1_lag_minutes(v_km_s, d_km=1.5e6)`. Known-answer tests: 400 km/s gives 62.5 min; 300 km/s gives 83.33 min; v ≤ 0 or NaN gives None.
- `windows_from_triggers(triggers, lag_fn, zones, tolerance_min=60, prospective=True)`. This returns `wrapper.Window` objects so `harness.score_period` scores them unchanged. Test: one trigger at t with lag 62.5 gives the window [t + 2.5, t + 122.5]; with lag 30 the clipped window is [t, t + 90].

**Run plan.**

| Stage | Command (once `run_b4.py` exists) | Data | What is reported |
|---|---|---|---|
| 1 | `python -m odin_scoring.run_b4 --stage 1` | The 10 dataset quakes, the as-logged density, and the SOLAR-1 L2 speed at each logged crossing minute | For each quake: old lag, new lag, and how far the window moves. Descriptive only, no test. |
| 2 | `python -m odin_scoring.run_b4 --stage 2` | Periods D and L, B2-cleaned | "No sustained crossings, untestable" (section 1). It is rerun if the live ledger later gains SOLAR-1 crossings. |
| 3 | `python -m odin_scoring.run_b4 --stage 3 --archive 2025-12-05:2026-12-05` | NOAA L1: DSCOVR to 2026-06-29, then SOLAR-1, B2-cleaned. ComCat for the same year. | The full B1 scoreboard for the density lag and the speed lag (δ = 0 and fitted δ). Reported for the evaluation half and for the whole year, split at 2026-06-30. |

**Success criterion (from P4).**

- The speed lag replaces `1450 / density` if it matches or beats it on IG over ETAS. The paired IG of speed over density, on the same targets, is reported with its t-test.
- If neither lag beats ETAS (IG > 0 with p < 0.05), both are reported as no-skill, and the physically correct one (speed) is kept for later arms.

**Output.** `results/b4/` with the same files as `results/b1/`. Scoreboard rows are labelled `B4 speed lag (δ=0)`, `B4 speed lag (δ fitted=…)` and `B4 reference: density lag`.

## 4. B5: real geomagnetic drivers instead of density ≥ 10

**Arms.** Each arm sets "charging" from one driver. The trigger is evaluated on a 1-minute series with the B2 rules (15-minute median from ≥ 8 valid minutes), except Kp.

| Arm | Trigger | Delay L | Zones |
|---|---|---|---|
| a | density ≥ 10 (the current rule, B2-cleaned) | the B4 winner | all 5 |
| b | Newell coupling dΦ/dt = v^(4/3) · B_T^(2/3) · sin^(8/3)(θ/2) above its 90th percentile (Newell et al. 2007). B_T = √(B_y² + B_z²) in GSM; θ = atan2(B_y, B_z). | the B4 winner (measured at L1) | all 5 |
| c | Kp ≥ 4. Issue time is the end of the 3-hour Kp interval, so the reading exists when it is used. | 0 (measured at Earth) | all 5 |
| d | local dB/dt: 1-minute \|ΔB_H\| at the nearest INTERMAGNET observatory above its 95th percentile | 0 | Zones with an observatory within 1000 km. The observatory is picked by great-circle distance from the published station list at run time, with the code and distance recorded. Other zones are reported "no data". |
| e | SWPC geoelectric field (Empirical EMTF 3D) at the zone's grid point above its 95th percentile | 0 | California target and Midland only. The offshore zones are outside the product and reported "no data". |

**Rules for the arms.**

- **Percentile thresholds** are computed on the 12 months before the scored window, from the same record. They are never computed on the scored data.
- **Zero-delay arms.** A delay of 0 with the B1 tolerance gives the window [t, t + 60 min] after clipping.
- **Comparability.** All arms use the same G-fitting rule (section 2), so they are compared on equal terms.

**Code to add, tests first.** In `odin_scoring/arms.py`:

- `newell_coupling(v, by_gsm, bz_gsm)`:
  - θ = 180° (B_z = −B_T, B_y = 0) at v = 400, B_T = 5 gives 400^(4/3) · 5^(2/3) · 1;
  - θ = 0 gives 0;
  - θ = 90° gives sin^(8/3)(45°) times the θ = 180° value.
- `percentile_threshold(series, q, start, end)`: NaN-aware, and the window is checked against the scored period so the two cannot overlap.
- `kp_triggers(rows, threshold=4)`: the issue time is the interval end.
- `dbdt_series(h_minutes)`: missing minutes stay NaN, with no interpolation.

**Run plan.**

| Stage | Command (once `run_b5.py` exists) | Data | What is reported |
|---|---|---|---|
| 1 | `python -m odin_scoring.run_b5 --stage 1 --arms a,b,c,d,e` | 2026-12-01 → 2026-12-04 watch history | Which arms fire, and when. P5 expects almost none: Kp stayed 0–2. |
| 2 | `python -m odin_scoring.run_b5 --stage 2 --arms a,b,c,d,e` | Periods D and L | The scoreboard per arm. Arms with no alarms are reported "no alarms". |
| 3 | `python -m odin_scoring.run_b5 --stage 3 --arms a,b,c,d,e --archive 2025-12-05:2026-12-05` | The 12-month archive, with the arm-specific products above | The scoreboard per arm, split at 2026-06-30 for arms that use the spacecraft. |

**Success criterion (from P5).** An arm replaces density ≥ 10 only if both of these hold:

- IG over ETAS is greater than 0 with p < 0.01 on the evaluation half. This is Bonferroni for five arms at a family-wise 0.05.
- The Molchan binomial p is below 0.01.

Every arm is reported whatever the outcome.

**Output.** `results/b5/`, with one scoreboard row per arm and stage.

## 5. Not covered here

- **B3**, the flare-first gate on and off, is plan P3.
- **B6**, real ground inputs, is plan P6.

Both use the same harness, and each gets its own design and pre-registration before it runs.
