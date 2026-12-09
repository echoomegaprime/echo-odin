"""Odin-SCPM resident prediction engine.

Wraps Jason's frozen model (odin_scpm.py, or odin_scpm_0_yrhk.py as
shipped) and the live-feed wrapper (odin_feeds.py) into a running
predictor:

  - pulls live feeds: latest GOES flare, RTSW solar wind density,
    planetary Kp, and per-zone Open-Meteo saturation now + 24h,
  - runs the model's prediction layer over the watch zones,
  - returns per-zone load rankings, the polar/ground split, and the
    24-hour saturation (full-release) forecast per zone,
  - keeps per-zone state between ticks (last status, load, and when
    the zone was last seen charging), so it can run resident as a
    service:  python odin_engine.py serve [interval_seconds]
  - one-shot:  python odin_engine.py once

Discipline matches the model and the feeds: missing data is None,
never invented; a dead feed degrades the picture, it never stops it.
The engine changes NO model rules — it only calls the model.
"""

import os
import sys
import time
from datetime import datetime, timezone

try:
    import odin_scpm as model
except ImportError:  # shipped filename
    import odin_scpm_0_yrhk as model

import odin_feeds as feeds
try:  # the Schumann gauge is optional: the engine runs without it
    import odin_schumann
except Exception:
    odin_schumann = None
import odin_state
import odin_usgs

_HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER_PATH = os.path.join(_HERE, "odin-live-ledger.jsonl")
_EMPTY_USGS = {"quakes_24h_m5plus": [], "quakes_7d_m5plus_count": 0,
               "near_zone_24h": [], "_near_detail": [], "_m5_detail": []}


# Watch zones: the three zones in the historical dataset, plus the two
# standing demo zones (Midland HQ and the California target from the
# model's own __main__ demo). Lat/lon anchor each zone for the
# saturation feed; longitude also drives the model's axis verdict.
ZONES = [
    {"name": "Vanuatu", "latitude": -13.9, "longitude": 167.1},
    {"name": "Japan Izu/Bonin", "latitude": 30.5, "longitude": 140.8},
    {"name": "NZ Hikurangi", "latitude": -37.6, "longitude": 178.3},
    {"name": "Midland", "latitude": 32.0, "longitude": -102.1},
    {"name": "California target", "latitude": 40.2, "longitude": -121.4},
]


