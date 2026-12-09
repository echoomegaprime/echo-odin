#!/usr/bin/env python3
"""Pull the public Odin snapshot from the QUENCH API over Tailscale and write
snapshot.json into the site directory. Only public fields are copied. On any
failure the previous snapshot stays in place and this exits non-zero.

2026-12-04: also carries the coordinates of the public USGS events the API
already reports (for the live globe), the public alert lines, and a trimmed
list of M2.5+ events near the watch zones."""
import datetime
import json
import math
import os
import sys
import urllib.request

API = "http://ODIN-API-HOST:8977/status"  # redacted: the monitor host's private address
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site", "snapshot.json")


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _quake(q):
    lat, lon = _num(q.get("lat")), _num(q.get("lon"))
    out = {"mag": _num(q.get("mag")), "place": q.get("place") if isinstance(q.get("place"), str) else None,
           "time_utc": q.get("time_utc") if isinstance(q.get("time_utc"), str) else None}
    if lat is not None and lon is not None and abs(lat) <= 90 and abs(lon) <= 180:
        out["lat"], out["lon"] = round(lat, 4), round(lon, 4)
    if isinstance(q.get("nearest_zone"), str):
        out["nearest_zone"] = q["nearest_zone"]
    if _num(q.get("distance_km")) is not None:
        out["distance_km"] = round(q["distance_km"], 1)
    return out


def main():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(API, headers={"User-Agent": "odinthor-snapshot/1.1"})
    with opener.open(req, timeout=25) as resp:
        status = json.loads(resp.read())

    usgs = status.get("usgs") or {}
    near = [q for q in (usgs.get("near_zone_24h") or []) if isinstance(q, dict) and (_num(q.get("mag")) or 0) >= 2.5]
    snap = {
        "updated_utc": status.get("updated_utc"),
        "pulled_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sun": status.get("sun") or {},
        "zones": [
            {
                "name": z.get("name"),
                "lat": z.get("lat"),
                "lon": z.get("lon"),
                "status": z.get("status"),
                "saturation": z.get("saturation"),
                "saturation_24h_max": z.get("saturation_24h_max"),
                "verdict_odin": z.get("verdict_odin"),
            }
            for z in (status.get("zones") or [])
        ],
        "score": status.get("score") or {},
        "usgs": {
            "quakes_24h_m5plus": [_quake(q) for q in (usgs.get("quakes_24h_m5plus") or []) if isinstance(q, dict)],
            "quakes_7d_m5plus_count": usgs.get("quakes_7d_m5plus_count"),
            "near_zone_24h_count": len(usgs.get("near_zone_24h") or []),
            "near_zone_24h": [_quake(q) for q in near[:150]],
        },
        "alerts": [a[:300] for a in (status.get("alerts") or []) if isinstance(a, str)][:8],
    }

    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(snap, f, indent=1)
    os.replace(tmp, OUT)
    print("snapshot written:", snap["pulled_utc"], "state:", snap["updated_utc"],
          "quakes:", len(snap["usgs"]["quakes_24h_m5plus"]), "near:", len(snap["usgs"]["near_zone_24h"]))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # keep the old snapshot; fail loudly in the journal
        print(f"snapshot pull FAILED: {exc}", file=sys.stderr)
        sys.exit(1)
