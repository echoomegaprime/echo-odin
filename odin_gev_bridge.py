#!/usr/bin/env python3
"""Odin -> God's Eye View bridge.

Reads Odin state from the Odin API (default http://127.0.0.1:8977/status) and
emits the artifacts God's Eye View (GEV) consumes through its documented
extension points (see odin-gev-bridge-design.md):

  odin-layer.geojson   Director data-pack asset: zone points, 500 km watch
                       circles, Odin corridor polygons (meridian -120.5 deg,
                       core +/-1.2 deg inside grid band +/-10 deg) plus the
                       antipodal pair (+59.5 deg), the Thor corridor polygon
                       (placeholder meridian, flagged unpinned), and the last
                       24 h M5+ USGS quakes as context points.
  odin.scene.json      Version-5 scene document declaring the pack above,
                       pinned by byteLength + sha256, one overview shot.
  odin-view.json       A GEV view (camera + earthquakes layer + annotations),
                       the MCP tools/call payload for show_in_gods_eye_view,
                       and the equivalent share URL.
  odin-share-link.txt  The share URL on its own line.

Push half (thin adapters, both optional):
  --push        POST the MCP payload to the GEV app's /mcp endpoint
                (default http://localhost:4173/mcp; GEV must be running).
  --gev-root P  Also install odin-layer.geojson into the GEV checkout at
                P/public/scene-assets/odin/odin-layer.geojson, the path the
                scene document's assets adapter serves.

Test half:
  --test STATE.json   Transform a saved Odin /status response and validate
                      every artifact against the documented GEV limits.
                      No network. Exit code 0 = all checks pass.

Stdlib only. Python 3.10+.
"""

import argparse
import hashlib
import json
import math
import sys
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------- constants

ODIN_AXIS_LON = -120.5            # Odin axis meridian (Jason's model)
ANTIPODE_LON = 59.5               # -120.5 + 180
CORE_HALF_DEG = 1.2               # Direct core half-width
GRID_HALF_DEG = 10.0              # Grid band half-width
THOR_LON_PLACEHOLDER = 29.5       # UNPINNED placeholder (Bob/Jason to name)
RELEASE_LINE = 0.8                # saturation full-release threshold
WATCH_RADIUS_KM = 500.0           # engine's near-zone radius
EARTH_R_KM = 6371.0

ANNOTATION_TYPES = {"pin", "highlight", "area", "arrow", "route", "label"}
ANNOTATION_COLORS = {"primary", "amber", "cyan", "green", "red"}
MAX_ANNOTATIONS = 24              # src/view/index.js MAX_ANNOTATIONS
MAX_AN_PARAM_CHARS = 6000         # src/view/index.js MAX_ANNOTATION_PARAM_CHARS
MAX_LABEL_CHARS = 120
MAX_PACK_FEATURES = 2000          # docs/DIRECTOR-DATA-PACKS.md
MAX_PACK_POSITIONS = 50000
MAX_PACK_BYTES = 8 * 1024 * 1024

DEFAULT_API = "http://127.0.0.1:8977/status"
DEFAULT_GEV_MCP = "http://localhost:4173/mcp"
DEFAULT_GEV_BASE = "http://localhost:4173"

# ------------------------------------------------------------------ helpers

def slug(name):
    return "-".join(name.lower().replace("/", " ").split())


def norm_lon(lon):
    """Normalize to [-180, 180)."""
    return (lon + 180.0) % 360.0 - 180.0


def band_polygon(center_lon, half_deg, lat_max=84.0, step=4.0, height=500.0):
    """Polygon ring for a meridian band: up the east edge, back down the west."""
    east = norm_lon(center_lon + half_deg)
    west = norm_lon(center_lon - half_deg)
    if east < west:
        raise ValueError("band crosses the antimeridian; not supported")
    lats = []
    lat = -lat_max
    while lat <= lat_max:
        lats.append(lat)
        lat += step
    ring = [[east, la, height] for la in lats]
    ring += [[west, la, height] for la in reversed(lats)]
    ring.append(list(ring[0]))
    return ring


