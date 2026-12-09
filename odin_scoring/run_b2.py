"""B2: input hygiene for the scoring inputs, then rescore under B1 rules.

Only the NOAA-designated active spacecraft (SOLAR-1), whole-sweep
validity, a Hampel spike filter and a 15-minute sustained exceedance.
Reruns every past hit. Live inputs and the model are not touched.

Run from the repository root (after run_b1):
    python -m odin_scoring.run_b2
"""
import argparse
import json
import math
import os
import re
import sys
from datetime import datetime, timedelta, timezone

import numpy as np

from . import catalog, harness, hygiene, io_out, legacy, scoreboard, wrapper
from .run_b1 import (ACE_URL, DATASET, PERIOD_D, PERIOD_L, ROOT, ace_minutes,
                     git_head, load_ticks_csv, scoreboard_rows)

UTC = timezone.utc
S3_LIST = ("https://archive.data.noaa.gov/satellite-spaceweather?list-type=2"
           "&prefix=SWFO/SOLAR-1/SWIPS/swips-l2/{y:04d}/{m:02d}/")
S3_OBJ = "https://archive.data.noaa.gov/satellite-spaceweather/{key}"
RTSW_URL = "https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json"
RTSW_SNAPSHOT = "swpc/20261209T070124Z__rtsw_wind_1m.json"
RTSW_RETRIEVED = "2026-12-09T07:01:24Z"
GRID_START = datetime(2026, 11, 20, 21, 0, tzinfo=UTC)
GRID_END = PERIOD_L.end


def solar1_keys(cache, start, end):
    """Latest-processed L2 operational file per day, from the S3 listing."""
    keys = {}
    months = sorted({(d.year, d.month) for d in
                     (start + timedelta(days=i) for i in range((end - start).days + 1))})
    for y, m in months:
        url = S3_LIST.format(y=y, m=m)
        xml = cache.get(url, f"solar1_l2/listing_{y:04d}{m:02d}_{datetime.now(UTC):%Y%m%d}.xml").decode()
        if "<IsTruncated>true</IsTruncated>" in xml:
            raise RuntimeError(f"S3 listing truncated for {y}-{m:02d}; paginate")
        for key in re.findall(r"<Key>([^<]+)</Key>", xml):
            mm = re.search(r"_s(\d{8})T\d{6}Z_e\d{8}T\d{6}Z_p(\d{8}T\d{6})Z", key)
            if not mm:
                continue
            day = datetime.strptime(mm.group(1), "%Y%m%d").replace(tzinfo=UTC)
            if not (start.date() <= day.date() <= end.date()):
                continue
            if day not in keys or mm.group(2) > keys[day][0]:
                keys[day] = (mm.group(2), key)
    return {d: k for d, (_, k) in sorted(keys.items())}


def solar1_records(cache):
    recs = []
    keys = solar1_keys(cache, GRID_START, GRID_END)
    for d, key in keys.items():
        raw = cache.get(S3_OBJ.format(key=key), "solar1_l2/" + key.split("/")[-1])
        r = hygiene.read_swips_l2(raw)
        for i, t in enumerate(r["time"]):
            recs.append({"time": t, "density": float(r["density"][i]),
                         "valid": bool(r["valid"][i]), "flags": int(r["flags"][i]),
                         "source": "SOLAR-1 L2"})
    return recs, keys


def rtsw_records(cache):
    path = os.path.join(cache.dir, RTSW_SNAPSHOT)
    cache.register(RTSW_URL, RTSW_SNAPSHOT, RTSW_RETRIEVED,
                   note="rolling 24 h product; this snapshot cannot be refetched")
    with open(path, encoding="utf-8") as fh:
        rows = json.load(fh)
    out = []
    for r in hygiene.rtsw_active(rows):
        t = datetime.fromisoformat(r["time_tag"]).replace(tzinfo=UTC)
        d = r.get("proton_density")
        ok = (d is not None and d > 0 and r.get("overall_quality", 0) == 0
              and r.get("proton_speed") is not None
              and 180 <= r["proton_speed"] <= 2510)
        out.append({"time": t, "density": float(d) if d is not None else math.nan,
                    "valid": bool(ok), "source": "RTSW active " + str(r.get("source"))})
    return out