def _iso_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def current_picture(zones=ZONES):
    """One full forward picture from the live feeds.

    Returns a dict:
      generated_at, flare {class, peak_flux, max_time} | None,
      density, speed, kp,
      polar_share, ground_share,
      ranked_zones: model predictions ranked by load (or a
        per-zone 'no live density' placeholder if the wind feed is
        down — the model cannot run without density),
      forecasts: per-zone {hours_until_full, mode, saturation_now},
      saturation: per-zone raw saturation result,
      provenance: per-feed provenance dicts.
    """
    flare, flare_prov = feeds.goes_latest_flare()
    if flare is None:
        peak, peak_prov = feeds.goes_peak_flux(hours=24)
        if peak is not None:
            flare = {"peak_flux": peak, "class": None,
                     "begin_time": None,
                     "max_time": peak_prov.get("peak_time"),
                     "end_time": None}
            flare_prov = peak_prov
    wind, wind_prov = feeds.solar_wind_latest()
    kp, kp_prov = feeds.planetary_kp_latest()

    density = wind.get("density") if wind else None
    speed = wind.get("speed") if wind else None
    flare_flux = flare.get("peak_flux") if flare else None

    saturation = {}
    model_zones = []
    for z in zones:
        sat, _sat_prov = feeds.zone_saturation(z["latitude"], z["longitude"])
        saturation[z["name"]] = sat
        model_zones.append({
            "name": z["name"],
            "longitude": z["longitude"],
            "saturation": sat.get("saturation_now") if sat else None,
        })

    picture = {
        "generated_at": _iso_now(),
        "flare": flare,
        "density": density,
        "speed": speed,
        "kp": kp,
        "saturation": saturation,
        "provenance": {
            "flare": flare_prov, "wind": wind_prov, "kp": kp_prov,
        },
    }

    if density is None:
        # The model divides by density; with no live wind reading
        # there is no honest prediction. Say so, per zone.
        picture["polar_share"] = model.polar_absorption_share(kp)
        picture["ground_share"] = (
            None if picture["polar_share"] is None
            else 1.0 - picture["polar_share"])
        picture["ranked_zones"] = [
            {"zone": z["name"], "status": "no live density",
             "load": None, "lag_minutes": None, "window_minutes": None,
             "verdict": None, "release": None,
             "saturation": (saturation[z["name"]] or {}).get(
                 "saturation_now") if saturation.get(z["name"]) else None}
            for z in zones
        ]
    else:
        prediction = model.predict_activity(flare_flux, density, kp,
                                            model_zones)
        picture["polar_share"] = prediction["polar_share"]
        picture["ground_share"] = prediction["ground_share"]
        picture["ranked_zones"] = prediction["zones"]

    forecasts = {}
    for z in zones:
        sat = saturation.get(z["name"])
        if not sat:
            forecasts[z["name"]] = {"hours_until_full": None,
                                    "mode": None, "saturation_now": None}
            continue
        hours, mode = model.forecast_release_window(
            sat.get("saturation_now"), sat.get("saturation_forecast_24h"))
        forecasts[z["name"]] = {"hours_until_full": hours, "mode": mode,
                                "saturation_now": sat.get("saturation_now")}
    picture["forecasts"] = forecasts
    try:
        picture["usgs"] = odin_usgs.live_usgs_picture(zones)
    except Exception:
        picture["usgs"] = dict(_EMPTY_USGS)
    # Schumann gauge (Tomsk charts): Bob's rule, read beside the model and
    # never fed into it. Reads the stored history; refreshes in background.
    picture["schumann"] = None
    if odin_schumann is not None:
        try:
            odin_schumann.ensure_fresh()
            picture["schumann"] = odin_schumann.schumann_gauge(zones=zones)
        except Exception:
            picture["schumann"] = None
    return picture


def format_picture(picture):
    """Plain-words readout of one forward picture."""
    lines = [f"ODIN FORWARD PICTURE — {picture['generated_at']} UTC"]
    flare = picture.get("flare")
    if flare:
        lines.append(
            f"  Latest flare: {flare.get('class') or 'class unknown'}"
            f" (peak flux {flare.get('peak_flux')},"
            f" peak {flare.get('max_time')})")
    else:
        lines.append("  Latest flare: no flare data from the feed.")
    lines.append(
        f"  Solar wind: density {picture.get('density')} p/cm3,"
        f" speed {picture.get('speed')} km/s; Kp {picture.get('kp')}")
    if picture.get("polar_share") is not None:
        lines.append(
            f"  Poles absorb {picture['polar_share'] * 100:.0f}%"
            f" — ground takes {picture['ground_share'] * 100:.0f}%.")
    if odin_schumann is not None and "schumann" in picture:
        lines.append("  " + odin_schumann.format_gauge(picture.get("schumann")))
    lines.append("  Zones by load:")
    for p in picture["ranked_zones"]:
        sat = p.get("saturation")
        sat_txt = f"{sat:.2f}" if isinstance(sat, (int, float)) else "n/a"
        if p.get("status") == "dissipating":
            lines.append(
                f"    {p['zone']}: dissipating — density under the"
                f" threshold of 10, nothing stored (saturation {sat_txt}).")
        elif p.get("load") is None and p.get("status") != "charging":
            lines.append(
                f"    {p['zone']}: {p.get('status')} (saturation {sat_txt}).")
        else:
            load = f"{p['load']:.2f}" if p.get("load") is not None else "unknown"
            verdict = (p["verdict"].split(":")[0]
                       if p.get("verdict") else "no verdict")
            if p.get("window_minutes"):
                win = (f"window {p['window_minutes'][0]:.0f}"
                       f"-{p['window_minutes'][1]:.0f} min")
            elif p.get("lag_minutes") is not None:
                win = f"earliest {p['lag_minutes']:.0f} min"
            else:
                win = "no window"
            lines.append(
                f"    {p['zone']}: load {load} — {verdict} — {win}"
                f" — release {p.get('release')} (saturation {sat_txt}).")
    lines.append("  24h saturation forecast:")
    for name, fc in picture["forecasts"].items():
        lines.append("  " + model.format_forecast_warning(
            name, fc["hours_until_full"], fc["mode"]))
    usgs = picture.get("usgs") or {}
    lines.append("  USGS live:")
    lines.append(
        f"    M5+ worldwide: {len(usgs.get('quakes_24h_m5plus') or [])}"
        f" in 24h; {usgs.get('quakes_7d_m5plus_count')} in 7d.")
    for q in (usgs.get("quakes_24h_m5plus") or [])[:10]:
        lines.append(
            f"    M{q.get('mag')} {q.get('place')} — {q.get('time_utc')}"
            f" — nearest zone {q.get('nearest_zone')},"
            f" {q.get('distance_km')} km.")
    near = usgs.get("near_zone_24h") or []
    lines.append(
        f"    Quakes within 500 km of a zone (24h, any size): {len(near)}.")
    for q in near[:10]:
        lines.append(
            f"    M{q.get('mag')} {q.get('place')} — {q.get('time_utc')}"
            f" — {q.get('distance_km')} km from {q.get('nearest_zone')}.")
    for e in picture.get("ledger_new") or []:
        lines.append(
            f"    Ledger {e['outcome'].upper()}: M{e.get('mag')}"
            f" {e.get('place')} vs {e.get('zone')} prediction"
            f" ({e.get('window_rule') or 'no live window'}).")
    return "\n".join(lines)


