"""Odin-SCPM data-feed wrapper.

One module that fetches every outside input the Odin Solar-Capacitor
Projection Model (odin_scpm_0_yrhk.py) consumes, from public sources,
and returns each value in exactly the model's units:

    flare peak_flux        W/m2, GOES 0.1-0.8 nm band
    solar_density          protons/cm3 (every RTSW spacecraft, merged: SOLAR-1, ACE, IMAP...)
    kp                     planetary K index, 0-9
    saturation_now         0.0-1.0 ground saturation under a zone
    saturation_forecast_24h  list of 24 hourly saturation values, 0.0-1.0
    quakes                 historical earthquake events per zone/window
                           (for the scoring loop)

DISCIPLINE — same as the model: missing data is None, never an invented
value. Every public function returns a (value, provenance) tuple.
On ANY failure (network, HTTP error, bad payload, missing field) the
value is None and the provenance says what was attempted. No function
in this module raises to the caller. Every request has a timeout and
bounded retries with backoff (3 attempts, 1 s then 3 s pauses).

Provenance dict: {"source": str, "url": str, "observed_at": iso|None,
"fetched_at": iso-utc, plus feed-specific extras}.

telluric_mV_per_km and conductivity_S_per_m have no public live feed
wired yet; the model accepts None for both and so does this wrapper —
they are simply not produced here.

Sources:
  NOAA SWPC JSON services  https://services.swpc.noaa.gov
  Open-Meteo forecast API  https://api.open-meteo.com
  USGS FDSN event service  https://earthquake.usgs.gov/fdsnws
"""

import os
import time
from datetime import datetime, timedelta, timezone

import requests

_TIMEOUT_S = 20
_RETRY_SLEEPS_S = (1.0, 3.0)  # backoff between the 3 bounded attempts
_USER_AGENT = "odin-scpm-feeds/0.1 (personal research; contact via operator)"

_SWPC = "https://services.swpc.noaa.gov"
GOES_XRAYS_6H_URL = _SWPC + "/json/goes/primary/xrays-6-hour.json"
GOES_XRAYS_7D_URL = _SWPC + "/json/goes/primary/xrays-7-day.json"
GOES_FLARES_LATEST_URL = _SWPC + "/json/goes/primary/xray-flares-latest.json"
GOES_SATELLITE_FEEDS = ("primary", "secondary")  # both GOES X-ray satellites SWPC serves

# Solar wind: every spacecraft in the RTSW feed is read, every minute, not only the
# newest row (Bob, 2026-12-05 17:33 CT: "use any feed that catches every flare or any
# flare that takes multiple feeds and then use them"). A reading of 10+ counts when its
# spacecraft holds 10+ for DENSITY_HOLD_MINUTES straight minutes, or another spacecraft
# also reads 10+ within DENSITY_CROSS_MINUTES; any other 10+ reading is a one-spacecraft
# blip and is set aside (listed in the provenance). Set ODIN_DENSITY_MERGE=union to count
# every reading from every spacecraft instead.
DENSITY_MERGE_RULE = os.environ.get("ODIN_DENSITY_MERGE", "confirmed").strip().lower()
DENSITY_EVENT_THRESHOLD = 10.0
DENSITY_HOLD_MINUTES = 5
DENSITY_CROSS_MINUTES = 10
DENSITY_WINDOW_MINUTES = 10  # look-back on each read: covers the time between 5-minute ticks
RTSW_WIND_1M_URL = _SWPC + "/json/rtsw/rtsw_wind_1m.json"
KP_URL = _SWPC + "/products/noaa-planetary-k-index.json"
OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
USGS_FDSN_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"

# The GOES long channel is the model's band.
_XRAY_LONG_BAND = "0.1-0.8nm"


# --------------------------------------------------------------------
# plumbing
# --------------------------------------------------------------------

def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _provenance(source, url, observed_at=None, **extra):
    prov = {
        "source": source,
        "url": url,
        "observed_at": observed_at,
        "fetched_at": _now_iso(),
    }
    prov.update(extra)
    return prov


