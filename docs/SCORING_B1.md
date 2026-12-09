# B1 and B2 scores for the unchanged Odin model

**The Odin SCPM model is experimental.** The earthquakes here are observed USGS ComCat events. Alarm windows and probabilities are model projections, scored against those events. Every count is given with its denominator.

- **Rules:** fixed in advance in `docs/PREREG_B1_B2.md`, committed before any result.
- **Code:** `odin_scoring/`.
- **Outputs:** `results/b1/` and `results/b2/`.
- **Background:** `docs/ACCURACY_RESEARCH.md` (PR #14).

The model is unchanged: `odin_scpm.py`, `odin_engine.py`, `odin_feeds.py` and the live site are untouched.

## 1. Summary

| | Jason's dataset (period D) | Live ledger (period L) |
|---|---|---|
| Window (UTC) | 2026-11-21 00:00 → 2026-12-04 01:00 | 2026-12-04 05:00 → 2026-12-09 07:00 |
| Old rule, regression | 2 hits of 10 logged M5+ quakes, reproduced exactly | 1 "hit" and 445 "no_prediction" rows of 446, reproduced exactly |
| Targets, M ≥ Mc (all, declustered, M5+) | 75, 23, 11 | 29, 11, 1 |
| **IG per earthquake over ETAS** (full targets, G_prereg) | **−0.015 nats** (t-test p = 0.11) | **−0.021 nats** (p = 0.11) |
| Molchan, full targets | 29 of 75 hit, τ = 0.32, gain 1.21, p = 0.13 | 6 of 29 hit, τ = 0.072 (Poisson-weighted), gain 2.9, p = 0.016 |
| Molchan, declustered | 9 of 23, p = 0.29 | 2 of 11, p = 0.19 |
| Molchan, M5+ | 4 of 11, p = 0.48 | 0 of 1 |
| B2: hits that survive cleaned inputs | 0 of 29 | 0 of 6 |
| B2: past "hits" that survive | Nov 26 01:48Z and 02:09Z NZ: neither | nc75474626: no |

**Reading.** The pre-registered skill claim needs both IG over ETAS greater than 0 with p < 0.05 and a Molchan p below 0.05. Neither period meets it. In both periods the model's forecast scores slightly below ETAS, but not significantly.

**Live-period Molchan p = 0.016.** The only Molchan p below 0.05 is on all targets in period L. Section 4 explains why it does not hold up:

- the hits are clustered;
- they come from three readings;
- none of those readings came from NOAA's active spacecraft.

**B2.** On the cleaned record of the active spacecraft, the model would have issued no alarm in either period.

**Provisional.** These numbers use the catalogue as of 2026-12-09. Events younger than 7 days are provisional. They will be rescored on the frozen catalogue after 2026-12-16 (`python -m odin_scoring.run_b1`, then `run_b2`).

## 2. How the unchanged model is scored

### Alarms

- Each logged density reading goes through the unchanged `odin_scpm.predict_zone_release` for each zone.
- A "charging" result read at time t with lag L opens the window [t + L − 60, t + L + 60] min (the Dec 3 rule). The window is clipped at t: a reading cannot forecast a quake that came before it.
- The engine passes no ground data. So charging depends only on density ≥ 10, and an alarm opens in all five zones at once.

### Inputs as logged

- **Period D.** The dataset's three crossings and the three quake-implied crossings, plus every ACE real-time SWEPAM minute ≥ 10 with status 0: 836 minutes, the feed the dataset matches.
- **Period L.** The 1,108 monitor ticks in the window, frozen in `results/inputs/monitor_ticks_20261209T073340Z.csv`. Seven of them read ≥ 10.

### Targets

- ComCat events within 500 km, tagged to the nearest zone.
- Completeness floor Mc:
  - 2.5 for California target and Midland (Midland is induced seismicity and flagged as such);
  - 4.0 for the offshore zones.
- Events within 16 s and 100 km of each other are merged as duplicates.
- Declustering uses Gardner–Knopoff.

### References

Both references are fitted per zone on 2021-11-21 → 2026-11-21:

- **Poisson**;
- **temporal ETAS** (Ogata 1988).

The ETAS kernel form was changed by amendment A1 before any IG value was read (PREREG §A1). The fits:

| Zone | Mc | b (Aki) | training events (mainshocks) | μ /day | K | α | c (days) | p | branching ratio (365 d) |
|---|---|---|---|---|---|---|---|---|---|
| Vanuatu | 4.0 | 0.67 | 2187 (262) | 0.550 | 0.0131 | 1.76 | 0.021 | 1.18 | ∞ (α > b·ln10) |
| Japan Izu/Bonin | 4.0 | 0.77 | 1630 (483) | 0.319 | 0.0246 | 1.44 | 0.0094 | 1.05 | 1.37 |
| NZ Hikurangi | 4.0 | 0.80 | 565 (256) | 0.179 | 0.0166 | 1.48 | 0.015 | 1.01 | 0.87 |
| Midland | 2.5 | 1.09 | 3219 (548) | 0.321 | 0.0353 | 1.21 | 0.0021 | 0.885 | 0.88 |
| California target | 2.5 | 1.03 | 4471 (1260) | 0.808 | 0.0175 | 1.51 | 0.0026 | 0.951 | 0.58 |

- All five fits converged.
- The Vanuatu and Japan branching ratios exceed 1 when averaged over Gutenberg–Richter magnitudes. This usually means a low b-value from mixed magnitude types, or an offshore Mc that is optimistic. Because the forecasts are first-order (no simulated cascades), they stay finite.
- ETAS is still the stronger reference in both periods:

  | Period | Bernoulli LL, ETAS | Bernoulli LL, Poisson | Expected count, ETAS | Expected count, Poisson | Observed |
  |---|---|---|---|---|---|
  | D | −279.8 | −286.3 | 75.4 | 86.2 | 75 |
  | L | −92.2 | −96.9 | 29.0 | 33.6 | 29 |

### Probability every hour

λ_model = λ_ETAS · (1 + (G − 1)f), where f is the alarm coverage of the hour, and P = 1 − e^(−λ).

- G_prereg = 0.848 comes from the independent Dec 5 12-month backtest. There, 15 of 536 charging events were followed by a zone M5+ quake, against 17.7 expected by chance.
- Because G_prereg is below 1, the model's own history implies slightly less than base-rate risk inside its alarms.
- That backtest year overlaps period D by 13 days and period L by about 5 hours. This is disclosed and not corrected.
- Every monitor tick gets a probability, including below threshold: `results/b1/ticks_L_probabilities.csv` (1,108 ticks × 5 zones). Below threshold f = 0, so the model's P equals ETAS's. The median one-hour P_ETAS over all ticks is 0.044.

## 3. Full results

Pooled over the five zones, with prospective windows. The scoreboard (`results/b1/scoreboard.md`) leads with IG over ETAS and lists every hit and miss by USGS event ID.

| Period, targets | N | Hits | τ (ETAS / Poisson / time) | Gain | Molchan p (ETAS / Poisson) | IG/eq vs ETAS (t-test p) | IG/eq vs Poisson |
|---|---|---|---|---|---|---|---|
| D, all | 75 | 29 | 0.319 / 0.319 / 0.319 | 1.21 | 0.13 / 0.13 | −0.0150 (0.11) | −0.0080 |
| D, declustered | 23 | 9 | — / 0.319 / 0.319 | 1.23 | — / 0.29 | n/a | −0.0222 (0.21) |
| D, M5+ | 11 | 4 | 0.316 / 0.319 / 0.319 | 1.15 | 0.48 / 0.49 | −0.0325 (0.22) | −0.0332 |
| L, all | 29 | 6 | 0.088 / 0.072 / 0.072 | 2.36 | 0.037 / 0.016 | −0.0208 (0.11) | −0.0214 |
| L, declustered | 11 | 2 | — / 0.072 / 0.072 | 2.51 | — / 0.19 | n/a | −0.0222 (0.30) |
| L, M5+ | 1 | 0 | 0.067 / 0.072 / 0.072 | 0 | 1 / 1 | +0.021 (N = 1, no test) | +0.026 |

- **Retrodictive windows (not clipped at t; for comparison only):** D gets 30 of 75 (M5+: 5 of 11); L is unchanged.
- **Literal rule (P = 1 inside an alarm).** 579 of 610 alarm zone-hours in D, and 59 of 65 in L, had no target. Each such hour has likelihood 0, so the rule as literally stated is falsified by its first empty alarm hour.
- **Sensitivity to G** (IG/eq vs ETAS, all targets):

  | Period | G = 0.5 | 0.848 | 1 | 2 | 5 | 10 | Oracle G* (upper bound, not skill) |
  |---|---|---|---|---|---|---|---|
  | D | −0.108 | −0.015 | 0 | −0.053 | −0.66 | −2.00 | 1.20 |
  | L | −0.100 | −0.021 | 0 | +0.056 | −0.018 | −0.31 | 2.36 |

  G = 2 is positive in L only, and choosing G after seeing L is not a test. No G between 0.5 and 10 is positive in D.

**Per zone, all targets (hits / N).**

| Period | Vanuatu | Japan Izu/Bonin | NZ Hikurangi | Midland | California target |
|---|---|---|---|---|---|
| D | 1/9 | 4/5 | 4/12 | 7/21 | 13/28 |
| L | 1/5 | 0/0 | 0/0 | 3/14 | 2/10 |

Alarm coverage was 31.9% of the time in D and 7.2% in L.

## 4. Why the live-period Molchan result is not evidence of skill

The six period-L hits come from three monitor readings.

| Reading (tick time, density) | Hits | Notes |
|---|---|---|
| 2026-12-06 23:06:41Z, 113.96 | tx2026yabuvf (M3.5, 23:27Z) and tx2026yaclpu (M3.1, 23:46Z), both near Toyah TX; nn00927872 (M4.11, 23:30Z) and nn00927886 (M2.51, 00:08Z), both near Tonopah NV | Two of the four are aftershocks of the other two. |
| 2026-12-07 01:26:50Z, 37.17 (repeated unchanged at 01:36:45Z) | tx2026yagxhs (M2.6, 02:00Z) | An aftershock (Gardner–Knopoff dependent). |
| 2026-12-07 01:41:54Z, 10.44 | us6000ug7p (M4.8, 04:09Z, Solomon Islands, Vanuatu zone) | An aftershock (Gardner–Knopoff dependent). |

- **Clustering.** Four of the six hits are aftershocks. The binomial test assumes independent events. With declustered targets the result is 2 of 11 (p = 0.19).
- **Inputs.** NOAA's active spacecraft, SOLAR-1, read 0.25 to 2.4 at all seven live readings ≥ 10. The readings that set off the alarms:
  - Four ticks match an ACE minute in the five minutes before them. One has status 0; three have status 1 ("bad data record" in SWPC's ACE list header).
  - Three ticks, including 113.96, match neither ACE nor SOLAR-1. The table is in `results/b2/live_ticks_ge10_vs_spacecraft.json`.
- **IG over ETAS is negative.** The pre-registered criterion requires both tests to pass.

### The ledger's only "hit", nc75474626

M1.63, 4 km W of Cobb CA, 2026-12-06 23:03:52Z. It is not a forecast hit:

- **Before the forecast.** The quake came 2.9 minutes before the ledger row was recorded (23:06:46Z) and before the 113.96 reading existed. The window was anchored on the flare maximum.
- **Below the completeness floor.** It is below California's Mc of 2.5, so it is not a target.

## 5. B2: input hygiene (scoring inputs only)

### Rules (PREREG §7)

- Only NOAA's designated active spacecraft. SOLAR-1 has been SWPC's primary real-time solar-wind source since 2026-06-30.
- Values come from NCEI SWiPS L2 operational files: 19 daily files, 2026-11-20 → 12-08, the latest processing of each, listed in `results/b2/summary.json`.
- The last 7 hours come from the cached RTSW rows flagged `active`.
- Whole-sweep validity per the NCEI ReadMe.
- A Hampel spike filter (±7 min, k = 3).
- A sustained 15-minute median ≥ 10 from at least 8 valid minutes.

### Results (2026-11-20 21:00 → 2026-12-09 07:00, 26,520 minutes)

| | Minutes |
|---|---|
| Valid | 22,277 (84%) |
| Removed by Hampel | 459 |
| ≥ 10, raw | 3 |
| ≥ 10, valid | 1 |
| Sustained crossings | **0** |

- As-logged readings ≥ 10 were 842 in D and 7 in L.
- With no crossing there is no alarm. B2 therefore leaves 0 hits of 75, 23 and 11 in D, and 0 of 29, 11 and 1 in L.
- **No past hit survives:**
  - **Nov 26 01:48Z and 02:09Z (NZ, M5.2 and M5.0).** Both rest on the ACE minute 01:07Z at 74.1 (status 0), flanked by bad records. SOLAR-1 read 0.93 and 0.90 at the logged crossing minute and at most 2.18 in the 6 hours before each quake.
  - **nc75474626.** SOLAR-1 read 0.25 at the 113.96 tick.

**Cross-check (not a correction).**

- **Paired minutes.** Over 18,608 paired minutes, ACE status-0 density is a median 1.66 times SOLAR-1. ACE had 739 status-0 minutes ≥ 10; SOLAR-1 had none.
- **Live feed, Dec 8–9.** In the cached RTSW day the two agree (median ratio 1.03 over 1,263 minutes, ACE maximum 9.9).
- **Sensitivity (not pre-registered).** The threshold is divided by 1.66, giving 6.0 on SOLAR-1.
  - This gives 203 sustained minutes between 2026-11-28 and 12-04.
  - No past hit survives.
  - D scores 1 of 75 (p = 0.89).
  - L scores 1 of 29 (p = 0.53). Its single M5+ event, us6000uflx, falls in an alarm (1 of 1, τ = 0.026). One event cannot carry a test.

### B2 pass criterion

Crossings must be reproducible from public NOAA data of the active spacecraft. Under the cleaned rule this holds: zero crossings, every input minute in the manifest.

## 6. Disclosures

- **G_prereg overlap.** The 12-month backtest that sets G_prereg overlaps period D by 13 days and period L by about 5 hours.
- **Provisional catalogue.** Rescore after 2026-12-16.
- **Midland is induced seismicity.** It is scored like the others and flagged.
- **Earlier hindcast.** An earlier hindcast worktree (commit 90a4590, untracked `backtest/` directory) was never pushed to GitHub. It is not used here.
- **Supercritical ETAS fits.** Vanuatu and Japan are supercritical in GR expectation (section 2). This barely affects the comparison. The model's forecast is ETAS scaled by (1 + (G − 1)f), so at each earthquake the log-ratio ln(1 + (G − 1)f) does not depend on ETAS at all. ETAS enters only through the expected count inside alarms.
- **Input-error fixes are not applied.** The GOES class scale (`m1_flux`) and the telluric reference are fixed on separate branches after this baseline. With the engine's current inputs neither changes an alarm window:
  - charging depends only on density;
  - the engine passes no ground data, so the telluric term is unused;
  - the flare scale changes only the reported load.

## 7. Reproduce

```
python -m pytest test_scoring_decluster_etas.py test_scoring_metrics_wrapper.py test_scoring_inputs.py
python -m odin_scoring.run_b1        # about 3 minutes; reads the frozen tick CSV in results/inputs/
python -m odin_scoring.run_b2        # about 3 minutes; needs results/b1/
```

- Downloads are cached in `data/cache/` (git-ignored).
- Every query URL, retrieval time and SHA-256 is in `results/b*/data_manifest.json`.
- The RTSW 24-hour file is a rolling product. Its snapshot is registered in the manifest and cannot be fetched again.
