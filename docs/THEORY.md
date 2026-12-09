# Odin SCPM — Theory

The model, layer by layer, as implemented in `odin_scpm.py`. The core is
Jason's design: every constant in it is a first-pass named parameter
that Jason corrects. The 2026-12-03 fixed build changed no model rule —
it repaired how verdicts are decided and graded the leak below the
release threshold (see "What the fixed build changed" at the end).

## Design intent, in Jason's words

From the model's own layer notes:

- "Flare first, then density charges the ground; the poles absorb much
  of it, and when the field gets low the charge can directly impact;
  dry ground stores it, wet ground releases it."
- On storage: "quakes charged for time then seemingly random are not
  random — the charge was stored, then discharged."
- On release: "the ground being dry would hold the charge, the wet
  layer would be the connection, so as the ground gets more saturated
  that's how it releases the charge… Wet enough to instantly complete
  the circuit, the whole charge goes at once. That's why a quake can
  come with no signs: the rain saturated the ground and finally made a
  connection strong enough to release the charge."
- The model uses **no vibration input** — ground shake is not a signal
  here.
- Resonance: "when the resonance is weak, there is a lot charging — the
  poles are not strong enough to deflect." The resonance feed (Tomsk)
  is dark, so resonance cannot drive the model yet; Kp is the working
  lever until that source is back.

## 1. Charging — solar density and the lag

`calculate_charging_speed(solar_density, base_constant=1450)`