def build_clean_series(cache):
    s1, keys = solar1_records(cache)
    rt = rtsw_records(cache)
    covered = {r["time"] for r in s1}
    merged = s1 + [r for r in rt if r["time"] not in covered]
    grid, raw = hygiene.to_grid(merged, GRID_START, GRID_END)
    _, valid = hygiene.to_grid(merged, GRID_START, GRID_END, valid_key="valid")
    spikes = hygiene.hampel_outliers(valid, half_window=7, k=3.0)
    clean = valid.copy()
    clean[spikes] = np.nan
    sustained = hygiene.sustained_crossings(grid, clean, threshold=10.0,
                                            window_min=15, min_valid=8)
    src = {r["time"]: r["source"] for r in merged}
    return {"grid": grid, "raw": raw, "valid": valid, "spikes": spikes, "clean": clean,
            "sustained": sustained, "source": src, "keys": keys,
            "n_rtsw_active_rows": len(rt)}


def value_at(series, t):
    i = int((t.replace(second=0, microsecond=0) - GRID_START).total_seconds() // 60)
    if 0 <= i < len(series["grid"]):
        return {"raw": series["raw"][i], "valid": series["valid"][i],
                "spike": bool(series["spikes"][i]), "clean": series["clean"][i],
                "source": series["source"].get(series["grid"][i])}
    return None


def window_stats(series, t0, t1):
    i0 = max(0, int((t0 - GRID_START).total_seconds() // 60))
    i1 = min(len(series["grid"]), int((t1 - GRID_START).total_seconds() // 60) + 1)
    seg = series["clean"][i0:i1]
    valid = series["valid"][i0:i1]
    return {"max_clean": float(np.nanmax(seg)) if np.isfinite(seg).any() else None,
            "max_valid_raw": float(np.nanmax(valid)) if np.isfinite(valid).any() else None,
            "valid_minutes": int(np.isfinite(valid).sum()), "minutes": i1 - i0}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "b2"))
    args = ap.parse_args(argv)
    print(f"free RAM {harness.require_ram(2.0):.2f} GB")
    os.makedirs(args.out, exist_ok=True)
    cache = catalog.Cache(os.path.join(ROOT, "data", "cache"))
    version = git_head()

    series = build_clean_series(cache)
    n_ge10_raw = int(np.nansum(series["raw"] >= 10))
    n_ge10_valid = int(np.nansum(series["valid"] >= 10))
    n_ge10_clean = int(np.nansum(series["clean"] >= 10))
    print(f"SOLAR-1 minutes: {len(series['grid'])}; valid {int(np.isfinite(series['valid']).sum())}; "
          f">=10 raw {n_ge10_raw}, valid {n_ge10_valid}, after Hampel {n_ge10_clean}; "
          f"sustained crossings {len(series['sustained'])}")
    cleaned = [wrapper.Tick(t, med, None, None) for t, med in series["sustained"]]

    refs = harness.build_zone_refs(cache)
    leg = legacy.dataset_score(DATASET)

    # As-logged readings again, for the side-by-side table.
    from .run_b1 import dataset_inputs
    din = dataset_inputs(cache, leg)
    d_logged = din["logged_crossings"] + din["quake_implied"] + din["ace_status0_ge10"]
    import glob
    l_ticks = load_ticks_csv(sorted(glob.glob(os.path.join(ROOT, "results", "inputs",
                                                            "monitor_ticks_*.csv")))[-1])
    l_ticks = [t for t in l_ticks if PERIOD_L.start - timedelta(hours=3) <= t.time < PERIOD_L.end]

    results, crossing_counts = {}, {}
    for key, period, logged in (("D", PERIOD_D, d_logged), ("L", PERIOD_L, l_ticks)):
        lo = period.start - timedelta(hours=3)
        cl = [t for t in cleaned if lo <= t.time < period.end]
        res = harness.score_period(refs, period, wrapper.alarm_windows(cl), "B2 cleaned")
        results[key] = res
        crossing_counts[key] = {
            "as_logged_readings_ge10": sum(1 for t in logged if t.density is not None
                                           and t.density >= 10 and lo <= t.time < period.end),
            "solar1_sustained_crossing_minutes": len(cl),
        }
        print(f"[{key}] as-logged >=10: {crossing_counts[key]['as_logged_readings_ge10']}, "
              f"cleaned sustained: {len(cl)}; "
              + "; ".join(f"{ts}: N={p['n']} hits={p['hits']}" for ts, p in res["pooled"].items()))

    # --- every past hit, rerun
    b1 = json.load(open(os.path.join(ROOT, "results", "b1", "summary.json"), encoding="utf-8"))
    past = []
    for q in leg["hit_quakes"]:
        res = [r for r in leg["results"] if r["quake"] is q][0]
        t = q["time"]
        crossing = t - timedelta(minutes=res["delta_min"])
        nz = [w for w in wrapper.alarm_windows(cleaned) if w.zone == "NZ Hikurangi"]
        past.append({
            "source": "Jason's dataset, old rule (odin_score.py)",
            "quake": f"{t:%Y-%m-%d %H:%MZ} M{q['mag']} {q['zone']}",
            "as_logged": f"density {res['density_used']} ({res['density_source']}), "
                         f"lag {res['lag_min']:.1f} min, landed {res['margin_min']:+.0f} min",
            "ace_minute_2026-11-26T01:07": next((r for r in hygiene.parse_ace_swepam_1m(
                cache.get(ACE_URL.format(d=datetime(2026, 11, 26, tzinfo=UTC)),
                          "ace/20261126_ace_swepam_1m.txt").decode()) if r["time"] ==
                datetime(2026, 11, 26, 1, 7, tzinfo=UTC)), None),
            "solar1_at_logged_crossing": value_at(series, crossing),
            "solar1_6h_before_quake": window_stats(series, t - timedelta(hours=6), t),
            "cleaned_crossings_6h_before": sum(1 for c in cleaned if t - timedelta(hours=6) <= c.time <= t),
            "survives": wrapper.in_alarm(t, nz)})
    rows = legacy.read_ledger(sorted(glob.glob(os.path.join(ROOT, "results", "inputs",
                                                            "odin-live-ledger_snapshot_*.jsonl")))[-1])
    hit = [r for r in rows if r["outcome"] == "hit"][0]
    tq = datetime.fromisoformat(hit["time_utc"].replace("Z", "+00:00"))
    tick = [t for t in l_ticks if t.density is not None and t.density >= 100][0]
    cal = [w for w in wrapper.alarm_windows(cleaned) if w.zone == "California target"]
    past.append({
        "source": "live ledger (odin_usgs.match_ledger)",
        "quake": f"{hit['quake_id']} {hit['time_utc']} M{hit['mag']} {hit['place']}",
        "as_logged": f"tick {tick.time:%Y-%m-%dT%H:%M:%SZ} density {tick.density}; window "
                     f"{hit['window_start_utc']} to {hit['window_end_utc']} anchored on the flare "
                     f"maximum; recorded {hit['recorded_utc']}, after the quake",
        "below_mc_floor": hit["mag"] < catalog.MC_FLOOR["California target"],
        "solar1_at_tick": value_at(series, tick.time),
        "solar1_ticks_around": {f"{(tick.time + timedelta(minutes=d)):%H:%M}":
                                value_at(series, tick.time + timedelta(minutes=d))
                                for d in (-10, -5, -1, 0, 1, 5, 10)},
        "solar1_6h_before_quake": window_stats(series, tq - timedelta(hours=6), tq),
        "survives": wrapper.in_alarm(tq, cal)})

    # B1 prospective hits: which survive cleaned inputs
    survival = {}
    for key in ("D", "L"):
        for ts in ("full", "decl", "m5"):
            old = set(b1["results"][f"{key}_prospective"]["pooled"][ts]["hit_ids"])
            new = set(results[key]["pooled"][ts]["hit_ids"])
            survival[f"{key}_{ts}"] = {"b1_hits": sorted(old), "surviving": sorted(old & new),
                                       "lost": sorted(old - new), "new_under_b2": sorted(new - old)}

    # live ticks >= 10: what the active spacecraft read at that minute
    ace_l = ace_minutes(cache, PERIOD_L.start - timedelta(hours=3), PERIOD_L.end)
    ace_idx = {r["time"]: r for r in ace_l}
    tick_tab = []
    for t in l_ticks:
        if t.density is None or t.density < 10:
            continue
        minute = t.time.replace(second=0, microsecond=0)
        near_ace = [ace_idx.get(minute - timedelta(minutes=d)) for d in range(0, 6)]
        near_ace = [a for a in near_ace if a]
        s1 = value_at(series, t.time)
        tick_tab.append({"tick_utc": f"{t.time:%Y-%m-%dT%H:%M:%SZ}", "logged_density": t.density,
                         "solar1_raw": s1["raw"] if s1 else None,
                         "solar1_valid": s1["valid"] if s1 else None,
                         "solar1_hampel_spike": s1["spike"] if s1 else None,
                         "ace_density_same_or_prior_5min": [
                             (f"{a['time']:%H:%M}", a["density"], a["status"]) for a in near_ace],
                         "solar1_max_valid_pm30min": window_stats(
                             series, t.time - timedelta(minutes=30), t.time + timedelta(minutes=30))["max_valid_raw"]})
    io_out.write_json(os.path.join(args.out, "live_ticks_ge10_vs_spacecraft.json"), tick_tab)

    # Sensitivity (NOT pre-registered): SOLAR-1 may read low against ACE.
    # Rescale the threshold by the median ACE(status 0)/SOLAR-1(valid)
    # ratio over the same minutes and report what would then cross.
    ace_all = {r["time"]: r for r in ace_minutes(cache, GRID_START, GRID_END)}
    pairs = np.array([(ace_all[t]["density"], series["valid"][i])
                      for i, t in enumerate(series["grid"])
                      if t in ace_all and ace_all[t]["status"] == 0
                      and ace_all[t]["density"] == ace_all[t]["density"]
                      and np.isfinite(series["valid"][i]) and series["valid"][i] > 0])
    ratio = float(np.median(pairs[:, 0] / pairs[:, 1]))
    thr = 10.0 / ratio
    sens = hygiene.sustained_crossings(series["grid"], series["clean"], threshold=thr,
                                       window_min=15, min_valid=8)
    sens_ticks = [wrapper.Tick(t, med * ratio, None, None) for t, med in sens]
    sens_res = {}
    for key, period in (("D", PERIOD_D), ("L", PERIOD_L)):
        lo = period.start - timedelta(hours=3)
        r_ = harness.score_period(refs, period, wrapper.alarm_windows(
            [t for t in sens_ticks if lo <= t.time < period.end]), "B2 sensitivity")
        sens_res[key] = {ts: {"n": p["n"], "hits": p["hits"], "hit_ids": p["hit_ids"],
                              "tau": p["refs"]["poisson"]["tau"],
                              "p_molchan": p["refs"]["poisson"]["molchan"]["p_value"]}
                         for ts, p in r_["pooled"].items()}
    sens_wins = wrapper.alarm_windows(sens_ticks)
    sensitivity = {
        "note": "not pre-registered; threshold divided by the median ACE/SOLAR-1 density ratio",
        "paired_minutes": int(len(pairs)), "median_ratio_ace_over_solar1": ratio,
        "threshold_on_solar1": thr, "sustained_crossing_minutes": len(sens),
        "first_last": [sens[0][0], sens[-1][0]] if sens else None,
        "past_hits_survive": {
            "2026-11-26 01:48Z NZ": wrapper.in_alarm(datetime(2026, 11, 26, 1, 48, tzinfo=UTC),
                                                     [w for w in sens_wins if w.zone == "NZ Hikurangi"]),
            "2026-11-26 02:09Z NZ": wrapper.in_alarm(datetime(2026, 11, 26, 2, 9, tzinfo=UTC),
                                                     [w for w in sens_wins if w.zone == "NZ Hikurangi"]),
            "nc75474626": wrapper.in_alarm(tq, [w for w in sens_wins if w.zone == "California target"])},
        "rescore": sens_res}
    print("sensitivity:", json.dumps(io_out.clean(sensitivity), indent=1)[:2500])

    rows_sb = []
    for key in ("D", "L"):
        rows_sb += scoreboard_rows(results[key], version, "B2 cleaned inputs (SOLAR-1, Hampel, 15-min median)")
    with open(os.path.join(args.out, "scoreboard.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("# B2 scoreboard: B1 rules on cleaned inputs (harness output only)\n\n")
        fh.write(scoreboard.render_markdown(rows_sb))
    io_out.write_json(os.path.join(args.out, "scoreboard.json"), rows_sb)
    io_out.write_json(os.path.join(args.out, "summary.json"), {
        "version": version, "generated_utc": datetime.now(UTC),
        "solar1_files": {d.strftime("%Y-%m-%d"): k for d, k in series["keys"].items()},
        "rtsw_active_rows_used": series["n_rtsw_active_rows"],
        "minutes": {"grid": len(series["grid"]),
                    "valid": int(np.isfinite(series["valid"]).sum()),
                    "hampel_spikes": int(series["spikes"].sum()),
                    "ge10_raw": n_ge10_raw, "ge10_valid": n_ge10_valid,
                    "ge10_after_hampel": n_ge10_clean,
                    "sustained_crossing_minutes": len(series["sustained"])},
        "sustained_crossings": series["sustained"],
        "crossing_counts": crossing_counts, "past_hits": past,
        "b1_hit_survival": survival, "sensitivity_scaled_threshold": sensitivity,
        "results": results})
    io_out.write_json(os.path.join(args.out, "data_manifest.json"), {
        "note": "Every download used by B2 (and B1), with query URL, retrieval time and SHA-256.",
        "files": cache.manifest()})
    print(json.dumps(io_out.clean(past), indent=1)[:4000])
    print(json.dumps(io_out.clean(survival), indent=1)[:3000])
    print("wrote", args.out)


if __name__ == "__main__":
    sys.exit(main())
