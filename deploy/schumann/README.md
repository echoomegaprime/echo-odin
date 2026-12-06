# Schumann gauge — deploy (2026-12-05)

`odin_schumann.py` reads the Schumann resonance off the Tomsk observatory's
live charts and gives Odin a gauge that sits **beside** the model. It never
feeds the telluric model or any of its values: no model rule, threshold or
number changes.

## What the gauge means

Bob, 2026-12-05 18:00 CT: the lower the Schumann resonance, the more direct
the hit the sun-facing side of Earth takes; the higher it is, the more the
poles absorb.

- **Reading:** mode 1 frequency (`f1`, Hz) by default. Set
  `ODIN_SCHUMANN_MEASURE` (`f1`–`f4`, `a1`–`a4`, `q1`–`q4`) to gauge another
  value.
- **Needle:** where the newest reading sits among the last 72 hours of
  readings, 0 (lowest) to 100 (highest). Bottom third reads
  `sun-facing side`, top third `poles`, the rest `between`.
- **Sun-facing now:** the subsolar point and the watch zones that are in
  daylight at the moment, so "the sun-facing side" names real places.
- **Stale:** a reading more than 3 hours old is flagged.

## Where the numbers come from

Tomsk State University's Space Observing System publishes only chart images,
in Tomsk time (UTC+7):
`https://sos70.ru/provider.php?file=srf.jpg` (frequency), `sra.jpg`
(amplitude) and `srq.jpg` (Q-factor). The reader:

- finds each mode's trace by colour and follows it column by column (12
  columns an hour);
- reads each mode's six axis labels with a template reader for the charts'
  5x9 digit font, drops labels that disagree (the logo hides one), and needs
  three agreeing labels;
- reads the three dates printed above the chart to place the time axis.

On the live charts of 2026-12-06 it read 23 of 24 axis labels, one missed under the
logo. Drawn back over the charts, every digitized point sat on its trace.
Precision is about one pixel, which is 0.01 Hz for mode 1 frequency. The tips of the sharpest spikes (Q and amplitude) can read 2-3 pixels low.

Every 15 minutes, when the engine builds a picture, a background thread
refreshes `schumann-history.json` next to the code. A tick never waits on
Tomsk. The history keeps every reading, so the record grows past the three
days the charts show.

## What gets wired

`apply_patch.py` patches whichever of these are present, all or nothing,
after backing each one up as `<name>.bak-<stamp>-pre-schumann`:

| File | Change |
|---|---|
| `odin_engine.py` | `current_picture()` adds `picture["schumann"]`; the readout prints the gauge under the polar/ground line |
| `odin_state.py` | the state carries a `schumann` section |
| `odin_monitor.py` | the state carries it, every alert event carries the reading at that moment, the tick log line names it |

## Deploy on QUENCH (PowerShell)

```powershell
cd D:\ECHO_OMEGA_PRIME\01_WORKSPACES\odin-review
$py = "C:\Program Files\Python314\python.exe"
$sha = "<commit of this PR>"
$base = "https://raw.githubusercontent.com/echoomegaprime/echo-odin/$sha"
New-Item -ItemType Directory -Force _schumann_patch | Out-Null
foreach ($f in "odin_schumann.py", "test_odin_schumann.py", "deploy/schumann/apply_patch.py") {
    Invoke-WebRequest "$base/$f" -OutFile ("_schumann_patch\" + (Split-Path $f -Leaf))
}
Get-FileHash _schumann_patch\* -Algorithm SHA256   # compare with the table below
Copy-Item _schumann_patch\odin_schumann.py, _schumann_patch\test_odin_schumann.py .
& $py odin_schumann.py refresh                      # seeds the history from Tomsk
& $py _schumann_patch\apply_patch.py . --dry-run
& $py _schumann_patch\apply_patch.py .
& $py -m pytest -q test_odin_schumann.py test_odin_scpm.py
Stop-ScheduledTask OdinMonitor; Start-ScheduledTask OdinMonitor
Get-Content odin-monitor.log -Tail 3                # "... schumann=poles" or similar
```

| File | SHA-256 |
|---|---|
| `odin_schumann.py` | `d0e5fe16910b6a159b8e9abdded2c327a60c870240c6723fbf200e5fd0dd640b` |
| `test_odin_schumann.py` | `41e96233edff070bbeaf90b06617e04809919832ac3cae8fd1bf60eb99905b03` |
| `apply_patch.py` | `9f9ff4927dbf4ba7ad80798e4dcaf1f17417505af6148b0c05c20d8979c1f03c` |

## Undo

```powershell
cd D:\ECHO_OMEGA_PRIME\01_WORKSPACES\odin-review
Get-ChildItem *.bak-*-pre-schumann                  # note the stamp
# for each of odin_engine.py, odin_state.py, odin_monitor.py:
Copy-Item odin_engine.py.bak-<stamp>-pre-schumann odin_engine.py -Force
Stop-ScheduledTask OdinMonitor; Start-ScheduledTask OdinMonitor
```

With the patch undone the engine never imports `odin_schumann.py`; the
history file can stay or go.
