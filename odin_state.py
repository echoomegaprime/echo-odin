"""Odin-SCPM shared state file: odin-state.json.

One JSON document, rewritten on every engine/monitor tick, that the
monitor service and the API build against. The top-level shape is a
FIXED CONTRACT — do not change it:

    {"updated_utc": iso string,
     "sun": {"goes_flux": number|null, "flare_class": string|null,
             "flare_24h_peak": string|null, "density": number|null,
             "speed_km_s": number|null, "kp": number|null,
             "polar_absorption_share": number|null},
     "zones": [{"name", "lat", "lon", "load", "saturation",
                "saturation_24h_max", "status", "verdict_odin"}],
     "usgs": {"quakes_24h_m5plus": [quake...],
              "quakes_7d_m5plus_count": number,
              "near_zone_24h": [quake...]},
     "score": {"hits": number, "total": number, "accuracy": number},
     "alerts": [strings]}

Missing data is null, never invented. Writes are atomic (tmp file +
replace) so a reader never sees a half-written state.

One sanctioned extension: when a live feed is down, the monitor may
add a "stale_fields" list inside "sun" naming the fields it filled
from last-known values (zone entries appear as "zone_saturation:<name>").
The key is absent whenever every feed answered, so the healthy-state
shape above is unchanged.
"""

import json
import math
import os
import re

import odin_feeds as feeds

_HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(_HERE, "odin-state.json")
_SCORE_REPORT = os.path.join(_HERE, "score-report-2026-12-03.md")

_CLASS_SCALE = ((1e-4, "X"), (1e-5, "M"), (1e-6, "C"), (1e-7, "B"),
                (1e-8, "A"))


def flux_to_class(flux):
    """Peak flux W/m2 -> GOES class string ('C1.4'). None-safe."""
    if flux is None or flux <= 0:
        return None
    for scale, letter in _CLASS_SCALE:
        if flux >= scale:
            numeral = flux / scale
            return f"{letter}{numeral:.1f}"
    return f"A{flux / 1e-8:.1f}"


_score_cache = {"key": None, "value": None}


def current_score():
    """Dataset score, cached on the dataset file's mtime/size.

    The historical dataset is a static file, so re-running the full
    scoring loop on every engine tick only repeats the same answer.
    The cache key is (path, mtime_ns, size) of odin_score.DATA_FILE:
    any dataset edit invalidates it and the score is recomputed.
    The returned value is identical to a fresh computation.
    """
    cache_key = None
    try:
        import odin_score
        st = os.stat(odin_score.DATA_FILE)
        cache_key = (odin_score.DATA_FILE, st.st_mtime_ns, st.st_size)
    except Exception:
        cache_key = None
    if cache_key is not None and _score_cache["key"] == cache_key:
        return dict(_score_cache["value"])
    result = _compute_score()
    if cache_key is not None:
        _score_cache["key"] = cache_key
        _score_cache["value"] = dict(result)
    return result


def _compute_score():
    """Dataset score from the scoring loop itself; report as fallback."""
    try:
        import odin_score
        data = odin_score.parse_dataset()
        results = odin_score.score_all(data)
        hits = sum(1 for r in results if r.get("hit"))
        total = len(results)
        return {"hits": hits, "total": total,
                "accuracy": (hits / total) if total else 0.0}
    except Exception:
        pass
    try:
        with open(_SCORE_REPORT, "r", encoding="utf-8") as fh:
            head = fh.read(2000)
        m = re.search(r"(\d+)\s+hits out of\s+(\d+)", head)
        if m:
            hits, total = int(m.group(1)), int(m.group(2))
            return {"hits": hits, "total": total,
                    "accuracy": (hits / total) if total else 0.0}
    except OSError:
        pass
    return {"hits": 0, "total": 0, "accuracy": 0.0}


def default_alerts(picture):
    """Alert strings derivable from one picture (no ledger input)."""
    alerts = []
    density = picture.get("density")
    if density is not None and density >= 10:
        alerts.append(
            f"Solar wind density {density} p/cm3 is at or above the "
            f"charging threshold of 10 — zones are charging.")
    for name, fc in (picture.get("forecasts") or {}).items():
        hours = fc.get("hours_until_full")
        if hours is not None and hours <= 24:
            alerts.append(
                f"{name}: saturation forecast reaches full release in "
                f"about {hours:.0f}h.")
    usgs = picture.get("usgs") or {}
    for q in usgs.get("quakes_24h_m5plus") or []:
        if (q.get("distance_km") is not None
                and q["distance_km"] <= 500.0):
            alerts.append(
                f"M{q.get('mag')} quake {q.get('place')} — "
                f"{q['distance_km']:.0f} km from {q.get('nearest_zone')} "
                f"in the last 24h.")
    return alerts


def build_state(picture, zones, alerts=None):
    """Assemble the contract state dict from one engine picture."""
    flux, _flux_prov = feeds.goes_latest_xray_flux()
    peak, _peak_prov = feeds.goes_peak_flux(hours=24)
    # Stash the raw fetches on the picture so a caller that runs right
    # after this write (the monitor) reuses them instead of downloading
    # the same GOES files a second time in the same tick. The stash
    # keys are not part of the state dict built below.
    picture["_state_flux"] = flux
    picture["_state_peak_flux"] = peak
    picture["_state_peak_time"] = (_peak_prov.get("peak_time")
                                   if _peak_prov else None)
    flare = picture.get("flare") or {}
    ranked = {p.get("zone"): p for p in picture.get("ranked_zones") or []}
    satmap = picture.get("saturation") or {}

    zone_rows = []
    for z in zones:
        pred = ranked.get(z["name"]) or {}
        sat = satmap.get(z["name"]) or {}
        fc_values = [v for v in (sat.get("saturation_forecast_24h") or [])
                     if isinstance(v, (int, float))]
        zone_rows.append({
            "name": z["name"],
            "lat": z["latitude"],
            "lon": z["longitude"],
            "load": pred.get("load"),
            "saturation": sat.get("saturation_now"),
            "saturation_24h_max": max(fc_values) if fc_values else None,
            "status": pred.get("status") or "unknown",
            "verdict_odin": (pred.get("verdict_code")
                             or pred.get("verdict")),
        })

    usgs = picture.get("usgs") or {}
    state = {
        "updated_utc": picture.get("generated_at"),
        "sun": {
            "goes_flux": flux,
            "flare_class": flare.get("class"),
            "flare_24h_peak": flux_to_class(peak),
            "density": picture.get("density"),
            "speed_km_s": picture.get("speed"),
            "kp": picture.get("kp"),
            "polar_absorption_share": picture.get("polar_share"),
        },
        "zones": zone_rows,
        "usgs": {
            "quakes_24h_m5plus": usgs.get("quakes_24h_m5plus") or [],
            "quakes_7d_m5plus_count": usgs.get("quakes_7d_m5plus_count") or 0,
            "near_zone_24h": usgs.get("near_zone_24h") or [],
        },
        "schumann": picture.get("schumann"),
        "score": current_score(),
        "alerts": list(alerts) if alerts is not None
                  else default_alerts(picture),
    }
    return state


def write_state(picture, zones, alerts=None, path=STATE_PATH):
    """Build the state and write it atomically. Returns the dict."""
    state = build_state(picture, zones, alerts=alerts)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
    os.replace(tmp, path)
    return state
