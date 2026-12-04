# Odin-SCPM — Lyra's panel analysis (2026-12-03)

Panel seat: Lyra. File reviewed in full: odin_scpm_0_yrhk.py (17,072 bytes).

## Strengths

1. **Layered, additive architecture.** Frozen v1 core, then ground extension, capacitor storage, wet release, prediction layer, saturation forecast — each layer added without touching the layers below, with dated headers and Jason's reasoning preserved in comments. Provenance is excellent: you can see why every piece exists.
2. **Honest None discipline.** Missing data returns None everywhere instead of invented numbers. The model says "no data" rather than faking a value, and the dissipating branch of predict_zone_release still returns a full structured dict.
3. **Pure functions, no hidden state.** Everything is a pure function of its inputs except the log writer. Easy to test, easy to reason about, no globals.
4. **The geometry is right.** Deviation wraps correctly at 180 degrees; the antipodal pair math is correct.
5. **Presentation is separated from computation.** format_prediction and format_forecast_warning turn dicts into plain words without contaminating the math.
6. **Thresholds are named parameters with defaults**, not buried magic numbers — 1450, 0.8, 42 days, the refs — all visible and tunable, which matches the "Jason corrects the numbers" workflow.

## Weaknesses

### Actual bugs
1. **ground_adjusted_lag drops its own base_constant.** It accepts base_constant=1450 but calls calculate_charging_speed(solar_density) without passing it. A caller who tunes the constant gets 1450 anyway, silently. One-line fix.
2. **ground_adjusted_verdict parses its own label strings** ("Direct" in verdict) to recover the step. If anyone edits the label wording, the logic silently breaks. Return a step code alongside the label instead.
3. **The __main__ demo hardcodes the antipode labels** as degrees S and E. Correct for the demo target, wrong in general — the formatting assumes the signs instead of deriving them.

### Logic and modelling gaps
4. **A ground upgrade can make the label lie about geometry.** A zone 90 degrees off-axis with absorption at or above 1.0 comes back labelled "Grid Match: Within 10-Degree Geometric Limit" — a geometric claim that is false. The ground effect may be Jason's theory, but the output should show the geometric verdict and the ground-adjusted verdict as two separate lines, not overwrite one with the other's language.
5. **Wet release is binary despite its own docstring.** The theory says a little wet leaks slow, wetter leaks faster — but the code has only "leak" below 0.8 and "full" at or above it. A zone at 0.79 saturation is treated exactly like one at 0.05. The leak needs a rate or a released fraction graded by saturation.
6. **Ranking cannot tell "unknown" from "zero."** predict_activity sorts a None load as 0.0, and the dissipating branch hard-codes load 0.0 even when the flare charge is known and large. A strong flare on a calm wind ranks identically to no flare at all.
7. **forecast_release_window conflates two different answers.** (None, "leak") means both "no forecast data supplied" and "forecast supplied, never crosses." Those need different returns — one is ignorance, the other is an all-clear.
8. **Linear scales on logarithmic quantities.** Polar share is linear in Kp, which is a quasi-logarithmic index; load is linear in X-ray flux, where flare classes step by factors of ten. Both are flagged as first-pass, but they are the two biggest levers in the prediction layer, and at Kp 9 the linear share hits exactly zero — the poles absorb nothing at all — which is a strong claim baked into a default.
9. **No input range validation.** Saturation outside 0 to 1 is accepted silently; latitude and longitude are never range-checked; the deviation wrap assumes longitude within one revolution of the meridian.
10. **Dead code.** charge_still_stored is defined and never used by the prediction layer. Either wire it into the forecast (it is the natural "is the banked charge still there" check) or mark it as a library function on purpose.

### The biggest weakness
11. **There is no scoring loop.** Every constant in the model — 1450, the conductivity and telluric refs, 42 days, the 0.8 threshold, the Kp step — is a first pass waiting for Jason to correct it, but nothing in the code ever compares a prediction against what actually happened. The run logger already timestamps predictions; the missing piece is a backtest that pulls the USGS catalog for the window after each logged prediction and scores hit or miss per zone. Without that, the numbers can never be corrected by evidence — only by feel. That harness is the single highest-value enhancement.

### Minor
12. Unused imports (math, os). The stale comment "Threshold 28.4 -> 10" above a check that uses 10 — the history is in the comment but reads as a contradiction. save_model_run_to_file appends with no locking; fine locally, worth knowing.

## Enhancements I would make (in order)
1. Fix the base_constant pass-through.
2. Verdicts carry a machine step code; labels are generated from the code, never parsed.
3. Output shows geometric verdict and ground-adjusted verdict separately.
4. Graded wet release: leak fraction per hour proportional to saturation below threshold.
5. Ranking distinguishes unknown load from zero load; dissipating zones keep their charge figure visible.
6. forecast_release_window returns a distinct no-data result.
7. Input validation: clamp saturation to 0–1, range-check lat/lon, reject Kp outside 0–9.
8. A backtest harness scoring logged predictions against the USGS catalog — this is what turns Jason's corrections into calibration.
9. A small test suite locking v1 behaviour before any further layers are added.

— Lyra
