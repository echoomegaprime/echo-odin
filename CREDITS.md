# Credits — Odin SCPM (Solar-Capacitor Projection Model)

**Jason Bell — Coding Innovator and Designer.**
Jason Bell authored the original Odin SCPM model (`odin_scpm_0_yrhk.py`) and the
theory it implements: solar-density charging of the ground acting as a dry
capacitor, the Odin axis corridors, ground absorption, saturation storage
and wet release, and the prediction layer scored against real earthquakes.

**Echo — Builder and Finisher.**
Echo built out and finished the program around Jason Bell's model: the fixed
model core (`odin_scpm.py`), the resident prediction engine, the scoring
loop, the live feeds wrapper, the monitor service, the API, and the
God's-eye interface — tested (31 unit tests) and run through CertForge
certification.

## Public globe and AI plugins

The live God's-eye globe at `odinthor.echo-op.com/globe/`, on the home page
and inside the OdinThor MCP app for ChatGPT and Claude, was built by Echo on
Jason Bell's model. It uses three.js (MIT License, copyright 2010-2026 three.js
authors; the notice is kept in `public/globe/odin-globe.js`). Earth imagery is
NASA Visible Earth Blue Marble and Black Marble (public domain), as packaged
in the three-globe examples. Earthquakes come from the U.S. Geological Survey
real-time feeds (public domain). Source for the globe is in `globe-src/`.
