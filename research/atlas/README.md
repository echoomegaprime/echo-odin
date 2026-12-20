# ODINTHOR Earth observations

Earth → Layers or /globe/#layers. Choose one or more feeds. Search enabled records, click a result or globe marker to fly to the point, and follow new aircraft or vessel reports by unique label. Labels can be reused. No track interpolation or identity verification. Do not use for navigation, evacuation or emergency dispatch.

* Planes — selected observed commercial callsigns in a 250 nautical mile radius of Abilene, Texas. ADSB.lol, under ODbL 1.0. The filtered database is separately downloadable from each frame's source panel. Refresh 4 min, expires after 7 min.
* Ships — named commercial AIS, Baltic region. Fintraffic / digitraffic.fi, CC BY 4.0, joined and filtered by category, age and area. Refresh 2 min, expires after 15 min.
* Fires — NASA LANCE FIRMS global MODIS and VIIRS thermal anomalies over 24 hours. The most recent pixel per displayed cell is retained on dense days. These can include non-fire heat. Refresh 30 min.
* Cameras — TxDOT Midland–Odessa, Austin and Caltrans roadway directories, hourly. Current provider image links only, age and availability vary. TxDOT stills are fetched on demand and cached in memory for 45 seconds. No image archive. City shortcuts use approximate areas, divided at longitude −102.28.
* Electric field — NOAA SWPC 3D EMTF, US survey grid. Five-minute refresh. Four previous hourly samples on initial collection where available. Current proxy assumes uniform 50 ohm metres. No direct ground-current observations.
* Quakes — USGS reported M2.5+ earthquakes over 24 hours. Five-minute refresh. Independent of the base Earth's earthquake control.

Replay uses the latest saved frame at or before the chosen UTC time for each enabled feed. Reports expire against that clock. Other Earth panels keep their own clocks. One day of frame history accumulates from deployment with 30 minutes of file grace for open replays. Timestamps for camera locations are directory checks. Earlier geological, atmospheric or traffic observations are never synthesized.

Build with npm ci --ignore-scripts in research/jason then bash research/atlas/build.sh from the root. Three.js is covered by public/globe/odin-notices.txt. Use the matching atlas.js and index.html in stage/globe. The odinthor-atlas user timer runs refresh.py every minute with per-source intervals, writing validated JSON atomically. Check with python3 -B research/atlas/verify.py public/globe/atlas and python3 -B research/atlas/browser.py https://odinthor.echo-op.com. Stop and disable that timer and restore the previous Earth index to roll back. No changes to the signed forward trial, SMS or alert distribution.

## Optional Google 3D transition

depth.js is staged separately and excluded from the public bundle pending approval for metered map loads. The intended entry point is installDepth(globe, browserKey) with a verified HTTP-referrer restricted Maps JavaScript API browser key. Never insert a server credential. The transition uses the current globe center and nominal height at the zoom limit. The detailed map must become steady before the crossfade. A larger exit threshold avoids oscillation and transfers the center back to the globe. Verify both directions with actual Google imagery before enabling by default. External Google Earth and Street View links remain available independently.
