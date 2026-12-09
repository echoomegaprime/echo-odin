"""Schumann resonance gauge, read off the Tomsk observatory's live charts.

What it reads
-------------
Tomsk State University's Space Observing System (sos70.ru, formerly
sosrff.tsu.ru) publishes live Schumann resonance charts for modes 1-4:
frequency (srf), amplitude (sra) and Q-factor (srq), each covering three
days in Tomsk time (UTC+7). It publishes no number files, so this module
reads the values off the charts:

- each mode's trace is found by its colour (mode 1 white, 2 yellow,
  3 red, 4 green) and followed column by column;
- each mode's axis is read from its six printed tick labels with a small
  template reader for the charts' fixed 5x9 digit font; labels that do
  not fall on one straight line (such as one half-hidden by the logo)
  are dropped, and a mode needs three agreeing labels or it is skipped;
- the three dates printed above the chart anchor the time axis; each
  chart column is 5 minutes (12 columns an hour, 288 a day).

Values are as precise as the chart: about one pixel, which is 0.01 Hz on
the mode 1 frequency axis. The SOS70 logo covers the chart's top-right
corner, so mode 1 and 2 readings late in Tomsk's third day can be
missing until the next chart.

What the gauge means (Bob, 2026-12-05 18:00 CT)
-----------------------------------------------
The gauge does not feed the telluric model or any of its values. It reads
where the sun's hit lands: the lower the Schumann resonance, the more
direct the hit the sun-facing side of Earth takes; the higher it is, the
more the poles absorb. The needle is where the newest reading sits among
the last 72 hours of readings (0 = lowest, 100 = highest); the bottom
third reads "sun-facing side", the top third "poles".

Discipline matches odin_feeds: missing data is None, never an invented
value, and nothing here raises into the engine. History accumulates in a
JSON file, so the record grows beyond the three days Tomsk shows.

Usage:
    python odin_schumann.py refresh    read the charts now, merge into history
    python odin_schumann.py gauge      print the current gauge
"""
from __future__ import annotations

import io
import json
import math
import os
import re
import sys
import threading
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

import numpy as np
import requests
from PIL import Image

CHART_URL = "https://sos70.ru/provider.php?file={name}.jpg"
CHARTS = {"f": "srf", "a": "sra", "q": "srq"}  # frequency, amplitude, Q-factor
UNITS = {"f": "Hz", "a": "chart units", "q": "Q"}
NAMES = {"f": "frequency", "a": "amplitude", "q": "Q-factor"}
TOMSK = timezone(timedelta(hours=7), "Tomsk")
HISTORY_FILE = Path(os.environ.get("ODIN_SCHUMANN_HISTORY")
                    or Path(__file__).resolve().parent / "schumann-history.json")
REFRESH_MINUTES = 15
LOCK_STALE_MINUTES = 10
_TIMEOUT_S = 30
_USER_AGENT = "odin-scpm-feeds/0.1 (personal research; contact via operator)"

# The gauge: Bob's rule, 2026-12-05 18:00 CT.
GAUGE_MEASURE = os.environ.get("ODIN_SCHUMANN_MEASURE", "f1")
GAUGE_WINDOW_HOURS = 72
GAUGE_MIN_POINTS = 36            # three hours of 5-minute readings
GAUGE_LOW_PERCENTILE = 100.0 / 3.0
GAUGE_HIGH_PERCENTILE = 200.0 / 3.0
GAUGE_STALE_HOURS = 3
GAUGE_RULE = ("Bob's rule (2026-12-05): the lower the Schumann resonance, the more "
              "direct the hit on the sun-facing side of Earth; the higher, the more "
              "the poles absorb. It does not feed the telluric model or its values.")

# Chart geometry (1006 x 340 px), measured on the charts of 2025-09-01 and 2026-12-06.
_SIZE = (1006, 340)
_DAY_COLUMNS = (71, 359, 647, 935)          # solid gridlines at each day boundary
_MINUTES_PER_COLUMN = 5
_PLOT_TOP, _PLOT_BOTTOM = 31, 320
_LOGO = (900, 105)                           # x from, y to: the SOS70 logo's corner
_DATE_ROWS = (3, 20)
_LABEL_ROWS = {1: range(30, 131, 20), 2: range(90, 191, 20),
               3: range(150, 251, 20), 4: range(210, 311, 20)}
