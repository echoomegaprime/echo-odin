# Odin-SCPM score report — 2026-12-03

Scoring loop: odin_score.py, run against odin-data-2026-12-03.md. Model rules unchanged; Jason's reads treated as data only.

## Headline

**2 hits out of 10 logged M5.0+ quakes — 20% under the dataset's own rules.**

Rules applied exactly as written in the dataset: flare-first (a quake before its charging event does not count) and the Dec 3 miss rule (a hit needs M5+ and landing inside lag +/- 60 minutes, lag = 1450 / density at the charging density). Charging density per quake: a recorded crossing where the record has one, else the quake row's Max 6h figure (the dataset's own peak density for the window holding the crossing).

Sensitivity, stated plainly: scored at the floor density of 10 for every quake the same rules give 1/10; scored at density-at-quake they give 0/10. The estimate matters, and the per-quake table below shows every number so anyone can re-derive the score.

## Per-quake breakdown

| Quake (UTC) | Mag | Zone | Hours after last crossing | Charging density (source) | Lag (min) | Off by (min) | Verdict |
|---|---|---|---|---|---|---|---|
| 2026-11-21 10:09Z | M5.2 | Japan Izu/Bonin | 8.3 | — | — | — | miss |
| 2026-11-25 06:34Z | M5.2 | NZ Hikurangi | 2.8 | 32.4 (dataset Max 6h) | 45 | +123 | miss |
| 2026-11-26 01:48Z | M5.2 | NZ Hikurangi | 0.6 | 74.1 (dataset Max 6h) | 20 | +16 | HIT |
| 2026-11-26 02:09Z | M5.0 | NZ Hikurangi | 0.9 | 74.1 (dataset Max 6h) | 20 | +34 | HIT |
| 2026-11-26 19:33Z | M5.1 | Japan Izu/Bonin | 18.3 | — | — | — | miss |
| 2026-11-27 02:13Z | M5.0 | Vanuatu | 25.0 | — | — | — | miss |
| 2026-11-28 17:10Z | M5.5 | NZ Hikurangi | 16.6 | — | — | — | miss |
| 2026-11-28 17:38Z | M5.2 | NZ Hikurangi | 17.1 | — | — | — | miss |
| 2026-11-29 02:27Z | M5.1 | NZ Hikurangi | 25.9 | — | — | — | miss |
| 2026-11-29 20:29Z | M5.2 | Vanuatu | 43.9 | — | — | — | miss |

Why each miss missed:

- 2026-11-21 10:09Z M5.2 Japan Izu/Bonin — 8.3h after the last crossing — outside every possible lag window (max lag 145 min at density 10, plus 60 min tolerance).
- 2026-11-25 06:34Z M5.2 NZ Hikurangi — landed +123 min from the predicted release — outside lag +/- 60.
- 2026-11-26 19:33Z M5.1 Japan Izu/Bonin — 18.3h after the last crossing — outside every possible lag window (max lag 145 min at density 10, plus 60 min tolerance).
- 2026-11-27 02:13Z M5.0 Vanuatu — 25.0h after the last crossing — outside every possible lag window (max lag 145 min at density 10, plus 60 min tolerance).
- 2026-11-28 17:10Z M5.5 NZ Hikurangi — 16.6h after the last crossing — outside every possible lag window (max lag 145 min at density 10, plus 60 min tolerance).
- 2026-11-28 17:38Z M5.2 NZ Hikurangi — 17.1h after the last crossing — outside every possible lag window (max lag 145 min at density 10, plus 60 min tolerance).
- 2026-11-29 02:27Z M5.1 NZ Hikurangi — 25.9h after the last crossing — outside every possible lag window (max lag 145 min at density 10, plus 60 min tolerance).
- 2026-11-29 20:29Z M5.2 Vanuatu — 43.9h after the last crossing — outside every possible lag window (max lag 145 min at density 10, plus 60 min tolerance).

