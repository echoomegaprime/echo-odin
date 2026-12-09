"""B1: rescore the UNCHANGED model. Jason's dataset first, then the live ledger.

Run from the repository root:
    python -m odin_scoring.run_b1 --monitor-log PATH_TO_odin-monitor.log

Downloads go to data/cache/ (git-ignored) with data/cache/MANIFEST.jsonl;
results go to results/b1/. Rules: docs/PREREG_B1_B2.md.
"""
import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import numpy as np

from . import catalog, harness, hygiene, io_out, legacy, metrics, scoreboard, wrapper

UTC = timezone.utc
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET = os.path.join(ROOT, "odin-data-2026-12-03.md")
ACE_URL = "https://sohoftp.nascom.nasa.gov/sdb/goes/ace/daily/{d:%Y%m%d}_ace_swepam_1m.txt"

PERIOD_D = harness.Period("D (Jason's dataset)", datetime(2026, 11, 21, tzinfo=UTC),
                          datetime(2026, 12, 4, 1, tzinfo=UTC))
PERIOD_L = harness.Period("L (live ledger)", datetime(2026, 12, 4, 5, tzinfo=UTC),
                          datetime(2026, 12, 9, 7, tzinfo=UTC))


def sha256_file(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def git_head():
    try:
        return subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"],
                                       text=True).strip()
    except Exception:
        return "unknown"


def ace_minutes(cache, start, end):
    rows = []
    d = start.replace(hour=0, minute=0, second=0, microsecond=0)
    while d < end:
        url = ACE_URL.format(d=d)
        txt = cache.get(url, f"ace/{d:%Y%m%d}_ace_swepam_1m.txt").decode("utf-8", "replace")
        rows.extend(r for r in hygiene.parse_ace_swepam_1m(txt) if start <= r["time"] < end)
        d += timedelta(days=1)
    return rows


def dataset_inputs(cache, leg):
    """As-logged readings for period D (PREREG section 2)."""
    data = leg["data"]
    logged = [wrapper.Tick(c["time"], c["density"], None, None) for c in data["crossings"]]
    implied = []
    for r in leg["results"]:
        if r["density_used"] is not None and r["delta_min"] is not None:
            t = r["quake"]["time"] - timedelta(minutes=r["delta_min"])
            implied.append(wrapper.Tick(t, r["density_used"], None, None))
    ace = ace_minutes(cache, PERIOD_D.start - timedelta(hours=3), PERIOD_D.end)
    ace_x = [wrapper.Tick(r["time"], r["density"], None, None) for r in ace
             if r["status"] == 0 and r["density"] == r["density"] and r["density"] >= 10]
    runs = [wrapper.Tick(r["time"], r["density"], None, r["kp"]) for r in data["runs"]]
    return {"logged_crossings": logged, "quake_implied": implied, "ace_status0_ge10": ace_x,
            "runs": runs, "ace_rows": len(ace)}


def monitor_inputs(log_path, out_csv):
    with open(log_path, encoding="utf-8", errors="replace") as fh:
        ticks = harness.parse_monitor_ticks(fh.read())
    io_out.write_csv(out_csv, [{"time_utc": t["time"].strftime("%Y-%m-%dT%H:%M:%SZ"),
                                "flux": t["flux"], "class": t["class"], "peak24": t["peak24"],
                                "density": t["density"], "kp": t["kp"]} for t in ticks])
    return [wrapper.Tick(t["time"], t["density"], t["flux"], t["kp"]) for t in ticks]


def load_ticks_csv(path):
    import csv
    out = []
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            f = lambda x: float(x) if x not in ("", "None") else None
            out.append(wrapper.Tick(datetime.fromisoformat(r["time_utc"].replace("Z", "+00:00")),
                                    f(r["density"]), f(r["flux"]), f(r["kp"])))
    return out


GKEY = f"{wrapper.G_PREREG:.3f}"
TARGET_LABEL = {"full": "M>=Mc (all)", "decl": "M>=Mc declustered (GK74)", "m5": "M>=5.0"}


def scoreboard_rows(res, version, label):
    rows = []
    for ts in ("full", "decl", "m5"):
        p = res["pooled"][ts]
        main_ref = "etas" if "etas" in p["refs"] else "poisson"
        r = p["refs"][main_ref]
        ig_e = p["refs"]["etas"]["by_gain"][GKEY]["rhoades"] if "etas" in p["refs"] else None
        ig_p = p["refs"]["poisson"]["by_gain"][GKEY]["rhoades"]
        rows.append(scoreboard.row(
            label=label, version=version, period=res["period"], targets=TARGET_LABEL[ts],
            n_events=p["n"], hits=p["hits"], misses=p["misses"],
            false_alarms=p["false_alarm_episodes"], tau=r["tau"], nu=r["molchan"]["nu"],
            gain=r["molchan"]["gain"], p_molchan=r["molchan"]["p_value"],
            ig_vs_etas=ig_e["ig_per_eq"] if ig_e else None,
            ig_t_p=(ig_e or ig_p)["p_two_sided"],
            ig_vs_poisson=ig_p["ig_per_eq"], hit_ids=p["hit_ids"], miss_ids=p["miss_ids"],
            tau_reference=main_ref))
    return rows


