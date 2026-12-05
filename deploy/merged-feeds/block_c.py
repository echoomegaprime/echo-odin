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