def circle_polygon(lat, lon, radius_km, n=48, height=300.0):
    """Approximate a ground circle as an n-gon of [lon, lat, height] points."""
    ang_rad = radius_km / EARTH_R_KM
    lat1 = math.radians(lat)
    lon1 = math.radians(lon)
    ring = []
    for i in range(n):
        brg = 2.0 * math.pi * i / n
        lat2 = math.asin(
            math.sin(lat1) * math.cos(ang_rad)
            + math.cos(lat1) * math.sin(ang_rad) * math.cos(brg)
        )
        lon2 = lon1 + math.atan2(
            math.sin(brg) * math.sin(ang_rad) * math.cos(lat1),
            math.cos(ang_rad) - math.sin(lat1) * math.sin(lat2),
        )
        ring.append([round(norm_lon(math.degrees(lon2)), 5),
                     round(math.degrees(lat2), 5), height])
    ring.append(list(ring[0]))
    return ring


def fmt(value, digits=2):
    if value is None:
        return "n/a"
    return f"{value:.{digits}f}"

# ---------------------------------------------------------------- transform

def build_geojson(state):
    """Odin state -> GEV data-pack GeoJSON FeatureCollection (a dict)."""
    features = []

    def add(fid, geometry, properties):
        features.append({
            "type": "Feature",
            "id": fid,
            "geometry": geometry,
            "properties": properties,
        })

    for zone in state.get("zones", []):
        zslug = slug(zone["name"])
        add(
            f"zone-{zslug}",
            {"type": "Point",
             "coordinates": [zone["lon"], zone["lat"], 1500.0]},
            {"kind": "watch_zone", "name": zone["name"],
             "load": zone.get("load"),
             "saturation": zone.get("saturation"),
             "saturation_24h_max": zone.get("saturation_24h_max"),
             "status": zone.get("status"),
             "verdict_odin": zone.get("verdict_odin")},
        )
        add(
            f"zone-watch-{zslug}",
            {"type": "Polygon",
             "coordinates": [circle_polygon(zone["lat"], zone["lon"],
                                            WATCH_RADIUS_KM)]},
            {"kind": "watch_area", "zone": zone["name"],
             "radius_km": WATCH_RADIUS_KM},
        )

    for prefix, center in (("odin", ODIN_AXIS_LON), ("odin-antipode", ANTIPODE_LON)):
        add(
            f"{prefix}-grid",
            {"type": "Polygon",
             "coordinates": [band_polygon(center, GRID_HALF_DEG)]},
            {"kind": "corridor", "axis": prefix, "band": "grid",
             "half_width_deg": GRID_HALF_DEG, "meridian": center},
        )
        add(
            f"{prefix}-core",
            {"type": "Polygon",
             "coordinates": [band_polygon(center, CORE_HALF_DEG)]},
            {"kind": "corridor", "axis": prefix, "band": "direct_core",
             "half_width_deg": CORE_HALF_DEG, "meridian": center},
        )

    add(
        "thor-grid-placeholder",
        {"type": "Polygon",
         "coordinates": [band_polygon(THOR_LON_PLACEHOLDER, GRID_HALF_DEG)]},
        {"kind": "corridor", "axis": "thor", "band": "grid",
         "half_width_deg": GRID_HALF_DEG, "meridian": THOR_LON_PLACEHOLDER,
         "pinned": False,
         "note": "UNPINNED PLACEHOLDER - Thor junction point not yet named "
                 "by Bob/Jason"},
    )

    for i, quake in enumerate(state.get("usgs", {}).get("quakes_24h_m5plus", [])):
        add(
            f"quake-m5-{i}",
            {"type": "Point",
             "coordinates": [quake["lon"], quake["lat"], 1000.0]},
            {"kind": "usgs_m5plus_24h", "mag": quake.get("mag"),
             "place": quake.get("place"), "time_utc": quake.get("time_utc"),
             "nearest_zone": quake.get("nearest_zone"),
             "distance_km": quake.get("distance_km")},
        )

    return {"type": "FeatureCollection", "features": features}


