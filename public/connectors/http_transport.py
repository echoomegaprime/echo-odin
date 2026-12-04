"""Read-only OdinThor MCP transport, mounted by the FORGE public site handler."""

import json
import logging
import math
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit


VERSION = "0.4.0"
PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26")
BASE = "https://odinthor.echo-op.com"
ORIGINS = {BASE, "https://claude.ai", "https://chatgpt.com"}
UI_URI = "ui://odinthor/globe-v4.html"
UI_MIME = "text/html;profile=mcp-app"
RESOURCE = {"uri": UI_URI, "name": "OdinThor globe", "mimeType": UI_MIME}
USGS_HOST = "https://earthquake.usgs.gov"
# Model geometry pinned in odin_scpm.py (Thor meridian and junction pinned 2026-12-04).
AXES = {
    "odin": {"meridian": -120.5, "antipode": 59.5},
    "thor": {"meridian": 29.5, "antipode": -150.5},
    "bands_degrees": {"direct": 1.2, "grid": 10.0},
    "verdicts": "Direct within 1.2 degrees of the meridian, Grid within 10 degrees, Ghost beyond.",
    "junction": {"latitude": -78.0, "longitude": 110.0, "description": "Odin-Thor junction at the Antarctic magnetic point."},
    "thresholds": {"charging_density_p_cm3": 10, "release_saturation": 0.8, "storage_days": 42},
    "experimental": True,
}
TITLES = {
    "odin_health": "Check the public snapshot timestamp and whether its measurements are stale.",
    "odin_status": "Read the public solar measurements, watch zones, score, alerts and USGS summary.",
    "odin_gods_eye": "Open the live OdinThor God's-eye globe in this chat: a real-time 3D Earth with the Odin and Thor corridors, the Antarctic junction, the five experimental watch zones, the day and night line, solar wind, a Kp aurora and USGS earthquakes.",
    "odin_axes": "Read the model geometry: the Odin and Thor meridians and antipodes, the Direct and Grid bands, the junction and the model thresholds.",
    "odin_sun": "Read solar wind speed and density, GOES flux, flare class, Kp and modeled polar share.",
    "odin_flares": "Read the solar flare class, GOES flux, peak flare class in the 24-hour window and recent flare alerts.",
    "odin_zones": "Read the experimental Odin watch zones, their coordinates and modeled saturation.",
    "odin_zone": "Read one experimental watch zone by its published name (case insensitive).",
    "odin_predictions": "Read the model's experimental zone status and 24-hour maximum saturation.",
    "odin_usgs": "Read catalogued earthquake observations, optionally filtered by magnitude. Returns newest events first and identifies the feed.",
    "odin_score": "Read the historical match count and number of observed earthquakes in the scored sample.",
}
LOG = logging.getLogger("odinthor.public.mcp")


def select(data, keys):
    return {k: data[k] for k in keys if k in data and not isinstance(data[k], (dict, list))}


def load_document(path):
    data = json.loads(Path(path).read_bytes())
    if not isinstance(data, dict):
        raise ValueError("invalid document")
    return data


def age_seconds(when):
    try:
        stamp = datetime.fromisoformat(when.replace("Z", "+00:00"))
        delta = (datetime.now(timezone.utc) - stamp).total_seconds()
        return round(delta) if delta >= -60 else None
    except (TypeError, AttributeError, ValueError):
        return None