_LABEL_SIDE = {1: (16, 70), 2: (938, 1000), 3: (16, 70), 4: (938, 1000)}
_COLOUR = {1: "white", 2: "yellow", 3: "red", 4: "green"}

# The charts' digit font, 5 wide x 9 tall, one row of 5 bits after another.
_DIGITS = {
    "0": (5, "011101000110001100011000110001100011000101110"),
    "1": (3, "000100111000010000100001000010000100001000010"),
    "2": (5, "011101000100001000010001000100010001000011111"),
    "3": (5, "011101000100001000010011000001000011000101110"),
    "4": (5, "000100011000110010100101010010111110001000010"),
    "5": (5, "111111000010000111101000100001000011000101110"),
    "6": (5, "011101000110000100001111010001100011000101110"),
    "7": (5, "111110000100010000100010000100010000100001000"),
    "8": (5, "011101000110001100010111010001100011000101110"),
    "9": (5, "011101000110001100010111100001000011000101110"),
}
_TEMPLATES = {ch: (w, np.array([b == "1" for b in bits]).reshape(9, 5))
              for ch, (w, bits) in _DIGITS.items()}
_DATE_RE = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$")

_refresh_guard = threading.Lock()
_last_attempt: float | None = None


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------- reading
def _mask(img: np.ndarray, colour: str) -> np.ndarray:
    r, g, b = img[..., 0], img[..., 1], img[..., 2]
    if colour == "white":  # neutral and bright: keeps yellow bleed out
        hi = np.maximum(np.maximum(r, g), b)
        lo = np.minimum(np.minimum(r, g), b)
        return (lo > 150) & (hi - lo < 40)
    if colour == "yellow":
        return (r > 150) & (g > 150) & (b < r - 40) & (np.abs(r - g) < 50)
    if colour == "red":
        return (r > 110) & (g < 110) & (b < 110) & (r - g > 45)
    if colour == "green":  # brighter than the dim green gridlines
        return (g >= 130) & (g - r >= 50) & (g - b >= 50)
    raise ValueError(f"unknown colour {colour!r}")


def _blobs(region: np.ndarray) -> list[np.ndarray]:
    """Column-separated blobs, left to right, each trimmed to its own rows."""
    found: list[np.ndarray] = []
    start = None
    for x, on in enumerate([*region.any(axis=0).tolist(), False]):
        if on and start is None:
            start = x
        elif not on and start is not None:
            part = region[:, start:x]
            rows = np.nonzero(part.any(axis=1))[0]
            found.append(part[rows.min():rows.max() + 1])
            start = None
    return found


def _classify(glyph: np.ndarray) -> str:
    padded = np.zeros((9, 5), bool)
    h, w = min(glyph.shape[0], 9), min(glyph.shape[1], 5)
    left = (5 - w) // 2
    padded[:h, left:left + w] = glyph[:h, :w]
    return min(_TEMPLATES, key=lambda ch: int(np.sum(_TEMPLATES[ch][1] != padded))
               + 2 * abs(_TEMPLATES[ch][0] - glyph.shape[1]))


def _label_value(img: np.ndarray, mode: int, row: int) -> float | None:
    x0, x1 = _LABEL_SIDE[mode]
    digits = [g for g in _blobs(_mask(img[row - 4:row + 11, x0:x1], _COLOUR[mode]))
              if g.shape[0] >= 8]
    if not 2 <= len(digits) <= 5:
        return None
    return int("".join(_classify(g) for g in digits)) / 100.0


def _axis(img: np.ndarray, mode: int) -> tuple[float, float, list[float | None]] | None:
    """(intercept, slope) mapping pixel row -> value, from the labels that agree."""
    rows = list(_LABEL_ROWS[mode])
    values = [_label_value(img, mode, r) for r in rows]
    best: list[int] = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            vi, vj = values[i], values[j]
            if vi is None or vj is None or vi <= vj:
                continue
            slope = (vj - vi) / (rows[j] - rows[i])
            tol = abs(slope) * 2  # two pixels
            fit = [k for k in range(len(rows)) if values[k] is not None
                   and abs(vi + slope * (rows[k] - rows[i]) - values[k]) <= tol]
            if len(fit) > len(best):
                best = fit
    if len(best) < 3:
        return None
    slope, intercept = np.polyfit(np.array([rows[k] for k in best], float),
                                  np.array([values[k] for k in best], float), 1)
    return float(intercept), float(slope), values


