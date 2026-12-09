"""Odin-SCPM solar flare monitor service.

Resident watcher over the Odin Solar-Capacitor Projection Model.
Ticks start on fixed slots (default every 300 s, on the five-minute
marks) rather than 300 s after the previous tick ends; a tick that
overruns skips to the next free slot. Every tick it:

  - pulls the live feeds through odin_feeds.py (GOES X-ray flux and
    flare events, RTSW solar wind, planetary Kp, per-zone Open-Meteo
    saturation),
  - runs the prediction engine (odin_engine.PredictionEngine) over
    the watch zones,
  - detects flare events: any new flare of M1.0 or stronger since the
    last tick, and any flare that sets a new 24-hour peak,
  - watches every zone for a saturation crossing of 0.8 (the model's
    full-release line) and for a 24h forecast that reaches full,
  - appends each detected event as one JSON line to
    odin-alerts.jsonl,
  - writes the shared state file odin-state.json ATOMICALLY (temp
    file + rename) in the contract shape the Odin API and the USGS
    integration are built against. The writer read-merge-writes: an
    existing "usgs" section is preserved verbatim (the USGS agent
    owns it) and an existing "score" section is preserved unless a
    future engine run supplies a newer one.

Discipline matches the model and the feeds: missing data is None,
never invented; a dead feed degrades the picture, it never stops the
watch; a bad tick is logged and the service keeps running. Where a
feed is down, the state carries the last-known value for that field
and names the field in sun["stale_fields"] (absent when all feeds
answer), so a stale value is never passed off as fresh.

After each successful state write the tick also refreshes the God's
Eye View artifacts through odin_gev_bridge.py (GeoJSON pack + scene
installed into the GEV checkout; the live annotation push is attempted
only when the GEV server is actually listening). A bridge failure is
logged and never fails the tick.

Usage:
    python odin_monitor.py              resident, 300 s ticks
    python odin_monitor.py --once       a single tick, then exit
    python odin_monitor.py --interval N resident, N-second ticks
"""

import argparse
import json
import math
import os
import shutil
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone

import odin_engine
import odin_feeds as feeds

HERE = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(HERE, "odin-state.json")
ALERTS_PATH = os.path.join(HERE, "odin-alerts.jsonl")
INTERNAL_PATH = os.path.join(HERE, "odin-monitor-internal.json")
BRIDGE_PATH = os.path.join(HERE, "odin_gev_bridge.py")
GEV_ROOT = r"D:\ECHO_OMEGA_PRIME\01_WORKSPACES\gods-eye-view"
GEV_PROBE_HOST = "127.0.0.1"
GEV_PROBE_PORT = 4173  # the bridge's --push target (GEV /mcp)

M_CLASS_FLUX = 1e-5          # M1.0 peak flux, W/m2 (0.1-0.8 nm)
FULL_RELEASE_SATURATION = 0.8
DEFAULT_SCORE = {"hits": 2, "total": 10, "accuracy": 0.2}
RECENT_ALERT_STRINGS = 10


def _iso_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def next_slot(now, interval, epoch=0.0):
    """The first slot strictly after `now` on the fixed grid epoch + k * interval."""
    return epoch + (math.floor((now - epoch) / interval) + 1) * interval


def run_fixed_rate(tick, interval, clock=time.time, sleep=time.sleep, epoch=0.0,
                   max_ticks=None, log=lambda line: print(line, flush=True)):
    """Run `tick` now, then at the start of every `interval`-second slot.

    Slots are fixed to the epoch (with 300 s and the Unix epoch they fall at
    :00, :05, :10 ... past the hour), so the cadence never drifts by the time
    the work takes. A tick that overruns one or more slots is not queued up:
    the loop skips to the next free slot and logs how many it skipped. A tick
    that raises is logged and the schedule carries on.
    """
    due = next_slot(clock(), interval, epoch)
    done = 0
    while True:
        try:
            tick()
        except Exception as exc:  # a bad tick never kills the watch
            log(f"[{_iso_now()}] tick failed: {exc}")
        done += 1
        if max_ticks is not None and done >= max_ticks:
            return
        now = clock()
        slot = due if now <= due else next_slot(now, interval, epoch)
        skipped = int(round((slot - due) / interval))
        if skipped:
            log(f"[{_iso_now()}] tick overran: skipped {skipped} slot(s)")
        sleep(max(0.0, slot - clock()))
        due = slot + interval