def _get_json(url, params=None):
    """GET JSON with timeout + bounded retries with backoff.

    Up to 3 attempts (initial + 2 retries, pausing 1 s then 3 s).
    Returns parsed JSON or None. Never raises.
    """
    headers = {"User-Agent": _USER_AGENT}
    attempts = len(_RETRY_SLEEPS_S) + 1
    for attempt in range(attempts):
        try:
            resp = requests.get(url, params=params, headers=headers,
                                timeout=_TIMEOUT_S)
            if resp.status_code == 200:
                return resp.json()
            # Non-200: fall through to the next retry, then give up.
        except Exception:
            pass
        if attempt < len(_RETRY_SLEEPS_S):
            time.sleep(_RETRY_SLEEPS_S[attempt])
    return None


def _parse_swpc_time(value):
    """Normalise a SWPC time_tag to an ISO string with Z. None-safe."""
    if not value or not isinstance(value, str):
        return None
    return value if value.endswith("Z") else value + "Z"


def _to_float(value):
    try:
        if value is None:
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------
# GOES X-ray flux (flare peak_flux, W/m2, 0.1-0.8 nm)
# --------------------------------------------------------------------

def _goes_url(satellite, name):
    return f"{_SWPC}/json/goes/{satellite}/{name}"


def _goes_long_rows(name):
    """Long-channel X-ray rows from both GOES satellites: [(time_tag, flux, satellite)].

    Returns (rows, satellites_read). A satellite whose feed fails adds no rows.
    """
    rows, read = [], []
    for sat in GOES_SATELLITE_FEEDS:
        data = _get_json(_goes_url(sat, name))
        if not isinstance(data, list):
            continue
        read.append(sat)
        for row in data:
            if not isinstance(row, dict) or row.get("energy") != _XRAY_LONG_BAND:
                continue
            flux = _to_float(row.get("flux"))
            t = row.get("time_tag")
            if flux is None or not t:
                continue
            rows.append((t, flux, row.get("satellite") or sat))
    return rows, read


def goes_latest_xray_flux():
    """Latest GOES long-channel (0.1-0.8 nm) X-ray flux, W/m2, from both GOES satellites.

    The newest minute either satellite reported wins; when both reported it, the larger
    flux. Returns (flux, provenance); flux None when neither feed answers.
    """
    rows, read = _goes_long_rows("xrays-6-hour.json")
    source = "NOAA SWPC GOES xrays-6-hour (primary + secondary)"
    if not rows:
        return None, _provenance(source, _goes_url("primary", "xrays-6-hour.json"), satellites_read=read)
    best = max(rows, key=lambda r: (r[0], r[1]))
    return best[1], _provenance(source, _goes_url("primary", "xrays-6-hour.json"),
                                observed_at=_parse_swpc_time(best[0]), band=_XRAY_LONG_BAND,
                                satellite=best[2], satellites_read=read)


def goes_peak_flux(hours=24):
    """Peak GOES long-channel flux over the last `hours` hours, W/m2, across both satellites.

    Returns (peak_flux, provenance); provenance carries peak_time and the satellite.
    None when neither feed answers or nothing falls in the window.
    """
    rows, read = _goes_long_rows("xrays-7-day.json")
    source = "NOAA SWPC GOES xrays-7-day (primary + secondary)"
    url = _goes_url("primary", "xrays-7-day.json")
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    best = None
    for t, flux, sat in rows:
        try:
            when = datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        except ValueError:
            continue
        if when >= cutoff and (best is None or flux > best[1]):
            best = (t, flux, sat)
    if best is None:
        return None, _provenance(source, url, window_hours=hours, satellites_read=read)
    return best[1], _provenance(source, url, observed_at=_parse_swpc_time(best[0]), band=_XRAY_LONG_BAND,
                                window_hours=hours, peak_time=_parse_swpc_time(best[0]),
                                satellite=best[2], satellites_read=read)


def _flare_from_row(row):
    peak = _to_float(row.get("max_xrlong"))
    if peak is None:
        peak = _flux_from_class(row.get("max_class"))
    if peak is None:
        return None
    return {"peak_flux": peak, "class": row.get("max_class"),
            "begin_time": _parse_swpc_time(row.get("begin_time")),
            "max_time": _parse_swpc_time(row.get("max_time")),
            "end_time": _parse_swpc_time(row.get("end_time")),
            "satellites": [row.get("satellite")]}


