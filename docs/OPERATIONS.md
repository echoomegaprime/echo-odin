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

## Service resilience settings

Both `OdinApi` and `OdinMonitor` run on logon and are set to restart
on failure. The monitor starts its ticks on fixed five-minute slots
(:00, :05, :10 ...), not five minutes after the previous tick ends,
and a tick that overruns skips to the next free slot. Each monitor tick also
refreshes the God's Eye View data pack and scene in the GEV checkout
and pushes the live annotation view when the GEV server is listening
(port 4173); the monitor log shows one `gev bridge refresh` line per
tick, and a bridge failure never fails the tick.

**Resident tasks need no execution time limit.** Task Scheduler stops
any task 72 hours after it starts unless its `ExecutionTimeLimit` is
`PT0S` (run indefinitely), and a task registered without the setting
gets the 72-hour default. A stop at the limit is not a failure, so the
restart-on-failure setting does not bring the service back, and a
logon trigger only fires at the next logon. Check both tasks after any
re-registration:

```powershell
foreach ($n in 'OdinApi','OdinMonitor') { "$n " + (Get-ScheduledTask $n).Settings.ExecutionTimeLimit }
```

Each line must end in `PT0S`. To fix one, back up its XML with
`Export-ScheduledTask`, then set `$t.Settings.ExecutionTimeLimit = 'PT0S'`
and apply it with `Set-ScheduledTask -InputObject $t`.

*Incident, 2026-12-09.* Both tasks were re-registered on 2026-12-05 at
20:10 CST without the setting and were stopped at the 72-hour limit on
2026-12-08 at about 20:15 CST (`LastTaskResult` 0x41306, task
terminated). The public snapshot kept serving the last model state,
2026-12-09T01:55:19Z, for about four and a half hours until both limits
were set to `PT0S` and the tasks were started again. The staleness
guard below shows this kind of stop on the page after 15 minutes, and
alerts the fleet after two consecutive stale checks (about 20 minutes).

**Self-healing registration.** `ops/quench/register_tasks.ps1` defines
the three resident tasks (`OdinApi`, `OdinMonitor` and `GodsEyeView`)
so that a stop of any kind is repaired within one interval:

- no time limit (`PT0S`);
- 10 restart-on-failure attempts, one minute apart;
- `IgnoreNew`, so an instance that is already running is never doubled;
- a logon trigger, plus a time trigger that repeats every 5 minutes
  indefinitely. While the task runs, the repeat does nothing; after
  any stop it starts the task again, including stops that
  restart-on-failure does not cover;
- the tasks keep running on battery power;
- `Priority` 4: normal CPU, I/O and memory priority.

Task Scheduler's default priority is 7: a `BelowNormal` process with
low I/O priority and `MEMORY_PRIORITY_LOW`. On a loaded monitor host
that made the API's 2 ms `/status` take 2 to 80 s, and the site's pull
gives up at 25 s.

Each task keeps its live action; only settings and triggers change.
The test `test_actions_reproduce_the_live_tasks_exactly` checks this
against the exported definitions.

The tasks use the signed-in user's interactive token, so a boot trigger
would not run them; the repeating trigger fills that role once the
user signs in.

By default the script only prints each definition and checks it
against the Task Scheduler schema (nothing is registered).
`-Apply -BackupDir <dir>` exports each existing task to the backup
folder, then registers the new definition. A running instance is
neither stopped nor started.

```powershell
pwsh -File ops/quench/register_tasks.ps1 -RuntimeDir <folder with the .pyw launchers> -GevDir <God's Eye View checkout>
pwsh -File ops/quench/register_tasks.ps1 -RuntimeDir <folder> -GevDir <folder> -Apply -BackupDir <backup folder>
pwsh -File ops/quench/register_tasks.ps1 -RuntimeDir <folder> -Task OdinApi,OdinMonitor
```

Tests: `python -B -m unittest test_register_tasks` from `ops/quench/`
(print-only; they never register).

The live runtime as it ran on 2026-12-09 is recorded in this repository:

- `odin_monitor.py`, `odin_api.py`, their modules and the two `.pyw`
  launchers, at the repository root;
- `ops/quench/tasks/*.xml`, the exported task definitions. They show
  the live tasks (default priority 7, logon trigger only). The
  deployable definitions are the ones `register_tasks.ps1` renders;
- `ops/forge/`, the snapshot pull and its systemd user units.

## Public snapshot staleness guard

The page promises a five-minute refresh. A public snapshot whose model
time (`updated_utc`) is more than **15 minutes** old (three missed
ticks), or that has no readable model time, is **stale**. One
definition, `site_runtime/staleness.py`, serves both checks.

**On the page.** `site_runtime/serve.py` adds a `freshness` block to
every `/snapshot.json` response, computed on the site host's clock:

```json
"freshness": {"stale": true, "age_seconds": 15849, "age_text": "4 h 24 min",
  "threshold_seconds": 900, "updated_utc": "2026-12-09T01:55:19Z",
  "checked_utc": "2026-12-09T06:19:28Z",
  "banner": "STALE: the model snapshot is 4 h 24 min old (last model update 2026-12-09T01:55:19Z). ..."}
```

The home page shows `banner` in a red `role="alert"` strip under the
header. If the page cannot refresh, it recomputes the age in the
browser from the last snapshot and keeps the strip up.

**In the fleet.** `site_runtime/staleness_watch.py` reads the public
`/snapshot.json` on a five-minute timer on a host other than the model
producer. It sends an alert when the snapshot is stale or unreachable
on **two consecutive checks** (`--confirm`, default 2). One late tick
therefore raises no alert. With the five-minute timer, the alert
arrives about 20 minutes after the last model update, while the page
strip shows at 15. The watcher repeats the alert every hour while the
problem lasts. Once the snapshot is fresh again it sends one
`RECOVERED` notice, but only if it raised an alert. The state file
it keeps (path given with `--state`, outside the checkout) records what
it sent. If an alert is not delivered, the watcher tries again on the
next run. Delivery is configured only through the environment:

| Variable | Effect |
|---|---|
| `ODIN_ESH_CMD` | JSON argv of the ESH CLI. The alert goes to `lyra` with `msg send --ref odinthor-staleness`. |
| `ODIN_FLEET_ALERT_CMD` | Optional JSON argv of any other alert command. The message is appended as its last argument. |

Every alert also goes to stderr, so it reaches the host log even when
no delivery command is set. The exit status is 0 when the snapshot is
fresh, 3 when stale, and 1 on a configuration error. Check a host
without sending anything:

```text
python -B site_runtime/staleness_watch.py --state <state-file> --dry-run
```

Tests: `python -B -m unittest test_staleness` from `site_runtime/`.
