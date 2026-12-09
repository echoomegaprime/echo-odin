"""The unchanged model as a forecast.

Alarms come from the unchanged `odin_scpm.predict_zone_release`. Each
logged reading that leaves a zone "charging" with lag L opens the Dec 3
rule window [t + L - 60, t + L + 60] minutes. By default the window is
clipped at the reading time t: a reading cannot predict a quake that
happened before it existed.

Probabilities every bin, including below threshold:
    lam_model = lam_ref * (1 + (G - 1) * f),  P = 1 - exp(-lam_model)
with f the alarm coverage of the bin and G the pre-registered gain from
an independent year (docs/PREREG_B1_B2.md section 4).
"""
import math
from collections import namedtuple
from dataclasses import dataclass
from datetime import datetime, timedelta

import numpy as np

try:
    import odin_scpm as model
except ImportError:  # shipped filename
    import odin_scpm_0_yrhk as model

from .catalog import ZONES

TOLERANCE_MIN = 60.0
BASE_CONSTANT = 1450

Tick = namedtuple("Tick", ["time", "density", "flux", "kp"])


@dataclass
class Window:
    zone: str
    issue: datetime
    start: datetime
    end: datetime
    lag_minutes: float
    density: float
    load: float = None


def prereg_gain(events, events_with_quake, quakes_per_year, window_hours):
    """Observed / chance windows with a quake, from an independent backtest."""
    p = 1.0 - math.exp(-quakes_per_year * window_hours / 8760.0)
    return events_with_quake / (events * p)


# Dec 5 12-month backtest, NOAA L1 record, live rule: 15 of 536 charging
# events had a zone M5+ quake in window; 147 zone M5+ quakes in the year.
G_PREREG = prereg_gain(events=536, events_with_quake=15, quakes_per_year=147,
                       window_hours=2.0)


def alarm_windows(ticks, zones=ZONES, prospective=True,
                  tolerance_min=TOLERANCE_MIN):
    """Alarm windows from logged readings, one per charging zone per reading."""
    out = []
    for tk in ticks:
        if tk.density is None or (isinstance(tk.density, float) and math.isnan(tk.density)):
            continue
        for z in zones:
            pred = model.predict_zone_release(
                z["name"], z["longitude"], tk.density, tk.flux, tk.kp, None)
            if pred.get("status") != "charging" or pred.get("lag_minutes") is None:
                continue
            lag = pred["lag_minutes"]
            start = tk.time + timedelta(minutes=lag - tolerance_min)
            end = tk.time + timedelta(minutes=lag + tolerance_min)
            if prospective and start < tk.time:
                start = tk.time
            out.append(Window(z["name"], tk.time, start, end, lag, tk.density,
                              pred.get("load")))
    return out


def merged_intervals(windows):
    """Union of [start, end] intervals, sorted (for one zone)."""
    iv = sorted((w.start, w.end) for w in windows)
    merged = []
    for s, e in iv:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [(s, e) for s, e in merged]


def bin_coverage(windows, t0, n_bins, bin_minutes=60):
    """Fraction of each bin [t0 + k*bin, t0 + (k+1)*bin) under alarm."""
    f = np.zeros(n_bins)
    width = bin_minutes * 60.0
    for s, e in merged_intervals(windows):
        a = (s - t0).total_seconds()
        b = (e - t0).total_seconds()
        k0 = max(0, int(math.floor(a / width)))
        k1 = min(n_bins - 1, int(math.floor(b / width)))
        for k in range(k0, k1 + 1):
            lo = max(a, k * width)
            hi = min(b, (k + 1) * width)
            if hi > lo:
                f[k] += (hi - lo) / width
    return np.minimum(f, 1.0)


def in_alarm(time, windows):
    return any(w.start <= time <= w.end for w in windows)


def hybrid_expected(ref_expected, coverage, gain):
    ref = np.asarray(ref_expected, float)
    f = np.asarray(coverage, float)
    return ref * (1.0 + (gain - 1.0) * f)


def probability(expected):
    return 1.0 - np.exp(-np.asarray(expected, float)) if np.ndim(expected) else \
        1.0 - math.exp(-expected)