def snapshot(path):
    raw = load_document(path)
    if not isinstance(raw.get("zones"), list) or not isinstance(raw.get("sun"), dict):
        raise ValueError("invalid snapshot")
    result = select(raw, ("updated_utc", "pulled_utc"))
    age = age_seconds(result.get("updated_utc"))
    result["age_seconds"] = age
    result["stale"] = age is None or age > 900
    result["sun"] = select(raw["sun"], ("goes_flux", "flare_class", "flare_24h_peak", "density",
                                       "speed_km_s", "kp", "polar_absorption_share"))
    result["zones"] = [select(zone, ("name", "lat", "lon", "status", "saturation", "saturation_24h_max",
                                    "verdict_odin")) for zone in raw["zones"] if isinstance(zone, dict)]
    result["score"] = select(raw.get("score") or {}, ("hits", "total"))
    result["score"]["interpretation"] = "Historical fraction of observed earthquakes matched under the dataset rules. This does not measure false alarms or prospective prediction accuracy."
    usgs = raw.get("usgs") or {}
    result["usgs"] = select(usgs, ("quakes_7d_m5plus_count", "near_zone_24h_count"))
    result["usgs"]["quakes_24h_m5plus"] = [select(event, ("mag", "place", "time_utc", "lat", "lon", "nearest_zone", "distance_km"))
                                         for event in usgs.get("quakes_24h_m5plus", []) if isinstance(event, dict)]
    result["alerts"] = [a[:300] for a in (raw.get("alerts") or []) if isinstance(a, str)][:8]
    return result


def numeric(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def observed_quakes(path, state, minimum, limit):
    try:
        if not path:
            raise ValueError("no file")
        data = load_document(path)
        if data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
            raise ValueError("invalid feed")
        events = []
        for feature in data["features"]:
            if not isinstance(feature, dict):
                continue
            props = feature.get("properties") or {}
            geometry = feature.get("geometry") or {}
            coords = geometry.get("coordinates") or []
            mag = props.get("mag")
            epoch = props.get("time")
            if (not numeric(mag) or mag < minimum or not numeric(epoch) or len(coords) < 2
                    or not all(numeric(n) for n in coords[:2])):
                continue
            try:
                utc = datetime.fromtimestamp(epoch / 1000, timezone.utc).isoformat().replace("+00:00", "Z")
            except (OverflowError, OSError, ValueError):
                continue
            events.append({"id": feature.get("id"), "mag": mag, "place": props.get("place"), "time_utc": utc,
                           "longitude": coords[0], "latitude": coords[1],
                           "depth_km": coords[2] if len(coords) > 2 and numeric(coords[2]) else None})
        events.sort(key=lambda e: e["time_utc"], reverse=True)
        generated = (data.get("metadata") or {}).get("generated")
        generated_utc = (datetime.fromtimestamp(generated / 1000, timezone.utc).isoformat().replace("+00:00", "Z")
                         if numeric(generated) else None)
        age = age_seconds(generated_utc)
        return {"source": "USGS", "feed": BASE + "/earthquakes.geojson", "generated_utc": generated_utc,
                "stale": age is None or age > 1800, "matching_event_count": len(events), "events": events[:limit]}
    except (OSError, ValueError, TypeError, OverflowError):
        if state is None:
            raise ValueError("earthquake observations unavailable") from None
        events = [e for e in state["usgs"]["quakes_24h_m5plus"] if numeric(e.get("mag")) and e["mag"] >= minimum]
        events.sort(key=lambda e: e.get("time_utc") or "", reverse=True)
        return {"source": "USGS via Odin M5+ 24-hour snapshot", "feed": BASE + "/snapshot.json",
                "generated_utc": state.get("updated_utc"), "stale": state["stale"],
                "matching_event_count": len(events), "events": events[:limit]}


def descriptor(name):
    schema = {"type": "object", "properties": {}, "additionalProperties": False}
    if name == "odin_zone":
        schema.update(properties={"name": {"type": "string", "minLength": 1, "maxLength": 96}}, required=["name"])
    if name == "odin_usgs":
        schema["properties"] = {"min_magnitude": {"type": "number", "minimum": -3, "maximum": 10, "default": 4.5},
                                "limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 20}}
    item = {"name": name, "description": TITLES[name], "inputSchema": schema,
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False}}
    if name == "odin_gods_eye":
        item["_meta"] = {"ui": {"resourceUri": UI_URI}, "openai/outputTemplate": UI_URI,
                         "openai/toolInvocation/invoking": "Opening the OdinThor globe",
                         "openai/toolInvocation/invoked": "OdinThor globe ready"}
    return item


class InvalidParams(ValueError):
    pass


def call_tool(name, args, snapshot_path, earthquakes_path):
    if not isinstance(name, str) or name not in TITLES or not isinstance(args, dict):
        raise InvalidParams("Unknown tool or invalid arguments.")
    if set(args) - descriptor(name)["inputSchema"]["properties"].keys():
        raise InvalidParams("Unexpected tool argument.")
    try:
        state = snapshot(snapshot_path)
    except (ValueError, OSError, TypeError):
        state = None
    if name == "odin_usgs":
        minimum, limit = args.get("min_magnitude", 4.5), args.get("limit", 20)
        if not numeric(minimum) or not -3 <= minimum <= 10 or type(limit) is not int or not 1 <= limit <= 50:
            raise InvalidParams("min_magnitude must be -3 to 10 and limit must be an integer from 1 to 50.")
        return observed_quakes(earthquakes_path, state, minimum, limit)
    if name == "odin_axes":
        return {"axes": AXES, "updated_utc": state.get("updated_utc") if state else None}
    if name == "odin_health":
        return {"available": state is not None, "stale": state["stale"] if state else True,
                "updated_utc": state.get("updated_utc") if state else None,
                "age_seconds": state.get("age_seconds") if state else None}
    if state is None:
        raise ValueError("Public Odin snapshot unavailable.")
    header = select(state, ("updated_utc", "stale", "age_seconds"))
    if name == "odin_gods_eye":
        try:
            observed = observed_quakes(earthquakes_path, state, 2.5, 60)
        except ValueError:
            observed = {"events": [], "stale": True}
        return {**state, "axes": AXES, "observations": observed, "globe_url": BASE + "/globe/"}
    if name == "odin_status":
        return state
    if name == "odin_zone":
        wanted = args.get("name")
        if not isinstance(wanted, str) or not 1 <= len(wanted.strip()) <= 96:
            raise InvalidParams("A zone name is required.")
        for zone in state["zones"]:
            if str(zone.get("name", "")).casefold() == wanted.strip().casefold():
                return {**header, "zone": zone}
        raise ValueError("No watch zone has that name. Use odin_zones to see available names.")
    if name == "odin_flares":
        alerts = [a for a in state.get("alerts", []) if "flare" in a.lower()]
        return {**header, "flares": select(state["sun"], ("flare_class", "goes_flux", "flare_24h_peak")), "flare_alerts": alerts}
    section = {"odin_sun": "sun", "odin_zones": "zones", "odin_predictions": "zones", "odin_score": "score"}[name]
    return {**header, section: state[section]}


def error(code, message, request_id=None):
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}


