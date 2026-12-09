"""Odin-SCPM live USGS integration.

Makes the USGS earthquake catalog a first-class live input:

  - m5_worldwide(hours, zones): every M5+ quake worldwide in the
    window, each tagged with its nearest watch zone and distance.
  - near_zone_quakes(zones): quakes of ANY size within 500 km of any
    watch zone in the last 24h, deduplicated, nearest zone tagged.
  - live_usgs_picture(zones): the combined picture the engine and
    the shared state file consume.
  - match_ledger(picture, path): prediction matching. Every near-zone
    quake not already recorded is appended to the live ledger
    (odin-live-ledger.jsonl) with an outcome judged by the model's
    own prediction for that zone:
        hit           quake time inside the predicted release window
        miss          a live prediction existed, quake outside it
        no_prediction the zone had no live prediction (e.g. the wind
                      was dissipating, so the model stored nothing)
    The predicted window follows the dataset's Dec 3 scoring rule:
    anchor (flare peak time, else the tick time) + the model's lag,
    plus/minus 60 minutes; when the model itself produced a discharge
    window (window_minutes) that window is used instead. The rule
    used is recorded on each ledger line.

Discipline matches the rest of the stack: a dead feed returns empty
lists, never invented quakes; no function raises to the caller.
"""

import json
import math
import os
from datetime import datetime, timedelta, timezone

import odin_feeds as feeds

NEAR_ZONE_RADIUS_KM = 500.0
LEDGER_TOLERANCE_MIN = 60.0
_NEAR_CAP = 300


def _parse_iso(text):
    if not text or not isinstance(text, str):
        return None
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(
            tzinfo=timezone.utc)
    except ValueError:
        return None


def _iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lon2 - lon1)
    a = (math.sin(dphi / 2.0) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(dlmb / 2.0) ** 2)
    return 2.0 * r * math.asin(min(1.0, math.sqrt(a)))


def nearest_zone(lat, lon, zones):
    """(zone_name, distance_km) of the closest watch zone."""
    best = (None, None)
    for z in zones:
        d = haversine_km(lat, lon, z["latitude"], z["longitude"])
        if best[1] is None or d < best[1]:
            best = (z["name"], d)
    return best


def _fdsn_events(params):
    """One FDSN geojson query -> raw feature list ([] on failure)."""
    data = feeds._get_json(feeds.USGS_FDSN_URL, params=params)
    if not isinstance(data, dict):
        return []
    return [f for f in (data.get("features") or []) if isinstance(f, dict)]


def _shape(feat, zones):
    props = feat.get("properties") or {}
    coords = (feat.get("geometry") or {}).get("coordinates") or []
    lat = coords[1] if len(coords) > 1 else None
    lon = coords[0] if len(coords) > 0 else None
    epoch_ms = props.get("time")
    when = None
    if epoch_ms is not None:
        when = _iso(datetime.fromtimestamp(epoch_ms / 1000.0,
                                           tz=timezone.utc))
    name, dist = (nearest_zone(lat, lon, zones)
                  if lat is not None and lon is not None else (None, None))
    return {
        "id": feat.get("id"),
        "mag": feeds._to_float(props.get("mag")),
        "place": props.get("place"),
        "time_utc": when,
        "lat": lat,
        "lon": lon,
        "nearest_zone": name,
        "distance_km": round(dist, 1) if dist is not None else None,
    }


def m5_worldwide(hours, zones, now=None):
    """All M5+ quakes worldwide in the last `hours`, oldest first."""
    now = now or datetime.now(timezone.utc)
    params = {
        "format": "geojson",
        "starttime": _iso(now - timedelta(hours=hours)),
        "endtime": _iso(now),
        "minmagnitude": 5.0,
        "orderby": "time-asc",
    }
    return [_shape(f, zones) for f in _fdsn_events(params)]


