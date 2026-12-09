"""B2 input hygiene for scoring inputs (the live feed is not touched).

- Active spacecraft only. SWPC designates one real-time solar-wind
  source as active; SOLAR-1 has been primary since 2026-06-30 (SWPC
  notice "Solar Wind Data and Display Changes"). Historical SOLAR-1
  values: NCEI SWiPS L2 operational NetCDF (proton_n_uncorr at the
  floor minute of sweep_start_time, which equals the RTSW SOLAR1
  proton_density row for row on 2026-12-08). Recent hours: RTSW rows
  flagged "active".
- Sweep validity, per the NCEI SOLAR-1 SWiPS Provisional Operational
  Data ReadMe v1.0 ("set all data in 1-minute sweep to fill"): a sweep
  is rejected if its flags value is non-zero (flag meanings are not
  published) or any of density, speed, temperature is a fill value or
  physically impossible (density <= 0; speed outside the instrument's
  180-2510 km/s range; temperature <= 0).
- Spike filter: Hampel identifier (Pearson 2002, IEEE TCST 10(1), 55-63,
  doi:10.1109/87.974338): reject x_i if |x_i - med| > k * 1.4826 * MAD
  over the +/- half_window neighbourhood.
- Sustained exceedance: a crossing needs the trailing 15-minute median
  of valid readings >= 10 from at least 8 readings
  (docs/ACCURACY_RESEARCH.md P2).
"""
import gzip
import io
import math
from datetime import datetime, timedelta, timezone

import numpy as np

UTC = timezone.utc
EPOCH_1958 = datetime(1958, 1, 1, tzinfo=UTC)
FILL = (-9999.0, -9999.99, -9999.9)
SPEED_RANGE = (180.0, 2510.0)


def _is_fill(a):
    a = np.asarray(a, float)
    out = np.isnan(a)
    for f in FILL:
        out |= np.isclose(a, f, atol=0.005)
    return out


def valid_sweeps(density, speed, temperature, flags):
    d = np.asarray(density, float)
    v = np.asarray(speed, float)
    t = np.asarray(temperature, float)
    fl = np.asarray(flags)
    bad = _is_fill(d) | _is_fill(v) | _is_fill(t)
    bad |= ~(d > 0)
    bad |= ~((v >= SPEED_RANGE[0]) & (v <= SPEED_RANGE[1]))
    bad |= ~(t > 0)
    bad |= fl != 0
    return ~bad


def read_swips_l2(gz_bytes):
    """SOLAR-1 SWiPS L2 operational file (gzip NetCDF-3) -> minute records."""
    from scipy.io import netcdf_file
    raw = gzip.decompress(gz_bytes) if gz_bytes[:2] == b"\x1f\x8b" else gz_bytes
    f = netcdf_file(io.BytesIO(raw), "r", mmap=False)
    try:
        start = np.array(f.variables["sweep_start_time"][:], dtype=float)
        dens = np.array(f.variables["proton_n_uncorr"][:], dtype=float)
        vel = np.array(f.variables["proton_v_uncorr_gse"][:], dtype=float)
        temp = np.array(f.variables["proton_t_uncorr"][:], dtype=float)
        flags = np.array(f.variables["flags"][:], dtype=int)
    finally:
        f.close()
    speed = np.sqrt((vel ** 2).sum(axis=1))
    speed[_is_fill(vel).any(axis=1)] = np.nan
    times = []
    for us in start:
        t = EPOCH_1958 + timedelta(microseconds=float(us))
        times.append(t.replace(second=0, microsecond=0))
    return {"time": times, "density": dens, "speed": speed,
            "temperature": temp, "flags": flags,
            "valid": valid_sweeps(dens, speed, temp, flags)}


def parse_ace_swepam_1m(text):
    """SWPC ACE SWEPAM 1-minute daily list -> records (status kept)."""
    rows = []
    for line in text.splitlines():
        if not line or line[0] in "#:":
            continue
        p = line.split()
        if len(p) < 9:
            continue
        try:
            yr, mo, da = int(p[0]), int(p[1]), int(p[2])
            hh, mm = int(p[3][:-2] or 0), int(p[3][-2:])
            status = int(p[6])
            dens, spd, temp = float(p[7]), float(p[8]), float(p[9]) if len(p) > 9 else math.nan
        except ValueError:
            continue
        nan = math.nan
        rows.append({"time": datetime(yr, mo, da, hh, mm, tzinfo=UTC),
                     "status": status,
                     "density": nan if dens <= -9999 else dens,
                     "speed": nan if spd <= -9999 else spd,
                     "temperature": nan if temp <= -1e5 + 1 else temp})
    return rows


def rtsw_active(rows):
    """Keep only RTSW rows of the SWPC-designated active spacecraft."""
    return [r for r in rows if r.get("active") is True]


def hampel_outliers(x, half_window=7, k=3.0):
    """Boolean mask of Hampel outliers on a regular series (NaN = missing)."""
    x = np.asarray(x, float)
    n = len(x)
    out = np.zeros(n, dtype=bool)
    for i in range(n):
        if np.isnan(x[i]):
            continue
        w = x[max(0, i - half_window): i + half_window + 1]
        w = w[~np.isnan(w)]
        if len(w) < 3:
            continue
        med = np.median(w)
        s = 1.4826 * np.median(np.abs(w - med))
        if abs(x[i] - med) > k * s:
            out[i] = True
    return out


def sustained_crossings(times, x, threshold=10.0, window_min=15, min_valid=8):
    """Minutes whose trailing window_min median of valid readings >= threshold.

    Returns [(time, median), ...] for every qualifying minute.
    """
    x = np.asarray(x, float)
    tmin = np.array([(t - times[0]).total_seconds() / 60.0 for t in times])
    out = []
    lo = 0
    for i in range(len(x)):
        while tmin[lo] <= tmin[i] - window_min:
            lo += 1
        w = x[lo: i + 1]
        w = w[~np.isnan(w)]
        if len(w) >= min_valid:
            med = float(np.median(w))
            if med >= threshold:
                out.append((times[i], med))
    return out


def minute_grid(start, end):
    n = int((end - start).total_seconds() // 60)
    return [start + timedelta(minutes=i) for i in range(n)]


def to_grid(records, start, end, value_key="density", valid_key=None):
    """Place records on a regular minute grid (NaN where missing/invalid)."""
    grid = minute_grid(start, end)
    idx = {t: i for i, t in enumerate(grid)}
    y = np.full(len(grid), np.nan)
    for r in records:
        i = idx.get(r["time"])
        if i is None:
            continue
        if valid_key is not None and not r[valid_key]:
            continue
        v = r[value_key]
        if v is not None and not (isinstance(v, float) and math.isnan(v)):
            y[i] = v
    return grid, y
