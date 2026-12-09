# Erratum: GOES flare classes were one class too high

**Finding F1 in `docs/ACCURACY_RESEARCH.md` (PR #14).**

NOAA classes a flare by its peak 0.1–0.8 nm X-ray flux:

| Class | Peak flux |
|---|---|
| C1.0 | 1e-6 W/m² |
| M1.0 | 1e-5 W/m² |
| X1.0 | 1e-4 W/m² |

Two places treated 1e-6 W/m² as "M1.0":

- `flare_charge_units(m1_flux=1e-6)` in `odin_scpm.py`;
- the hand-logged dataset `odin-data-2026-12-03.md`, section 1 ("Solar flares, M-class and up").

Both are one class too high. The logged fluxes are right. The live feed (`odin_feeds.py`) already uses the NOAA scale.

## What this branch changes

| Change | Effect |
|---|---|
| `odin_scpm.flare_charge_units` now divides by `m1_flux=1e-5` | Every `charge_units` and `load` value becomes one tenth of its old value. This is a pure rescale: zone ranking and relative loads are unchanged. |
| `docs/THEORY.md` | The flare-charge definition now gives the NOAA scale. |
| `test_odin_scpm.py` | Known answers: M1.0 = 1.0, M9.8 = 9.8, X1.1 = 11.0, C1.0 = 0.1. Also two dataset fluxes checked against the GOES-19 L2 summaries, and a check that the rescale keeps order. |

What is **not** changed, and why:

- **Jason's frozen original** `odin_scpm_0_yrhk.py`. It is kept as written.
- **The dataset file.** It is Jason's record and is treated as data. The corrected classes are below.
- **Alarm windows.**
  - Charging depends only on density.
  - The flare leg feeds `load`, which the engine reports and sorts by, but never thresholds.
  - The B1 harness score for the unchanged model is therefore not expected to move. Rerun `python -m odin_scoring.run_b1` after merging to record that.

## Corrected classes for the dataset's 26 flares

- **Rows with a logged flux (18).** The NOAA class comes from the flux.
- **Rows without a flux (8).** The class is inferred: the label is moved down one letter, the same shift every row with a flux shows. These are marked "inferred".
- **Checked against GOES-19.** Six rows were checked against the GOES-19 L2 science flare summaries and all agree (research §3.1): 12-02 14:58 M1.1, 09:24 C2.6, 17:01 C1.6, 22:16 C2.9, 12-03 07:19 C3.1, 09:20 C9.0. The GOES-19 values come from its own peak-time fluxes.

| Start (UTC) | Logged label | Logged peak flux (W/m²) | NOAA class |
|---|---|---|---|
| 2026-11-27 04:23 | M2.2 | — | C2.2 (inferred) |
| 2026-12-01 02:53 | M1.1 | — | C1.1 (inferred) |
| 2026-12-01 05:23 | M1.0 | 1.029e-06 | C1.0 |
| 2026-12-02 01:29 | M1.2 | 1.201e-06 | C1.2 |
| 2026-12-02 02:30 | M1.0 | 1.040e-06 | C1.0 |
| 2026-12-02 03:35 | M1.1 | — | C1.1 (inferred) |
| 2026-12-02 05:04 | M9.8 | 9.804e-06 | C9.8 |
| 2026-12-02 05:52 | M1.0 | 1.039e-06 | C1.0 |
| 2026-12-02 07:24 | M1.0 | — | C1.0 (inferred) |
| 2026-12-02 08:44 | M1.3 | — | C1.3 (inferred) |
| 2026-12-02 09:24 | M2.6 | 2.60e-06 | C2.6 |
| 2026-12-02 13:20 | M1.0 | 1.028e-06 | C1.0 |
| 2026-12-02 14:58 | X1.1 | 1.129e-05 | M1.1 |
| 2026-12-02 16:05 | M1.0 | — | C1.0 (inferred) |
| 2026-12-02 17:01 | M1.6 | 1.62e-06 | C1.6 |
| 2026-12-02 18:33 | M1.1 | 1.13e-06 | C1.1 |
| 2026-12-02 20:31 | M1.9 | — | C1.9 (inferred) |
| 2026-12-02 21:21 | M1.9 | 1.904e-06 | C1.9 |
| 2026-12-02 22:16 | M2.8 | 2.79e-06 | C2.8 |
| 2026-12-02 23:05 | M1.1 | 1.051e-06 | C1.1 |
| 2026-12-03 07:19 | M3.1 | 3.089e-06 | C3.1 |
| 2026-12-03 09:03 | M1.0 | 1.032e-06 | C1.0 |
| 2026-12-03 09:20 | M8.9 | 8.907e-06 | C8.9 |
| 2026-12-03 10:06 | M1.5 | 1.455e-06 | C1.5 |
| 2026-12-03 10:47 | M1.0 | 1.015e-06 | C1.0 |
| 2026-12-03 19:46 | M1.1 | 1.060e-06 | C1.1 |

## What the correction means

- **One M-class flare, not 26.** Of the 26 flares, one (2026-12-02 14:58) is M-class; the other 25 are C-class.
- **Other statements.** Every "M-class" or "X-class" statement in the dataset and in `docs/SCORING.md` means NOAA C-class or M-class respectively.
- **Flare-first.** Under the NOAA scale, flare-first selects much less than it appeared to: GOES-19 logged 13 flares of C1.0 or above on 2026-12-02 alone. Testing the gate on and off is plan P3 (B3), scored with the B1 harness.

**Landing order.** This lands only after the unchanged model's B1 score is on record (`docs/SCORING_B1.md`, harness PR), so any later score change is attributable.
