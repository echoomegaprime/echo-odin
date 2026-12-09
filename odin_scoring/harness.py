"""Shared scoring core for the B1 and B2 runs.

Builds per-zone references (Poisson, temporal ETAS) from ComCat, then
scores a set of alarm windows over a period, hour by hour, against
three target sets (full, declustered, M5+). Rules:
docs/PREREG_B1_B2.md.
"""
import ctypes
import math
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import numpy as np

from . import catalog, decluster, etas, metrics, wrapper

UTC = timezone.utc
REF = datetime(2020, 11, 21, tzinfo=UTC)        # auxiliary history start
TRAIN_START = datetime(2021, 11, 21, tzinfo=UTC)
TRAIN_END = datetime(2026, 11, 21, tzinfo=UTC)
CATALOG_END = datetime(2026, 12, 9, 8, 0, tzinfo=UTC)
BIN_MIN = 60
G_GRID = [0.5, wrapper.G_PREREG, 1.0, 2.0, 5.0, 10.0]
M_TARGET = 5.0


def free_ram_gb():
    """Free physical RAM via GlobalMemoryStatusEx (Windows), else /proc."""
    if os.name == "nt":
        class MEM(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        m = MEM()
        m.dwLength = ctypes.sizeof(MEM)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        return m.ullAvailPhys / 2 ** 30
    with open("/proc/meminfo") as fh:
        for line in fh:
            if line.startswith("MemAvailable"):
                return int(line.split()[1]) / 2 ** 20
    return float("nan")


def require_ram(min_gb=2.0):
    gb = free_ram_gb()
    if gb < min_gb:
        raise SystemExit(f"only {gb:.2f} GB RAM free; need >= {min_gb} GB")
    return gb


def day(t):
    return (t - REF).total_seconds() / 86400.0


@dataclass
class Period:
    name: str
    start: datetime
    end: datetime

    @property
    def n_bins(self):
        return int((self.end - self.start).total_seconds() // (BIN_MIN * 60))

    def bin_start(self, k):
        return self.start + timedelta(minutes=BIN_MIN * k)


@dataclass
class ZoneRef:
    name: str
    mc: float
    events: list                      # deduplicated, M >= mc, time-sorted
    t: np.ndarray = None              # days since REF
    m: np.ndarray = None
    main: np.ndarray = None           # Gardner-Knopoff mainshock mask
    model: etas.TemporalETAS = None
    rate_full: float = None           # per day, training window
    rate_decl: float = None
    b: float = None
    n_train: int = None
    n_train_decl: int = None
    dropped_dupes: list = field(default_factory=list)


def _delta_m(mags):
    mags = np.asarray(mags, float)
    on_tenth = np.isclose(np.round(mags * 10) / 10, mags, atol=1e-6).mean()
    return 0.1 if on_tenth > 0.9 else 0.0


def build_zone_refs(cache, log=print):
    refs = {}
    for z in catalog.ZONES:
        mc = catalog.MC_FLOOR[z["name"]]
        ev, _ = catalog.fetch_zone_catalog(cache, z, REF, CATALOG_END, mc)
        ev = [e for e in ev if e["mag"] is not None and e["mag"] >= mc - 1e-9]
        ev, dropped = catalog.dedup(ev)
        ev = [e for e in catalog.tag_nearest_zone(ev) if e["zone"] == z["name"]]
        ev.sort(key=lambda e: e["time"])
        r = ZoneRef(z["name"], mc, ev, dropped_dupes=dropped)
        r.t = np.array([day(e["time"]) for e in ev])
        r.m = np.array([e["mag"] for e in ev])
        la = np.array([e["latitude"] for e in ev])
        lo = np.array([e["longitude"] for e in ev])
        r.main = decluster.gardner_knopoff(r.t, la, lo, r.m)
        t0, t1 = day(TRAIN_START), day(TRAIN_END)
        tr = (r.t >= t0) & (r.t < t1)
        r.n_train = int(tr.sum())
        r.n_train_decl = int((tr & r.main).sum())
        r.rate_full = r.n_train / (t1 - t0)
        r.rate_decl = r.n_train_decl / (t1 - t0)
        r.b = etas.aki_b_value(r.m[tr], mc, _delta_m(r.m[tr]))
        hist = r.t < t1
        log(f"[{z['name']}] {len(ev)} events M>={mc} since {REF:%Y-%m-%d}; "
            f"train {r.n_train} ({r.n_train_decl} mainshocks); b={r.b:.2f}; fitting ETAS")
        r.model = etas.fit(r.t[hist], r.m[hist], mc=mc, T0=t0, T1=t1, tmax_days=365.0)
        md = r.model
        log(f"  mu={md.mu:.4g}/d K={md.k:.3g} alpha={md.alpha:.3g} c={md.c:.3g} d "
            f"p={md.p:.3g} n365={etas.branching_ratio(md.k, md.alpha, r.b, md.c, md.p, md.tmax_days):.3f} conv={md.converged} "
            f"LL={md.loglik_value:.1f}")
        refs[z["name"]] = r
    return refs


def targets(ref, period):
    """Indices of target events in the period, per target set."""
    t0, t1 = day(period.start), day(period.end)
    inp = (ref.t >= t0) & (ref.t < t1)
    return {"full": np.where(inp)[0],
            "decl": np.where(inp & ref.main)[0],
            "m5": np.where(inp & (ref.m >= M_TARGET - 1e-9))[0]}


def reference_bins(ref, period):
    """Expected counts per bin: ETAS, Poisson full, Poisson declustered."""
    edges = day(period.start) + np.arange(period.n_bins + 1) * BIN_MIN / 1440.0
    et = ref.model.expected_bins(edges, ref.t, ref.m)
    pf = np.full(period.n_bins, ref.rate_full * BIN_MIN / 1440.0)
    pd = np.full(period.n_bins, ref.rate_decl * BIN_MIN / 1440.0)
    s5 = 10 ** (-ref.b * (M_TARGET - ref.mc))
    return {"etas": et, "poisson_full": pf, "poisson_decl": pd,
            "etas_m5": et * s5, "poisson_m5": pf * s5, "edges": edges}


PAIRS = {
    # target set -> (references to score against, headline reference)
    "full": [("etas", "etas"), ("poisson", "poisson_full")],
    "decl": [("poisson", "poisson_decl")],
    "m5": [("etas", "etas_m5"), ("poisson", "poisson_m5")],
}


def score_period(refs, period, windows, label, gains=None):
    """Score alarm windows over a period. Returns a dict of results."""
    gains = gains or G_GRID
    per_zone = {}
    pooled = {}
    for zname, ref in refs.items():
        zw = [w for w in windows if w.zone == zname]
        f = wrapper.bin_coverage(zw, period.start, period.n_bins, BIN_MIN)
        rb = reference_bins(ref, period)
        tg = targets(ref, period)
        zres = {"coverage_time_fraction": float(f.mean()), "n_windows": len(zw),
                "episodes": [(s.isoformat(), e.isoformat())
                             for s, e in wrapper.merged_intervals(zw)]}
        for tset, idx in tg.items():
            times = [ref.events[i]["time"] for i in idx]
            inal = np.array([wrapper.in_alarm(t, zw) for t in times], dtype=bool)
            bins = np.array([int((t - period.start).total_seconds() // (BIN_MIN * 60))
                             for t in times], dtype=int)
            y = np.zeros(period.n_bins, dtype=int)
            for b in bins:
                y[b] += 1
            ent = {"n": len(idx),
                   "ids": [ref.events[i]["id"] for i in idx],
                   "hit_ids": [ref.events[i]["id"] for i, a in zip(idx, inal) if a],
                   "miss_ids": [ref.events[i]["id"] for i, a in zip(idx, inal) if not a],
                   "events": [{"id": ref.events[i]["id"],
                               "time": ref.events[i]["time"].isoformat(),
                               "mag": ref.events[i]["mag"],
                               "place": ref.events[i].get("place"),
                               "status": ref.events[i]["status"],
                               "mainshock": bool(ref.main[i]),
                               "in_alarm": bool(a),
                               "alarm_readings": [
                                   {"issue": w.issue.isoformat(), "density": w.density,
                                    "lag_min": round(w.lag_minutes, 2)}
                                   for w in zw if w.start <= ref.events[i]["time"] <= w.end][:5]}
                              for i, a in zip(idx, inal)],
                   "false_alarm_episodes": _false_alarms(zw, times),
                   "refs": {}}
            for rname, key in PAIRS[tset]:
                lam = rb[key]
                e_alarm = float((lam * f).sum())
                ent["refs"][rname] = {
                    "expected_total": float(lam.sum()),
                    "expected_in_alarm": e_alarm,
                    "tau": metrics.alarm_fraction(f, lam),
                    "lam": lam, "f": f, "y": y, "in_alarm": inal,
                }
            zres[tset] = ent
            pooled.setdefault(tset, []).append(ent)
        per_zone[zname] = zres
    return {"label": label, "period": period.name,
            "start": period.start.isoformat(), "end": period.end.isoformat(),
            "per_zone": per_zone,
            "pooled": {ts: _pool(ents, gains) for ts, ents in pooled.items()},
            "per_zone_summary": {z: {ts: _pool([per_zone[z][ts]], gains)
                                     for ts in PAIRS} for z in per_zone}}


def _false_alarms(zone_windows, target_times):
    n = 0
    for s, e in wrapper.merged_intervals(zone_windows):
        if not any(s <= t <= e for t in target_times):
            n += 1
    return n


def _pool(ents, gains):
    n = sum(e["n"] for e in ents)
    hits = sum(len(e["hit_ids"]) for e in ents)
    out = {"n": n, "hits": hits, "misses": n - hits,
           "false_alarm_episodes": sum(e["false_alarm_episodes"] for e in ents),
           "hit_ids": sum((e["hit_ids"] for e in ents), []),
           "miss_ids": sum((e["miss_ids"] for e in ents), []), "refs": {}}
    for rname in ents[0]["refs"]:
        lam = np.concatenate([e["refs"][rname]["lam"] for e in ents])
        f = np.concatenate([e["refs"][rname]["f"] for e in ents])
        y = np.concatenate([e["refs"][rname]["y"] for e in ents])
        inal = np.concatenate([e["refs"][rname]["in_alarm"] for e in ents])
        tau = metrics.alarm_fraction(f, lam)
        mol = metrics.molchan_point(hits, n, tau)
        e_alarm = float((lam * f).sum())
        res = {"expected_total": float(lam.sum()), "expected_in_alarm": e_alarm,
               "tau": tau, "tau_time": float(f.mean()), "molchan": mol,
               "oracle_gain": metrics.oracle_gain(hits, e_alarm), "by_gain": {}}
        p_ref = wrapper.probability(lam)
        ll_ref = metrics.bernoulli_loglik(p_ref, y)
        res["ll_ref"] = ll_ref
        for g in gains:
            lam_a = wrapper.hybrid_expected(lam, f, g)
            lr = np.where(inal, math.log(g), 0.0)
            ig = metrics.rhoades_ig(lr, float(lam_a.sum()), float(lam.sum()))
            ll_a = metrics.bernoulli_loglik(wrapper.probability(lam_a), y)
            res["by_gain"][f"{g:.3f}"] = {
                "gain": g, "rhoades": ig, "ll_model": ll_a,
                "dll_per_eq": (ll_a - ll_ref) / n if n else None}
        # literal claim: P = 1 wherever the alarm covers any of the bin
        alarm_bins = f > 0
        res["literal"] = {"alarm_bins": int(alarm_bins.sum()),
                          "alarm_bins_without_target": int((alarm_bins & (y == 0)).sum()),
                          "ll": (-math.inf if (alarm_bins & (y == 0)).any()
                                 else metrics.bernoulli_loglik(
                                     np.where(alarm_bins, 1.0, p_ref), y))}
        res["reliability_ref"] = metrics.reliability_table(
            p_ref, y, [0.0, 0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0])
        res["reliability_model"] = metrics.reliability_table(
            wrapper.probability(wrapper.hybrid_expected(lam, f, wrapper.G_PREREG)), y,
            [0.0, 0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1.0])
        out["refs"][rname] = res
    return out


def tick_forecasts(refs, ticks, windows, horizon_min=BIN_MIN):
    """Per tick and zone: P(>= 1 target M >= Mc in [tick, tick + horizon)).

    Uses only windows issued at or before the tick (what the model knew).
    """
    rows = []
    for tk in ticks:
        known = [w for w in windows if w.issue <= tk.time]
        t0 = tk.time
        t1 = t0 + timedelta(minutes=horizon_min)
        for zname, ref in refs.items():
            zw = [w for w in known if w.zone == zname]
            cov = 0.0
            for s, e in wrapper.merged_intervals(zw):
                lo, hi = max(s, t0), min(e, t1)
                if hi > lo:
                    cov += (hi - lo).total_seconds() / (horizon_min * 60.0)
            cov = min(cov, 1.0)
            lam_e = ref.model.expected(day(t0), day(t1), ref.t, ref.m)
            lam_p = ref.rate_full * horizon_min / 1440.0
            lam_m = lam_e * (1 + (wrapper.G_PREREG - 1) * cov)
            charging = tk.density is not None and not (
                isinstance(tk.density, float) and math.isnan(tk.density)) and tk.density >= 10
            rows.append({"tick_utc": t0.strftime("%Y-%m-%dT%H:%M:%SZ"), "zone": zname,
                         "mc": ref.mc, "density": tk.density,
                         "status": "charging" if charging else "dissipating",
                         "alarm_coverage_next_60min": round(cov, 4),
                         "p_poisson": 1 - math.exp(-lam_p),
                         "p_etas": 1 - math.exp(-lam_e),
                         "p_model_on_etas": 1 - math.exp(-lam_m)})
    return rows


TICK_RE = re.compile(r"^\[(?P<t>[0-9TZ:-]+)\] tick ok: flux=(?P<flux>\S+) class=(?P<cls>\S+) "
                     r"peak24=(?P<peak>\S+) density=(?P<dens>\S+) kp=(?P<kp>\S+)")


def parse_monitor_ticks(text):
    out = []
    for line in text.splitlines():
        m = TICK_RE.match(line.strip())
        if not m:
            continue

        def num(x):
            try:
                return float(x)
            except ValueError:
                return None
        out.append({"time": datetime.fromisoformat(m["t"].replace("Z", "+00:00")),
                    "flux": num(m["flux"]), "class": m["cls"], "peak24": m["peak"],
                    "density": num(m["dens"]), "kp": num(m["kp"])})
    return out