def flux_to_class(flux):
    """GOES class string for a peak flux: 1.4e-6 -> 'C1.4'. None-safe."""
    if flux is None or flux <= 0:
        return None
    for letter, scale in (("X", 1e-4), ("M", 1e-5), ("C", 1e-6),
                          ("B", 1e-7), ("A", 1e-8)):
        if flux >= scale:
            value = flux / scale
            return f"{letter}{value:.1f}"
    return None


def _atomic_write_json(path, payload):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    os.replace(tmp, path)


def _read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


class Monitor:
    def __init__(self):
        self.engine = odin_engine.PredictionEngine()
        self.internal = _read_json(INTERNAL_PATH)
        self.seeded = bool(self.internal.get("seeded"))

    # -- alert plumbing -------------------------------------------------
    def _emit_alert(self, alert_type, message, **details):
        event = {"ts_utc": _iso_now(), "type": alert_type,
                 "message": message}
        event.update(details)
        gauge = getattr(self, "_schumann", None)
        if gauge:
            event["schumann"] = {k: gauge.get(k) for k in (
                "measure", "value", "percentile", "reading", "observed_at")}
        with open(ALERTS_PATH, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(event) + "\n")
        print(f"[{event['ts_utc']}] ALERT {alert_type}: {message}",
              flush=True)
        return message

    # -- God's Eye View refresh ----------------------------------------
    def _refresh_gev(self, now):
        """Refresh the GEV artifacts from the state just written.

        Runs the bridge transform (GeoJSON pack + scene + view) and
        installs the pack into the GEV checkout when it exists. The
        annotation push is attempted only when the GEV server is
        actually listening. Fully wrapped: any failure is logged and
        swallowed — the bridge can never fail a monitor tick.
        """
        try:
            if not os.path.exists(BRIDGE_PATH):
                return
            cmd = [sys.executable, BRIDGE_PATH,
                   "--state-file", STATE_PATH]
            gev_present = os.path.isdir(GEV_ROOT)
            if gev_present:
                cmd += ["--gev-root", GEV_ROOT]
            push = False
            try:
                with socket.create_connection(
                        (GEV_PROBE_HOST, GEV_PROBE_PORT), timeout=2):
                    push = True
            except OSError:
                push = False
            if push:
                cmd.append("--push")
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=120, cwd=HERE)
            if gev_present:
                # Keep the scene document next to the pack in the
                # checkout as well (the bridge emits it in HERE).
                try:
                    dest_dir = os.path.join(
                        GEV_ROOT, "public", "scene-assets", "odin")
                    os.makedirs(dest_dir, exist_ok=True)
                    shutil.copyfile(
                        os.path.join(HERE, "odin.scene.json"),
                        os.path.join(dest_dir, "odin.scene.json"))
                except OSError:
                    pass
            detail = ""
            if proc.returncode != 0:
                tail = (proc.stdout or "").strip().splitlines()
                detail = f" last: {tail[-1]}" if tail else ""
            print(f"[{now}] gev bridge refresh: rc={proc.returncode} "
                  f"push={'attempted' if push else 'skipped (GEV down)'}"
                  f"{detail}", flush=True)
        except Exception as exc:  # the bridge never fails the tick
            print(f"[{now}] gev bridge refresh failed: {exc}",
                  flush=True)

    # -- one tick --------------------------------------------------------
    def tick(self):
        now = _iso_now()
        picture = self.engine.tick()
        self._schumann = picture.get("schumann")

        # Feed dedupe: the engine tick already fetched the flare (and
        # odin_state.build_state fetched the latest flux and the 24h
        # peak while writing its state, stashing them on the picture).
        # Reuse those instead of downloading the same GOES files a
        # second time; fall back to a direct fetch only when the
        # picture does not carry the value.
        flare = None
        flare_prov = (picture.get("provenance") or {}).get("flare") or {}
        if (picture.get("flare") is not None
                and str(flare_prov.get("source") or "").endswith(
                    "xray-flares-latest")):
            flare = picture["flare"]
        if flare is None:
            flare, _flare_prov = feeds.goes_latest_flare()
        if "_state_flux" in picture:
            flux_now = picture["_state_flux"]
        else:
            flux_now, _flux_prov = feeds.goes_latest_xray_flux()
        if "_state_peak_flux" in picture:
            peak_flux = picture["_state_peak_flux"]
            peak_time = picture.get("_state_peak_time")
        else:
            peak_flux, peak_prov = feeds.goes_peak_flux(hours=24)
            peak_time = peak_prov.get("peak_time") if peak_prov else None

        # Last-known store: when a feed is down this tick, the state
        # carries the last value actually read for that field and the
        # field is named in sun["stale_fields"]. Updated on every
        # fresh read; persisted in the internal file.
        last_known = self.internal.setdefault(
            "last_known", {"sun": {}, "zone_saturation": {}})
        lk_sun = last_known.setdefault("sun", {})
        lk_zones = last_known.setdefault("zone_saturation", {})
        stale_fields = []

        def sun_value(field, fresh):
            if fresh is not None:
                lk_sun[field] = {"value": fresh, "at": now}
                return fresh
            entry = lk_sun.get(field)
            if entry is not None:
                stale_fields.append(field)
                print(f"[{now}] feed stale: {field} — using last-known "
                      f"{entry.get('value')} from {entry.get('at')}",
                      flush=True)
                return entry.get("value")
            return None

        tick_alerts = []
        internal = self.internal

        # --- flare event detection (edge-triggered, seeded baseline) ---
        if not self.seeded:
            # First ever tick: record the current flare/peak/saturation
            # as the baseline so startup does not fire false alerts.
            internal["seen_flare_max_time"] = (
                flare.get("max_time") if flare else None)
            internal["prev_peak_flux"] = peak_flux
            internal["prev_peak_time"] = peak_time
            internal["prev_zone_saturation"] = {}
            internal["forecast_full"] = {}
            internal["seeded"] = True
            self.seeded = True
        else:
            if flare and flare.get("max_time"):
                if flare["max_time"] != internal.get("seen_flare_max_time"):
                    internal["seen_flare_max_time"] = flare["max_time"]
                    if (flare.get("peak_flux") is not None
                            and flare["peak_flux"] >= M_CLASS_FLUX):
                        tick_alerts.append(self._emit_alert(
                            "flare_new",
                            f"New {flare.get('class') or flux_to_class(flare['peak_flux'])} "
                            f"flare peaked {flare['max_time']} "
                            f"(peak flux {flare['peak_flux']:.3g} W/m2)",
                            flare_class=flare.get("class"),
                            peak_flux=flare.get("peak_flux"),
                            max_time=flare["max_time"]))
            if (peak_flux is not None
                    and internal.get("prev_peak_flux") is not None
                    and peak_flux > internal["prev_peak_flux"]
                    and peak_time != internal.get("prev_peak_time")):
                tick_alerts.append(self._emit_alert(
                    "flare_new_24h_peak",
                    f"New 24h flare peak: {flux_to_class(peak_flux)} "
                    f"at {peak_time} (peak flux {peak_flux:.3g} W/m2), "
                    f"above the previous 24h peak "
                    f"{flux_to_class(internal['prev_peak_flux'])}",
                    peak_flux=peak_flux, peak_time=peak_time))
            if peak_flux is not None:
                internal["prev_peak_flux"] = peak_flux
                internal["prev_peak_time"] = peak_time

        # --- zones + saturation crossing watch ---
        predictions = {p["zone"]: p for p in picture["ranked_zones"]}
        prev_sat = internal.setdefault("prev_zone_saturation", {})
        fc_full = internal.setdefault("forecast_full", {})
        zones_out = []
        for z in odin_engine.ZONES:
            name = z["name"]
            pred = predictions.get(name, {})
            sat_result = picture["saturation"].get(name) or {}
            sat_now = sat_result.get("saturation_now")
            if sat_now is None:
                sat_now = pred.get("saturation")
            if sat_now is not None:
                lk_zones[name] = {"value": sat_now, "at": now}
            else:
                lk_entry = lk_zones.get(name)
                if lk_entry is not None:
                    sat_now = lk_entry.get("value")
                    stale_fields.append(f"zone_saturation:{name}")
                    print(f"[{now}] feed stale: zone_saturation:{name} "
                          f"— using last-known {sat_now} from "
                          f"{lk_entry.get('at')}", flush=True)
            forecast = sat_result.get("saturation_forecast_24h") or []
            sat_values = [v for v in [sat_now] + list(forecast)
                          if isinstance(v, (int, float))]
            sat_24h_max = max(sat_values) if sat_values else None

            if self.seeded and sat_now is not None:
                before = prev_sat.get(name)
                if (before is not None and before < FULL_RELEASE_SATURATION
                        <= sat_now):
                    tick_alerts.append(self._emit_alert(
                        "saturation_crossing",
                        f"{name} saturation crossed the full-release "
                        f"line: {before:.2f} -> {sat_now:.2f} "
                        f"(threshold {FULL_RELEASE_SATURATION})",
                        zone=name, saturation=sat_now))
                fc = picture["forecasts"].get(name, {})
                predicts_full = (fc.get("mode") == "full"
                                 and fc.get("hours_until_full") is not None)
                if predicts_full and not fc_full.get(name):
                    tick_alerts.append(self._emit_alert(
                        "saturation_forecast_full",
                        f"{name} forecast reaches full release in "
                        f"{fc['hours_until_full']}h "
                        f"(saturation now {sat_now:.2f})",
                        zone=name,
                        hours_until_full=fc.get("hours_until_full")))
                fc_full[name] = bool(predicts_full)
            if sat_now is not None:
                prev_sat[name] = sat_now

            verdict = pred.get("verdict_code")
            if not verdict and pred.get("verdict"):
                verdict = pred["verdict"].split(":")[0]
            zones_out.append({
                "name": name,
                "lat": z["latitude"],
                "lon": z["longitude"],
                "load": pred.get("load"),
                "saturation": sat_now,
                "saturation_24h_max": sat_24h_max,
                "status": pred.get("status") or "unknown",
                "verdict_odin": verdict,
            })

        # --- assemble the shared state (read-merge-write) ---
        existing = _read_json(STATE_PATH)
        usgs = existing.get("usgs") or {
            "quakes_24h_m5plus": [], "quakes_7d_m5plus_count": 0,
            "near_zone_24h": []}
        score = existing.get("score") or dict(DEFAULT_SCORE)
        recent = list(existing.get("alerts") or [])
        recent.extend(tick_alerts)
        recent = recent[-RECENT_ALERT_STRINGS:]

        flare_class = None
        if flare and flare.get("class"):
            flare_class = flare["class"]
        elif flux_now is not None:
            flare_class = flux_to_class(flux_now)

        sun = {
            "goes_flux": sun_value("goes_flux", flux_now),
            "flare_class": sun_value("flare_class", flare_class),
            "flare_24h_peak": sun_value(
                "flare_24h_peak", flux_to_class(peak_flux)),
            "density": sun_value("density", picture.get("density")),
            "speed_km_s": sun_value("speed_km_s", picture.get("speed")),
            "kp": sun_value("kp", picture.get("kp")),
            "polar_absorption_share": sun_value(
                "polar_absorption_share", picture.get("polar_share")),
        }
        if stale_fields:
            sun["stale_fields"] = stale_fields

        state = {
            "updated_utc": now,
            "sun": sun,
            "zones": zones_out,
            "schumann": picture.get("schumann"),
            "usgs": usgs,
            "score": score,
            "alerts": recent,
        }
        _atomic_write_json(STATE_PATH, state)
        _atomic_write_json(INTERNAL_PATH, internal)
        self._refresh_gev(now)

        stale_note = (f" stale={','.join(stale_fields)}"
                      if stale_fields else "")
        print(f"[{now}] tick ok: flux={flux_now} class={flare_class} "
              f"peak24={state['sun']['flare_24h_peak']} "
              f"density={picture.get('density')} kp={picture.get('kp')} "
              f"alerts={len(tick_alerts)}{stale_note} "
              f"schumann={(picture.get('schumann') or {}).get('reading')}",
              flush=True)
        return state

    def serve(self, interval_seconds):
        print(f"Odin monitor resident - tick every {interval_seconds}s "
              f"on fixed slots", flush=True)
        run_fixed_rate(self.tick, interval_seconds)


def main():
    parser = argparse.ArgumentParser(description="Odin flare monitor")
    parser.add_argument("--once", action="store_true",
                        help="run a single tick and exit")
    parser.add_argument("--interval", type=int, default=300,
                        help="tick interval in seconds (default 300)")
    args = parser.parse_args()
    monitor = Monitor()
    if args.once:
        monitor.tick()
    else:
        monitor.serve(args.interval)


if __name__ == "__main__":
    main()
