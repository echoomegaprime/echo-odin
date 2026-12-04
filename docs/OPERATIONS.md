# Odin SCPM — Operations

Running the live system day to day. Everything lives on QUENCH in
`D:\ECHO_OMEGA_PRIME\01_WORKSPACES\odin-review\` and runs under
QUENCH's Python 3.14.7.

> **The `py` launcher on QUENCH is broken.** Every launcher and
> command below uses the full interpreter path,
> `C:\Program Files\Python314\python.exe`. Never substitute `py`.

## The two services

| Service | Scheduled task | Trigger | Tick / bind |
|---|---|---|---|
| Monitor | `OdinMonitor` | Logon, interactive session | Every 300 s |
| API | `OdinApi` | Logon, interactive session | 0.0.0.0:8977 |

Both survive SSH disconnects and restart at logon.

### Monitor — `OdinMonitor`

Runs `run_odin_monitor.cmd` → `odin_monitor.py`. Each tick it pulls
the live feeds, runs the prediction engine over the five zones,
checks the alert rules, and writes `odin-state.json` atomically.

```text
schtasks /end /tn OdinMonitor      stop (also ends the Python child)
schtasks /run /tn OdinMonitor      start / restart
schtasks /delete /tn OdinMonitor /f   remove the task entirely
```

Manual runs, from the build folder:

```text
C:\Program Files\Python314\python.exe odin_monitor.py --once
C:\Program Files\Python314\python.exe odin_monitor.py --interval 30
```

### API — `OdinApi`

Runs `start-odin-api.cmd` → `odin_api.py` (FastAPI + uvicorn). It
re-reads `odin-state.json` on every request, so monitor state changes
are visible immediately — no API restart needed when the state file
updates.

```text
schtasks /end /tn OdinApi          stop
schtasks /run /tn OdinApi          start / restart
```

Check it: `curl http://127.0.0.1:8977/health` on QUENCH (or the LAN /
Tailscale addresses in docs/API.md).

## Files that matter

| File | What it is |
|---|---|
| `odin-state.json` | The shared live state. The single source every consumer reads. |
| `odin-monitor.log` | Monitor output, appended by the launcher. |
| `odin-api.log` | API output, appended by the launcher. |
| `odin-alerts.jsonl` | One JSON line per alert event (ts_utc, type, message, numbers). Created when the first event fires — the file legitimately does not exist while the Sun is quiet. |
| `odin-live-ledger.jsonl` | One line per near-zone quake judged against live predictions (hit / miss / no_prediction). |
| `odin-monitor-internal.json` | Monitor bookkeeping (seen flare, previous peaks and saturations). Not part of the state contract — do not edit. |

## Alert rules

All four are edge-triggered, and the first tick after startup seeds a
baseline so startup itself fires nothing.

| Type | Fires when |
|---|---|
| `flare_new` | The latest GOES flare's peak time is new since the last tick **and** its peak flux is M1.0 or stronger (≥ 1e-5 W/m²) |
| `flare_new_24h_peak` | The 24-hour GOES peak flux rises above the previous tick's peak, at a new peak time |
| `saturation_crossing` | A zone's saturation crosses from below 0.8 to 0.8 or above — the full-release line |
| `saturation_forecast_full` | A zone's 24-hour forecast first reaches full release (once per zone until the forecast clears) |

Alerts append to `odin-alerts.jsonl`; the state file's `alerts` list
carries the 10 most recent alert messages, and `GET /flares` surfaces
the flare ones.

## Daily checks

1. **State is fresh.** `GET /health` — `state_age_seconds` should be
   under ~300 (one tick) and `state_stale` false. Stale means the
   monitor has not written in over 900 s: check `OdinMonitor` is
   running and read the tail of `odin-monitor.log`.
2. **Both tasks are running.** `schtasks /query /tn OdinMonitor` and
   `/tn OdinApi`. If a task is missing, it was deleted — recreate it
   from the launcher .cmd files or restore from the build reports.
3. **The picture makes sense.** `GET /status` — density under 10 with
   all zones dissipating is the normal quiet-Sun picture, not a
   fault. Saturations near 0.8 deserve a look at `/predictions`.

## Engine and scoring by hand

```text
C:\Program Files\Python314\python.exe odin_engine.py            one live pass
C:\Program Files\Python314\python.exe odin_engine.py serve 300  resident loop
C:\Program Files\Python314\python.exe odin_score.py             re-score the record
C:\Program Files\Python314\python.exe -m pytest test_odin_scpm.py   31 tests
```

## God's Eye View — status

Odin's own God's-eye page is served by the API at `/` from
`odin-gods-eye.html` in the build folder — no separate service. The
external God's Eye View globe application is **not** recorded as
installed in the build reports as of 2026-12-03; if it is installed
later, its task name, port, and stop/restart commands belong in this
document, added from the install report — not before.

## Certification note

The CertForge signed verdict on the current build expires
**2026-12-11**. Re-certification to PRODUCTION_READY requires a
production deployment enrolled for CertForge production E2E
attestation; see the README's project status. Day-to-day operation
of the QUENCH deployment does not depend on the verdict.