def _chart_dates(img: np.ndarray) -> list[date] | None:
    """The three dates printed above the chart (D.MM.YYYY), or None."""
    white = _mask(img, "white")
    dates: list[date] = []
    for x0, x1 in zip(_DAY_COLUMNS[:-1], _DAY_COLUMNS[1:]):
        text = ""
        for blob in _blobs(white[_DATE_ROWS[0]:_DATE_ROWS[1], x0:min(x1, _LOGO[0])]):
            if blob.shape[0] >= 8:
                text += _classify(blob)
            elif blob.shape[0] <= 3 and blob.shape[1] <= 3:
                text += "."
        match = _DATE_RE.match(text)
        if not match:
            return None
        try:
            dates.append(date(int(match.group(3)), int(match.group(2)), int(match.group(1))))
        except ValueError:
            return None
    if any(b - a != timedelta(days=1) for a, b in zip(dates, dates[1:])):
        return None
    return dates


def _runs(column: np.ndarray) -> list[tuple[int, int]]:
    """Runs of set pixels down one column; a one-pixel gap does not split a run."""
    idx = np.nonzero(column)[0]
    if idx.size == 0:
        return []
    runs, start, prev = [], int(idx[0]), int(idx[0])
    for i in idx[1:].tolist():
        if i - prev > 2:
            runs.append((start, prev))
            start = i
        prev = i
    runs.append((start, prev))
    return runs


def _trace_rows(mask: np.ndarray, columns: Iterable[int],
                top_of: Callable[[int], int]) -> dict[int, float]:
    """The trace's row in each column where it is drawn, followed by continuity.

    A sample sits where the line turns: a spike's sample is the far end of
    its column's run, a step's sample is the run's middle.
    """
    chosen: dict[int, tuple[int, int]] = {}
    prev_y: float | None = None
    prev_x: int | None = None
    for x in columns:
        top = top_of(x)
        runs = [(a + top, b + top) for a, b in _runs(mask[top:_PLOT_BOTTOM, x])]
        if not runs:
            continue
        if prev_y is not None and prev_x is not None and x - prev_x <= 6:
            py = prev_y
            run = min(runs, key=lambda r: 0.0 if r[0] <= py <= r[1]
                      else min(abs(r[0] - py), abs(r[1] - py)))
        else:
            run = max(runs, key=lambda r: r[1] - r[0])
            if run[1] == run[0]:
                # A lone pixel with nothing beside it is a speck; a thin flat
                # line has a neighbour within two rows.
                y0 = run[0]
                lo, hi = max(y0 - 2, top), min(y0 + 3, _PLOT_BOTTOM)
                if not any(0 <= nx < mask.shape[1] and mask[lo:hi, nx].any()
                           for nx in (x - 1, x + 1)):
                    continue
        chosen[x] = run
        prev_y, prev_x = (run[0] + run[1]) / 2.0, x
    rows: dict[int, float] = {}
    for x, (a, b) in chosen.items():
        mid = (a + b) / 2.0
        left, right = chosen.get(x - 1), chosen.get(x + 1)
        if b - a > 2 and left and right:
            lm, rm = sum(left) / 2.0, sum(right) / 2.0
            if lm > mid and rm > mid:
                rows[x] = float(a)   # peak: the top end
                continue
            if lm < mid and rm < mid:
                rows[x] = float(b)   # dip: the bottom end
                continue
        rows[x] = mid
    return rows