Flare leg, for the record: 6 of 10 quakes had no M-class flare at all in the 7 days before them (C-class only); the rest followed an M3.9 by 12 to 40 hours. The crossing, not the flare, is what the Dec 3 rule scores — but the flare-first ordering is satisfied by every quake scored above, since each one's crossing precedes it on the record.

Forward direction check: the three recorded crossings (Dec 1 23:23Z at 30.4, Dec 2 03:23Z at 10.0, Dec 2 03:53Z at 11.0) are followed by no logged M5.0+ quake in the dataset at all — the quake log ends Nov 29 and the watch history starts Dec 1, so this record can only be scored quake-anchored, as above.

## What the data says about the tuning knobs

Observations only. No model rule was changed.

1. Ground impedance: the dataset carries no telluric or conductivity readings at all, so this knob is untestable on this record. Direction check: in the model, absorption only ever shortens the lag, and 8 of 10 misses are quakes arriving later than the predicted release, not earlier — shortening the lag pushes the wrong way for this dataset.

2. Saturation effects: the strongest signal in the record. 7 of 10 quakes landed more than 3.4 hours after their last crossing — unreachable by any lag the model can produce — yet inside the 42-day capacitor hold, and their own pattern labels read as stored charge released by rain (heavy 42-to-8-day rain columns; Jason's Vanuatu read has rain taking about 2 days to saturate). Release timing in this record is gated by saturation arriving, not by the charging lag. If any knob moves this score, it is this one.

3. Temperature: no temperature field exists anywhere in the dataset (the flare feed carries none either). Nothing in this record can say whether it would move the score.

4. Earth-field resonance: Kp across all 134 watch runs stayed between 0 and 2 — a quiet field the whole window, so the model's polar share barely moved — and the 10 logged quakes all predate the Kp record anyway. No resonance variation exists in this data to score against.

5. Release direction: every logged quake sits in a Ghost zone under the model's own deviation test — Vanuatu 72 degrees off axis (Ghost Deviation); Japan Izu/Bonin 99 degrees off axis (Ghost Deviation); NZ Hikurangi 61 degrees off axis (Ghost Deviation). The dataset holds no Direct or Grid zone quake at all, so direction cannot be scored here; used as a filter it would zero the score by construction.

## Live forward picture (engine run at report time)

```
ODIN FORWARD PICTURE — 2026-12-04T05:14:25Z UTC
  Latest flare: class unknown (peak flux 1.0579448826320004e-05, peak 2026-12-03T05:20:00Z)
  Solar wind: density 3.13 p/cm3, speed 585.61 km/s; Kp 2.33
  Poles absorb 67% — ground takes 33%.
  Zones by load:
    Vanuatu: dissipating — density under the threshold of 10, nothing stored (saturation 0.00).
    Japan Izu/Bonin: dissipating — density under the threshold of 10, nothing stored (saturation 0.00).
    NZ Hikurangi: dissipating — density under the threshold of 10, nothing stored (saturation 0.54).
    Midland: dissipating — density under the threshold of 10, nothing stored (saturation 0.48).
    California target: dissipating — density under the threshold of 10, nothing stored (saturation 0.70).
  24h saturation forecast:
    Vanuatu: stays leak for the next 24 hours.
    Japan Izu/Bonin: stays leak for the next 24 hours.
    NZ Hikurangi: stays leak for the next 24 hours.
    Midland: stays leak for the next 24 hours.
    California target: stays leak for the next 24 hours.
```

## Method notes

- Parsed from the dataset: 26 flares, 134 watch runs, 10 quakes, 3 crossings at or above density 10.
- Ground-adjusted lag is not used: the dataset carries no telluric or conductivity values, so absorption is None and the model's plain lag applies — the same lag the frozen model produces.
- The capacitor discharge window (lag out to lag + 42 days) is deliberately NOT the hit window: the Dec 3 rule names lag +/- 60 minutes, and the loop applies the rule as written. The gap between the two windows is the saturation observation above.