def molchan_figure(path, res, refs, period, title):
    pf = res["pooled"]["full"]
    m5 = res["pooled"]["m5"]
    # ETAS as an alarm generator, tau against Poisson: score = ETAS / Poisson per bin
    score, refw, ev = [], [], []
    off = 0
    for zname, ref in refs.items():
        rb = harness.reference_bins(ref, period)
        score.extend(rb["etas"] / rb["poisson_full"])
        refw.extend(rb["poisson_full"])
        for i in harness.targets(ref, period)["full"]:
            ev.append(off + int((ref.events[i]["time"] - period.start).total_seconds() // 3600))
        off += period.n_bins
    taus, nus = metrics.molchan_curve(np.array(score), np.array(refw), ev)
    pts = [("model, M>=Mc", pf["refs"]["poisson"]["tau"], pf["refs"]["poisson"]["molchan"]["nu"], "#d62728"),
           ("model, M>=5", m5["refs"]["poisson"]["tau"], m5["refs"]["poisson"]["molchan"]["nu"], "#1f77b4")]
    io_out.molchan_svg(path, title, pts, [("ETAS as alarm (M>=Mc)", taus, nus, "#2ca02c")], pf["n"])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--monitor-log", help="odin-monitor.log to freeze (first run only)")
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "b1"))
    args = ap.parse_args(argv)
    gb = harness.require_ram(2.0)
    print(f"free RAM {gb:.2f} GB")
    os.makedirs(args.out, exist_ok=True)
    inputs_dir = os.path.join(ROOT, "results", "inputs")
    cache = catalog.Cache(os.path.join(ROOT, "data", "cache"))
    version = git_head()

    # --- regression under the old rules (must reproduce exactly)
    leg = legacy.dataset_score(DATASET)
    ledger_path = sorted(glob.glob(os.path.join(inputs_dir, "odin-live-ledger_snapshot_*.jsonl")))[-1]
    led = legacy.ledger_counts(ledger_path)
    hit_row = [r for r in legacy.read_ledger(ledger_path) if r["outcome"] == "hit"][0]
    regression = {
        "dataset": {"rule": "odin_score.py (Dec 3 rule)", "n": leg["n"], "hits": leg["hits"],
                    "hit_quakes": [q["time"].isoformat() + " M" + str(q["mag"]) + " " + q["zone"]
                                   for q in leg["hit_quakes"]],
                    "expected": "2 of 10", "reproduced": leg["hits"] == 2 and leg["n"] == 10},
        "ledger": dict(led, snapshot=os.path.basename(ledger_path),
                       sha256=sha256_file(ledger_path),
                       reproduced=led["outcomes"] == {"hit": 1, "no_prediction": led["rows"] - 1}),
        "ledger_hit_prospective_check": legacy.prospective_check(hit_row),
    }
    print("regression:", json.dumps(io_out.clean(regression), indent=1))

    # --- references
    refs = harness.build_zone_refs(cache)
    ref_info = {z: {"mc": r.mc, "induced_flag": z in catalog.INDUCED_FLAG,
                    "events_since_aux_start": len(r.events), "train_events": r.n_train,
                    "train_mainshocks": r.n_train_decl, "rate_full_per_day": r.rate_full,
                    "rate_decl_per_day": r.rate_decl, "b_value": r.b,
                    "dropped_duplicates": r.dropped_dupes,
                    "etas": {"mu_per_day": r.model.mu, "K": r.model.k, "converged": r.model.converged, "alpha": r.model.alpha,
                             "c_days": r.model.c, "p": r.model.p, "tmax_days": r.model.tmax_days,
                             "loglik": r.model.loglik_value, "n_fit": r.model.n_fit,
                             "branching_ratio": harness.etas.branching_ratio(r.model.k, r.model.alpha, r.b, r.model.c, r.model.p, r.model.tmax_days)}}
                for z, r in refs.items()}
    io_out.write_json(os.path.join(args.out, "references.json"), {
        "aux_start": harness.REF, "train": [harness.TRAIN_START, harness.TRAIN_END],
        "catalog_end": harness.CATALOG_END, "zones": ref_info})

    # --- period D inputs (as logged)
    din = dataset_inputs(cache, leg)
    d_readings = din["logged_crossings"] + din["quake_implied"] + din["ace_status0_ge10"]
    # --- period L inputs (as logged): frozen monitor ticks
    snaps = sorted(glob.glob(os.path.join(inputs_dir, "monitor_ticks_*.csv")))
    if args.monitor_log:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        out_csv = os.path.join(inputs_dir, f"monitor_ticks_{stamp}.csv")
        l_ticks = monitor_inputs(args.monitor_log, out_csv)
    elif snaps:
        l_ticks = load_ticks_csv(snaps[-1])
    else:
        raise SystemExit("no monitor ticks: pass --monitor-log once")
    l_ticks = [t for t in l_ticks if PERIOD_L.start - timedelta(hours=3) <= t.time < PERIOD_L.end]

    results = {}
    for key, period, readings in (("D", PERIOD_D, d_readings), ("L", PERIOD_L, l_ticks)):
        for mode, prosp in (("prospective", True), ("retrodictive", False)):
            wins = wrapper.alarm_windows(readings, prospective=prosp)
            res = harness.score_period(refs, period, wins, f"B1 {mode}")
            res["n_readings_ge10"] = len({w.issue for w in wins})
            results[f"{key}_{mode}"] = res
            print(f"[{key} {mode}] readings>=10: {res['n_readings_ge10']}; "
                  + "; ".join(f"{ts}: N={p['n']} hits={p['hits']}" for ts, p in res["pooled"].items()))

    # --- per-tick probabilities (every tick, below threshold too)
    l_wins = wrapper.alarm_windows(l_ticks)
    tick_rows = harness.tick_forecasts(refs, [t for t in l_ticks if t.time >= PERIOD_L.start], l_wins)
    io_out.write_csv(os.path.join(args.out, "ticks_L_probabilities.csv"), tick_rows)
    d_wins = wrapper.alarm_windows(d_readings)
    d_tick_rows = harness.tick_forecasts(refs, din["runs"], d_wins)
    io_out.write_csv(os.path.join(args.out, "ticks_D_runs_probabilities.csv"), d_tick_rows)

    # --- figures, scoreboard, summary
    molchan_figure(os.path.join(args.out, "molchan_D.svg"), results["D_prospective"], refs, PERIOD_D,
                   "Molchan diagram, period D (Jason's dataset), unchanged model")
    molchan_figure(os.path.join(args.out, "molchan_L.svg"), results["L_prospective"], refs, PERIOD_L,
                   "Molchan diagram, period L (live ledger), unchanged model")
    rows = []
    for key in ("D_prospective", "L_prospective", "D_retrodictive", "L_retrodictive"):
        mode = key.split("_")[1]
        rows += scoreboard_rows(results[key], version,
                                f"B1 unchanged model, {mode} windows, G={wrapper.G_PREREG:.3f}")
    legacy_rows = [
        {"label": "Old rule (Dec 3), dataset", "period": "D", "targets": "logged M5+ quakes",
         "hits": leg["hits"], "n_events": leg["n"]},
        {"label": "Old rule, live ledger", "period": "L", "targets": "any magnitude",
         "hits": led["outcomes"].get("hit", 0), "n_events": led["rows"]},
    ]
    with open(os.path.join(args.out, "scoreboard.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# B1 scoreboard (harness output; the live page is unchanged)\n\n")
        fh.write("Headline: information gain per earthquake over ETAS (nats). "
                 "Positive = better than ETAS.\n\n")
        fh.write(scoreboard.render_markdown(rows))
        fh.write("\n## Old-rule counts (regression only, not a skill measure)\n\n")
        for r in legacy_rows:
            fh.write(f"- {r['label']}: {r['hits']} hits of {r['n_events']} ({r['targets']})\n")
    io_out.write_json(os.path.join(args.out, "scoreboard.json"), rows)
    io_out.write_json(os.path.join(args.out, "summary.json"), {
        "version": version, "generated_utc": datetime.now(UTC),
        "g_prereg": wrapper.G_PREREG, "regression": regression,
        "inputs": {"D": {"logged_crossings": len(din["logged_crossings"]),
                         "quake_implied": len(din["quake_implied"]),
                         "ace_rows": din["ace_rows"],
                         "ace_status0_ge10": len(din["ace_status0_ge10"])},
                   "L": {"ticks": len(l_ticks),
                         "ticks_ge10": sum(1 for t in l_ticks if t.density is not None and t.density >= 10)}},
        "results": results})
    manifest = cache.manifest()
    io_out.write_json(os.path.join(args.out, "data_manifest.json"), {
        "note": "Every download used by B1, with its query URL, retrieval time and SHA-256. "
                "Files are cached under data/cache/ (git-ignored).",
        "files": manifest,
        "frozen_inputs": [{"file": os.path.relpath(p, ROOT).replace(os.sep, "/"),
                           "sha256": sha256_file(p)}
                          for p in sorted(glob.glob(os.path.join(inputs_dir, "*")))]})
    print("wrote", args.out)


if __name__ == "__main__":
    sys.exit(main())