def read_chart(image: bytes, now: datetime | None = None
               ) -> tuple[dict[int, list[tuple[datetime, float]]], dict[str, Any]]:
    """Every mode's trace on one chart as [(utc_time, value)], plus what was read."""
    now = now or datetime.now(timezone.utc)
    img = np.asarray(Image.open(io.BytesIO(image)).convert("RGB")).astype(int)
    if (img.shape[1], img.shape[0]) != _SIZE:
        raise ValueError(f"unexpected chart size {img.shape[1]}x{img.shape[0]}")
    info: dict[str, Any] = {"axes": {}, "skipped_modes": []}
    dates = _chart_dates(img)
    if dates is not None:
        first_day, info["dates"] = dates[0], "read off the chart"
    else:
        first_day = now.astimezone(TOMSK).date() - timedelta(days=2)
        info["dates"] = "assumed from the fetch time"
    start = datetime(first_day.year, first_day.month, first_day.day, tzinfo=TOMSK)
    columns = range(_DAY_COLUMNS[0] + 1, _DAY_COLUMNS[-1])

    def top_of(x: int) -> int:
        return _LOGO[1] if x >= _LOGO[0] else _PLOT_TOP

    out: dict[int, list[tuple[datetime, float]]] = {}
    for mode in (1, 2, 3, 4):
        axis = _axis(img, mode)
        if axis is None:
            info["skipped_modes"].append(mode)
            continue
        intercept, slope, labels = axis
        info["axes"][mode] = {"labels": labels, "per_pixel": round(slope, 6)}
        rows = _trace_rows(_mask(img, _COLOUR[mode]), columns, top_of)
        out[mode] = [((start + timedelta(minutes=(x - _DAY_COLUMNS[0]) * _MINUTES_PER_COLUMN)
                       ).astimezone(timezone.utc), round(intercept + slope * y, 4))
                     for x, y in sorted(rows.items())]
    newest = max((pts[-1][0] for pts in out.values() if pts), default=None)
    if newest is not None and newest > now + timedelta(minutes=30):
        if dates is None:  # the chart had not rolled over to today yet
            out = {m: [(t - timedelta(days=1), v) for t, v in pts] for m, pts in out.items()}
            info["dates"] += ", shifted back one day (chart not yet rolled over)"
        else:
            info["warning"] = "newest reading is later than the fetch time"
    info["first_day_tomsk"] = (start.date() - timedelta(
        days=1 if "shifted" in info["dates"] else 0)).isoformat()
    return out, info


# --------------------------------------------------------------------------- fetching
def _get(url: str) -> bytes | None:
    for pause in (1.0, 3.0, None):
        try:
            resp = requests.get(url, headers={"User-Agent": _USER_AGENT}, timeout=_TIMEOUT_S)
            if resp.status_code == 200 and resp.content[:2] == b"\xff\xd8":
                return resp.content
        except Exception:
            pass
        if pause is not None:
            time.sleep(pause)
    return None


def snapshot(now: datetime | None = None
             ) -> tuple[dict[str, dict[str, float]], dict[str, Any]]:
    """Read all three charts now: {utc_iso: {"f1": Hz, "a1": ..., "q1": ...}} plus provenance."""
    now = now or datetime.now(timezone.utc)
    records: dict[str, dict[str, float]] = {}
    prov: dict[str, Any] = {
        "source": "Tomsk State University SOS70 Schumann charts, read off the charts",
        "url": CHART_URL.format(name="srf"), "fetched_at": _iso(now), "charts": {}}
    for key, name in CHARTS.items():
        image = _get(CHART_URL.format(name=name))
        if image is None:
            prov["charts"][name] = "no chart"
            continue
        try:
            series, info = read_chart(image, now)
        except Exception as exc:  # a changed chart layout must not stop the watch
            prov["charts"][name] = f"unreadable: {type(exc).__name__}"
            continue
        prov["charts"][name] = info
        for mode, points in series.items():
            for t, value in points:
                records.setdefault(_iso(t), {})[f"{key}{mode}"] = value
    return records, prov


# --------------------------------------------------------------------------- history
def _load(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("records"), dict):
            return data
    except Exception:
        pass
    return {"records": {}, "updated_at": None}


def _save(path: Path, data: dict[str, Any]) -> None:
    path = Path(path)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    for attempt in range(10):  # Windows refuses a replace while a reader holds the file
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 9:
                raise
            time.sleep(0.2)


def refresh(path: Path = HISTORY_FILE, now: datetime | None = None) -> dict[str, Any]:
    """Read the charts and merge them into the history file; returns the provenance."""
    records, prov = snapshot(now)
    prov["new_points"] = len(records)
    data = _load(path)
    if records:
        for stamp, values in records.items():
            data["records"].setdefault(stamp, {}).update(values)
        data["updated_at"] = prov["fetched_at"]
    data["last_refresh"] = prov
    _save(path, data)
    return prov


