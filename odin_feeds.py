"""Odin-SCPM data-feed wrapper.

One module that fetches every outside input the Odin Solar-Capacitor
Projection Model (odin_scpm_0_yrhk.py) consumes, from public sources,
and returns each value in exactly the model's units:

    flare peak_flux        W/m2, GOES 0.1-0.8 nm band
    solar_density          protons/cm3 (DSCOVR/ACE solar wind plasma)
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
exactly one retry.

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

import time
from datetime import datetime, timedelta, timezone

import requests

_TIMEOUT_S = 20
_USER_AGENT = "odin-scpm-feeds/0.1 (personal research; contact via operator)"

_SWPC = "https://services.swpc.noaa.gov"
GOES_XRAYS_6H_URL = _SWPC + "/json/goes/primary/xrays-6-hour.json"
GOES_XRAYS_7D_URL = _SWPC + "/json/goes/primary/xrays-7-day.json"
GOES_FLARES_LATEST_URL = _SWPC + "/json/goes/primary/xray-flares-latest.json"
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
    """GET JSON with timeout + one retry. Returns parsed JSON or None.

    Never raises.
    """
    headers = {"User-Agent": _USER_AGENT}
    for attempt in range(2):
        try:
            resp = requests.get(url, params=params, headers=headers,
                                timeout=_TIMEOUT_S)
            if resp.status_code == 200:
                return resp.json()
            # Non-200: fall through to the single retry, then give up.
        except Exception:
            pass
        if attempt == 0:
            time.sleep(1.0)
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

def goes_latest_xray_flux():
    """Latest GOES long-channel (0.1-0.8 nm) X-ray flux, W/m2.

    Returns (flux, provenance); flux None on any failure.
    """
    data = _get_json(GOES_XRAYS_6H_URL)
    if not isinstance(data, list):
        return None, _provenance("NOAA SWPC GOES xrays-6-hour",
                                 GOES_XRAYS_6H_URL)
    best = None
    for row in data:
        if not isinstance(row, dict) or row.get("energy") != _XRAY_LONG_BAND:
            continue
        flux = _to_float(row.get("flux"))
        t = row.get("time_tag")
        if flux is None or not t:
            continue
        if best is None or t > best[0]:
            best = (t, flux)
    if best is None:
        return None, _provenance("NOAA SWPC GOES xrays-6-hour",
                                 GOES_XRAYS_6H_URL)
    return best[1], _provenance("NOAA SWPC GOES xrays-6-hour",
                                GOES_XRAYS_6H_URL,
                                observed_at=_parse_swpc_time(best[0]),
                                band=_XRAY_LONG_BAND)


def goes_peak_flux(hours=24):
    """Peak GOES long-channel flux over the last `hours` hours, W/m2.

    Uses the 7-day X-ray series. Returns (peak_flux, provenance);
    provenance carries peak_time. None on any failure.
    """
    data = _get_json(GOES_XRAYS_7D_URL)
    if not isinstance(data, list):
        return None, _provenance("NOAA SWPC GOES xrays-7-day",
                                 GOES_XRAYS_7D_URL, window_hours=hours)
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    best = None
    for row in data:
        if not isinstance(row, dict) or row.get("energy") != _XRAY_LONG_BAND:
            continue
        flux = _to_float(row.get("flux"))
        t = row.get("time_tag")
        if flux is None or not t:
            continue
        try:
            when = datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").replace(
                tzinfo=timezone.utc)
        except ValueError:
            continue
        if when < cutoff:
            continue
        if best is None or flux > best[1]:
            best = (t, flux)
    if best is None:
        return None, _provenance("NOAA SWPC GOES xrays-7-day",
                                 GOES_XRAYS_7D_URL, window_hours=hours)
    return best[1], _provenance("NOAA SWPC GOES xrays-7-day",
                                GOES_XRAYS_7D_URL,
                                observed_at=_parse_swpc_time(best[0]),
                                band=_XRAY_LONG_BAND,
                                window_hours=hours,
                                peak_time=_parse_swpc_time(best[0]))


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


def goes_latest_flare():
    """Most recent GOES flare event from SWPC xray-flares-latest.

    Returns (flare, provenance) where flare is a dict:
        {"peak_flux": W/m2 (0.1-0.8 nm), "class": "C1.4",
         "begin_time": iso, "max_time": iso, "end_time": iso|None}
    peak_flux comes from the feed's max_xrlong, which SWPC serves
    already in W/m2 (verified live 2026-12-03: max_xrlong
    1.408e-06 alongside max_class C1.4). If max_xrlong is absent the
    peak is derived from max_class. flare is None on any failure.
    """
    data = _get_json(GOES_FLARES_LATEST_URL)
    prov = _provenance("NOAA SWPC GOES xray-flares-latest",
                       GOES_FLARES_LATEST_URL)
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return None, prov
    row = data[0]
    peak = _to_float(row.get("max_xrlong"))
    if peak is None:
        peak = _flux_from_class(row.get("max_class"))
    if peak is None:
        return None, prov
    flare = {
        "peak_flux": peak,
        "class": row.get("max_class"),
        "begin_time": _parse_swpc_time(row.get("begin_time")),
        "max_time": _parse_swpc_time(row.get("max_time")),
        "end_time": _parse_swpc_time(row.get("end_time")),
    }
    prov["observed_at"] = flare["max_time"]
    return flare, prov


# --------------------------------------------------------------------
# Solar wind plasma (DSCOVR/ACE via SWPC real-time solar wind)
# --------------------------------------------------------------------

def _rtsw_rows():
    """Raw RTSW 1-minute wind rows, newest first as served. None-safe."""
    data = _get_json(RTSW_WIND_1M_URL)
    if not isinstance(data, list):
        return None
    return [r for r in data if isinstance(r, dict)]


def solar_wind_latest():
    """Latest solar wind proton density and speed.

    Returns (reading, provenance) where reading is:
        {"density": protons/cm3, "speed": km/s,
         "temperature": K|None, "spacecraft": "ACE"|"DSCOVR"|...}
    The newest row (by time_tag) with a non-null density wins; its
    spacecraft is named in the reading and the provenance.
    (None, provenance) on any failure.
    """
    rows = _rtsw_rows()
    prov = _provenance("NOAA SWPC RTSW wind 1m", RTSW_WIND_1M_URL)
    if not rows:
        return None, prov
    best = None
    for row in rows:
        density = _to_float(row.get("proton_density"))
        t = row.get("time_tag")
        if density is None or not t:
            continue
        if best is None or t > best.get("time_tag", ""):
            best = row
    if best is None:
        return None, prov
    reading = {
        "density": _to_float(best.get("proton_density")),
        "speed": _to_float(best.get("proton_speed")),
        "temperature": _to_float(best.get("proton_temperature")),
        "spacecraft": best.get("source"),
    }
    prov["observed_at"] = _parse_swpc_time(best.get("time_tag"))
    prov["spacecraft"] = best.get("source")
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
