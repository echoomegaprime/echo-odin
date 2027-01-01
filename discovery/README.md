# ECHO Autonomous Scientific Discovery Engine

ODIN THOR is the first mission. Jason Bell is the Coding Innovator and Designer. Echo is the Builder and Finisher.

This experimental offline runner compares paired forecasts, records the inputs and result, and permits separate advisory critiques. It has no publication route, alert mechanism, scheduler or control over the live ODIN model. It does not modify the signed forecast ledger. The production website and separate scoring and partner-intake proposals are outside this change.

## Protocol 01

For each UTC day D use the presence of a global USGS M6+ event and a NOAA GOES 0.1–0.8 nm reported flare peak at or above 1e-5 W/m². The binary target is at least one global M6+ event on D+2. Exclude dates without a flare report from both arms. Lack of an M-class report on a day with records is a catalog observation, not proof of uninterrupted coverage.

Use 365 eligible dates for initial training. At each step use only labels through D. The baseline uses a Laplace-smoothed frequency conditional on seismic activity. The augmented arm also conditions on flare exposure and shrinks toward the baseline with 20 pseudo-observations. Score on exactly the same subsequent days. Lower Brier score is better. Positive paired gain favors solar. The interval is a descriptive circular bootstrap with 1,000 draws and 14-observation blocks, not a causal test or a correction for searching hypotheses.

These are revised scientific catalogs. No point-in-time availability, spatial skill, ETAS comparison or actionable predictive capability is established. Selection on report availability, aftershocks and solar-cycle drift are limitations. Freeze future hypotheses before evaluation, use stronger seismic baselines and independent prospective observations before considering any claim.

## Reproduce

Python 3.11+ and the standard library suffice. From the repository root run:

```sh
python3 -B -m unittest discovery.test_engine test_odin_scpm
python3 -B -m discovery plan --calls 10000
```

Execution is restricted to the designated Linux worker. The operator supplies the existing ODIN USGS training export with start and exclusive end as UTC epoch seconds and events as arrays of ID, epoch seconds, longitude, latitude and magnitude (M5+). Use a complete catalog. Inspect the existing snapshot directory separately. The rolling snapshot feed is never substituted for a historical peak series.

```sh
set -eu
umask 077
dir="$HOME/.local/state/echo-discovery"
mkdir -p "$dir"
python3 -B -m discovery inspect
python3 -B - <<'PY'
from discovery.archive import FILES, ROOT, Path, hashlib
from urllib.request import urlopen
for name, expected in FILES.items():
    target = Path.home()/".local/state/echo-discovery"/name
    data = target.read_bytes() if target.exists() else urlopen(ROOT+name, timeout=30).read(2000000)
    if hashlib.sha256(data).hexdigest()!=expected:
        raise ValueError(name)
    if not target.exists():
        target.write_bytes(data)
PY
python3 -B -m discovery.archive > "$dir/solar.tmp"
mv "$dir/solar.tmp" "$dir/solar.json"
python3 -B -m discovery run --solar "$dir/solar.json"
```

The run key binds the mission code, protocol and both input files. The local SQLite journal caches each completed result. Input files, database and review text stay outside the repository. A process lock serializes work. Budget per invocation is 60 CPU seconds and 512 MiB address space for the controller. Model servers are separate and share resources with existing applications.

## Review policy

The default run makes zero model calls. Use the review subcommand only on a completed run, selecting one provider explicitly. Muse uses the local bridge. Grok requires an operator-approved run ID, a fresh operator quota timestamp and broker-supplied API access. The timestamp is an operator assertion, not an automatic balance check. One reservation per run and provider is committed before sending. A timeout leaves the reservation in place. Reconcile it manually against provider records. No retries, tool calls or model fallback. Advisory text may be truncated at 500 generated tokens and cannot alter the scores.

The plan command shows alternatives at 2,000 input and 500 output tokens per request. It is an estimate, not a billing cap. GPT and Claude are price comparisons only. Check current pricing and account limits before any paid use.

## First offline screen

NOAA GOES science release 1-0-1 for 2022–2025, USGS training export ending exclusively 2026-12-20. Of 1,461 dates, 11 had no listed flare report and 365 were warmup. Across 1,085 test days there were 300 event days and 577 exposed days. Seismic-only Brier 0.201319, solar-augmented 0.201905. Gain −0.000586 with descriptive 95% interval [−0.001714, 0.000710]. No improvement demonstrated.

Run `6ac445adb6bd9aa4bede3589d1a7a83fd53bf5b259b8cb44c20eff5ffbc61b5d`. USGS export SHA-256 `b0ac4004aebcbb749474ef9385b4ac456619c9721e92bd4896fcf1d0ae59f72e`. Annual NOAA source links and exact file hashes appear in archive.py.
