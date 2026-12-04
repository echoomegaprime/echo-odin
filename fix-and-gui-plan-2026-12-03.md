# Odin-SCPM — fix plan and God's-eye GUI design (Lyra, 2026-12-03)

## Part 1 — Fix the errors and make the program whole

### Code fixes (from Lyra's panel analysis)
1. **base_constant pass-through.** ground_adjusted_lag must pass its base_constant into calculate_charging_speed. One line; today the tuning knob is dead.
2. **Verdicts carry a step code.** evaluate and ground_adjusted_verdict return a machine code (DIRECT / GRID / GHOST) alongside the label. Labels are generated from the code, never parsed back out of strings.
3. **Two verdicts, shown separately.** Output always shows the geometric verdict (deviation from the Odin axis) AND the ground-adjusted verdict. Ground can upgrade the call, but it never rewrites the geometry's wording.
4. **Wet release keeps its cliff — Bob's correction, voice, 2026-12-03 18:16 CT.** The instant drop-off at the saturation threshold is the physics, not a bug: the ground acts as a dry capacitor, so when saturation completes the circuit the whole charge dumps at once. The binary full release at threshold STAYS. The only refinement: below threshold, the slow leak may carry a rate (wetter leaks faster), but nothing grades the dump itself.
5. **Unknown is not zero.** Ranking keeps None loads as "unknown" and sorts them below scored zones but visibly; dissipating zones keep their flare charge figure on the readout instead of a flat 0.0.
6. **forecast_release_window gets a real no-data result** — distinct from "forecast says it never crosses."
7. **Input validation.** Saturation clamped to 0–1, latitude/longitude range-checked, Kp rejected outside 0–9, longitude normalised before the deviation wrap.
8. **charge_still_stored gets wired in** — the forecast layer uses it to answer "is the banked charge still in the ground" for a zone at a given hour. No dead code.
9. **Jason's constants move to a config file** (odin_config.json): 1450, refs, 42 days, 0.8 threshold, Kp step, axis meridian. Jason corrects numbers without touching code; every run logs which config produced it.
10. **A test suite locks v1 behaviour** before any of the above lands, so the frozen core stays frozen in fact.

### Make it whole — the two missing organs
11. **Live feeds.** Today the model eats hand-typed numbers. Wire it to: NOAA SWPC for GOES X-ray flux (flare class) and solar wind density/speed (DSCOVR), SWPC Kp index, and Open-Meteo for rainfall/soil-moisture saturation per zone (the forecast layer already assumes it). Telluric and conductivity start as a per-zone table Jason fills in; station feeds can replace them later.
12. **The scoring loop (backtest).** Every prediction is logged with its timestamp and config. A scorer pulls the USGS catalog for each zone's release window and marks hit or miss, magnitude vs release mode (leak should mean small tremors, full should mean the real event). Scores accumulate per zone and per constant set — that is what turns "Jason corrects the numbers" into calibration by evidence.

### The built-in prediction model (Bob's order, voice, 2026-12-03 18:17 CT)
13. **An analysis model lives inside the program.** Not a hand-run script: a resident engine that (a) watches the live feeds continuously, (b) runs the full prediction layer on every new flare and every Kp/density change, (c) keeps per-zone charge state between events (banked charge, hold clocks, saturation), (d) issues the 24-hour warnings itself, and (e) feeds its own predictions into the scoring loop and recalibrates Jason's constants against outcomes. The fixed Odin-SCPM functions are its physics core; the engine is what makes it a running predictor instead of a calculator. It runs as a service on FORGE and drives the God's-eye map live.

## Part 2 — The GUI: God's-eye view

The map is the interface. One screen, the whole Earth seen from directly above — God's eye — with the model drawn on it live.

- **The globe/map fills the screen** (world map, top-down). The Odin axis is drawn as a glowing meridian band at -120.5°: a bright 1.2° core corridor inside a fainter 10° grid band, wrapping through the antipode in the Southern Indian Ocean, which gets its own marker — the alternative conductor path made visible.
- **Zones are living markers.** Each watched zone is a pin whose size and heat colour show its current load. A ring around the pin is its release window: the ring fills as the window approaches and pulses when the zone is inside it. Leak mode smoulders; full-release risk flares.
- **The Sun feed sits at the top.** Latest flare class, solar wind density, Kp — and the split bar: this much the poles absorb, this much reaches the ground. When a flare fires, you watch the ground share light up the zones in load order.
- **A timeline scrubber runs along the bottom.** Drag forward through the next 24 hours (saturation forecast) out to 42 days (capacitor hold) and the map re-draws itself at that hour: which zones cross the full-release line, when, and in what order. The 24-hour mega-quake warning is just the map at hour +24 with the crossing zones lit.
- **Click any zone for its card:** both verdicts, deviation, load, window in plain words ("goes full in about 6 hours"), saturation curve, and its track record.
- **A scoreboard strip** keeps the model honest on the same screen: predictions made, windows hit, windows missed, per zone. Jason sees at a glance whether the model is earning trust.
- **Build:** a web app on FORGE (per the all-sites-on-FORGE rule), Python backend running the fixed model on the live feeds, map front end, works on Bob's phone as an installable page like Roofline. Phase 00 Lyra Inject from the start, per standing orders.

## Addendum — Bob's spec, voice, 2026-12-03 18:15 CT

- **Odin and Thor are two different things.** The model and the map carry TWO separate axes/junctions — an Odin axis and a Thor axis — never merged into one. Each gets its own corridor, its own verdicts, its own load path.
- **The Odin–Thor junction runs through the mountain in Antarctica — "that magnetic point."** On the God's-eye map the junction is drawn in Antarctica, through the mountain, at the magnetic point, and the axes connect there.
- OPEN, to pin with Bob/Jason: the exact mountain and the exact coordinates of the magnetic point (literal south magnetic pole vs the model's own point). Do not invent coordinates — the design holds the slot until the point is named.

## Addendum — Bob's account and open items, voice, 2026-12-03 18:19 CT

- **Bob's account (unverified):** the Russians had a patent for this in the 1940s, but it is not accepted by academia because it runs off "the lighter stuff," and Bob reads that as the government lying. Recorded as his statement, not as a verified fact — no patent number or source on record.
- **Argon — OPEN.** Bob ordered the panel to include Argon; Argon matches no seat or app anywhere in the fleet, so it was not run. Fix/resolve when Bob is back: identify what Argon is and get its review into the consensus before the enhanced version is final.

## Order of work
1. Tests lock v1 → code fixes 1–8 → config file.
2. Live feeds in, hand-typed inputs become overrides.
3. Scoring loop on, backtest against the last year of flares and quakes.
4. God's-eye GUI on top of the verified engine.
Panel consensus (Fable, Astra, Gemini) folds into step 1 when their reviews land.