def near_zone_quakes(zones, hours=24, radius_km=NEAR_ZONE_RADIUS_KM,
                     now=None):
    """Quakes of any size within radius_km of any zone, last `hours`.

    Deduplicated by USGS id; each quake carries its NEAREST zone.
    Newest first, capped so a busy induced-seismicity zone cannot
    flood the state file.
    """
    now = now or datetime.now(timezone.utc)
    by_id = {}
    for z in zones:
        params = {
            "format": "geojson",
            "starttime": _iso(now - timedelta(hours=hours)),
            "endtime": _iso(now),
            "latitude": z["latitude"],
            "longitude": z["longitude"],
            "maxradiuskm": radius_km,
            "minmagnitude": -2.0,
            "orderby": "time-asc",
        }
        for feat in _fdsn_events(params):
            q = _shape(feat, zones)
            if q["id"] is not None:
                by_id[q["id"]] = q
    quakes = sorted(by_id.values(),
                    key=lambda q: q["time_utc"] or "", reverse=True)
    return quakes[:_NEAR_CAP]


def _public(q):
    return {k: q.get(k) for k in
            ("mag", "place", "time_utc", "lat", "lon",
             "nearest_zone", "distance_km")}


def live_usgs_picture(zones, now=None):
    """The combined live USGS picture for one engine tick."""
    now = now or datetime.now(timezone.utc)
    q24 = m5_worldwide(24, zones, now=now)
    q7d = m5_worldwide(24 * 7, zones, now=now)
    near = near_zone_quakes(zones, hours=24, now=now)
    return {
        "quakes_24h_m5plus": [_public(q) for q in q24],
        "quakes_7d_m5plus_count": len(q7d),
        "near_zone_24h": [_public(q) for q in near],
        "_near_detail": near,
        "_m5_detail": q24,
    }


# --------------------------------------------------------------------
# Live hit/miss ledger
# --------------------------------------------------------------------

def _ledger_seen_ids(path):
    seen = set()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if rec.get("quake_id"):
                    seen.add(rec["quake_id"])
    except OSError:
        pass
    return seen


def match_ledger(picture, ledger_path):
    """Judge new near-zone quakes against the picture's predictions.

    Appends one JSON line per new quake to the ledger and returns the
    new entries. Already-recorded quake ids are never written twice.
    """
    usgs = picture.get("usgs") or {}
    near = usgs.get("_near_detail") or []
    if not near:
        return []
    preds = {p.get("zone"): p for p in picture.get("ranked_zones") or []}
    flare = picture.get("flare") or {}
    anchor = (_parse_iso(flare.get("max_time"))
              or _parse_iso(picture.get("generated_at"))
              or datetime.now(timezone.utc))
    seen = _ledger_seen_ids(ledger_path)
    new_entries = []
    for q in near:
        if not q.get("id") or q["id"] in seen:
            continue
        zone = q.get("nearest_zone")
        pred = preds.get(zone) or {}
        quake_time = _parse_iso(q.get("time_utc"))
        entry = {
            "recorded_utc": _iso(datetime.now(timezone.utc)),
            "quake_id": q["id"],
            "mag": q.get("mag"),
            "place": q.get("place"),
            "time_utc": q.get("time_utc"),
            "zone": zone,
            "distance_km": q.get("distance_km"),
            "zone_status": pred.get("status"),
            "zone_load": pred.get("load"),
            "lag_minutes": pred.get("lag_minutes"),
            "window_start_utc": None,
            "window_end_utc": None,
            "window_rule": None,
            "outcome": "no_prediction",
        }
        lag = pred.get("lag_minutes")
        window = pred.get("window_minutes")
        if (pred.get("status") == "charging" and quake_time is not None
                and (window or lag is not None)):
            if window:
                start = anchor + timedelta(minutes=window[0])
                end = anchor + timedelta(minutes=window[1])
                entry["window_rule"] = "model discharge window"
            else:
                centre = anchor + timedelta(minutes=lag)
                start = centre - timedelta(minutes=LEDGER_TOLERANCE_MIN)
                end = centre + timedelta(minutes=LEDGER_TOLERANCE_MIN)
                entry["window_rule"] = "lag +/- 60 min (Dec 3 rule)"
            entry["window_start_utc"] = _iso(start)
            entry["window_end_utc"] = _iso(end)
            entry["outcome"] = ("hit" if start <= quake_time <= end
                                else "miss")
        new_entries.append(entry)
        seen.add(q["id"])
    if new_entries:
        with open(ledger_path, "a", encoding="utf-8") as fh:
            for entry in new_entries:
                fh.write(json.dumps(entry) + "\n")
    return new_entries
