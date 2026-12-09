# Pre-registration: B1 scoring harness and B2 input hygiene

Written and committed **before** any rescoring run, per the common scoring rules of
`docs/ACCURACY_RESEARCH.md` §9 (PR #14). The commit that adds this file precedes the
commit that adds any result. Nothing below changes the model: `odin_scpm.py`,
`odin_engine.py`, `odin_feeds.py` and the live site are untouched.

## 1. Forecast unit and targets

| Item | Rule |
|---|---|
| Zones | The five `odin_engine.ZONES` points (Vanuatu, Japan Izu/Bonin, NZ Hikurangi, Midland, California target). |
| Region | Epicentres within 500 km of the zone point (great circle, R = 6371 km); each event is tagged to its nearest zone, as the live `odin_usgs.near_zone_quakes` does. |
| Catalogue | USGS ComCat FDSN event service, `format=csv`, `eventtype=earthquake`, preferred origin and magnitude. Every query URL, retrieval time and SHA-256 goes into `results/b1/data_manifest.json`. |
| Completeness floor (Mc) | California target M2.5, Midland M2.5 (induced seismicity, flagged), offshore zones (Vanuatu, Japan, NZ) M4.0. |
| Duplicates | Two events within 16 s and 100 km of each other are one event; the larger magnitude is kept and the dropped ID is listed. |
| Declustering | Gardner & Knopoff (1974) windows as tabulated by van Stiphout et al. (2012, CORSSA eq. 1): d = 10^(0.1238 M + 0.983) km; t = 10^(0.032 M + 2.7389) days if M ≥ 6.5, else 10^(0.5409 M − 0.547) days. Largest-first: each event not yet assigned becomes a mainshock and every event inside its window (before or after it) becomes a dependent. |
| Target sets | **Full**: every event at or above Mc. **Declustered**: Gardner–Knopoff mainshocks at or above Mc. **M5+**: every event at or above M5.0 (the Dec 3 rule's magnitude). |
| Catalogue freeze | Rule: freeze at T + 7 days. Events younger than 7 days at query time are flagged *provisional*. Rescore after 2026-12-16 for the frozen version. |

## 2. Scoring periods and bins

| Period | Window (UTC) | Model input, as logged |
|---|---|---|
| D, Jason's dataset | 2026-11-21T00:00 → 2026-12-04T01:00 | Crossings logged in `odin-data-2026-12-03.md` (section 4, runs at density ≥ 10, and each quake row's implied last crossing), plus every ACE real-time SWEPAM 1-minute reading ≥ 10 with status 0. That is the feed the dataset's density columns match (the 74.1 "Max 6h" behind the Nov 26 hits is the ACE minute 2026-11-26 01:07). |
| L, live ledger | 2026-12-04T05:00 → 2026-12-09T07:00 | The live monitor's tick values (`odin-monitor.log`, frozen copy), one reading per tick. |

Bins are 60 minutes, aligned to the hour. A bin's outcome is whether at least one target event falls in it.

## 3. Reference models

- **Poisson.** Constant rate per zone and target set over the training window 2021-11-21 → 2026-11-21. One rate uses the full catalogue, a second uses the declustered catalogue.
- **Temporal ETAS** (Ogata 1988). λ(t) = μ + Σ_{t_i < t} K e^{α(m_i − Mc)} (p − 1) c^{p−1} (t − t_i + c)^{−p}.
  - Kernel truncated at 365 days.
  - Fitted per zone by maximum likelihood on the same training window, with one year of earlier events as triggering history only.
  - Each bin's expected count is computed from all events before the bin start, test-period events included.
  - Events inside the bin are not used (a first-order approximation for 60-minute bins).
  - Why not the `etas` package (Mizrahi, v4.1.0, docs read 2026-12-09):
    - it is spatio-temporal only, with μ per km² and a spatial kernel;
    - its forecasts are simulation-based;
    - it needs geopandas, pyproj and shapely.
    
    Per-zone, per-hour temporal probabilities need neither the spatial kernel nor simulations. A documented temporal implementation is therefore used.
- **M5+ targets.** Both references are scaled from Mc to M5.0 with the Gutenberg–Richter b-value. b is estimated per zone from the training catalogue by the Aki (1965) maximum-likelihood estimator.

## 4. The unchanged model as a forecast

- **Alarms.** Each logged reading is run through the unchanged `odin_scpm.predict_zone_release` for every zone. The engine passes no ground data, so the status depends only on density.
  - A "charging" result with lag L, read at time t, opens the alarm window [t + L − 60 min, t + L + 60 min] (the Dec 3 rule).
  - The window is **clipped at t**: a reading cannot predict a quake that happened before the reading existed. The unclipped (retrodictive) variant is reported beside it for comparison only.
- **Probability every hour, including below threshold.** In a bin with alarm coverage fraction f:

  λ_model = λ_ref · (1 + (G − 1) f) and P = 1 − exp(−λ_model).

  - G_prereg = 15 / (536 · (1 − e^{−147·2/8760})) = **0.848**. Source: the independent Dec 5 12-month backtest, NOAA L1 record, live rule. 15 of 536 charging events had a zone M5+ quake in window, against 17.69 expected by chance from 147 quakes a year.
  - That year overlaps period D for 13 days and period L for about 5 hours. This is disclosed and not corrected.
  - **Literal variant:** P = 1 inside alarm windows, which is what the rule claims.
  - **Oracle G\*:** the maximum-likelihood G on the scored data itself, reported only as an upper bound, never as skill.
  - **Sensitivity:** information gain (IG) at G ∈ {0.5, 0.848, 1, 2, 5, 10}.

## 5. Metrics

- **Hits and misses, listed by USGS event ID.** A hit is a target whose origin time is inside a (clipped) alarm window of its zone. A false alarm is an alarm window with no target in it.
- **Molchan point** (Molchan 1990; Zechar & Jordan 2008):
  - τ = alarm fraction, weighted by the reference rate (ETAS and Poisson), with the plain time fraction also reported;
  - ν = 1 − hits/N;
  - probability gain = (1 − ν)/τ;
  - one-sided binomial p = P(X ≥ hits | N, τ).
- **Bernoulli log-likelihood per bin** for each forecast.
- **Information gain per earthquake** (Rhoades et al. 2011):

  I = (1/N) Σ_i ln(λ_A,i / λ_B,i) − (N̂_A − N̂_B)/N, with a paired t-test (N − 1 degrees of freedom).

  The headline is **the model's IG over ETAS**, on full targets, pooled over zones. Also reported: IG over Poisson (full and declustered targets), and the Bernoulli log-likelihood difference per earthquake.
- **Reliability table** of forecast probability against observed frequency.
- **Scoreboard.** The headline column changes from hit percentage to IG per earthquake over ETAS. Every row carries N, hits, misses, τ, ν, gain and the p-values. This change is made in the harness's output only; the live page is unchanged.

## 6. Pass criteria

- **B1 regression (must pass).** The harness reproduces the existing counts under the old rules exactly:
  - `odin_score.py` on the dataset: 2 hits of 10;
  - the live ledger snapshot: 1 hit and 445 "no_prediction" rows of 446.
- **B1 baseline.** Published as measured. No skill threshold applies to the baseline itself. Any later claim of skill needs **both** of these:
  - IG over ETAS > 0 with t-test p < 0.05;
  - Molchan binomial p < 0.05.
- **B2.** A data-validity fix, so skill is reported but is not the pass criterion. The pass criterion is that every crossing becomes reproducible from public NOAA data of the designated active spacecraft.

## 7. B2 input hygiene (scoring inputs only)

- **Active spacecraft.**
  - SOLAR-1 has been SWPC's primary real-time solar-wind source since 2026-06-30 (SWPC notice "Solar Wind Data and Display Changes").
  - The real-time `active` flag is not archived. The cached 24 h of `rtsw_wind_1m.json` shows SOLAR1 as the active source on every row.
  - Historical SOLAR-1 values come from NCEI's SWiPS L2 operational files (`proton_n_uncorr` at the floor minute of `sweep_start_time`). For 2026-12-08 these match the RTSW SOLAR1 `proton_density` on 1017 of 1017 shared minutes.
  - The last hours of period L come from the cached RTSW rows flagged `active`.
- **Sweep validity** (NCEI SWiPS operational ReadMe v1.0). A whole 1-minute sweep is rejected if any of these holds:
  - its `flags` value is non-zero (flag meanings are not published, so non-zero is treated as not nominal);
  - any of density, speed or temperature is a fill value (−9999 or −9999.99);
  - density ≤ 0;
  - speed is outside 180–2510 km/s;
  - temperature ≤ 0.
- **Spike filter.** A Hampel identifier: a reading is rejected if it lies more than 3 scaled MADs (1.4826 · MAD) from the median of the ±7-minute window around it (Pearson 2002).
- **Sustained exceedance.** A crossing needs the trailing 15-minute median of valid readings to be ≥ 10, from at least 8 valid readings.
- **Rerun of every past hit:**
  - the dataset's two Nov 26 NZ hits;
  - the live ledger's nc75474626.

  A hit survives if, on the cleaned active-spacecraft record, a sustained crossing's clipped window contains the quake.

## 8. Not done here

B4 (speed-based delay) and B5 (geomagnetic drivers) are designed in `docs/DESIGN_B4_B5.md` and are not run. The two established input errors (GOES class labels one class high; telluric reference 100 mV/km) are fixed on separate branches, and only after this baseline is on record.

## References

- Gardner, J. K., & Knopoff, L. (1974). BSSA 64(5), 1363–1367. doi:10.1785/BSSA0640051363
- van Stiphout, T., Zhuang, J., & Marsan, D. (2012). Seismicity declustering. CORSSA. doi:10.5078/corssa-52382934
- Ogata, Y. (1988). JASA 83(401), 9–27. doi:10.1080/01621459.1988.10478560
- Molchan, G. M. (1990). PEPI 61(1–2), 84–98. doi:10.1016/0031-9201(90)90097-H
- Zechar, J. D., & Jordan, T. H. (2008). GJI 172(2), 715–724. doi:10.1111/j.1365-246X.2007.03676.x
- Rhoades, D. A., Schorlemmer, D., Gerstenberger, M. C., Christophersen, A., Zechar, J. D., & Imoto, M. (2011). Acta Geophysica 59(4), 728–747. doi:10.2478/s11600-011-0013-5
- Pearson, R. K. (2002). IEEE TCST 10(1), 55–63. doi:10.1109/87.974338
- Aki, K. (1965). Bull. Earthq. Res. Inst. 43, 237–239.

## Amendment A1 (2026-12-09, before any information-gain value was read)

- **What changed.** The ETAS kernel moves from the normalised form (p − 1) c^{p−1} (t + c)^{−p}, which needs p > 1, to Ogata's (1988) original form K (t + c)^{−p}. The new form is truncated at 365 days and has p bounded to [0.3, 3.0].
- **Why.** The first real-data fit ended at the p > 1 boundary in all five zones. A 1/t-like kernel was standing in for a background that is not constant, such as the induced Midland seismicity and the offshore swarms. With the 365-day truncation the original form is integrable for any p > 0, so the fit no longer sits on a bound.
- **What was seen before the change.** Only the regression output, the fitted parameters and hit counts. Hit counts do not depend on ETAS. That output was deleted unread, and the run was repeated after this amendment and its tests were committed.
- **Branching ratio.** It is now reported over the 365-day kernel: K · β/(β − α) · ∫₀³⁶⁵ (s + c)^{−p} ds.