- Density below **10 protons/cm³** (Jason's threshold, set 2026-12-01):
  the charge dissipates. The function returns `None`, and the zone's
  status is *dissipating* — a flare may have fired, but with a calm
  wind nothing is stored and there is nothing to release.
- At or above the threshold, the charging lag is:

  **lag (minutes) = 1450 / density**

  At the threshold density of 10 the lag is 145 minutes — the longest
  lag the model can produce. At density 58.9 (the demo case) it is
  about 24.6 minutes; at 74.1 (the strongest charging window in the
  scored record) about 20 minutes.

## 2. Ground absorption

`ground_absorption(telluric_mV_per_km, conductivity_S_per_m)` —
Jason's ground extension (2026-11-25): "ground affects absorption and
effect." Two inputs, both required:

**absorption = (telluric / 1.5) × (conductivity / 0.01)**

The references are quiet-day typical values (1.5 mV/km telluric,
0.01 S/m conductivity), so an absorption of 1.0 means typical ground.
The telluric reference is the measured CONUS median of NOAA SWPC's
Empirical EMTF 3D geoelectric field on quiet days (1.83 and 1.11 mV/km
on 2026-12-08/09; quiet fields are 1–6 mV/km). Until 2026-12-09 it was
100 mV/km, 30–100 times the measured value, which put every quiet-day
reading in the "< 0.25, downgrade" band (finding F7 in
`docs/ACCURACY_RESEARCH.md`, PR #14).
Higher absorption = the ground absorbs more charge. If either input is
missing, absorption is `None` and every ground effect below falls back
to the plain model.

`ground_adjusted_lag` applies absorption to the lag — stronger
absorption charges faster, so the lag shortens:

**adjusted lag = lag / (1 + absorption)**

Absorption also moves verdicts one step (Section 6) and scales zone
load (Section 5).

## 3. Capacitor storage — the 42-day hold

`capacitor_hold_days(conductivity)` — dry ground stores charge; wet
ground leaks it away:

**hold (days) = min(42, 42 × (0.01 / conductivity))**

At the reference conductivity the hold is the full **42 days** (six
weeks, dry season). Wetter, more conductive ground shortens the hold in
proportion.

`capacitor_discharge_window(lag, hold)` gives the window in minutes
after charging starts: earliest = the lag; latest = lag + hold × 1440.
A quake inside that window was, in the theory, charged rather than
random. (Note: the scoring rules deliberately do **not** use this wide
window as the hit window — see docs/SCORING.md.)

## 4. Wet release — the cliff and the graded leak

`wet_release_mode(saturation, release_threshold=0.8)` — saturation is
ground wetness on a 0.0–1.0 scale (from rainfall / soil-moisture data
under the target):

- **Saturation ≥ 0.8: full release.** The wet layer completes the
  circuit and the whole stored charge goes at once. The cliff at the
  threshold is by design — Bob's ruling (2026-12-03): the ground acts
  like a dry capacitor, with an instant drop-off when it hits its
  limit.
- **Below 0.8: leak.** Charge bleeds off slowly — small tremors.

`wet_leak_rate(saturation)` (2026-12-03 fix) grades the leak instead of
leaving it flat:

**leak rate = 0.5 × (saturation / 0.8)² per hour**

Dry ground leaks nothing; just under the threshold the leak approaches
half the stored charge per hour. At or above the threshold there is no
leak to grade — the release is full — so the rate is `None`.

## 5. The prediction layer

Built on top of the frozen core (2026-12-03); it only calls the layers
above.

**Polar absorption** — `polar_absorption_share(kp, base_share=0.9,
kp_step=0.1)`:

**polar share = clamp(0.9 − 0.1 × Kp, 0, 1)**

At Kp 0 the poles take 90% and the ground 10%. Each Kp step disturbs
the field, the poles absorb less, and more reaches the ground direct;
at Kp 9 the poles take ~0. The ground share is `1 − polar share`.

**Flare charge** — `flare_charge_units(peak_flux)`: flare strength in
M1.0 units, `peak_flux / 1e-6` with flux in W/m² (GOES 0.1–0.8 nm).
M1.0 = 1.0, M9.8 = 9.8, X1.1 = 11.0.

**Zone load** — `predict_zone_release(...)` combines the path:

**load = charge units × ground share × (1 + absorption)**

with the plain `(1 + 0)` uptake when no ground data exists. If charge
or the Kp split is unknown, load is `None` — unknown is never reported
as zero. A dissipating zone reports load 0.0 with its flare charge
still shown.

`predict_activity(...)` ranks all zones by load, highest first, and
returns the polar split alongside.

## 6. The axes and the verdicts

![Odin and Thor axes](../assets/axes-diagram.png)

Each zone is judged by its longitude deviation from an axis meridian,
wrapped at 180°:

| Band | Deviation | Meaning |
|---|---|---|
| **Direct** | ≤ 1.2° | Core axis corridor |
| **Grid** | ≤ 10° | Within the geometric limit |
| **Ghost** | > 10° | External to the axis node |

- **Odin axis:** meridian **−120.5°**. Its antipodal pair (latitude
  negated, longitude ±180°) is the alternative conductor path — the
  demo target at 40.2°N, 121.4°W pairs to 40.2°S, 58.6°E in the
  southern Indian Ocean.
- **Thor axis:** a **separate** axis with its own corridor and its own
  verdicts, never merged with Odin's. Its junction with the Odin axis
  runs through the mountain in Antarctica at the magnetic point.
  **The Thor meridian is pinned at +29.5°** (Bob, 2026-12-04), antipode
  −150.5°, and the junction at the Antarctic magnetic point is pinned at
  lat −78.0°, lon 110.0°. `thor_axis_meridian` defaults to `29.5`, and
  Thor verdicts run off +29.5° exactly as Odin verdicts run off −120.5°:
  Direct within 1.2°, Grid within 10°, Ghost beyond. The God's-eye
  interface draws the Thor axis and the junction solid, flagged
  confirmed. Passing `thor_axis_meridian=None` explicitly still holds
  the Thor slot empty.

**Verdict discipline (2026-12-03 fix).** Verdicts are decided as
machine step codes — DIRECT, GRID, GHOST — and labels are generated
from the codes, never parsed out of label text. Ground absorption
moves the adjusted call one step (≥ 1.0 upgrades, < 0.25 downgrades),
with one hard rule: **the adjusted code can be DIRECT only if the
geometric code is DIRECT** — ground can support a call, it cannot
invent a corridor. When ground moves a call, the label says so plainly
and shows the geometric deviation it stands on; every prediction
carries the geometric verdict and the adjusted code separately.

## 7. The saturation forecast

`forecast_release_window(saturation_now, saturation_forecast_24h)` —
Jason's 24-hour notice layer (2026-12-03): given the current
saturation and an hourly 24-hour forecast, it returns the hours until
saturation first reaches 0.8 and the mode — *full* if it crosses inside
24 hours, *leak* if it stays below, 0 hours if the zone is already at
or over the line. The forecast exists to give a day's notice on
charging danger areas before banked charge releases.

## Honest-data discipline

Throughout the model, missing data returns `None` rather than an
invented number: no Kp, no ground readings, no saturation — the model
says so, and downstream layers (ranking, the interface, the API)
preserve the distinction between *unknown* and *zero*.

## What the fixed build changed (2026-12-03)

Relative to Jason's frozen original (`odin_scpm_0_yrhk.py`, untouched):

1. `ground_adjusted_lag` now passes its `base_constant` through — in
   v1 the tuning knob was silently dropped on the ground path.
2. Verdicts are step codes with generated labels, and DIRECT is
   geometry-gated (Section 6).
3. The leak below 0.8 is graded (Section 4). The cliff itself is
   unchanged, per Bob's ruling.
4. Thor stands as a separate axis through the same machinery, its
   meridian deliberately unset.
5. The demo derives its antipode hemisphere labels from the actual
   signs instead of hardcoding them; demo output is unchanged.

Everything else — the density threshold of 10, the lag math, the
42-day hold, polar absorption, M1.0 flare units — is v1 exactly.