def build_scene(geojson_bytes):
    """Scene document (version 5) declaring the Odin data pack, pinned."""
    digest = hashlib.sha256(geojson_bytes).hexdigest()
    return {
        "version": 5,
        "scenes": [{
            "id": "odin",
            "title": "Odin SCPM - live watch",
            "dataPacks": [{
                "id": "odin-layer",
                "version": 1,
                "format": "geojson",
                "source": {"adapter": "assets",
                           "path": "odin/odin-layer.geojson"},
                "attribution": {
                    "text": "Odin SCPM - Echo Omega Prime",
                    "license": "Proprietary - Bob's own system data",
                },
                "placement": {"altitudeReference": "ellipsoid"},
                "byteLength": len(geojson_bytes),
                "sha256": digest,
            }],
            "shots": [{
                "id": "overview",
                "title": "Odin overview",
                "camera": {"lat": 15.0, "lon": -30.0, "alt": 14000000,
                           "pitch": -90},
                "durationSec": 6,
                "holdSec": 4,
                "dataPackIds": ["odin-layer"],
            }],
        }],
    }


def zone_color(zone):
    sat = zone.get("saturation")
    sat24 = zone.get("saturation_24h_max")
    worst = max([v for v in (sat, sat24) if v is not None], default=0.0)
    if worst >= RELEASE_LINE:
        return "red"
    if worst >= 0.6:
        return "amber"
    return "cyan"


def build_annotations(state):
    """Odin state -> GEV view annotations (schema: src/view/index.js)."""
    anns = []

    def label(lat, lon, text, color, kind="label"):
        anns.append({
            "type": kind,
            "latitude": round(lat, 4),
            "longitude": round(lon, 4),
            "label": text[:MAX_LABEL_CHARS],
            "color": color,
        })

    for zone in state.get("zones", []):
        text = (
            f"{zone['name']} - sat {fmt(zone.get('saturation'))}"
            f"->{fmt(zone.get('saturation_24h_max'))}"
            f" - load {fmt(zone.get('load'), 0)}"
            f" - {zone.get('status', 'unknown')}"
        )
        if zone.get("verdict_odin"):
            text += f" - {zone['verdict_odin']}"
        label(zone["lat"], zone["lon"], text, zone_color(zone), kind="pin")

    label(35.0, ODIN_AXIS_LON,
          "ODIN AXIS -120.5 - core +/-1.2 - grid +/-10", "primary")
    label(35.0, ANTIPODE_LON, "ODIN ANTIPODE +59.5", "primary")
    label(-30.0, THOR_LON_PLACEHOLDER,
          "THOR AXIS +29.5 - PLACEHOLDER, UNPINNED", "amber")

    score = state.get("score", {})
    if score:
        label(58.0, -102.1,
              f"ODIN SCORE {score.get('hits')}/{score.get('total')}"
              f" - {fmt((score.get('accuracy') or 0) * 100, 0)}%"
              f" - {state.get('updated_utc', '')}",
              "green")

    sun = state.get("sun", {})
    if sun:
        label(-52.0, -60.0,
              f"SUN {sun.get('flare_class', 'n/a')}"
              f" - 24h peak {sun.get('flare_24h_peak', 'n/a')}"
              f" - density {fmt(sun.get('density'), 1)}"
              f" - wind {fmt(sun.get('speed_km_s'), 0)} km/s"
              f" - Kp {fmt(sun.get('kp'), 1)}"
              f" - polar {fmt((sun.get('polar_absorption_share') or 0) * 100, 0)}%",
              "amber")

    zones = state.get("zones", [])
    for alert in state.get("alerts", []):
        if len(anns) >= MAX_ANNOTATIONS:
            break
        anchor = zones[0] if zones else {"lat": 0.0, "lon": 0.0}
        label(anchor["lat"], anchor["lon"], f"ALERT: {alert}", "red")

    return anns[:MAX_ANNOTATIONS]


def build_view(state):
    return {
        "camera": {"lat": 15.0, "lon": -30.0, "altitude_m": 16000000,
                   "heading_deg": 0, "pitch_deg": -90},
        "layers": ["earthquakes"],
        "annotations": build_annotations(state),
    }


def build_mcp_payload(view):
    return {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": "show_in_gods_eye_view", "arguments": view},
    }