class PredictionEngine:
    """Resident engine: ticks on an interval, keeps per-zone state."""

    def __init__(self, zones=ZONES):
        self.zones = zones
        self.state = {z["name"]: {"last_status": None, "last_load": None,
                                  "charging_since": None, "ticks": 0}
                      for z in zones}
        self.last_picture = None

    def tick(self):
        picture = current_picture(self.zones)
        now = picture["generated_at"]
        for p in picture["ranked_zones"]:
            st = self.state[p["zone"]]
            st["ticks"] += 1
            st["last_status"] = p.get("status")
            st["last_load"] = p.get("load")
            if p.get("status") == "charging" and st["charging_since"] is None:
                st["charging_since"] = now
            if p.get("status") == "dissipating":
                st["charging_since"] = None
        try:
            picture["ledger_new"] = odin_usgs.match_ledger(
                picture, LEDGER_PATH)
        except Exception:
            picture["ledger_new"] = []
        try:
            alerts = odin_state.default_alerts(picture)
            for e in picture["ledger_new"]:
                if e.get("outcome") == "hit":
                    alerts.append(
                        f"Live ledger HIT: M{e.get('mag')} quake"
                        f" {e.get('place')} fell inside the predicted"
                        f" window for {e.get('zone')}.")
            odin_state.write_state(picture, self.zones, alerts=alerts)
        except Exception:
            pass
        self.last_picture = picture
        return picture

    def serve(self, interval_seconds=300):
        print(f"Odin engine resident — tick every {interval_seconds}s",
              flush=True)
        while True:
            try:
                picture = self.tick()
                print(format_picture(picture), flush=True)
            except Exception as exc:  # a bad tick never kills the watch
                print(f"[{_iso_now()}] tick failed: {exc}", flush=True)
            time.sleep(interval_seconds)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "once"
    if mode == "serve":
        interval = int(sys.argv[2]) if len(sys.argv) > 2 else 300
        PredictionEngine().serve(interval)
    else:
        pic = current_picture()
        try:
            pic["ledger_new"] = odin_usgs.match_ledger(pic, LEDGER_PATH)
        except Exception:
            pic["ledger_new"] = []
        try:
            odin_state.write_state(pic, ZONES)
        except Exception:
            pass
        print(format_picture(pic))