def _same_flare(a, b, minutes=10):
    try:
        ta = datetime.strptime(a["max_time"], "%Y-%m-%dT%H:%M:%SZ")
        tb = datetime.strptime(b["max_time"], "%Y-%m-%dT%H:%M:%SZ")
    except (TypeError, ValueError):
        return False
    return abs((ta - tb).total_seconds()) <= minutes * 60


def goes_latest_flare():
    """Most recent GOES flare seen by either GOES satellite (xray-flares-latest).

    Returns (flare, provenance) where flare is a dict:
        {"peak_flux": W/m2 (0.1-0.8 nm), "class": "C1.4", "begin_time": iso,
         "max_time": iso, "end_time": iso|None, "satellites": [18, 19]}
    When both satellites report the same flare (peaks within 10 minutes) it is one flare:
    the primary's times are kept and the larger peak wins. A flare only one satellite
    caught is still returned. peak_flux comes from max_xrlong (W/m2), else from
    max_class. flare is None when neither feed answers.
    """
    found, read = [], []
    for sat in GOES_SATELLITE_FEEDS:
        data = _get_json(_goes_url(sat, "xray-flares-latest.json"))
        if not isinstance(data, list):
            continue
        read.append(sat)
        if data and isinstance(data[0], dict):
            flare = _flare_from_row(data[0])
            if flare is not None and flare["max_time"]:
                found.append(flare)
    prov = _provenance("NOAA SWPC GOES xray-flares-latest (primary + secondary)",
                       _goes_url("primary", "xray-flares-latest.json"), satellites_read=read)
    if not found:
        return None, prov
    newest = max(found, key=lambda f: f["max_time"])
    group = [newest] + [f for f in found if f is not newest and _same_flare(newest, f)]
    if len(group) > 1:
        base = found[0] if any(f is found[0] for f in group) else newest  # the primary's times stay put
        peak = max(group, key=lambda f: f["peak_flux"])
        newest = dict(base, peak_flux=peak["peak_flux"],
                      satellites=sorted({s for f in group for s in f["satellites"]}, key=str))
        newest["class"] = peak["class"]
    prov["observed_at"] = newest["max_time"]
    prov["satellites"] = newest["satellites"]
    return newest, prov


# GOES class letter -> W/m2 scale for the numeral that follows it.
_CLASS_SCALE = {"A": 1e-8, "B": 1e-7, "C": 1e-6, "M": 1e-5, "X": 1e-4}


def _flux_from_class(goes_class):
    """'C1.4' -> 1.4e-6 W/m2. None if unparseable."""
    if not goes_class or not isinstance(goes_class, str):
        return None
    letter = goes_class[0].upper()
    scale = _CLASS_SCALE.get(letter)
    numeral = _to_float(goes_class[1:])
    if scale is None or numeral is None:
        return None
    return numeral * scale


# --------------------------------------------------------------------
# Solar wind plasma (DSCOVR/ACE via SWPC real-time solar wind)
# --------------------------------------------------------------------

def _rtsw_rows():
    """Raw RTSW 1-minute wind rows, newest first as served. None-safe."""
    data = _get_json(RTSW_WIND_1M_URL)
    if not isinstance(data, list):
        return None
    return [r for r in data if isinstance(r, dict)]