def build_share_url(view, base=DEFAULT_GEV_BASE):
    cam = view["camera"]
    an = json.dumps(view["annotations"], separators=(",", ":"))
    from urllib.parse import quote
    return (
        f"{base}/#v=2&lat={cam['lat']}&lon={cam['lon']}"
        f"&alt={cam['altitude_m']}&an={quote(an, safe='')}"
    )


def transform(state):
    """All artifacts from one Odin state dict. Returns a dict of payloads."""
    geojson = build_geojson(state)
    geojson_bytes = json.dumps(geojson, indent=1).encode("utf-8")
    scene = build_scene(geojson_bytes)
    view = build_view(state)
    return {
        "geojson": geojson,
        "geojson_bytes": geojson_bytes,
        "scene": scene,
        "view": view,
        "mcp_payload": build_mcp_payload(view),
        "share_url": build_share_url(view),
    }

# -------------------------------------------------------------- validation

def count_positions(geometry):
    coords = geometry.get("coordinates", [])
    if geometry["type"] == "Point":
        return 1
    if geometry["type"] == "LineString":
        return len(coords)
    if geometry["type"] == "Polygon":
        return sum(len(ring) for ring in coords)
    return 0


def validate(state, artifacts):
    """Check artifacts against the documented GEV limits. Returns failures."""
    failures = []

    def check(cond, message):
        if not cond:
            failures.append(message)

    geojson = artifacts["geojson"]
    check(geojson.get("type") == "FeatureCollection",
          "geojson is not a FeatureCollection")
    features = geojson.get("features", [])
    check(len(features) <= MAX_PACK_FEATURES,
          f"too many features: {len(features)}")
    check(len(artifacts["geojson_bytes"]) <= MAX_PACK_BYTES,
          "geojson exceeds 8 MiB pack limit")
    ids = [f.get("id") for f in features]
    check(all(isinstance(i, str) and i for i in ids),
          "every feature needs a unique string id")
    check(len(set(ids)) == len(ids), "feature ids are not unique")
    positions = 0
    for feature in features:
        geom = feature.get("geometry", {})
        positions += count_positions(geom)
        stack = [geom.get("coordinates", [])]
        while stack:
            node = stack.pop()
            if isinstance(node, list) and node and isinstance(node[0], (int, float)):
                lon, lat = node[0], node[1]
                check(-180 <= lon <= 180, f"longitude out of range: {lon}")
                check(-90 <= lat <= 90, f"latitude out of range: {lat}")
            elif isinstance(node, list):
                stack.extend(node)
    check(positions <= MAX_PACK_POSITIONS,
          f"too many positions: {positions}")

    scene = artifacts["scene"]
    pack = scene["scenes"][0]["dataPacks"][0]
    check(pack["byteLength"] == len(artifacts["geojson_bytes"]),
          "scene byteLength does not match geojson bytes")
    check(pack["sha256"] == hashlib.sha256(artifacts["geojson_bytes"]).hexdigest(),
          "scene sha256 does not match geojson bytes")
    check(pack["attribution"]["text"] and pack["attribution"]["license"],
          "pack attribution must be nonempty")

    anns = artifacts["view"]["annotations"]
    check(len(anns) <= MAX_ANNOTATIONS,
          f"too many annotations: {len(anns)}")
    for ann in anns:
        check(ann["type"] in ANNOTATION_TYPES,
              f"bad annotation type: {ann['type']}")
        check(ann.get("color") in ANNOTATION_COLORS,
              f"bad annotation color: {ann.get('color')}")
        check(len(ann.get("label", "")) <= MAX_LABEL_CHARS,
              "annotation label over 120 chars")
        check(-90 <= ann["latitude"] <= 90, "annotation latitude out of range")
        check(-180 <= ann["longitude"] <= 180,
              "annotation longitude out of range")
    an_json = json.dumps(anns, separators=(",", ":"))
    check(len(an_json) <= MAX_AN_PARAM_CHARS,
          f"an parameter too long: {len(an_json)} chars")

    zone_pins = [a for a in anns if a["type"] == "pin"]
    check(len(zone_pins) == len(state.get("zones", [])),
          "annotation pins do not match zone count")
    zone_features = [f for f in features
                     if f["properties"].get("kind") == "watch_zone"]
    check(len(zone_features) == len(state.get("zones", [])),
          "geojson zone features do not match zone count")

    return failures

