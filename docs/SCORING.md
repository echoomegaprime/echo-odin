# Odin SCPM — Scoring

How the model is graded, what it scored, and what the record says
would move the number. The scoring loop is `odin_score.py`; the
generated report is `score-report-2026-12-03.md`. Model rules were
not changed by scoring — Jason's reads in the dataset are treated as
data only.

## The dataset

`odin-data-2026-12-03.md` — everything the flare watch and the
quake-density log collected through Dec 3, 2026, 18:24 CST. Sources:
NOAA SWPC (GOES X-ray flux, solar wind, planetary Kp), USGS,
Open-Meteo ERA5 rain. Contents:

- **26** M-class-and-up flares
- **134** density/Kp watch runs, 30 minutes apart, Dec 1 05:53Z –
  Dec 4 00:23Z (runs before Dec 1 were lost when the state file was
  rebuilt)
- **10** logged M5.0+ zone quakes (Nov 21–29)
- **3** density crossings of the threshold of 10: Dec 1 23:23Z at
  30.4, Dec 2 03:23Z at 10.0, Dec 2 03:53Z at 11.0

## The rules, verbatim from the dataset

> - Flare-first rule: a quake before its flare does not count. Before flares doesnt count.
> - Miss rule (Dec 3): quake must land inside lag +/- 60 min and be M5+ to count as a hit on a crossing.
> - Model code is odin_scpm.py — this file is the data only, no model changes.

How the loop applies them:

- **Lag** = 1450 / charging density (the model's own lag).
- **Charging density** per quake: a recorded crossing where the record
  has one, else the quake row's Max 6h figure — the dataset's own peak
  density for the window holding the crossing.
- The capacitor discharge window (lag out to lag + 42 days) is
  deliberately **not** the hit window: the Dec 3 rule names lag
  ±60 minutes, and the loop applies the rule as written. The gap
  between the two windows is the saturation observation below.
- Ground-adjusted lag is not used: the dataset carries no telluric or
  conductivity values, so absorption is `None` and the plain lag
  applies — the same lag the frozen model produces.
- The record can only be scored **quake-anchored**: the three recorded
  crossings (Dec 1–2) are followed by no logged M5.0+ quake — the
  quake log ends Nov 29 and the watch history starts Dec 1.

## Result: 2 hits out of 10

**2 hits out of 10 logged M5.0+ quakes — 20% under the dataset's own
rules.**

| Quake (UTC) | Mag | Zone | Hours after last crossing | Charging density (source) | Lag (min) | Off by (min) | Verdict |
|---|---|---|---|---|---|---|---|
| 2026-11-21 10:09Z | M5.2 | Japan Izu/Bonin | 8.3 | — | — | — | miss |
| 2026-11-25 06:34Z | M5.2 | NZ Hikurangi | 2.8 | 32.4 (dataset Max 6h) | 45 | +123 | miss |
| 2026-11-26 01:48Z | M5.2 | NZ Hikurangi | 0.6 | 74.1 (dataset Max 6h) | 20 | +16 | **HIT** |
| 2026-11-26 02:09Z | M5.0 | NZ Hikurangi | 0.9 | 74.1 (dataset Max 6h) | 20 | +34 | **HIT** |
| 2026-11-26 19:33Z | M5.1 | Japan Izu/Bonin | 18.3 | — | — | — | miss |
| 2026-11-27 02:13Z | M5.0 | Vanuatu | 25.0 | — | — | — | miss |
| 2026-11-28 17:10Z | M5.5 | NZ Hikurangi | 16.6 | — | — | — | miss |
| 2026-11-28 17:38Z | M5.2 | NZ Hikurangi | 17.1 | — | — | — | miss |
| 2026-11-29 02:27Z | M5.1 | NZ Hikurangi | 25.9 | — | — | — | miss |
| 2026-11-29 20:29Z | M5.2 | Vanuatu | 43.9 | — | — | — | miss |

Why the misses missed:

- Seven quakes (Nov 21, Nov 26 19:33Z, Nov 27, both Nov 28, both
  Nov 29) landed 8.3 to 43.9 hours after their last crossing —
  outside every lag window the model can produce (maximum lag
  145 minutes at density 10, plus the 60-minute tolerance).
- The Nov 25 NZ Hikurangi quake had a window and missed it by
  +123 minutes — outside lag ±60.
- Flare leg, for the record: 6 of 10 quakes had no M-class flare at
  all in the 7 days before them (C-class only); the rest followed an
  M3.9 by 12 to 40 hours. The crossing, not the flare, is what the
  Dec 3 rule scores — and the flare-first ordering is satisfied by
  every quake scored, since each one's crossing precedes it on the
  record.

## Sensitivity — the density estimate matters

The headline 2/10 rests on the Max 6h charging-density estimate
documented above. The same rules under the other defensible
estimates:

| Charging-density estimate | Score |
|---|---|
| Dataset Max 6h peak (headline) | **2 / 10** |
| Floor density of 10 for every quake | 1 / 10 |
| Density at the moment of the quake | 0 / 10 |

Every number in the per-quake table is shown so anyone can re-derive
the score under any of these.

## What the data says about the tuning knobs

Observations only — no model rule was changed.

1. **Saturation effects — the strongest signal in the record.** 7 of
   10 quakes landed more than 3.4 hours after their last crossing —
   unreachable by any lag the model can produce — yet inside the
   42-day capacitor hold, and their own pattern labels read as stored
   charge released by rain (heavy 42-to-8-day rain columns; Jason's
   Vanuatu read has rain taking about 2 days to saturate). Release
   timing in this record is gated by saturation arriving, not by the
   charging lag. If any knob moves this score, it is this one.
2. **Ground impedance — untestable on this record.** The dataset
   carries no telluric or conductivity readings at all. Direction
   check: in the model, absorption only ever shortens the lag, and
   8 of 10 misses are quakes arriving *later* than the predicted
   release — shortening the lag pushes the wrong way for this
   dataset.
3. **Temperature — no data.** No temperature field exists anywhere in
   the dataset (the flare feed carries none either). Nothing in this
   record can say whether it would move the score.
4. **Earth-field resonance — no variation to score.** Kp across all
   134 watch runs stayed between 0 and 2 — a quiet field the whole
   window, so the model's polar share barely moved — and the 10
   logged quakes all predate the Kp record anyway.
5. **Release direction — cannot be scored here.** Every logged quake
   sits in a Ghost zone under the model's own deviation test:
   Vanuatu 72° off axis, Japan Izu/Bonin 99°, NZ Hikurangi 61°. The
   dataset holds no Direct or Grid zone quake at all; used as a
   filter, direction would zero the score by construction.

## The live ledger — scoring from here on

Historical scoring is half the instrument. The live ledger
(`odin-live-ledger.jsonl`, written by `odin_usgs.py` on every engine
tick) judges each new near-zone quake against the model's live
prediction for its zone — hit, miss, or no_prediction — under the
same Dec 3 window rule. It started empty of judgements by honesty:
at first live run the Sun was quiet, every zone was dissipating, and
all 74 near-zone quakes recorded `no_prediction`. Hit/miss judging
activates on its own the first tick where density reaches the
charging threshold. See docs/ARCHITECTURE.md.