def _rtsw_minute(t):
    try:
        return datetime.strptime(t[:16], "%Y-%m-%dT%H:%M").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def merge_density_rows(rows, rule=None, now=None):
    """Pick the solar wind reading from every RTSW spacecraft. Pure: no network.

    rows: RTSW 1-minute rows (dicts with time_tag, source, active, proton_density,
    proton_speed, proton_temperature). rule: "confirmed" (default from
    DENSITY_MERGE_RULE) or "union". now: end of the look-back window; defaults to the
    newest row's minute so a lagging feed still yields its latest data.

    Returns (reading, details) or (None, details). In the window, the strongest
    counted reading of 10+ wins (an event is never missed between ticks); with none,
    the newest reading from the active spacecraft, else the newest from any.
    """
    rule = rule or DENSITY_MERGE_RULE
    if rule not in ("confirmed", "union"):
        rule = "confirmed"
    by_craft = {}
    for row in rows or []:
        density = _to_float(row.get("proton_density"))
        minute = _rtsw_minute(row.get("time_tag"))
        craft = row.get("source") or "unknown"
        if density is None or minute is None:
            continue
        prev = by_craft.setdefault(craft, {}).get(minute)
        if prev is None or str(row.get("time_tag")) >= str(prev[1].get("time_tag")):
            by_craft[craft][minute] = (density, row)
    details = {"merge_rule": rule, "spacecraft_read": sorted(by_craft), "set_aside": []}
    if not by_craft:
        return None, details
    newest = max(m for series in by_craft.values() for m in series)
    end = now or newest
    start = end - timedelta(minutes=DENSITY_WINDOW_MINUTES)
    step = timedelta(minutes=1)
    threshold = DENSITY_EVENT_THRESHOLD

    def held(craft, minute):
        series, run, t = by_craft[craft], 1, minute - step
        while t in series and series[t][0] >= threshold:
            run, t = run + 1, t - step
        t = minute + step
        while t in series and series[t][0] >= threshold:
            run, t = run + 1, t + step
        return run

    def seen_elsewhere(craft, minute):
        span = timedelta(minutes=DENSITY_CROSS_MINUTES)
        return sorted(other for other, series in by_craft.items() if other != craft and any(
            v >= threshold and minute - span <= m <= minute + span for m, (v, _) in series.items()))

    counted = []
    for craft, series in by_craft.items():
        for minute, (density, row) in series.items():
            why = None
            if density >= threshold and rule == "confirmed":
                run, others = held(craft, minute), seen_elsewhere(craft, minute)
                if run >= DENSITY_HOLD_MINUTES:
                    why = f"held {run} min"
                elif others:
                    why = "also seen by " + ", ".join(others)
                else:
                    if start <= minute <= end:
                        details["set_aside"].append({"spacecraft": craft, "time": _parse_swpc_time(
                            minute.strftime("%Y-%m-%dT%H:%M:%S")), "density": density, "held_min": run})
                    continue
            counted.append((minute, density, craft, row, why))
    details["set_aside"] = sorted(details["set_aside"], key=lambda d: d["time"])[-20:]
    if not counted:
        return None, details
    in_window = [c for c in counted if start <= c[0] <= end]
    events = [c for c in in_window if c[1] >= threshold]
    if events:
        pick = max(events, key=lambda c: (c[1], c[0]))
    else:
        pool = in_window or counted  # a stale feed still yields its newest counted reading
        active = [c for c in pool if c[3].get("active") is True]
        pick = max(active or pool, key=lambda c: c[0])
    minute, density, craft, row, why = pick
    reading = {"density": density, "speed": _to_float(row.get("proton_speed")),
               "temperature": _to_float(row.get("proton_temperature")), "spacecraft": craft,
               "event": density >= threshold, "counted_because": why,
               "active_spacecraft": bool(row.get("active"))}
    details["observed_at"] = _parse_swpc_time(row.get("time_tag"))
    return reading, details


def solar_wind_latest():
    """Solar wind proton density and speed from every RTSW spacecraft, merged.

    Returns (reading, provenance) where reading is:
        {"density": protons/cm3, "speed": km/s, "temperature": K|None,
         "spacecraft": "SOLAR1"|"ACE"|"IMAP"|..., "event": bool,
         "counted_because": str|None, "active_spacecraft": bool}
    Every spacecraft's rows over the last DENSITY_WINDOW_MINUTES are read; the strongest
    counted reading of 10+ wins, so an event between ticks is not missed, and a 10+
    reading only one spacecraft saw for under DENSITY_HOLD_MINUTES is set aside (see
    merge_density_rows). With no event, the active spacecraft's newest reading.
    (None, provenance) on any failure.
    """
    rows = _rtsw_rows()
    prov = _provenance("NOAA SWPC RTSW wind 1m (all spacecraft)", RTSW_WIND_1M_URL)
    if not rows:
        return None, prov
    reading, details = merge_density_rows(rows)
    prov.update(details)
    if reading is None:
        return None, prov
    prov["spacecraft"] = reading["spacecraft"]
    return reading, prov