# -------------------------------------------------------------------- i/o

def fetch_state(api_url):
    with urllib.request.urlopen(api_url, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def emit(artifacts, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "odin-layer.geojson").write_bytes(artifacts["geojson_bytes"])
    (out / "odin.scene.json").write_text(
        json.dumps(artifacts["scene"], indent=1), encoding="utf-8")
    (out / "odin-view.json").write_text(json.dumps({
        "view": artifacts["view"],
        "mcp_payload": artifacts["mcp_payload"],
        "share_url": artifacts["share_url"],
    }, indent=1), encoding="utf-8")
    (out / "odin-share-link.txt").write_text(
        artifacts["share_url"] + "\n", encoding="utf-8")
    return out

# -------------------------------------------------------------- push half

def push_mcp(artifacts, mcp_url):
    """POST the show_in_gods_eye_view call to the GEV app's /mcp endpoint."""
    body = json.dumps(artifacts["mcp_payload"]).encode("utf-8")
    req = urllib.request.Request(
        mcp_url, data=body,
        headers={"Content-Type": "application/json",
                 "Accept": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return True, f"HTTP {resp.status}: {resp.read()[:400]!r}"
    except Exception as exc:  # GEV down is a reportable state, not a crash
        return False, f"{type(exc).__name__}: {exc}"


def install_pack(artifacts, gev_root):
    """Drop the GeoJSON asset where the scene's assets adapter serves it."""
    dest_dir = Path(gev_root) / "public" / "scene-assets" / "odin"
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "odin-layer.geojson"
    dest.write_bytes(artifacts["geojson_bytes"])
    return dest

# -------------------------------------------------------------------- main

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api", default=DEFAULT_API,
                        help="Odin API status URL")
    parser.add_argument("--state-file",
                        help="read Odin state from this JSON file instead")
    parser.add_argument("--out", default=str(Path(__file__).resolve().parent),
                        help="output directory (default: script folder)")
    parser.add_argument("--push", action="store_true",
                        help="also POST the view to the GEV /mcp endpoint")
    parser.add_argument("--gev-mcp", default=DEFAULT_GEV_MCP)
    parser.add_argument("--gev-root",
                        help="GEV checkout root; installs the pack asset")
    parser.add_argument("--test", metavar="STATE_JSON",
                        help="transform + validate only, no network")
    args = parser.parse_args(argv)

    if args.test:
        state = json.loads(Path(args.test).read_text(encoding="utf-8-sig"))
        artifacts = transform(state)
        failures = validate(state, artifacts)
        print(f"features: {len(artifacts['geojson']['features'])}")
        print(f"geojson bytes: {len(artifacts['geojson_bytes'])}")
        print(f"annotations: {len(artifacts['view']['annotations'])}")
        print(f"share url chars: {len(artifacts['share_url'])}")
        if failures:
            for failure in failures:
                print(f"FAIL: {failure}")
            return 1
        print("ALL CHECKS PASS")
        return 0

    if args.state_file:
        state = json.loads(Path(args.state_file).read_text(encoding="utf-8-sig"))
    else:
        state = fetch_state(args.api)

    artifacts = transform(state)
    failures = validate(state, artifacts)
    if failures:
        for failure in failures:
            print(f"VALIDATION FAIL: {failure}")
        return 1

    out = emit(artifacts, args.out)
    print(f"state updated_utc: {state.get('updated_utc')}")
    print(f"wrote odin-layer.geojson "
          f"({len(artifacts['geojson']['features'])} features, "
          f"{len(artifacts['geojson_bytes'])} bytes) to {out}")
    print(f"wrote odin.scene.json, odin-view.json, odin-share-link.txt")

    if args.gev_root:
        dest = install_pack(artifacts, args.gev_root)
        print(f"installed pack asset: {dest}")

    if args.push:
        ok, detail = push_mcp(artifacts, args.gev_mcp)
        print(f"mcp push {'OK' if ok else 'FAILED'}: {detail}")
        if not ok:
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
