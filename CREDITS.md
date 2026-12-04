# Credits — Odin SCPM (Solar-Capacitor Projection Model)

**Jason — Coding Innovator and Designer.**
Jason authored the original Odin SCPM model (`odin_scpm_0_yrhk.py`) and the
theory it implements: solar-density charging of the ground acting as a dry
capacitor, the Odin axis corridors, ground absorption, saturation storage
and wet release, and the prediction layer scored against real earthquakes.

**Echo — Builder and Finisher.**
Echo built out and finished the program around Jason's model: the fixed
model core (`odin_scpm.py`), the resident prediction engine, the scoring
loop, the live feeds wrapper, the monitor service, the API, and the
God's-eye interface — tested (31 unit tests) and run through CertForge
certification.