def solar_wind_series(hours=6):
    """Recent solar wind series: last `hours` of 1-minute samples.

    Returns (samples, provenance); samples is a list, oldest first, of
    {"time": iso, "density": protons/cm3|None, "speed": km/s|None}
    with only rows that carry at least a density or a speed.
    (None, provenance) on any failure.
    """
    rows = _rtsw_rows()
    prov = _provenance("NOAA SWPC RTSW wind 1m", RTSW_WIND_1M_URL,
                       window_hours=hours)
    if rows is None:
        return None, prov
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    samples = []
    for row in rows:
        t = row.get("time_tag")
        if not t:
            continue
        try:
            when = datetime.strptime(t, "%Y-%m-%dT%H:%M:%S").replace(
                tzinfo=timezone.utc)
        except ValueError:
            continue
        if when < cutoff:
            continue
        density = _to_float(row.get("proton_density"))
        speed = _to_float(row.get("proton_speed"))
        if density is None and speed is None:
            continue
        samples.append({"time": _parse_swpc_time(t),
                        "density": density, "speed": speed})
    samples.sort(key=lambda s: s["time"])
    if samples:
        prov["observed_at"] = samples[-1]["time"]
        prov["sample_count"] = len(samples)
    return samples, prov


# --------------------------------------------------------------------
# Planetary K index
# --------------------------------------------------------------------

def planetary_kp_latest():
    """Latest official 3-hour planetary K index (0-9, float).

    Returns (kp, provenance). None on any failure.
    """
    data = _get_json(KP_URL)
    prov = _provenance("NOAA SWPC planetary K index", KP_URL)
    if not isinstance(data, list) or not data:
        return None, prov
    best = None
    for row in data:
        if not isinstance(row, dict):
            continue
        kp = _to_float(row.get("Kp"))
        t = row.get("time_tag")
        if kp is None or not t:
            continue
        if best is None or t > best[0]:
            best = (t, kp)
    if best is None:
        return None, prov
    prov["observed_at"] = _parse_swpc_time(best[0])
    return best[1], prov


# --------------------------------------------------------------------
# Open-Meteo saturation (per zone)
#
# FIRST-PASS CONVERSION (Jason corrects the numbers):
#   Open-Meteo gives volumetric soil moisture theta (m3/m3) for the
#   0-1 cm and 1-3 cm layers, plus hourly precipitation (mm).
#   theta_hour  = mean of the two layers (whichever is present)
#   saturation  = clamp01( theta_hour / THETA_SAT + RAIN_BUMP * precip_mm )
#   with THETA_SAT = 0.45 m3/m3 (assumed soil porosity at saturation)
#   and RAIN_BUMP = 0.02 per mm of rain that hour (surface wetting the
#   moisture layers lag behind). Result clamped to 0.0-1.0.
#   An hour with no soil-moisture data at all yields None for that
#   hour — never a guessed number.
# --------------------------------------------------------------------

THETA_SAT = 0.45
RAIN_BUMP_PER_MM = 0.02


def _hour_saturation(theta_top, theta_next, precip_mm):
    layers = [v for v in (theta_top, theta_next) if v is not None]
    if not layers:
        return None
    theta = sum(layers) / len(layers)
    rain = precip_mm if precip_mm is not None else 0.0
    sat = theta / THETA_SAT + RAIN_BUMP_PER_MM * rain
    return max(0.0, min(1.0, sat))