def _lock_path(path: Path) -> Path:
    return Path(path).with_name(Path(path).name + ".lock")


def _run_locked_refresh(path: Path) -> None:
    lock = _lock_path(path)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            if time.time() - lock.stat().st_mtime > LOCK_STALE_MINUTES * 60:
                lock.unlink()
        except OSError:
            pass
        return
    try:
        os.write(fd, str(os.getpid()).encode())
        os.close(fd)
        refresh(path)
    except Exception:
        pass
    finally:
        try:
            lock.unlink()
        except OSError:
            pass
        _refresh_guard.release()


def ensure_fresh(path: Path = HISTORY_FILE, now: datetime | None = None) -> bool:
    """Start a background refresh when the history is older than REFRESH_MINUTES.

    Never blocks and never raises: the engine's tick goes on with the
    history it has. Returns True when a refresh was started.
    """
    global _last_attempt
    try:
        now = now or datetime.now(timezone.utc)
        stamp = _load(path).get("updated_at")
        if stamp and now - _parse(stamp) < timedelta(minutes=REFRESH_MINUTES):
            return False
        if _last_attempt is not None and time.time() - _last_attempt < REFRESH_MINUTES * 60:
            return False
        if not _refresh_guard.acquire(blocking=False):
            return False
        _last_attempt = time.time()
        threading.Thread(target=_run_locked_refresh, args=(Path(path),),
                         name="odin-schumann-refresh", daemon=True).start()
        return True
    except Exception:
        return False


def schumann_latest(path: Path = HISTORY_FILE, measure: str = GAUGE_MEASURE
                    ) -> dict[str, Any] | None:
    """Newest stored reading that has `measure`: {"time": iso, "f1": ..., ...}, or None."""
    records = _load(path)["records"]
    stamps = [t for t, v in records.items() if isinstance(v.get(measure), (int, float))]
    if not stamps:
        return None
    newest = max(stamps)
    return {"time": newest, **records[newest]}


def schumann_at(when: datetime, path: Path = HISTORY_FILE,
                within_minutes: int = 15) -> dict[str, Any] | None:
    """The stored reading nearest to `when` (UTC), if one lies within `within_minutes`."""
    records = _load(path)["records"]
    best: tuple[float, str] | None = None
    for stamp in records:
        gap = abs((_parse(stamp) - when).total_seconds())
        if gap <= within_minutes * 60 and (best is None or gap < best[0]):
            best = (gap, stamp)
    return {"time": best[1], **records[best[1]]} if best else None


# --------------------------------------------------------------------------- sun geometry
def subsolar_point(when: datetime) -> tuple[float, float]:
    """(latitude, longitude) in degrees of the point where the sun is overhead.

    Astronomical Almanac low-precision solar position, good to about 0.01 degree.
    """
    n = when.timestamp() / 86400.0 + 2440587.5 - 2451545.0
    mean_lon = (280.460 + 0.9856474 * n) % 360.0
    anomaly = math.radians((357.528 + 0.9856003 * n) % 360.0)
    ecl_lon = math.radians(mean_lon + 1.915 * math.sin(anomaly) + 0.020 * math.sin(2 * anomaly))
    obliquity = math.radians(23.439 - 0.0000004 * n)
    declination = math.degrees(math.asin(math.sin(obliquity) * math.sin(ecl_lon)))
    right_asc = math.degrees(math.atan2(math.cos(obliquity) * math.sin(ecl_lon),
                                        math.cos(ecl_lon))) % 360.0
    sidereal = (280.46061837 + 360.98564736629 * n) % 360.0
    longitude = (right_asc - sidereal + 180.0) % 360.0 - 180.0
    return declination, longitude


def sun_elevation(lat: float, lon: float, when: datetime) -> float:
    """Sun's elevation in degrees above the horizon at (lat, lon); negative is night."""
    dec, sub_lon = subsolar_point(when)
    la, de, ha = math.radians(lat), math.radians(dec), math.radians(lon - sub_lon)
    return math.degrees(math.asin(math.sin(la) * math.sin(de)
                                  + math.cos(la) * math.cos(de) * math.cos(ha)))


