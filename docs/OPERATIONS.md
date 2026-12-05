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

## API key gate (optional, off by default)

The API ships **ungated**: with no key configured it behaves exactly
as it always has (open on the LAN/Tailscale). To gate it:

1. Choose a key value yourself — the code sets and ships none.
2. Set the environment variable `ODIN_API_KEY` to that value in the
   environment of the `OdinApi` task (e.g. in
   `start-odin-api.cmd`: `set ODIN_API_KEY=<value>` before the
   python line).
3. Restart the task (`schtasks /end /tn OdinApi` then
   `schtasks /run /tn OdinApi`).

With a key set, every endpoint except `GET /health` requires the
header `X-API-Key: <value>`; a missing or wrong key returns
`401 {"error": "unauthorized"}`. `GET /health` always stays open and
reports `"api_key_gate": true/false` so the gate state is checkable.
Callers pass the header per request; the key is compared in constant
time and is never logged.

## Access log and feed freshness

Every API request is logged (method, path, status, duration, client)
to `odin-api-access.log` in the build folder, rotating at 1 MB with
3 backups. Unhandled errors are logged there with their traceback
server-side; clients only ever receive JSON errors.

`GET /health` carries a `feeds` block: the state's age plus
`sun_stale_fields`. When a live feed is down, the monitor keeps the
watch running on last-known values and names the affected fields in
`sun.stale_fields` inside `odin-state.json` (zone entries appear as
`zone_saturation:<name>`); the key is absent when every feed answers.
A non-empty `sun_stale_fields` means the picture is degraded, not
dead — check the named feed.

## Every feed, merged (2026-12-05)

Bob's order (2026-12-05): use every feed that catches a flare, and
combine feeds when one alone does not. `odin_feeds.py` now reads:

- **Both GOES satellites** for X-ray flux, the 24-hour peak and the
  latest flare. If one satellite's feed is down, the other covers it;
  the same flare on both is one flare with the larger peak, and its
  `satellites` field names who saw it.
- **Every RTSW spacecraft** (SOLAR-1, ACE, IMAP, …), every minute of
  the last 10, on each tick. The strongest counted reading of 10+ wins,
  so an event between ticks is not missed; with no event, the active
  spacecraft's newest reading.

A reading of 10+ counts when its spacecraft holds 10+ for 5 straight
minutes, or another spacecraft also reads 10+ within 10 minutes. Any
other 10+ reading is a one-spacecraft blip: it is set aside and listed
under `set_aside` in the solar wind provenance. (The Nov 26 hits rested
on one such blip: ACE read 74.1 for one minute while SOLAR-1 read 2.2.)
To count every reading from every spacecraft instead, set
`ODIN_DENSITY_MERGE=union` in the monitor's environment and restart it.

Installing on a machine whose `odin_feeds.py` differs from this repo:
`python deploy/merged-feeds/apply_patch.py <installed odin_feeds.py>
<patched copy>` splices the same code in, writes nothing unless every
anchor matches once, and compiles the result. Keep a copy of the old
file, swap in the patched one, then `schtasks /end /tn OdinMonitor` and
`schtasks /run /tn OdinMonitor`.

## Service resilience settings

Both `OdinApi` and `OdinMonitor` run on logon and are set to restart
on failure (3 attempts, 1 minute apart). Each monitor tick also
refreshes the God's Eye View data pack and scene in the GEV checkout
and pushes the live annotation view when the GEV server is listening
(port 4173); the monitor log shows one `gev bridge refresh` line per
tick, and a bridge failure never fails the tick.
