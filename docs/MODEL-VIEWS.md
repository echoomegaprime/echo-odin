# Model views on the God’s Eye globe

Earth and the Home embed use one selector. Direct links are `/globe/?model=echo`, `/globe/?model=model-2`, `/globe/?model=odin-thor` and `/globe/#compare`. The existing `#odin-grid` and `#solar-events` links open Model 2 details. Model changes clear selected cards, hide unrelated layers, preserve the observed USGS layer selection and restore Echo layer preferences when returning. The monitoring dialog has no combined leaderboard. The four rules in the separate Bell comparison are a different experiment.

Jason Bell is the Coding Innovator and Designer. Echo is the Builder and Finisher. The experiments are for research. Follow official sources for warnings.

## Sources

- Echo uses the existing pinned Ed25519 key and the signed ODIN-hour-v1 summary. The UI checks the signature, protocol, publication clock, coverage and totals. A last verified record over five minutes old is marked stale. A failed signature or time regression clears scores. The summary clock measures publication, and the latest forecast has its own start time. A Vanuatu saturation of zero gets a coverage caution. No published forecasts or grades are changed.
- Model 2 uses the public God’s Eye snapshot from https://themostunlikely.github.io/gods-eye-view/data/odin.json. It is requested when the user selects the grid or opens Compare and refreshed while the page is visible. It contains geometry and measurements. A recent download alone cannot establish that observations are recent. The UI checks wind and magnetic observation times independently, allowing twenty minutes and a 30-second clock tolerance. Archived flags and aggregate traffic start hidden. No experimental flags are translated into model accuracy.
- The separate Odin-Thor slot reads `/globe/data/jason-odin-thor.json` from the site. The initial file explicitly says disconnected. Only supply output authorized for publication. The optional payload is a proposed interchange format. No owner publisher is installed here. A publisher can replace the initial placeholder with a same-origin JSON object containing model `jason-odin-thor`, schema `odin-view-v1`, status `published`, a nonempty revision, UTC timestamps `issued_utc` and `valid_until_utc`, and `paths` as arrays of longitude/latitude pairs in degrees. The UI checks structure, clock order and coordinate bounds. This feed relies on the website publisher and HTTPS. It does not authenticate the author or carry a calibrated performance score. Expired or rejected paths are removed. No private engine, repository access or map reconstruction is embedded.
- Open-page checks run once per minute, on foregrounding and on manual refresh. The view recomputes expiry while visible. A replacement server and external monitoring are outside this change.

## Verification and release

Build from the pinned dependencies. Run these commands in the repository root.

```sh
(cd research/jason && npm ci --ignore-scripts && bash build.sh && cmp stage/globe/odin-grid.js ../../public/globe/odin-grid.js)
node --test research/jason/*.test.mjs
python3 -B -m unittest test_odin_scpm
(cd site_runtime && python3 -B -m unittest test_public_site)
python3 -B energy/train_test.py public
python3 -B research/jason/test_views.py
```

The browser test accepts CHROMIUM for the browser path. Optional MODEL2_CAPTURE and ECHO_CAPTURE point to local copies of the public snapshot and signed trial summary. The test exercises the disconnected state, synthetic projection admission and removal, URL history, a zero-network Home iframe, six screen widths, and WebGL failure. The synthetic records never leave the test. A live check should confirm actual source access, cache behavior, timers, and revision on the serving host.

The release base is PR #18 at c5baf790b28d11101b2c8e2c33dc70fd00bdc004. The live Earth HTML and globe renderer matched that release before the change. Preserve existing runtime-only assets. Deploy only the reviewed static files. Install the stylesheet, initial disconnected JSON if absent, and rebuilt grid before the three HTML files. Never overwrite a publisher’s live output with the placeholder. Restore previous HTML and bundles together to roll back. Leave all ledgers, keys, model tasks and delivery services intact.

## Area and hour review

Select an Echo beacon, tap a gold Model 2 polygon, use the Model 2 list, or open Compare → Zone results. The list also works without WebGL. Desktop shows three columns and narrow screens stack the same cards. All five circles and the available public polygons have separate identities. A quake marker keeps its own detail card. To inspect that area choose it in Compare. Geometry labels describe longitude from the display axis, with Direct through 1.2°, Grid through 10° and Ghost beyond that.

The forecast-index.json file provides navigation only. The newest listed graded hour is selected on first open. The hour selection persists across areas. Refresh reloads the index and checks the selected hour. The app verifies each signed forecast and each global M5+ outcome independently against the pinned site key. A half-open UTC hour, exact center and radius, lead time, date, outcome delay, IDs and bounds are checked. The site evaluates 300 km epicentral distance using a 6,371 km sphere. A polygon uses the union of the current public rings with shortest spherical edges, including the boundary. This is a new retrospective spatial query, not the polygon publisher's grade. A match in two areas is still a single event. No catalog result is inferred from a failed request or stale flags.

## Optional publication contract for the two other models

For a future authorized publisher, list the hour start (Unix seconds) under comparisons in the index and provide forecast-START-comparison.json under /globe/data/ with the same signed envelope as the existing records. This website only reads records. No publisher, credentials or trial changes are included. The site signature attests to a receipt. It does not authenticate the original model author. A trusted publisher must verify owner signatures, identical input digests and prior submission times independently before signing. Public site receipts alone cannot prove a controlled trial.

The signed message uses protocol ODIN-zone-v1, start, seconds 3600, minMagnitude 5 and rows. Each row includes model (jason-odin-thor or jason-model-2), revision, issued, received, shape, probability and a native boolean flag. Both timestamps are UTC seconds in the 30-to-5-minute pre-hour window, with receipt no earlier than issue. Each exact target is [name,latitude,longitude,300] or [name,polygons] with the full ordered longitude-latitude rings. Only one row per model and shape is accepted. Explicit zero is valid. Missing, duplicate, late, invalid and mismatched rows receive no grade. Never fill a missing value from the neighboring model or an archive label.

For browser evidence, give test_views.py the two existing captures and optionally SITE_CAPTURE (public snapshot) and HOURS_CAPTURE (object keyed by forecast-index, forecast-1797876000-issue and forecast-1797876000-outcome, each with its unmodified public JSON value). The fixture replays a signed Japan event, removes future navigation at the replay clock, switches area, injects a corrupt signature in memory and checks a quiet result and a touchscreen tap. ZONE_PREVIEW optionally saves the comparison screenshot. Captures stay outside version control.
