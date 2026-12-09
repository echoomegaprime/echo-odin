# OdinThor accuracy research: an evidence-graded review

Date: 2026-12-09. Scope: the five-part research order (Bob, relayed by Lyra, ESH ref `6c9cee4abc0e4f53`).
Status: research and documentation only. No model parameter, rule, feed or deployment was changed.
Repository state reviewed: `main` at `e3eaa74` (merge of PR #10). The live runtime was read, never modified.

How to read this document. Every finding carries one of four grades:

| Grade | Meaning |
|---|---|
| **Established** | Agency definition, direct measurement, or settled peer-reviewed physics. Reproducible. |
| **Supported** | Peer-reviewed evidence with replication or sound physics, but the size or conditions are still debated. |
| **Speculative** | Proposed in the literature or by the model, but retrospective only, unreplicated, or without a working mechanism. Not refuted. |
| **Debunked** | Tested and failed, or contradicted by established physics or measurement by orders of magnitude. |

Sources are numbered `[R#]` and listed with a DOI or URL at the end. Numbers marked "computed here" were derived for this review from public data (USGS ComCat, NOAA SWPC, NOAA NCEI) with the exact queries given in section 10. That makes them reproducible.

---

## 0. Executive summary

### The honest accuracy finding

**">98% accuracy" cannot be reached with the model's current inputs. As a metric, it would also be meaningless.**

1. **"Accuracy" is the wrong scoreboard number for rare events.**
   - Within 500 km of the California target, an M5+ earthquake falls in any given 2-hour window about 0.11% of the time (computed here, 10-year USGS catalogue).
   - A model that always says "no M5 in this window" is therefore "right" 99.9% of the time while knowing nothing.
   - Any accuracy figure above 98% is reachable this way, and it would tell Bob nothing.
2. **Deterministic short-term prediction has never been achieved.** No method predicts time, place and magnitude at anything close to 98%.
   - USGS states that no scientist has ever predicted a major earthquake [R6].
   - The International Commission on Earthquake Forecasting (ICEF) reached the same conclusion [R40].
   - The best operational short-term forecasts are probabilistic and come from earthquake clustering (Omori/ETAS) [R30–R33]. They raise probabilities by large factors over long-term rates, but absolute probabilities for damaging events stay low [R40].
3. **The current model shows no skill above chance on its own data.**
   - Forward 12-month backtest (NOAA L1 density): 15 of 536 charging events had a zone M5+ inside the window. About 17.7 were expected by chance (computed here from that backtest's own counts).
   - The ACE-density variant: 2 observed against about 5.5 expected.
   - The only live-ledger "hit" is an M1.6 at The Geysers. An M1.6+ event falls within 500 km of the California target in about 68% of all 2-hour windows (computed here). That hit rests on a single one-tick density reading of about 114 between ticks of 1.09 and 0.83.
4. **Most of the model's physical mechanism conflicts with established physics** (section 6). Three examples:
   - The 42-day "capacitor" would need σ ≈ 2.4×10⁻¹⁷ S/m. That is about 4×10¹⁰ times more insulating than very dry crystalline rock (1e-6 S/m) and about 4×10¹⁴ times more than average crust (0.01 S/m) (section 4.5, computed here).
   - The lag is keyed to the wrong solar-wind variable.
   - The electromagnetic stresses involved are about 8 to 9 orders of magnitude below tidal stresses, and tidal stresses themselves only nudge earthquake rates by small amounts [R26–R28].

### What would have to be true to get closer

1. **A causal precursor with high signal-to-noise must exist and be measurable before events.** No solar or geomagnetic observable has been shown to carry one (section 5.6).
2. **The target must be fixed in advance.** That means a magnitude at or above catalogue completeness, a region, and a time window. Moving targets ("any magnitude, 500 km") guarantee hits.
3. **The forecast must be probabilistic and prospective,** and it must beat ETAS, not just a random-days Poisson null, under CSEP-style scoring [R37–R39].
4. **Enough independent events must be tested.**
   - Suppose the alarm covers 5% of space-time and catches 20% of target events. Test it with a one-sided exact binomial test against the 5% alarm fraction (computed here):
     - An observed 20% catch first reaches p < 0.01 at **25** declustered target events (5 of 25 hits, p ≈ 0.007). At 16 events, a 20% catch is 3 hits, with p ≈ 0.043.
     - 25 is the bare minimum. For an 80% chance of reaching p < 0.01 when the true catch rate is 20%, about **50** events are needed. Power first passes 0.8 at 44 events but dips to 0.79 at 49; from 50 to 200 events (checked) it stays at 0.81 or above.
   - For California-target M5+ alone (48 in ten years, about 4.8 per year; section 5.1), that is about 5 years of live testing for 25 events and about 10 years for 50.
   - Using M5+ across the five zones (about 100 per year) or M4+ in California (about 36 per year), 25 events take about 3 or 8 months, and 50 events about 6 or 16 months. These rates come from the section 5.1 table, which is not declustered. Declustering lowers them, so the real times are longer.

The realistic and honest goal is to **demonstrate any statistically significant information gain over ETAS** in a prospective, pre-registered test. That number, not a percentage, should go on the scoreboard.

### Top graded findings (detail in section 6)

1. **The 42-day charge "capacitor" is Debunked.**
   - Free charge in rock relaxes in τ = ε/σ: about 9 ns at 0.01 S/m, and under 0.1 ms even for very dry crust.
   - Holding charge for 42 days needs σ ≈ 2.4×10⁻¹⁷ S/m, which is insulator territory.
   - What can persist for weeks in the crust is pore pressure. That is a hydrological mechanism, not an electrical one [R24, R25].
2. **lag = 1450/density is Debunked as physics.**
   - The solar-wind delay from L1 to Earth is set by speed: about 1.5 million km ÷ v, or 31–83 minutes for 800–300 km/s [R2].
   - Geomagnetic driving is controlled by the southward magnetic field and the speed (Dungey reconnection, Newell coupling), not by density [R9, R10].
   - Flare X-rays have no propagation lag at all [R1].
3. **Two input scales are off by large factors (Established).**
   - **Telluric reference:** the code labels 100 mV/km "quiet-day typical". The live NOAA 3-D geoelectric map read for this review shows a CONUS median of 1.1–1.8 mV/km and 2.9 mV/km at the California target [R3].
   - **Flare units:** the Dec 3 dataset and `flare_charge_units` label fluxes one GOES class too high. For example, 1.129e-05 W/m² is called "X1.1", but NOAA and the GOES-19 science data both call it M1.1 [R1, R4]. The live feed uses the correct NOAA scale, so the code and its own feed disagree by a factor of 10.
4. **Solar–seismic correlations are Speculative and contested.**
   - The positive claims are retrospective: Marchitelli 2020, Chen 2020, Novikov 2020.
   - Independent and mainstream tests find no significant effect: Love & Thomas 2013, Akhoondzadeh & De Santis 2022, and Chen 2025 against random series.
   - The most-cited flare case (the X9.3 flare of 2017-09-06, "+68% global M4+") turns into a 14% decrease once the Chiapas M8.2 aftershocks are removed (computed here).
   - Lab thresholds for electrical triggering sit 7–8 orders of magnitude above natural current densities [R45].
5. **The headline evidence for the release knobs is a base-rate artefact (Established, computed here).**
   - "Inside the 42-day hold" is guaranteed by background seismicity: P(≥1 M5+ in 42 days) is 99.7% at Vanuatu, 95% at Japan Izu/Bonin and 87% at NZ Hikurangi.
   - The Odin (−120.5°) and Thor (+29.5°) ±10° meridian bands hold only 0.37–0.38 times the share of global M5+ that a uniform spread would give.

### Top three backtests (detail in section 9)

1. **B1, scoring harness and baseline.** Rescore the unchanged model with five additions:
   - a magnitude-of-completeness floor;
   - declustering;
   - Poisson and ETAS null models;
   - Molchan / log-likelihood metrics;
   - a continuous probability output.

   Run it on Jason's dataset, then the live ledger. Every other change is judged against this baseline.
2. **B2, density hygiene.** Use the SWPC "active" spacecraft only and reject spikes. Re-run every historical "hit" and see how many survive.
3. **B4/B5, the driver.** Compare the speed-based L1 delay and real geomagnetic drivers (Kp, local dB/dt, the SWPC geoelectric field, Newell coupling) against `1450/density` with a density threshold of 10, all scored under B1.

---

## 1. Method

- **Repository review.** Every tunable knob was traced to code (section 2).
- **Sources.** Literature came from Consensus, PubMed and Firecrawl research search. DOIs were verified with Crossref bibliographic search.
- **Official data.**
  - NOAA SWPC product pages and the live geoelectric JSON [R1–R3];
  - NOAA NCEI GOES-19 XRS L2 flare summaries [R4];
  - the USGS ComCat FDSN event service [R5];
  - the USGS FAQ [R6];
  - NERC TPL-007-4 [R7];
  - EarthScope MT [R8];
  - INTERMAGNET [R55].
- **Internal evidence, read-only:**
  - the live ledger `odin-live-ledger.jsonl` (426 rows, 2026-12-03T05:38Z to 2026-12-09T01:46Z);
  - `odin-monitor.log` and `odin-state.json`;
  - the 12-month backtest report `backtest-2026-12-05/odin-backtest-12m-2026-12-05.md`.
- **What was not done.** No backtest was run against changed parameters, which is outside this order. The script behind the 12-month backtest (`odin_backtest_12m.py`) and its CSVs were not found in the repository or the runtime folder, so its counts are quoted from the report.

---

## 2. Knob map: where each tunable lives

| Knob | Code location (`odin_scpm.py` unless noted) | What it does today |
|---|---|---|
| lag = 1450/density | `calculate_charging_speed(solar_density, base_constant=1450)`, lines 43–48 | Lag in minutes. Returns None below density 10. |
| density threshold 10 | same function, line 45 (`if solar_density < 10`); `odin_score.py` line 56 (`MAX_LAG_MIN = 1450/10 = 145`) | Below 10 the zone is "dissipating" and its load is forced to 0.0. |
| ground absorption (impedance) | `ground_absorption(telluric, conductivity, telluric_ref=100.0, conductivity_ref=0.01)`, lines 161–172 | (E/100 mV/km)·(σ/0.01 S/m). None when either input is missing. |
| ground-adjusted lag | `ground_adjusted_lag`, lines 175–189 | lag/(1+absorption). |
| ground verdict step | `verdict_codes`, lines 96–120; `ground_adjusted_verdict`, lines 192–208 | absorption ≥ 1.0 moves the verdict up one step; < 0.25 moves it down one step. **Direct clamp:** an upgrade that would give Direct is set back to Grid unless the geometric verdict is already Direct (lines 118–119). So ground can upgrade Ghost to Grid but never Grid to Direct: a zone at 5° with absorption 2.0 stays Grid. The `ground_adjusted_verdict` docstring (line 195) still says "Grid -> Direct"; the code does not do that. |
| 42-day hold | `capacitor_hold_days(..., max_hold_days=42.0)`, lines 220–232 | min(42, 42·0.01/σ) days. None without conductivity. |
| discharge window | `capacitor_discharge_window`, lines 235–244 | (lag, lag + hold·1440) minutes. |
| 0.8 cliff | `wet_release_mode(saturation, release_threshold=0.8)`, lines 272–285 | "full" at or above 0.8, otherwise "leak". |
| sub-threshold leak | `wet_leak_rate(..., max_leak_rate=0.5)`, lines 288–306 | 0.5·(sat/0.8)² per hour below the cliff. |
| saturation-gated forecast | `forecast_release_window`, lines 489–513; `odin_engine.py` lines 128–136 | Hours until the 24-hour saturation forecast crosses 0.8. |
| polar share (resonance / Kp proxy) | `polar_absorption_share(kp, base_share=0.9, kp_step=0.1)`, lines 324–336 | clamp(0.9 − 0.1·Kp). The ground share is 1 − polar. |
| flare units | `flare_charge_units(peak_flux, m1_flux=1e-6)`, lines 339–348 | flux / 1e-6. The docstring says "M1.0 = 1.0, X1.1 = 11.0". |
| zone load | `predict_zone_release`, lines 351–418 | charge · ground_share · (1+absorption). The saturation does not enter the load, lag or window. |
| release direction (axes) | `evaluate_extended_grid_deviation` (Odin −120.5), `axis_verdicts` (Thor +29.5), lines 50–158 | Direct ≤ 1.2°, Grid ≤ 10°, Ghost beyond. |
| scoring | `odin_score.py` lines 54–56 (`TOLERANCE_MIN=60`, `MIN_MAG=5.0`) | Hit = M5+ within lag ± 60 min of a crossing. The scorer applies "flare-first" to the charging event (docstring lines 8–11; check at lines 184–188): only a prior density crossing is required. It parses the flare column (line 144) and reports it, but the hit decision does not use it (section 3.1). |
| unscored: temperature | none | No temperature input exists anywhere. |

Three code facts that matter for accuracy:

- **The live engine never supplies ground inputs.** `odin_engine.py` `model_zones` passes only name, longitude and saturation. So absorption, hold and window are always None live, and **the 42-day hold has never run in production.**
- **Saturation is a label, not a computation.** In `predict_zone_release`, saturation only sets the reported `release` and `leak_rate_per_hour`. It changes neither the load, the lag nor the window. "Saturation-gated release" is not scored anywhere.
- **The sub-threshold leak cannot be reached at low density.** When density is below 10, the function returns before `wet_leak_rate` runs, with load 0.0. The Dec 8 California state (saturation about 0.70, density about 1.4) therefore produced no number to score (section 7).

---

## 3. Scope 1: solar input

### 3.1 Solar flares

- **Definition (Established).** NOAA classes flares by peak 0.1–0.8 nm X-ray flux from GOES: A 1e-8, B 1e-7, C 1e-6, M 1e-5, X 1e-4 W/m² [R1].
- **Effect (Established).** Flare radiation travels at the speed of light. It ionises the lower, sunlit ionosphere (the D-layer) and causes radio blackouts on the dayside [R1]. There is no propagation delay to model: the effect starts as the flare is observed.
- **The scale error (Established, computed here).** The Dec 3 dataset section "Solar flares, M-class and up" and `flare_charge_units(m1_flux=1e-6)` both treat 1e-6 W/m² as "M1.0". NOAA's definition puts that at C1.0. The GOES-19 L2 science flare summaries for 2026-12-02 and -03 [R4] confirm that the dataset fluxes are right and the labels are one class too high:

| Dataset row (label, flux) | GOES-19 L2 flare summary (peak time, class, flux) |
|---|---|
| 12-02 14:58Z "X1.1" 1.129e-05 | 12-02 15:08Z **M1.1** 1.148e-05 |
| 12-02 09:24Z "M2.6" 2.60e-06 | 12-02 09:50Z **C2.6** 2.622e-06 |
| 12-02 17:01Z "M1.6" 1.62e-06 | 12-02 17:20Z **C1.6** 1.684e-06 |
| 12-02 22:16Z "M2.8" 2.79e-06 | 12-02 22:21Z **C2.9** 2.973e-06 |
| 12-03 07:19Z "M3.1" 3.089e-06 | 12-03 07:27Z **C3.1** 3.114e-06 |
| 12-03 09:20Z "M8.9" 8.907e-06 | 12-03 09:25Z **C9.0** 9.050e-06 |

  - The live feed (`odin_feeds.py` line 183) uses the correct NOAA scale (`C: 1e-6, M: 1e-5`). The code docstring and the hand-logged dataset do not. Because load is linear in flux, relative loads are unaffected.
  - Every statement that says "M-class" or "X-class" in the dataset and in `THEORY.md` refers to NOAA C-class and M-class events.
  - Rows without a flux value cannot be checked from the table alone. Some dataset rows (for example 12-01 05:23Z) have no GOES-19 counterpart, which may reflect a different primary satellite or time convention.
- **Whether the flare-first gate is selective is not established (Unverified, computed here).**
  - On an active day it filters almost nothing. GOES-19 logged 13 flares of C1.0 or above on 2026-12-02 alone [R4], and under the dataset's scale every one of them counts as an "M-class" flare.
  - The dataset's own quake windows point the other way. For 6 of the 10 scored quakes (21–27 Nov), the quake table records no prior "M+" flare within 7 days (`odin-data-2026-12-03.md` lines 185–190). Those rows read "n/a" with a 7-day maximum between C5.4 and C6.5; line 185, for example, reads `n/a (C6.5 max 7d)`. The score report states the same count: "6 of 10 quakes had no M-class flare at all in the 7 days before them" (`score-report-2026-12-03.md` line 39). Both current hits, the 26 Nov NZ M5.2 and M5.0 (lines 187–188), are among the six.
  - The scale of that column is unconfirmed. It has no flux values. The dataset's flare list (its section 1) starts on 2026-11-27 and has no entry for the 11-28 "M3.9" that the quake table cites.
    - If the column uses the dataset's scale (one class high), those six windows had no NOAA C1+ flare. A gate that requires a prior flare would then remove all six, including both hits.
    - If it uses the NOAA scale, "C6.5" is a dataset "M6.5", and the gate passes all ten.
  - The rule is also ambiguous. The dataset states it as "a quake before its flare does not count" (line 208), which does not say what happens to a quake with no flare in the window.
  - The scorer applies neither reading. Its docstring applies flare-first "to the charging event" (`odin_score.py` lines 8–11), and its check only requires a prior density crossing (lines 184–188). It parses the flare column (line 144) and prints it as a "Flare leg, for the record" (lines 381–394), but the hit decision does not use it. So the published 2/10 was scored without a flare gate.
  - B3 fixes the column's scale and scores both readings.

### 3.2 Coronal mass ejections

- **Transit time (Established).** CMEs reach Earth in roughly 1–4 days. Empirical arrival models predict transit time from CME speed [R11].
- **Geoeffectiveness (Established).** A CME drives a storm only when its magnetic field has a sustained southward component at Earth [R9].
- **Consequence for the model.** None of these delays matches the model's 12–145 minute lag.

### 3.3 Solar-wind coupling

- **What drives geomagnetic activity (Established).** Energy enters the magnetosphere mainly through dayside reconnection with a southward interplanetary magnetic field, the Dungey cycle [R9].
- **Best predictor.** The best single predictor of activity is the Newell coupling function, dΦ/dt ∝ v^(4/3)·B_T^(2/3)·sin^(8/3)(θ/2). It contains speed and the field's clock angle; density enters only weakly [R10].
- **Where the energy goes (Established).** Magnetospheric energy is deposited in the thermosphere and ionosphere as Joule heating and particle precipitation, not in the ground [R12].
- **What reaches the ground** is the electric field induced by the changing magnetic field (section 4).
- **Grade for the model's trigger.** Using proton density ≥ 10 cm⁻³ as the switch for "charging" has no basis in coupling physics: **Debunked as the driver variable.** Density is still a valid input, for example for dynamic pressure and storm-sudden commencements.

### 3.4 Kp, Dst and polar cap absorption

- **Kp (Established).** Kp is a quasi-logarithmic 3-hour index of planetary magnetic disturbance [R13]. As Kp rises, the auroral oval and its strongest currents move equatorward.
- **The polar-share formula.** The model's idea that more energy reaches the ground at mid-latitudes as Kp rises is qualitatively right. The formula `0.9 − 0.1·Kp` is invented: no published relation splits energy into a polar share and a ground share this way. **Grade: the direction is Established; the formula is Speculative.**
- **Dst.** Dst tracks the ring current during storms. It is not used by the model.
- **Polar cap absorption (Established).**
  - Solar energetic protons (≥ 10 MeV) can cross the Sun–Earth distance in tens of minutes [R56].
  - Guided by field lines into the polar atmosphere, they ionise the bottom of the ionosphere and absorb HF radio [R56].
  - It is an ionospheric radio effect at high latitude. Nothing in it delivers energy to the ground at the five zones.

### 3.5 Energy that reaches the ground, and the delays

| Path | Delay to Earth | What arrives at the ground | Source |
|---|---|---|---|
| Flare X-ray / EUV | none (observed at 8.3 light-minutes) | Nothing directly. Dayside D-layer ionisation and radio blackout. | [R1] |
| Solar energetic protons | tens of minutes or less | Nothing at mid-latitudes. Polar cap HF absorption. | [R56] |
| Solar wind from L1 | ~1.5×10⁶ km ÷ v: 83 min at 300 km/s, 62 min at 400, 54 min at 460, 31 min at 800 (computed here) | Through the magnetosphere: magnetic variations dB/dt, which induce E in the ground | [R2, R9] |
| CME | ~1–4 days | Storms when the field turns southward. Large dB/dt and geoelectric fields. | [R11] |
| Induced geoelectric field | effectively instantaneous with dB/dt | E of ~1–6 mV/km quiet (measured below); V/km in extreme storms | [R3, R7, R18, R19] |

The model's `lag = 1450/density` gives 145 minutes at density 10 and 12.7 minutes at density 114. Physically:

- the arrival time depends on speed, not density;
- the ground response to dB/dt is immediate;
- fast, geoeffective wind is usually low-density.

A density-keyed lag therefore runs backwards in exactly the conditions that matter. **Grade: Debunked.**

### 3.6 Spacecraft and spikes

- **One active spacecraft (Established).** SWPC distributes real-time solar wind from several L1 spacecraft (SOLAR-1, IMAP I-ALiRT, DSCOVR, ACE) and designates exactly one as "active" at any time for forecasters and models [R2].
- **What the model does instead.** The OdinThor history mixes spacecraft and accepts single-minute spikes.
- **Internal evidence.**
  - In the 12-month backtest, 23 of the 25 ACE "hits" rest on spikes of 3 minutes or less.
  - The Nov 26 NZ hits rest on one ACE minute.
  - The 2026-12-06 live-ledger hit rests on a single tick of about 114 between neighbouring ticks of 1.09 and 0.83.
  - The Dec 5 "confirmed" merge rule (5-minute hold or cross-craft agreement within 10 minutes, PR #11 draft) reduces this but does not remove it.
- **Grade: Established data-quality problem.**

---

## 4. Scope 2: ground

### 4.1 Telluric currents and GIC

- **How the field arises (Established).** Changing ionospheric and magnetospheric currents induce an electric field in the conducting Earth. That field drives telluric currents, and geomagnetically induced currents (GIC) in grounded conductors such as power lines and pipelines [R14, R15].
- **What sets its size.** It depends on dB/dt and on the 3-D electrical conductivity of the crust and mantle to depths of tens to hundreds of kilometres [R15, R16].
- **Hazard numbers.**
  - Once-per-century geoelectric amplitudes reach the V/km range in the most resistive US regions [R18, R19].
  - The NERC planning benchmark is a peak of 8 V/km at 60° geomagnetic latitude, scaled down for lower latitude and for local conductivity [R7].

### 4.2 Crustal conductivity and MT data: the real numbers

- **What exists for CONUS (Established).** Magnetotelluric (MT) impedance tensors from the EarthScope USArray / USMTArray now cover the contiguous US [R8, R17].
- **NOAA SWPC product.** SWPC publishes a 1-minute geoelectric field in mV/km on a 0.5° grid (the "Empirical EMTF 3D" product) [R3].
  - Inputs: USGS and NRCan observatory magnetometers, interpolated with spherical elementary current systems, plus MT transfer functions of quality 3 or higher.
  - Data directory: `services.swpc.noaa.gov/json/lists/rgeojson/InterMagEarthScope/`.
  - SWPC itself cautions that the maps "are in need of further validation" [R3].

Values read for this review from the live product (computed here):

| File (UTC) | CONUS median |E| | CONUS 95th pct | Max | Grid point nearest California target (40.0, −121.5) | Nearest Midland (32.0, −102.0) |
|---|---|---|---|---|---|
| 2026-12-08T20:27 | 1.83 mV/km | 5.51 | 24.95 | 2.94 | 1.94 |
| 2026-12-09T06:26 | 1.11 mV/km | 5.82 | 33.47 | 2.92 | 0.93 |

- **Physics check (computed here).** A plane wave of 5 nT at a 300 s period over 100 Ω·m ground gives E ≈ 6 mV/km.
- **What this means for `telluric_ref = 100 mV/km`.**
  - The reference, documented as a "quiet-day typical value", is **30–100 times too high**.
  - With real inputs, absorption at the California target on Dec 8–9 would have been about 0.03 (at σ = 0.01). Every zone would sit in the "< 0.25, downgrade" band on every quiet day.
  - **Grade: Established mis-scaling.**
- **Coverage gap.** Only California and Midland have SWPC/USArray coverage. Vanuatu, Japan Izu/Bonin and NZ Hikurangi are offshore and outside it. For three of the five zones the ground knob cannot be fed with measured impedance from these products.
- **INTERMAGNET** [R55] is the global network of geomagnetic observatories behind products like this. It is the natural source of local dB/dt for non-US zones (for example the Kakioka observatory for Japan, Eyrewell for NZ). Its access path was confirmed only at the portal level in this pass.

### 4.3 Depth: why soil moisture is irrelevant to induction

- **Skin depth (Established).** Electromagnetic skin depth is δ ≈ 503·√(ρ·T) metres [R16]. At 100 Ω·m, δ is 16 km at a 10 s period, 50 km at 100 s and 159 km at 1000 s (computed here).
- **Consequence.** The fields that make telluric currents and GIC sample tens to hundreds of kilometres. The live saturation feed averages soil moisture in the 0–1 cm and 1–3 cm layers (`ARCHITECTURE.md`). Water in the top 3 cm cannot measurably change induction at those periods.
- **Grade: Established.** Saturation has no physical path into the electrical part of the model.

### 4.4 Soil moisture against resistivity

- **The relation is real (Established).** Archie's law ρ = a·ρ_w·φ^(−m)·S_w^(−n) and decades of near-surface geophysics show that water content strongly lowers resistivity [R21, R22].
- **But it is shallow.** The effect is confined to the wetted layer, from centimetres to tens of metres.
- **Temperature.** Resistivity of near-surface materials falls about 2% per °C [R23], also confined to the shallow layer.
- **What these support.** They describe shallow resistivity changes, not a crustal electrical store.

### 4.5 The capacitor: real numbers

Bob asked for real numbers here. They are:

- **Relaxation time (Established).** Any free charge in a conducting medium relaxes with τ = ε/σ. Taking a relative permittivity of 10 (computed here):

| Conductivity σ | Typical material | τ = ε/σ |
|---|---|---|
| 1e-2 S/m (100 Ω·m) | wet sediments, average crust | ~9 nanoseconds |
| 1e-4 S/m (10 kΩ·m) | dry, resistive rock | ~0.9 microseconds |
| 1e-6 S/m (1 MΩ·m) | very dry crystalline rock | ~90 microseconds |
| **≈2.4×10⁻¹⁷ S/m** | **what a 42-day hold would require** | **42 days** |

- **Verdict.** A 42-day hold needs σ = ε/τ = (10 × 8.854×10⁻¹² F/m) ÷ (42 × 86,400 s) ≈ 2.4×10⁻¹⁷ S/m (computed here). That is about 4×10¹⁰ times more insulating than very dry crystalline rock (1e-6 S/m) and about 4×10¹⁴ times more than average crust (0.01 S/m). There is no bulk ground capacitor that stores solar charge for weeks. **Grade: Debunked as a charge-storage mechanism.**
- **What can persist for weeks to months** is fluid pressure diffusing through rock (section 5.4). That is a mechanical and hydrological memory, testable with real rainfall data.
- **Energy, for scale (computed here).**
  - Ohmic dissipation σE² at quiet levels (3 mV/km, 0.01 S/m) is about 1e-13 W/m³.
  - In a 1-V/km storm it is about 1e-8 W/m³.
  - Over a 10×10×10 km block for a day, that is about 10⁴ J (quiet) to about 10⁹ J (storm), dissipated continuously as heat.
  - An M5 radiates about 2×10¹² J [R54].
  - Triggering needs stress rather than energy, and the stresses involved are tiny (section 5.6).

### 4.6 Ground impedance: what the knob could be

- **A physical reading of the knob.** The model's absorption (E/E_ref)·(σ/σ_ref) is proportional to telluric current density J = σE, with J_ref = 1e-6 A/m². That is a physically meaningful quantity and can be computed from the SWPC field and MT impedance.
- **Real values.** Quiet values are about 3×10⁻⁸ A/m² (computed here).
- **Comparison with the electrical-triggering claims** (section 5.6):
  - The Bishkek/Pamir pulse experiments claim effects at 10⁻⁷–10⁻⁸ A/m² at hypocentral depth [R44, R45]. Natural telluric currents reach those densities every quiet day.
  - Laboratory triggering needed about 20 A/m², 7–8 orders of magnitude more [R45].

---

## 5. Scope 3: seismic

### 5.1 Catalogue statistics and base rates (Established, USGS ComCat [R5], computed here)

Ten years, 2016-01-01 to 2026-01-01 (3653 days), within 500 km of each zone point:

| Zone | M3+ | M4+ | M5+ | M5+ per day | P(≥1 M5+) per 2 h | P(≥1 M5+) per 42 days |
|---|---|---|---|---|---|---|
| California target (40.2, −121.4) | 2646 | 364 | 48 | 0.013 | 0.11% | 42% |
| Midland (32.0, −102.1) | 1103 | 71 | 8 | 0.002 | 0.02% | 8.8% |
| Vanuatu (−13.9, 167.1) | 3758 | 3756 | 519 | 0.142 | 1.2% | **99.7%** |
| Japan Izu/Bonin (30.5, 140.8) | 2792 | 2782 | 254 | 0.070 | 0.6% | **94.6%** |
| NZ Hikurangi (−37.6, 178.3) | 1691 | 1671 | 178 | 0.049 | 0.4% | **87.1%** |

- **Completeness.** For the three offshore zones, the M3+ count almost equals the M4+ count. ComCat's global coverage there is complete only from about M4. The live ledger's "any magnitude" scoring mixes complete onshore catalogues with incomplete offshore ones.
- **California small events.**
  - Using 2025 alone, M1.6+ events within 500 km of the California target number 4,994 per year, about 1.14 per 2 hours. P(≥1 in any 2-hour window) ≈ 68%.
  - M2.8+: 517 per year, P(≥1 per day) ≈ 76%.
- **Global M5+.** 17,562 events in the same ten years (used in section 6.F16).

### 5.2 Clustering: Omori and ETAS (Established)

- **What the models say.** Earthquakes cluster. Aftershock rates decay roughly as 1/t (Omori–Utsu) [R30]. The epidemic-type aftershock sequence (ETAS) model, in which every event can trigger others, is the standard description [R31, R32].
- **Short-term forecasting.** It is built on this clustering [R33].
- **Declustering.** Methods such as Gardner–Knopoff and Reasenberg separate mainshocks from dependents [R34, R35].
- **What it means for scoring.**
  - Two "hits" inside one sequence are one success, not two. The Nov 26 NZ M5.2 and M5.0, 21 minutes apart, are a likely example.
  - Any precursor claim must beat ETAS, because ETAS already explains most short-term clustering.

### 5.3 Tidal triggering (Supported, small effect)

- **Positive results.** Solid-earth and ocean tides change fault stress by about 1–10 kPa. Strong tides correlate with thrust earthquakes in some settings [R26]. Large earthquakes are somewhat more likely at high tidal stress [R27].
- **Size.** Global studies find a small but significant modulation [R28].
- **California.** It finds little or no tidal correlation, which is interpreted as a high tectonic stressing rate [R29].
- **Why it matters here.** It is the best-studied external stress modulation, and even it gives percent-level effects, not deterministic timing.

### 5.4 Hydrological and rainfall triggering (Supported, site-specific)

- **The evidence.**
  - Rain-triggered seismicity is documented at Mt. Hochstaufen, Germany [R24].
  - A rate model driven by rainfall gives probability gains of order 4 per event there [R25].
  - In California, seasonal hydrological loading modulates seismicity rates [R36].
- **Mechanism.** Pore-pressure diffusion with lag t ≈ r²/(4D). For D = 0.1–1 m²/s and r = 1–5 km this gives about 3 to 260 days (computed here).
- **Where this meets the model.** This is the only established mechanism resembling Jason's "dry holds, wet releases". It works through cumulative rainfall infiltrating to hypocentral depth over weeks to months. It does not work through 0–3 cm soil moisture crossing 0.8 within hours.
- **Grades.** The 42-day order of magnitude is not absurd for diffusion. **The electrical interpretation is Debunked; the diffusion interpretation is Supported** for specific sites.

### 5.5 Dynamic and static triggering (Established, bounded)

- **Static.** Static stress changes of about 0.01 MPa (0.1 bar) and above shift aftershock locations [R43].
- **Dynamic.** Remote dynamic triggering by passing seismic waves (stresses of about 10–100 kPa) is real but rare: conservatively under 2% of large mainshocks in western-US catalogues [R42].
- **These are the thresholds** any proposed external trigger must be compared with.

### 5.6 Solar–seismic claims and their critiques

**Physics bound (computed here).** Electromagnetic stresses from space weather are minute:

- magnetic pressure of a 500 nT storm disturbance: about 1e-7 Pa;
- J×B over a 10 km fault at J = 1e-6 A/m²: about 5e-7 Pa;
- inverse-piezoelectric stress from a 100 mV/km field in quartz: up to about 6e-6 Pa.

All are at most about 1e-5 Pa. That is 8–9 orders of magnitude below tidal stresses (kPa) and static triggering thresholds (about 10 kPa).

| Claim | Evidence offered | Mainstream critique / test | Grade |
|---|---|---|---|
| Solar activity triggers earthquakes (Simpson 1967) [R46] | Early correlation | Not reproduced. Later controlled tests are null [R47]. | Debunked |
| Solar-wind / geomagnetic activity modulates global seismicity (Love & Thomas 2013) [R47] | Rigorous test of the hypothesis | Found **insignificant** solar-terrestrial triggering | Established (null result) |
| Proton density predicts M > 5.6 with a 1-day lag (Marchitelli et al. 2020; PubMed PMID 32661344) [R48] | 20 years of SOHO data, ISC-GEM catalogue, p < 1e-5 | Retrospective. Lag and threshold choices invite multiple-testing inflation. Clustering affects significance. No prospective test. Akhoondzadeh & De Santis (2022) studied 333 Mw ≥ 7 events (2000–2022). They found solar and geomagnetic index anomalies one day before 33% of them, but analogous anomalies appeared in 100 simulated datasets, so there is no significant correlation [R49]. | Speculative |
| Geomagnetic storms precede M ≥ 7 (Chen et al. 2020; PubMed PMID 33287039) [R50] | Superposed epoch, Monte Carlo days | The same group's 2025 follow-up finds a 27–28-day storm-to-quake excess whose significance diminishes when the earthquakes are replaced with random series. They state the probability gain is insufficient for reliable prediction [R51]. | Speculative |
| X9.3 flare of 2017-09-06 raised global M ≥ 4 by 68% (Novikov et al. 2020) [R52] | Before/after counts, ±11 days | Single event. The M8.2 Chiapas earthquake (2017-09-08) and its aftershocks fall inside the "after" window. Recomputed here from ComCat: global M4+ was 369 in the 11 days before and 613 after (+66%, reproducing the claim). 296 of the 613 lie within 300 km of Chiapas. Without them the "after" count is 317, a 14% **decrease**. The rise is one aftershock sequence. | Debunked as evidence (computed here) |
| Flare-ionisation currents trigger quakes (Sorokin et al. 2019, 2024) [R53, R57] | Theory: surface E ~0.01 mV/m = 10 mV/km, J ~1e-6 A/m² | The computed fields are the size of ordinary geomagnetic activity, which occurs constantly without triggering. No prospective validation. | Speculative |
| MHD-generator pulses triggered weak seismicity, Bishkek/Pamir (Tarasov & Tarasova 2004) [R44] | Rate rise 2–6 days after pulses | A reanalysis of the 1990s pulse source found no noticeable change in the regime [R58]. Lab threshold about 20 A/m², 7–8 orders above field values [R45]. Novikov et al. (2026) conclude that no proposed mechanism explains triggering at such densities [R59]. | Speculative (contested) |
| Proton-flux "trigger share" up to 0.28 (Lyubushin & Rodionov 2025; PMID 40422460) [R60] | Point-process model on 2000–2024 data | Model-dependent and retrospective | Speculative |
| LSTM classifies solar-linked events (Altaibek et al. 2024) [R61] | Retrospective machine learning on proton density | No out-of-sample prospective skill shown | Speculative |
| Solar-wind case studies (Anagnostopoulos et al. 2010) [R62] | One 40-day case | Anecdotal | Speculative |
| ULF magnetic precursor to Loma Prieta (Fraser-Smith et al. 1990) [R63] | One magnetometer | Shown to be an instrument artefact [R64]. Reviews find ULF precursor claims unsupported [R65]. | Debunked |
| Positive-hole currents and LAIC precursors (Freund 2011; Pulinets & Ouzounov 2011) [R66, R67] | Lab and case studies | No validated prospective skill. Thermal precursors are unreliable [R68]. | Speculative |
| Schumann resonance as a precursor or energy channel | Case reports | Schumann resonances are excited by global lightning [R69]. No validated seismic link. | Speculative |
| Preferred days of the year or lunar cycle for M ≥ 8 (Hough 2018) [R70] | Test of cyclic claims | No significant preference | Established (null) |

PubMed was searched for "solar activity earthquakes correlation". The two relevant hits are Marchitelli et al. 2020 ([DOI](https://doi.org/10.1038/s41598-020-67860-3)) and Chen et al. 2020 ([DOI](https://doi.org/10.3390/e22111270)), both retrospective and graded above.

Even taken at face value, the strongest positive claim (Marchitelli) describes a **global, 1-day-lag** statistical modulation of M > 5.6. It does not describe a 12–145-minute, zone-specific release, so it cannot support the model's lag.

### 5.7 Induced seismicity confounders (Established)

- **Midland.** The zone sits in the Delaware/Permian Basin, where wastewater disposal and production drive most recent seismicity [R71].
- **The Geysers.** The California target's 500 km circle includes The Geysers geothermal field, where injection-induced earthquakes occur every few hours [R72]. It contributed 75 of the 2,646 M3+ events (computed here) and both California ledger events discussed below.
- **Why it matters.** Induced events follow injection, not space weather. Unless they are separated, they dominate the small-magnitude ledger.

---

## 6. Scope 4: evidence-graded table and model mapping

"Change" below is a **proposal to backtest**, not a shipped parameter. The B-numbers refer to section 9.

| # | Finding | Grade | Sources | Knob | Proposed change (backtest first) | Backtest |
|---|---|---|---|---|---|---|
| F1 | Flare fluxes in the dataset and code are labelled one GOES class too high; the live feed is correct | Established | [R1, R4] | flare units `m1_flux=1e-6` | Set `m1_flux=1e-5` (NOAA M1.0) or rename the unit to "C1 units". Relabel the dataset classes. | B3 |
| F2 | Flare radiation has no propagation delay and acts on the sunlit D-layer. Whether flare-first is selective is open. On 12-02 it passes nearly every window. But the quake table shows no prior "M+" flare for 6 of the 10 November quakes, both hits included, and that column's scale is unconfirmed (section 3.1). | Physics Established; selectivity Unverified | [R1, R4]; dataset | flare-first gate | Fix the column's scale, then test the gate on and off under both readings of the rule. Drop it if it adds no information. | B3 |
| F3 | L1-to-Earth delay is ~1.5e6 km ÷ v (31–83 min), not 1450/density | Established | [R2, R9] | lag = 1450/density | Replace with L1 propagation using the active spacecraft's speed. Any extra "ground lag" becomes a separate, fitted parameter. | B4 |
| F4 | Geomagnetic driving is controlled by southward field and speed (Newell coupling), not density | Established | [R9, R10] | density threshold 10 | Replace the density trigger with a driver (Newell dΦ/dt, Kp, local dB/dt, SWPC E-field). Keep density ≥ 10 as one comparison arm. | B5 |
| F5 | SWPC designates one active spacecraft. Single-minute spikes created most historical "hits". | Established | [R2]; internal backtest | density input | Use the active-spacecraft series only. Require a sustained exceedance (e.g. 15-min median). | B2 |
| F6 | Polar share = 0.9 − 0.1·Kp has no physical derivation; the oval does expand with Kp | Direction Established, formula Speculative | [R13] | polar share (resonance proxy) | Replace with measured local dB/dt or the SWPC E-field at the zone | B5/B6 |
| F7 | `telluric_ref` 100 mV/km is 30–100× the measured quiet value (1–6 mV/km) | Established | [R3]; computed here | ground absorption refs | Feed the SWPC 3D EMTF E-field at the zone grid point. Use J = σE with a measured climatology as the reference. | B6 |
| F8 | Real MT impedance exists for CONUS only (California, Midland). The offshore zones have none from these products. | Established | [R3, R8, R17] | conductivity input | Use USMTArray/SWPC for the two CONUS zones. Mark the ground knob "not testable" for the three offshore zones. | B6 |
| F9 | Induction samples 16–160 km. 0–3 cm soil moisture cannot affect it. | Established | [R16]; computed here | saturation (electrical path) | Remove soil moisture from every electrical pathway | B7 |
| F10 | Free charge relaxes in ns–µs (τ = ε/σ). A 42-day hold needs σ ≈ 2.4e-17 S/m. | Debunked (as charge storage) | physics; [R16, R21] | 42-day hold | Retire the "stored charge" interpretation. A weeks-long memory, if kept, becomes a pore-pressure diffusion kernel with explicit D and r. | B7 |
| F11 | Rainfall triggering is real at specific sites, with lags of days to months through cumulative infiltration | Supported | [R24, R25, R36] | 0.8 cliff, leak | Replace the 0–3 cm cliff with cumulative precipitation convolved with a diffusion kernel. Test against ETAS. | B7 |
| F12 | Saturation only labels the output; load, lag and window ignore it, and the scorer never uses it | Established (code fact) | `odin_scpm.py` 351–418 | saturation-gated release | Either make it a scored term (via F11) or stop presenting it as a release prediction | B7 |
| F13 | At density < 10 the leak path is never reached and the model emits nothing | Established (code fact) | `odin_scpm.py` 369–387 | sub-threshold behaviour | Emit a probability every tick, including when dissipating | B8 |
| F14 | Temperature changes near-surface resistivity (~2%/°C); thermal precursors are unreliable | Supported (shallow effect) / Debunked (precursor) | [R23, R68] | temperature (unscored) | Do not add to the model. Allowed only as a separate pre-registered hypothesis with zero forecast weight. | B10 |
| F15 | Schumann resonance is excited by global lightning; no validated seismic link | Speculative | [R69] | resonance (unscored; PR #12 gauge) | Keep any gauge observational only. Pre-register a test before it gets weight. | B10 |
| F16 | The Odin ±10° band holds 2.1% of global M5+ against 5.6% if uniform (ratio 0.37, rank 12 of 18 20° bands). Thor ±10° gives 0.38. Direct ±1.2° gives 0.09 (Odin) and 0.22 (Thor). | Debunked as a seismicity concentrator (computed here) | [R5] | release direction (axes) | Remove from scoring, or run as a pre-registered hypothesis with a plate-boundary-aware null | B9 |
| F17 | Solar–seismic correlations are retrospective and contested; mainstream tests are null | Speculative | [R46–R53, R60–R62] | all solar inputs | No parameter change. An optional side test is a Marchitelli-style replication (global M ≥ 5.6, 1-day lag) on post-2020 data. | B10 |
| F18 | Electrical triggering at natural current densities has no mechanism; the lab threshold is 7–8 orders higher | Speculative (contested) | [R44, R45, R58, R59] | causal premise | None. Record as the model's central untested premise. | – |
| F19 | Space-weather EM stresses ≤ ~1e-5 Pa against tides at ~kPa | Established (order of magnitude, computed here) | [R26–R28, R43] | causal premise | None. Sets expectations: any real effect must be very small. | – |
| F20 | Base rates: California-target M3+ 0.72/day (52% Poisson, 38.6% of actual days); M1.6+ in 68% of 2-h windows; offshore completeness ~M4 | Established | [R5]; computed here | scoring (any magnitude, 500 km) | Set a magnitude-of-completeness floor per zone (e.g. M2.5 California, M4.0 offshore) and score against base rates | B1 |
| F21 | Clustering (Omori/ETAS) explains most short-term rate changes | Established | [R30–R35] | scoring | Decluster the targets. Use ETAS as the null. | B1 |
| F22 | Midland and The Geysers seismicity is largely induced | Established | [R71, R72] | zones | Exclude induced clusters from the tectonic score, or score them separately | B1 |
| F23 | Forecast skill is measured probabilistically (CSEP, Molchan, likelihood) | Established | [R37–R40] | scoreboard | Publish Molchan points, information gain against Poisson and ETAS, and p-values | B1 |
| F24 | The model's own 12-month forward backtest is at chance (15 observed vs ~17.7 expected; ACE 2 vs ~5.5) | Established (internal) | `backtest-2026-12-05` | all | Treat "no demonstrated skill" as the baseline | B1 |
| F25 | Landing "inside the 42-day hold" is guaranteed by base rates (99.7% / 94.6% / 87.1% offshore) | Established (computed here) | [R5] | 42-day hold / saturation | Withdraw it as supporting evidence (`odin_score.py` knob note 2). Any hold-window claim must beat the base rate. | B7 |

Correction to the existing scorer note. `odin_score.py` tuning observation 2 calls saturation "the strongest signal in the record" because 7 of 10 quakes fell inside the 42-day hold. F25 shows this happens for almost any 10 random times at Vanuatu, Japan and NZ, so it is not evidence for the knob.

---

## 7. The Dec 8 case: sub-threshold behaviour

**What the model said.**

- From 2026-12-08 into 12-09, the live state showed solar-wind density about 1.4 cm⁻³, speed about 462 km/s and Kp 0.67.
- Every zone was "dissipating": load 0.0, no verdict, no window.
- California saturation was the highest zone value at 0.703–0.707 (24-hour maximum 0.7089), below the 0.8 cliff.
- The monitor log shows the California saturation feed was **stale**: "using last-known 0.7055…" from 2026-12-08T20:23:46Z.
- The engine issued nothing.

**What happened** (USGS ComCat [R5]):

| Time (UTC) | Magnitude | Place | Distance from California target | Note |
|---|---|---|---|---|
| 2026-12-08 19:36:37 | **M3.41 ml** (`nn00927962`) | 18 km SE of Silver Springs, NV | ~223 km | The ledger recorded M3.1. The magnitude was revised upward after the fact. |
| 2026-12-09 01:08:12 (17:08 PST Dec 8) | M2.8 md (`nc75475571`) | 2 km NNE of The Geysers, CA | inside the circle | Geothermal induced-seismicity field |

The "~M3.0" is one of these. The Nevada event is the stronger candidate.

**What the base rate says (computed here, 10 years):**

- M3+ within 500 km of the California target occurs about 0.72 times per day.
- A Poisson model gives P(≥1 per day) ≈ 52%. Counting actual days, **38.6% of all days (1,411 of 3,653)** had at least one M3+ (clustering lowers the share of days).
- So an M3 on a given day is the ordinary outcome of an unremarkable day, close to a coin flip.
- Its likelihood ratio between "the model's mechanism was active" and "background" is near 1. The event neither confirms nor refutes the model.

**Why the model "issued nothing" (code fact).**

- With density below 10, `predict_zone_release` returns before `wet_leak_rate` runs, so the defined sub-threshold leak is never computed.
- Had the zone been "charging", saturation 0.703 would have given a leak label of 0.5·(0.703/0.8)² ≈ 0.39 per hour. Even then, nothing in the load or window would have changed, because saturation is not part of them (F12).

**What to change.**

- A binary model that is silent below threshold cannot take credit or blame for sub-threshold events.
- To be scored on days like Dec 8, the model must **issue a probability every tick**: P(M ≥ Mc within R km in the next window), including when dissipating.
- Score it with the log-likelihood (information gain) against the base rate and against ETAS.
- Under that scheme, the Dec 8 M3 contributes a small, honest number. Today it contributes an unscorable "no_prediction", like 425 of the 426 ledger rows.

**Two data-hygiene lessons from the same case:**

1. **Magnitudes are revised** (3.1 → 3.41). Freeze a catalogue snapshot at a fixed delay, for example T + 7 days, before scoring, and publish both.
2. **Stale feeds must be flagged in the forecast record**, not silently held.

---

## 8. Achievable accuracy against the >98% aspiration

| Definition of "accuracy" | What the numbers give | Meaning |
|---|---|---|
| Fraction of 2-h windows called correctly, M5+, California target | "Never" scores 99.89% | Meaningless: trivially above 98% with zero knowledge |
| Fraction of real M5+ events forecast within lag ± 60 min (hit rate) | Model: at chance in the 12-month forward test (15/536 alarms hit vs ~17.7 expected) | No demonstrated skill |
| Deterministic time + place + magnitude prediction | Never achieved by any method [R6, R40, R41] | Not a realistic target |
| Probabilistic forecast skill against ETAS | ETAS-class models are the operational state of the art. Rainfall-driven rate models reach probability gains of ~4 at favourable sites [R25]. | The achievable, testable target |

**The honest bottom line.**

- With the current inputs, the defensible expected skill is the base rate. The inputs are proton density, GOES flare flux and 0–3 cm soil moisture, and the physics bounds of sections 4.5 and 5.6 apply to them.
- The path to a credible number is to stop measuring "accuracy". Instead, measure **information gain over ETAS, prospectively, on pre-registered targets**.
- Getting closer than that would require:
  1. **A causal precursor.** It would have to be a measurable signal tied to the earthquake source, which no space-weather observable has been shown to be.
  2. **Target discipline.** A fixed Mc, a fixed region and a fixed window.
  3. **Statistical power.** For a modest effect (alarm fraction 5%, hit fraction 20%, p < 0.01): at least 25 declustered target events before an observed 20% catch can be significant, and about 50 for an 80% chance of significance (exact binomial; computed here). Large effects need fewer, small effects many more.
  4. **Beating clustering.** Any signal must add information beyond what ETAS already explains.

---

## 9. Prioritised change list with backtest plans

**Rule for every item: no parameter ships on a paper's say-so.** A change ships only if its backtest passes the pre-registered criterion, first on Jason's dataset (as a regression and sanity stage) and then prospectively on the live ledger.

Jason's Dec 3 dataset has only 10 logged M5+ quakes (Nov 21–29) and a 3-day watch history. It can catch large regressions and bookkeeping errors. It cannot prove skill. Proof comes from the live ledger and, where noted, a rebuilt 12-month archive.

### Common scoring and publishing rules (apply to every backtest)

- **Pre-registration.** Before a variant runs, commit to `docs/` the exact rule, targets (Mc, radius, window), metric and pass criterion.
- **Targets.** Declustered events at or above the zone's completeness: M2.5 California target, M2.5 Midland (induced flagged), M4.0 offshore zones. Catalogue snapshot frozen at T + 7 days.
- **Metrics.**
  - hits, misses and false alarms;
  - alarm fraction τ and miss rate ν (a Molchan point) [R38];
  - probability gain ν_hit/τ;
  - binomial p-value against the alarm fraction;
  - for probabilistic output, log-likelihood information gain per event against (a) a Poisson base rate and (b) an ETAS forecast [R37, R39].
- **Scoreboard publishing.**
  - Each variant gets its own row beside the baseline: version or commit, target definition, N events, hits, misses, false alarms, τ, ν, gain, p-value and information gain.
  - **Misses are listed by USGS event ID with the same prominence as hits.**
  - Forecasts are written to the append-only ledger before the outcome window opens.
  - Published rows are never edited. A re-score appears as a new, labelled row.
  - Magnitude revisions show both the original and the revised value.
- **Live site boundary.** This document proposes the scoreboard rows. It changes nothing on the live site, which another agent owns (stall-guard branch).

### P1. Scoring harness and baseline (prerequisite)

Change: add the Mc floor, declustering, Poisson and ETAS nulls, Molchan and likelihood metrics, and a probabilistic output wrapper. Fixes F13, F20–F24. No model parameter moves.

**B1:**

- **Stage 1, Jason's dataset.** Rescore the 10 quakes.
  - Expect the "2/10" to drop: the Nov 26 pair is one sequence, and both rest on one ACE minute.
  - Publish the before/after table.
- **Stage 2, live ledger.** Rescore all rows since 2026-12-03 with the Mc floors and probabilistic output.
- **Stage 3.** Rebuild the 12-month archive backtest inside the repository, since the original script is missing, so every later variant has a 147-event test bed.
- **Success criterion.** The harness reproduces the existing counts under the old rules exactly. That is the regression check. The new baseline numbers are then published as the reference every later change must beat.

### P2. Density input hygiene

Change: use the SWPC-designated active spacecraft only [R2] and require a sustained exceedance (for example, a 15-minute median at or above the threshold). Fixes F5.

**B2:**

- **Stage 1.** Re-derive the Nov 26 NZ and other dataset crossings from the active spacecraft. List which "hits" survive.
- **Stage 2.** Replay the live ledger window. The Dec 6 one-tick 113.96 spike, and with it the only ledger "hit", should disappear. Publish that loss openly.
- **Metrics.** Number of crossings, and hits/misses/τ/ν under B1.
- **Success criterion.** Crossing counts become reproducible from public SWPC data. A skill change is reported but is not the pass criterion (this is a data-validity fix).

### P3. Flare scale and flare-first gate

Change: `m1_flux` 1e-6 → 1e-5 (or rename the unit), relabel dataset classes, and test flare-first on and off. Fixes F1 and F2.

**B3:**

- **Stage 1.** Show that relative loads are unchanged (pure rescale) and that every relabelled class matches NCEI [R4]. Also fix the scale of the quake table's flare column from NCEI GOES data for 2026-11-14 to 2026-11-29 (7 days before the earliest scored quake through the last).
- **Stage 2.** Add a real flare gate to the scorer; today's "flare-first" check only tests for a prior density crossing (section 3.1).
  - Score Jason's 10 quakes and the live ledger with the gate off and on.
  - Score the gate under both readings of the dataset rule: strict (a prior flare must exist in the window) and lenient (only a flare after the quake disqualifies it).
  - Report how many quakes and hits each reading removes. If the column is on the dataset's scale, the strict reading removes 6 of the 10 quakes, including both current hits.
- **Success criterion.** Keep the gate only if gate-on beats gate-off with p < 0.05 on the information-gain test. Otherwise drop it.

### P4. Speed-based L1 delay

Change: replace `1450/density` with distance/speed from the active spacecraft. Optionally add one fitted ground-delay parameter, pre-registered. Fixes F3.

**B4:**

- **Stage 1.** Recompute the 10 quake lags. Report how far each moves.
- **Stage 2.** Score live-ledger windows under both lags.
- **Stage 3.** Run the 12-month archive (147 events).
- **Success criterion.** The new lag matches or beats `1450/density` on information gain against ETAS. If neither beats the null, report both as no-skill and keep the physically correct one.

### P5. Replace the density-10 trigger with a geomagnetic driver

Change: test arms in which "charging" is set by (a) density ≥ 10 (current), (b) Newell coupling above its 90th percentile, (c) Kp ≥ 4, (d) local dB/dt from the nearest observatory [R55], and (e) the SWPC E-field above its 95th percentile at the zone [R3]. Fixes F4 and F6.

**B5:**

- **Stage 1.** Report which arms would have fired in the Dec 1–3 watch history. Kp stayed 0–2, so expect almost none to.
- **Stage 2.** Score the live ledger.
- **Stage 3.** Run the 12-month archive.
- **Success criterion.** An arm replaces density ≥ 10 only if it shows a positive information gain against ETAS with p < 0.05 after correcting for the five arms (Bonferroni, p < 0.01 each).

### P6. Real ground inputs (California and Midland only)

Change: feed the SWPC 3D EMTF E-field and USMTArray-derived conductivity, replace the reference constants with measured climatology, and express absorption as J = σE. Fixes F7 and F8.

**B6:**

- **Stage 1.** Not possible: the dataset has no ground readings. Record "untestable on Jason's dataset".
- **Stage 2.** Prospectively archive the SWPC 3D grid value at each CONUS zone every 5 minutes, then score the ground-adjusted lag and verdict against the unadjusted ones. Score the adjusted verdict the code emits (`verdict_codes`, including the Direct clamp in section 2), not a re-derived one-step rule.
- **Success criterion.** Information gain over P4/P5 at p < 0.05. The offshore zones are excluded and reported as "no data".

### P7. Replace the capacitor and cliff with a hydrological term

Change: retire the 42-day charge hold and the 0–3 cm 0.8 cliff. Add cumulative precipitation convolved with a pore-pressure diffusion kernel (D and r explicit and pre-registered) as a rate modifier on ETAS [R24, R25, R36]. Fixes F9–F12 and F25.

**B7:**

- **Stage 1.** Show that the dataset's "inside 42 days" outcome is matched by random times, which is the F25 control.
- **Stage 2.** Score California only (documented hydrological modulation) with rainfall-ETAS against plain ETAS.
- **Success criterion.** Rainfall-ETAS beats ETAS on information gain at p < 0.05 over at least one full wet season. Otherwise report it as no gain and keep plain ETAS.

### P8. Continuous probabilistic output, including sub-threshold

Change: every tick emits P(M ≥ Mc within R km within the next window) for each zone, including when dissipating. Fixes F13 and the Dec 8 class of case.

**B8:**

- **Stage 1.** Dataset days scored with the probabilistic wrapper over the B1 baseline.
- **Stage 2.** All live-ledger rows, so "no_prediction" disappears.
- **Success criterion.** The model is calibrated: forecast probabilities match observed frequencies within a reliability diagram's 95% band. Its information gain against the base rate is reported. Calibration is the pass criterion; skill is published either way.

### P9. Release-direction axes

Change: remove the axes from the hit/miss rule, or test them as a pre-registered hypothesis. Fixes F16.

**B9:**

- **Stage 1.** All 10 dataset quakes are "Ghost", so the axes cannot be scored there. Record that.
- **Stage 2.** On the 12-month archive and the live ledger, compare event rates in Direct/Grid against Ghost. Normalise by the plate-boundary seismicity in each band, not by uniform longitude.
- **Success criterion.** Keep the axes only if the Direct/Grid rate ratio exceeds 1 at p < 0.05 after normalisation. The global counts here (ratio 0.37–0.38) suggest it will not.

### P10. Unscored terms: temperature, resonance, solar–seismic replication

Change: none to the forecast. Optional side tests only. Fixes F14, F15 and F17.

**B10:**

- **Stage 1.** Not testable on the dataset (no temperature or resonance fields).
- **Stage 2.** Archive the Schumann gauge (PR #12) and zone temperature prospectively and test correlation with declustered target events. Separately, run a Marchitelli-style replication (global M ≥ 5.6, 1-day lag) on post-2020 data.
- **Success criterion.** Any term needs p < 0.01 on the prospective test before it is allowed into the forecast. Results publish on a "hypotheses" panel, separate from the forecast scoreboard.

---

## 10. Reproduction notes and limitations

**Base rates.**

- USGS FDSN count endpoint, for example: `https://earthquake.usgs.gov/fdsnws/event/1/count?format=geojson&starttime=2016-01-01&endtime=2026-01-01&latitude=40.2&longitude=-121.4&maxradiuskm=500&minmagnitude=5.0`
- Swap in the zone coordinates and magnitudes as needed.
- The distinct-day count uses the matching `query?format=csv` download for M3+.

**Longitude bands.** The same endpoint with `minlongitude`/`maxlongitude`, M5+, for 2016–2025. The global total is 17,562.

**Geoelectric field.**

- Listing: `https://services.swpc.noaa.gov/json/lists/rgeojson/rgeojson.json`.
- Files used: `InterMagEarthScope/20261208T202730-…json` and `20261209T062630-…json`. |E| = √(Ex² + Ey²).

**Flares.** NCEI GOES-19 `sci_xrsf-l2-flsum_g19_d2026120{1,2,3}_v2-2-2.nc` (HDF5), `EVENT_PEAK` records [R4].

**Limitations.**

- The 12-month backtest script was not found, so its counts are quoted.
- The physics bounds are order-of-magnitude estimates.
- Offshore zones lack MT coverage.
- Some Dec 1 dataset flare rows could not be matched to GOES-19.
- No change was backtested in this work, by design.

**Docs-first ingest.** See the pull request description for whether key sources were ingested into the Echo knowledge store.

---

## 11. References

Official data and agency sources

- [R1] NOAA SWPC, Solar Flares (Radio Blackouts). https://www.spaceweather.gov/phenomena/solar-flares-radio-blackouts
- [R2] NOAA SWPC, Real Time Solar Wind (spacecraft, single active source). https://www.spaceweather.gov/products/real-time-solar-wind
- [R3] NOAA SWPC, Geoelectric Field Models (US-Canada 1D and Empirical EMTF 3D). https://www.spaceweather.gov/products/geoelectric-field-models-1-minute ; data https://services.swpc.noaa.gov/json/lists/rgeojson/InterMagEarthScope/
- [R4] NOAA NCEI, GOES-19 XRS L2 flare summaries. https://data.ngdc.noaa.gov/platforms/solar-space-observing-satellites/goes/goes19/l2/data/xrsf-l2-flsum_science/2026/12/
- [R5] USGS ComCat FDSN event web service. https://earthquake.usgs.gov/fdsnws/event/1/
- [R6] USGS FAQ, Can you predict earthquakes? https://www.usgs.gov/faqs/can-you-predict-earthquakes
- [R7] NERC TPL-007-4, Transmission System Planned Performance for Geomagnetic Disturbance Events (8 V/km benchmark). https://www.nerc.com/globalassets/standards/reliability-standards/tpl/tpl-007-4.pdf
- [R8] EarthScope Consortium, Magnetotellurics. https://www.earthscope.org/what-is/mt/
- [R55] INTERMAGNET. https://intermagnet.org/
- [R56] NOAA SWPC, Solar Radiation Storm. https://www.spaceweather.gov/phenomena/solar-radiation-storm

Solar wind and geomagnetism

- [R9] Dungey, J. W. (1961). Interplanetary magnetic field and the auroral zones. Phys. Rev. Lett. https://doi.org/10.1103/PhysRevLett.6.47
- [R10] Newell, P. T., et al. (2007). A nearly universal solar wind-magnetosphere coupling function. JGR. https://doi.org/10.1029/2006JA012015
- [R11] Gopalswamy, N., et al. (2001). Predicting the 1-AU arrival times of coronal mass ejections. JGR. https://doi.org/10.1029/2001JA000177
- [R12] Knipp, D. J., et al. (2004). Direct and indirect thermospheric heating sources for solar cycles 21–23. Solar Physics. https://doi.org/10.1007/s11207-005-6393-4
- [R13] Matzka, J., et al. (2021). The geomagnetic Kp index and derived indices. Space Weather. https://doi.org/10.1029/2020SW002641

Ground, geoelectric fields and GIC

- [R14] Boteler, D. H., & Pirjola, R. J. (2017). Modeling geomagnetically induced currents. Space Weather. https://doi.org/10.1002/2016SW001499
- [R15] Kelbert, A. (2019). The role of global/regional Earth conductivity models in natural geomagnetic hazard mitigation. Surv. Geophys. https://doi.org/10.1007/s10712-019-09579-z
- [R16] Chave, A. D., & Jones, A. G. (2012). The Magnetotelluric Method. Cambridge Univ. Press. https://doi.org/10.1017/CBO9781139020138
- [R17] Kelbert, A., et al. (2026). The United States Magnetotelluric Array and the National Impedance Map. Rev. Geophys. https://doi.org/10.1029/2024RG000850
- [R18] Love, J. J., et al. (2016). Geoelectric hazard maps for the continental United States. GRL. https://doi.org/10.1002/2016GL070469
- [R19] Lucas, G. M., et al. (2020). A 100-year geoelectric hazard analysis for the U.S. high-voltage power grid. Space Weather. https://doi.org/10.1029/2019SW002329
- [R20] Bedrosian, P. A., & Love, J. J. (2015). Mapping geoelectric fields during magnetic storms. GRL. https://doi.org/10.1002/2015GL066636
- [R21] Archie, G. E. (1942). The electrical resistivity log as an aid in determining some reservoir characteristics. Trans. AIME. https://doi.org/10.2118/942054-G
- [R22] Samouëlian, A., et al. (2005). Electrical resistivity survey in soil science: a review. Soil Till. Res. https://doi.org/10.1016/j.still.2004.10.004
- [R23] Hayley, K., et al. (2007). Low temperature dependence of electrical resistivity. GRL. https://doi.org/10.1029/2007GL031124

Seismicity, triggering and forecasting

- [R24] Hainzl, S., et al. (2006). Evidence for rainfall-triggered earthquake activity. GRL. https://doi.org/10.1029/2006GL027642
- [R25] Hainzl, S., et al. (2013). Testing atmospheric and tidal earthquake triggering at Mt. Hochstaufen, Germany. JGR Solid Earth. https://doi.org/10.1002/jgrb.50387
- [R26] Cochran, E. S., Vidale, J. E., & Tanaka, S. (2004). Earth tides can trigger shallow thrust fault earthquakes. Science. https://doi.org/10.1126/science.1103961
- [R27] Ide, S., Yabe, S., & Tanaka, Y. (2016). Earthquake potential revealed by tidal influence on earthquake size-frequency statistics. Nat. Geosci. https://doi.org/10.1038/ngeo2796
- [R28] Métivier, L., et al. (2009). Evidence of earthquake triggering by the solid earth tides. EPSL. https://doi.org/10.1016/j.epsl.2008.12.024
- [R29] Vidale, J. E., et al. (1998). Absence of earthquake correlation with Earth tides. JGR. https://doi.org/10.1029/98JB00594
- [R30] Utsu, T., Ogata, Y., & Matsu'ura, R. S. (1995). The centenary of the Omori formula. J. Phys. Earth. https://doi.org/10.4294/jpe1952.43.1
- [R31] Ogata, Y. (1988). Statistical models for earthquake occurrences and residual analysis for point processes. JASA. https://doi.org/10.1080/01621459.1988.10478560
- [R32] Ogata, Y. (1998). Space-time point-process models for earthquake occurrences. Ann. Inst. Stat. Math. https://doi.org/10.1023/A:1003403601725
- [R33] Reasenberg, P. A., & Jones, L. M. (1989). Earthquake hazard after a mainshock in California. Science. https://doi.org/10.1126/science.243.4895.1173
- [R34] Gardner, J. K., & Knopoff, L. (1974). Is the sequence of earthquakes in Southern California, with aftershocks removed, Poissonian? BSSA. https://doi.org/10.1785/BSSA0640051363
- [R35] Reasenberg, P. (1985). Second-order moment of central California seismicity. JGR. https://doi.org/10.1029/JB090iB07p05479
- [R36] Johnson, C. W., Fu, Y., & Bürgmann, R. (2017). Seasonal water storage, stress modulation, and California seismicity. Science. https://doi.org/10.1126/science.aak9547
- [R37] Zechar, J. D., & Jordan, T. H. (2008). Testing alarm-based earthquake predictions. GJI. https://doi.org/10.1111/j.1365-246X.2007.03676.x
- [R38] Molchan, G. M. (1990). Strategies in strong earthquake prediction. PEPI. https://doi.org/10.1016/0031-9201(90)90097-H
- [R39] Schorlemmer, D., et al. (2018). The Collaboratory for the Study of Earthquake Predictability: achievements and priorities. SRL. https://doi.org/10.1785/0220180053
- [R40] Jordan, T. H., et al. (2011). Operational earthquake forecasting: state of knowledge and guidelines for utilization (ICEF). Ann. Geophys. https://doi.org/10.4401/ag-5350
- [R41] Geller, R. J. (1997). Earthquake prediction: a critical review. GJI. https://doi.org/10.1111/j.1365-246X.1997.tb06588.x
- [R42] Pankow, K. L., & Kilb, D. (2020). Going beyond rate changes as the sole indicator for dynamic triggering of earthquakes. Sci. Rep. https://doi.org/10.1038/s41598-020-60988-2
- [R43] King, G. C. P., Stein, R. S., & Lin, J. (1994). Static stress changes and the triggering of earthquakes. BSSA. https://doi.org/10.1785/BSSA0840030935
- [R54] Kanamori, H. (1977). The energy release in great earthquakes. JGR. https://doi.org/10.1029/JB082i020p02981
- [R70] Hough, S. E. (2018). Do large (M ≥ 8) global earthquakes occur on preferred days of the calendar year or lunar cycle? SRL. https://doi.org/10.1785/0220170154
- [R71] Skoumal, R. J., et al. (2020). Induced seismicity in the Delaware Basin, Texas. JGR Solid Earth. https://doi.org/10.1029/2019JB018558
- [R72] Majer, E. L., et al. (2007). Induced seismicity associated with Enhanced Geothermal Systems. Geothermics. https://doi.org/10.1016/j.geothermics.2007.03.003

Solar–seismic and electromagnetic claims

- [R44] Tarasov, N. T., & Tarasova, N. V. (2004). Spatial-temporal structure of seismicity of the North Tien Shan and its change under effect of high energy electromagnetic pulses. Ann. Geophys. https://doi.org/10.4401/ag-3272
- [R45] Novikov, V. A., et al. (2017). Electrical triggering of earthquakes: results of laboratory experiments at spring-block models. Earthquake Science. https://doi.org/10.1007/s11589-017-0181-8
- [R46] Simpson, J. F. (1967). Solar activity as a triggering mechanism for earthquakes. EPSL. https://doi.org/10.1016/0012-821X(67)90071-4
- [R47] Love, J. J., & Thomas, J. N. (2013). Insignificant solar-terrestrial triggering of earthquakes. GRL. https://doi.org/10.1002/grl.50211
- [R48] Marchitelli, V., et al. (2020). On the correlation between solar activity and large earthquakes worldwide. Sci. Rep. (PubMed PMID 32661344). https://doi.org/10.1038/s41598-020-67860-3
- [R49] Akhoondzadeh, M., & De Santis, A. (2022). Is the apparent correlation between solar-geomagnetic activity and occurrence of powerful earthquakes a casual artifact? Atmosphere. https://doi.org/10.3390/atmos13071131
- [R50] Chen, H., et al. (2020). A statistical study of the correlation between geomagnetic storms and M ≥ 7.0 global earthquakes during 1957–2020. Entropy (PubMed PMID 33287039). https://doi.org/10.3390/e22111270
- [R51] Chen, H., Han, P., Zhuang, J., Hattori, K., et al. (2025). On solar-terrestrial interactions: correlation between intense geomagnetic storms and global strong earthquakes. GRL. https://doi.org/10.1029/2024GL108590
- [R52] Novikov, V., et al. (2020). Space weather and earthquakes: possible triggering of seismic activity by strong solar flares. Ann. Geophys. https://doi.org/10.4401/ag-7975
- [R53] Sorokin, V. M., et al. (2019). A possible mechanism of stimulation of seismic activity by ionizing radiation of solar flares. Earthquake Science. https://doi.org/10.29382/eqs-2019-0026-3
- [R57] Sorokin, V., et al. (2024). Possible interrelations of space weather and seismic activity: an implication for earthquake forecast. Geosciences. https://doi.org/10.3390/geosciences14050116
- [R58] Sychev, V. N., et al. (2019). Electromagnetic soundings of the earth crust and deformation processes in geosphere of the Bishkek geodynamic polygon. IOP Conf. Ser. EES. https://doi.org/10.1088/1755-1315/324/1/012008
- [R59] Novikov, V. A., et al. (2026). Electromagnetic triggering of earthquakes: analysis of possible physical mechanisms. Dynamic Processes in Geospheres. https://consensus.app/papers/details/w:94465929-7c5e-4615-b495-e6f18d72df60/?utm_source=claude_desktop
- [R60] Lyubushin, A., & Rodionov, E. (2025). Quantitative assessment of the trigger effect of proton flux on seismicity. Entropy (PubMed PMID 40422460). https://doi.org/10.3390/e27050505
- [R61] Altaibek, A., et al. (2024). Classifying seismic events linked to solar activity: a retrospective LSTM approach using proton density. Atmosphere. https://doi.org/10.3390/atmos15111290
- [R62] Anagnostopoulos, G., Papandreou, A., & Antoniou, P. (2010). Solar wind triggering of geomagnetic disturbances and strong (M > 6.8) earthquakes during the November–December 2004 period. arXiv:1012.3585. https://arxiv.org/abs/1012.3585
- [R63] Fraser-Smith, A. C., et al. (1990). Low-frequency magnetic field measurements near the epicenter of the Ms 7.1 Loma Prieta earthquake. GRL. https://doi.org/10.1029/GL017i009p01465
- [R64] Thomas, J. N., Love, J. J., & Johnston, M. J. S. (2009). On the reported magnetic precursor of the 1989 Loma Prieta earthquake. PEPI. https://doi.org/10.1016/j.pepi.2008.11.014
- [R65] Masci, F., & Thomas, J. N. (2015). Are there new findings in the search for ULF magnetic precursors to earthquakes? JGR Space Physics. https://doi.org/10.1002/2015JA021336
- [R66] Freund, F. (2011). Pre-earthquake signals: underlying physical processes. J. Asian Earth Sci. https://doi.org/10.1016/j.jseaes.2010.03.009
- [R67] Pulinets, S., & Ouzounov, D. (2011). Lithosphere–Atmosphere–Ionosphere Coupling (LAIC) model. J. Asian Earth Sci. https://doi.org/10.1016/j.jseaes.2010.03.005
- [R68] Blackett, M., Wooster, M. J., & Malamud, B. D. (2011). Exploring land surface temperature earthquake precursors: a focus on the Gujarat (India) earthquake of 2001. GRL. https://doi.org/10.1029/2011GL048282
- [R69] Price, C. (2016). ELF electromagnetic waves from lightning: the Schumann resonances. Atmosphere. https://doi.org/10.3390/atmos7090116
