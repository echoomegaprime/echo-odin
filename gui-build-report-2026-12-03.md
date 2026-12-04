# Odin God's-eye interface + scoreboard — build report (2026-12-03)

Builder leg: Gemini's assigned leg, built directly by Lyra's crew after the seat produced no output. Sources read first: fix-and-gui-plan-2026-12-03.md, lyra-analysis-2026-12-03.md, and odin_scpm_0_yrhk.py (vocabulary and output shapes taken from predict_zone_release / predict_activity).

## What was built

odin-gods-eye.html — a single self-contained HTML file (37,177 bytes), inline CSS and JS, zero external dependencies, no map tiles. The Earth view is drawn on a canvas in equirectangular projection with a hand-drawn coarse continent set and graticule.

On the screen:

- Sun feed strip across the top: latest flare class, solar wind density and speed, Kp, and the polar split bar — poles absorb vs ground receives, driven by polar_share / ground_share.
- The Odin axis drawn as a glowing meridian band at −120.5°: a bright 1.2° core corridor inside a fainter 10° grid band, repeated at the antipodal meridian (59.5°E) with an antipode marker for the first zone (the alternative conductor path).
- The Thor axis drawn as its own separate corridor (violet, dashed edges) — never merged with Odin.
- The Odin–Thor junction drawn in Antarctica as a triangle marker at the magnetic point slot.
- Zones as living pins: size, heat colour and pulse speed scale with load; a ring around each pin fills over the 24 hours before its release window and goes solid inside the window (red ring = full release, amber = leak); unknown load is a grey hollow pin, never shown as zero; dissipating zones render dimmed with their flare charge still on the card.
- Timeline scrubber along the bottom: 0 to 1008 hours (42 days, the capacitor hold limit), with Now and Play controls. Scrubbing re-draws every zone at that hour and re-ranks the scoreboard's top-loaded list.
- Scoreboard panel: scored accuracy, predictions made, windows hit, windows missed, top loaded zones at the scrub time, and the per-zone track record.
- Click any pin for its zone card: both verdicts (geometric and ground-adjusted, shown separately), deviation, load at scrub time, charge units, saturation at scrub time, release mode, the window in plain words ("Goes full in about 9 hours"), hold days, track record, and a saturation sparkline with the 0.8 full-release threshold and a scrub-time marker.

Scrub display rules (also documented in the file's contract comment): full release holds its load until eta, flares inside the window, then drops to 10% at once — Bob's dry-capacitor cliff, never graded; leak decays to 75% of remaining load per day after eta; past hold_days the banked charge is expired and shows 0; null load stays unknown at every scrub time.

## Data contract

The page renders one object, ODIN_DATA, defined in a clearly marked script block. The full contract is in a comment at the top of the HTML file. Shape mirrors the engine: sun (flare class/flux, density, speed, Kp), polar_share, ground_share, axes (Odin meridian/core/grid, Thor meridian + confirmed flag, junction), scoreboard (predictions/hits/misses), and zones carrying the predict_zone_release fields (status, load, charge_units, verdict_geo and verdict_ground as code+label objects per the fix plan, release, saturation, lag/window/hold) plus registry lat/lon, a saturation_curve out to 1008 hours, release_eta_hours, and the per-zone scoring record. The embedded data is labelled SAMPLE; the engine crew swaps in live JSON of the same shape without touching the page.

Two slots are placeholders by design, per the plan's do-not-invent rule: the Thor meridian (29.5 in the sample) and the junction coordinates (−78, 110 in the sample) both carry confirmed=false, render with an on-screen "placeholder / unconfirmed" tag, and are single fields for Bob/Jason to pin.

## Verification

- node --check passed on both script blocks (data block and main block) — no syntax errors.
- Full headless execution: the complete page script ran under Node against a DOM/canvas stub for several animation frames, exercising the draw path, all seven sample zones at ten scrub times each, every zone card, the sparkline, the scoreboard and the sun bar — no runtime errors.
- Display rules verified numerically in the same run: Vanuatu (full release) load 118.4 before and inside its window, 11.84 after — the cliff fires; Aleutian Arc load stays null at hour 500; Midland (38-day hold) reports expired at hour 1008.
- Not done: no pixel-level render in a real browser was performed from this VM. The page should be eyeballed once when it is served from FORGE.

## Notes for the merge

- This is the standalone page per the build split. The plan's FORGE web-app deployment (Python backend on the live feeds, installable page, Phase 00 Lyra Inject registration) is the deployment step that wraps this file — the page's data contract is the seam the backend feeds.
- When Jason pins the Thor meridian and the Antarctic junction point, only the axes block of ODIN_DATA changes.