def zone_saturation(latitude, longitude):
    """Ground saturation now + next-24-hours forecast for one zone.

    Returns (result, provenance) where result is:
        {"saturation_now": float|None,
         "saturation_forecast_24h": [24 values, float|None each],
         "latitude": lat, "longitude": lon}
    saturation_now is the value at the latest forecast hour at or
    before now (UTC); the forecast list is the 24 hourly values after
    that hour, None-padded where the feed has no data.
    (None, provenance) only when the feed itself fails.
    Conversion: see the first-pass formula documented above.
    """
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "hourly": "precipitation,soil_moisture_0_to_1cm,soil_moisture_1_to_3cm",
        "past_days": 1,
        "forecast_days": 2,
        "timezone": "UTC",
    }
    data = _get_json(OPEN_METEO_URL, params=params)
    prov = _provenance("Open-Meteo forecast", OPEN_METEO_URL,
                       latitude=latitude, longitude=longitude,
                       conversion="theta/0.45 + 0.02*precip_mm, clamp01")
    if not isinstance(data, dict):
        return None, prov
    hourly = data.get("hourly")
    if not isinstance(hourly, dict):
        return None, prov
    times = hourly.get("time") or []
    top = hourly.get("soil_moisture_0_to_1cm") or []
    nxt = hourly.get("soil_moisture_1_to_3cm") or []
    precip = hourly.get("precipitation") or []
    if not times:
        return None, prov

    def _at(seq, i):
        if i < len(seq):
            return _to_float(seq[i])
        return None

    sats = [
        _hour_saturation(_at(top, i), _at(nxt, i), _at(precip, i))
        for i in range(len(times))
    ]

    now_hour = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:00")
    now_idx = None
    for i, t in enumerate(times):
        if t <= now_hour:
            now_idx = i
        else:
            break
    if now_idx is None:
        return None, prov

    forecast = []
    for j in range(1, 25):
        idx = now_idx + j
        forecast.append(sats[idx] if idx < len(sats) else None)

    result = {
        "saturation_now": sats[now_idx],
        "saturation_forecast_24h": forecast,
        "latitude": latitude,
        "longitude": longitude,
    }
    prov["observed_at"] = times[now_idx] + ":00Z"
    return result, prov


# --------------------------------------------------------------------
# USGS earthquake catalog (scoring loop)
# --------------------------------------------------------------------

def usgs_quakes(latitude, longitude, radius_km, start_time, end_time,
                min_magnitude=1.0):
    """Earthquakes near a zone inside a time window, from USGS FDSN.

    start_time / end_time: ISO strings ("2026-11-26" or full ISO).
    Returns (quakes, provenance); quakes is a list, oldest first, of:
        {"id", "time": iso, "magnitude": float|None,
         "latitude", "longitude", "depth_km", "place"}
    An empty list is a successful answer (no quakes), NOT a failure.
    (None, provenance) only on feed failure.
    """
    params = {
        "format": "geojson",
        "starttime": start_time,
        "endtime": end_time,
        "latitude": latitude,
        "longitude": longitude,
        "maxradiuskm": radius_km,
        "minmagnitude": min_magnitude,
        "orderby": "time-asc",
    }
    data = _get_json(USGS_FDSN_URL, params=params)
    prov = _provenance("USGS FDSN event service", USGS_FDSN_URL,
                       latitude=latitude, longitude=longitude,
                       radius_km=radius_km, start=start_time, end=end_time,
                       min_magnitude=min_magnitude)
    if not isinstance(data, dict) or "features" not in data:
        return None, prov
    quakes = []
    for feat in data.get("features") or []:
        if not isinstance(feat, dict):
            continue
        props = feat.get("properties") or {}
        geom = feat.get("geometry") or {}
        coords = geom.get("coordinates") or []
        epoch_ms = props.get("time")
        when = None
        if epoch_ms is not None:
            when = datetime.fromtimestamp(epoch_ms / 1000.0,
                                          tz=timezone.utc).strftime(
                                              "%Y-%m-%dT%H:%M:%SZ")
        quakes.append({
            "id": feat.get("id"),
            "time": when,
            "magnitude": _to_float(props.get("mag")),
            "latitude": coords[1] if len(coords) > 1 else None,
            "longitude": coords[0] if len(coords) > 0 else None,
            "depth_km": coords[2] if len(coords) > 2 else None,
            "place": props.get("place"),
        })
    prov["event_count"] = len(quakes)
    if quakes:
        prov["observed_at"] = quakes[-1]["time"]
    return quakes, prov