# --------------------------------------------------------------------------- the gauge
def schumann_gauge(path: Path = HISTORY_FILE, now: datetime | None = None,
                   measure: str = GAUGE_MEASURE, window_hours: int = GAUGE_WINDOW_HOURS,
                   zones: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """The gauge for the Odin picture, or None when there is no reading.

    Bob's rule: low reads "sun-facing side" (the more direct hit), high
    reads "poles" (the poles absorb more). Read-only: never fetches.
    """
    now = now or datetime.now(timezone.utc)
    try:
        points = sorted((t, v[measure]) for t, v in _load(path)["records"].items()
                        if isinstance(v.get(measure), (int, float)))
        if not points:
            return None
        newest_stamp, value = points[-1]
        newest = _parse(newest_stamp)
        since = newest - timedelta(hours=window_hours)
        window = [v for t, v in points if _parse(t) >= since]
        age_minutes = round((now - newest).total_seconds() / 60.0, 1)
        gauge: dict[str, Any] = {
            "measure": measure,
            "label": f"mode {measure[1:]} {NAMES.get(measure[0], measure)}",
            "unit": UNITS.get(measure[0], ""),
            "value": value,
            "observed_at": newest_stamp,
            "age_minutes": age_minutes,
            "stale": age_minutes > GAUGE_STALE_HOURS * 60,
            "window_hours": window_hours,
            "window_points": len(window),
            "window_low": min(window),
            "window_median": float(np.median(window)),
            "window_high": max(window),
            "percentile": None,
            "reading": None,
            "rule": GAUGE_RULE,
            "feeds_model": False,
            "source": "Tomsk State University SOS70 charts (sos70.ru), read off the charts",
        }
        if len(window) >= GAUGE_MIN_POINTS:
            below = sum(1 for v in window if v < value)
            equal = sum(1 for v in window if v == value)
            pct = 100.0 * (below + 0.5 * equal) / len(window)
            gauge["percentile"] = round(pct, 1)
            gauge["reading"] = ("sun-facing side" if pct <= GAUGE_LOW_PERCENTILE
                                else "poles" if pct >= GAUGE_HIGH_PERCENTILE else "between")
        lat, lon = subsolar_point(now)
        gauge["subsolar_point"] = {"lat": round(lat, 2), "lon": round(lon, 2), "at": _iso(now)}
        if zones:
            gauge["sun_facing_zones"] = [
                z["name"] for z in zones
                if sun_elevation(z["latitude"], z["longitude"], now) > 0.0]
        return gauge
    except Exception:
        return None


def format_gauge(gauge: dict[str, Any] | None) -> str:
    """One plain-words line for the readout."""
    if not gauge:
        return "Schumann gauge (Tomsk): no reading yet."
    unit = f" {gauge['unit']}" if gauge.get("unit") and gauge["unit"] != "Q" else ""
    head = (f"Schumann gauge (Tomsk {gauge['label']}): {gauge['value']:.2f}{unit}"
            f" at {gauge['observed_at']}")
    if gauge.get("stale"):
        head += f" (stale, {gauge['age_minutes'] / 60:.1f} h old)"
    if gauge.get("reading") is None:
        return head + " — building history."
    meaning = {"sun-facing side": "the sun-facing side takes the more direct hit",
               "poles": "the poles absorb more",
               "between": "between the two"}[gauge["reading"]]
    line = (f"{head} — {gauge['percentile']:.0f}th percentile of the last"
            f" {gauge['window_hours']} h — {meaning}")
    if gauge.get("sun_facing_zones") is not None:
        facing = ", ".join(gauge["sun_facing_zones"]) or "none of the zones"
        line += f"; sun-facing now: {facing}"
    return line + "."


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else "gauge"
    if command == "refresh":
        prov = refresh()
        charts = {name: (info if isinstance(info, str) else
                         {"dates": info.get("dates"), "skipped_modes": info.get("skipped_modes")})
                  for name, info in prov["charts"].items()}
        print(json.dumps({"fetched_at": prov["fetched_at"], "new_points": prov["new_points"],
                          "charts": charts}, indent=2))
        return 0 if prov["new_points"] else 1
    if command == "gauge":
        gauge = schumann_gauge()
        print(format_gauge(gauge))
        print(json.dumps(gauge, indent=2))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
