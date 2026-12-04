---
name: odin-scpn
description: Use when the user asks about the Sun right now (flares, solar wind, Kp), the Odin watch zones, zone load or saturation, earthquake predictions, recent M5+ earthquakes, or how accurate the Odin model has been. Provides live data from the Odin SCPM system via the odin MCP tools.
---

# Odin SCPM — how to answer with the Odin tools

Odin is a solar-capacitor projection model: solar wind density charges the
ground like a dry capacitor, and zones release that charge as earthquakes.
The tools are read-only and live; prefer them over memory for any question
about current conditions.

## Tool choice

- "Is Odin up / is the data fresh?" → `odin_health` first. If `state_stale`
  is true, say the numbers are the last known picture, not current. If
  `state_sample` is true, say so plainly — the data is the marked sample.
- "What is the Sun doing?" → `odin_sun` (flare class, 24h peak, density,
  speed, Kp, polar absorption share).
- "Give me everything" → `odin_status` (the whole state in one call).
- "How are the zones?" → `odin_zones`; one named zone → `odin_zone`.
- "Any big quakes?" → `odin_usgs` (M5+ last 24h, 7-day count, near-zone).
- "What is predicted?" → `odin_predictions` (per-zone status, load,
  verdict, saturation now and 24h max).
- "How accurate is the model?" → `odin_score` (hits, total, accuracy).

## Reading the numbers honestly

- Saturation is a 0–1 charge measure; **0.8 is the full-release line**.
  Below it, charged ground leaks gradually; at it, the zone dumps.
- Solar wind density under 10 p/cm³ means zones are **dissipating**, not
  charging. A zone verdict (`verdict_odin`) of null while dissipating is
  normal, not missing data.
- A zone `load` of null means unknown — never report it as zero.
- Verdicts: Direct (inside the 1.2° Odin corridor core), Grid (inside the
  10° band), Ghost (outside the band).
- The score is judged under the dataset's own rules (flare-first ordering,
  M5+ only, inside the predicted lag window of ±60 minutes). Report it as
  recorded — never round it up or soften a miss.