def dispatch(req, snapshot_path, earthquakes_path):
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0" or not isinstance(req.get("method"), str):
        return error(-32600, "Invalid JSON-RPC request.")
    method = req["method"]
    if "id" not in req:
        return None
    ident = req["id"]
    if type(ident) not in (int, str):
        return error(-32600, "Invalid request id.")
    params = req.get("params", {})
    if not isinstance(params, dict):
        return error(-32602, "Parameters must be an object.", ident)
    if method == "initialize":
        requested = params.get("protocolVersion")
        result = {"protocolVersion": requested if requested in PROTOCOLS else PROTOCOLS[0],
                  "capabilities": {"tools": {}, "resources": {}}, "serverInfo": {"name": "odinthor", "version": VERSION}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [descriptor(n) for n in TITLES]}
    elif method == "resources/list":
        result = {"resources": [RESOURCE]}
    elif method == "resources/templates/list":
        result = {"resourceTemplates": []}
    elif method == "resources/read":
        if params.get("uri") != UI_URI:
            return error(-32002, "Unknown resource.", ident)
        csp = {"connectDomains": [BASE, USGS_HOST], "resourceDomains": [BASE]}
        meta = {"ui": {"prefersBorder": True, "csp": csp},
                "openai/widgetCSP": {"connect_domains": [BASE, USGS_HOST], "resource_domains": [BASE]},
                "openai/widgetDomain": BASE,
                "openai/widgetDescription": "A live 3D globe of the Odin research model: corridors, junction, watch zones and observed USGS earthquakes."}
        html = Path(__file__).with_name("globe_app.html").read_text(encoding="utf-8")
        result = {"contents": [{"uri": UI_URI, "mimeType": UI_MIME, "text": html, "_meta": meta}]}
    elif method == "tools/call":
        try:
            data = call_tool(params.get("name"), params.get("arguments", {}), snapshot_path, earthquakes_path)
            result = {"structuredContent": data, "content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}
        except InvalidParams as exc:
            return error(-32602, str(exc), ident)
        except (OSError, ValueError):
            result = {"isError": True, "content": [{"type": "text", "text": "The requested public data is unavailable. Check odin_health or list watch zones with odin_zones."}]}
    else:
        return error(-32601, "Method not found.", ident)
    return {"jsonrpc": "2.0", "id": ident, "result": result}


def handle_mcp(handler, snapshot_path, earthquakes_path=None):
    if urlsplit(handler.path).path not in ("/mcp", "/mcp/"):
        return False
    def send(status, payload=None, extra=None):
        buf = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode() if payload is not None else b""
        handler.send_response(status)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.send_header("Content-Length", str(len(buf)))
        handler.send_header("Cache-Control", "no-store")
        handler.send_header("X-Content-Type-Options", "nosniff")
        for key, val in (extra or {}).items():
            handler.send_header(key, val)
        if origin in ORIGINS:
            handler.send_header("Access-Control-Allow-Origin", origin)
            handler.send_header("Vary", "Origin")
        handler.end_headers()
        if buf and handler.command != "HEAD":
            handler.wfile.write(buf)
        return True

    origin = handler.headers.get("Origin")
    if origin and origin not in ORIGINS:
        return send(403, error(-32000, "Origin is not permitted."))
    if handler.command == "OPTIONS":
        return send(204, extra={"Access-Control-Allow-Methods": "POST, OPTIONS",
                                "Access-Control-Allow-Headers": "Content-Type, Accept, MCP-Protocol-Version, MCP-Method, MCP-Name, MCP-Session-Id"})
    if handler.command != "POST":
        return send(405, error(-32000, "Send MCP requests using POST."), {"Allow": "POST, OPTIONS"})
    if handler.headers.get_content_type() != "application/json":
        return send(415, error(-32600, "An application/json body is required."))
    try:
        size = int(handler.headers.get("Content-Length", ""))
    except ValueError:
        return send(411, error(-32600, "A valid content length is required."))
    if handler.headers.get("Transfer-Encoding") or not 1 <= size <= 65536:
        handler.close_connection = True
        return send(413, error(-32600, "Request body size is unsupported."))
    try:
        message = json.loads(handler.rfile.read(size).decode("utf-8"))
    except (ValueError, UnicodeError, RecursionError):
        return send(400, error(-32700, "Cannot parse JSON."))
    if isinstance(message, dict) and message.get("method") not in ("initialize", "server/discover"):
        version = handler.headers.get("MCP-Protocol-Version")
        if version and version not in PROTOCOLS:
            return send(400, error(-32600, "Unsupported protocol version.", message.get("id")))
    response = dispatch(message, snapshot_path, earthquakes_path)
    method = message.get("method") if isinstance(message, dict) else None
    known = {"ping", "initialize", "tools/list", "resources/list", "resources/templates/list", "resources/read", "tools/call", "notifications/initialized"}
    LOG.debug("odin_mcp_request method=%s status=%s", method if isinstance(method, str) and method in known else "other",
              "accepted" if response is None else ("error" if "error" in response else "ok"))
    return send(202 if response is None else 200, response)
