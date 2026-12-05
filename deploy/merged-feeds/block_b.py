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
