"""Odin flare-quake API.

Serves odin-state.json (written by the Odin monitor/engine) as a small JSON
HTTP API for Bob's other AIs and apps. Binds 0.0.0.0:8977.

State file: odin-state.json in this script's folder. If the file is missing
or unreadable, data endpoints return the last known good state, or a clear
503 JSON if no state has ever been loaded. This process never crashes on a
bad state file.

Optional API key gate: if the ODIN_API_KEY environment variable is set
(non-empty) for this service, every endpoint except /health requires the
key in the X-API-Key request header; a missing or wrong key gets a 401
JSON. If ODIN_API_KEY is unset, the API behaves exactly as it always has
(open on the LAN/Tailscale). No key value is set or shipped by the code —
creating one is the operator's act (see the OPERATIONS notes).

Every request is logged (method, path, status, duration, client) to
odin-api-access.log next to this script, rotating at 1 MB with 3
backups. Errors return JSON only — no stack traces reach clients;
tracebacks go to the same log file server-side.
"""
import hmac
import json
import logging
import logging.handlers
import os
import threading
import time
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, HTMLResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATE_PATH = os.path.join(BASE_DIR, "odin-state.json")
PAGE_PATH = os.path.join(BASE_DIR, "odin-gods-eye.html")
ACCESS_LOG_PATH = os.path.join(BASE_DIR, "odin-api-access.log")
PORT = 8977
STALE_AFTER_SECONDS = 900  # state older than 15 min is reported stale

# Optional gate: read once at startup. Empty string counts as unset.
API_KEY = os.environ.get("ODIN_API_KEY") or None

_log = logging.getLogger("odin_api")
_log.setLevel(logging.INFO)
if not _log.handlers:
    _handler = logging.handlers.RotatingFileHandler(
        ACCESS_LOG_PATH, maxBytes=1_000_000, backupCount=3,
        encoding="utf-8")
    _handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    _log.addHandler(_handler)
    _log.propagate = False

_lock = threading.Lock()
_last_good = {"state": None, "loaded_at": None}


def _parse_ts(value):
    if not value:
        return None
    try:
        text = str(value).replace("Z", "+00:00")
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def load_state():
    """Return (state_dict_or_None, info_dict). Re-reads the file each call."""
    info = {"present": False, "age_seconds": None, "stale": True,
            "updated_utc": None, "sample": False, "error": None}
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as fh:
            state = json.load(fh)
        info["present"] = True
        info["sample"] = bool(state.get("sample"))
        info["updated_utc"] = state.get("updated_utc")
        ts = _parse_ts(state.get("updated_utc"))
        if ts is not None:
            age = (datetime.now(timezone.utc) - ts).total_seconds()
            info["age_seconds"] = round(age, 1)
            info["stale"] = age > STALE_AFTER_SECONDS
        with _lock:
            _last_good["state"] = state
            _last_good["loaded_at"] = datetime.now(timezone.utc).isoformat()
        return state, info
    except FileNotFoundError:
        info["error"] = "odin-state.json not found"
    except Exception as exc:  # bad JSON etc. — never crash
        info["error"] = "state file unreadable: %s" % exc
    with _lock:
        cached = _last_good["state"]
    if cached is not None:
        info["serving_last_known"] = True
        info["sample"] = bool(cached.get("sample"))
        info["updated_utc"] = cached.get("updated_utc")
        return cached, info
    return None, info


def need_state():
    state, info = load_state()
    if state is None:
        return None, JSONResponse(
            status_code=503,
            content={"error": "no_state", "detail": info.get("error"),
                     "state_file": STATE_PATH})
    return state, None


app = FastAPI(title="Odin API", docs_url=None, redoc_url=None, openapi_url=None)


def _log_access(request, status_code, started):
    try:
        duration_ms = (time.perf_counter() - started) * 1000.0
        client = request.client.host if request.client else "-"
        _log.info("%s %s -> %s %.1fms client=%s",
                  request.method, request.url.path, status_code,
                  duration_ms, client)
    except Exception:
        pass  # logging must never break a request


@app.middleware("http")
async def gate_and_log(request: Request, call_next):
    """Optional API-key gate (all paths except /health) + access log."""
    started = time.perf_counter()
    if API_KEY is not None and request.url.path != "/health":
        supplied = request.headers.get("x-api-key") or ""
        if not hmac.compare_digest(supplied, API_KEY):
            response = JSONResponse(
                status_code=401,
                content={"error": "unauthorized",
                         "detail": "missing or invalid API key"})
            _log_access(request, response.status_code, started)
            return response
    response = await call_next(request)
    _log_access(request, response.status_code, started)
    return response


@app.get("/")
def root():
    if os.path.exists(PAGE_PATH):
        with open(PAGE_PATH, "r", encoding="utf-8") as fh:
            return HTMLResponse(fh.read())
    return JSONResponse({"service": "odin-api",
                         "note": "odin-gods-eye.html not present in build folder",
                         "endpoints": ["/health", "/status", "/sun", "/zones",
                                       "/zones/{name}", "/flares", "/usgs",
                                       "/predictions", "/score"]})


@app.get("/health")
def health():
    state, info = load_state()
    feeds = None
    if state is not None:
        sun = state.get("sun") or {}
        zones = state.get("zones") or []
        usgs = state.get("usgs") or {}
        feeds = {
            "sun_stale_fields": sun.get("stale_fields", []),
            "zones_reporting_saturation": sum(
                1 for z in zones
                if isinstance(z, dict) and z.get("saturation") is not None),
            "zones_total": len(zones),
            "usgs_quakes_24h_m5plus": len(usgs.get("quakes_24h_m5plus")
                                          or []),
            "recent_alerts": len(state.get("alerts") or []),
        }
    return {"ok": True, "service": "odin-api", "port": PORT,
            "state_file": STATE_PATH, "state_present": info["present"],
            "state_age_seconds": info["age_seconds"],
            "state_stale": info["stale"], "state_sample": info["sample"],
            "updated_utc": info["updated_utc"],
            "serving_last_known": bool(info.get("serving_last_known")),
            "api_key_gate": API_KEY is not None,
            "feeds": feeds,
            "error": info["error"]}


@app.get("/status")
def status():
    state, err = need_state()
    if err:
        return err
    return state


@app.get("/sun")
def sun():
    state, err = need_state()
    if err:
        return err
    return state.get("sun", {})


@app.get("/zones")
def zones():
    state, err = need_state()
    if err:
        return err
    return {"zones": state.get("zones", [])}


@app.get("/zones/{name}")
def zone_one(name: str):
    state, err = need_state()
    if err:
        return err
    for zone in state.get("zones", []):
        if str(zone.get("name", "")).lower() == name.lower():
            return zone
    return JSONResponse(status_code=404,
                        content={"error": "zone_not_found", "zone": name})


@app.get("/flares")
def flares():
    state, err = need_state()
    if err:
        return err
    sun = state.get("sun", {})
    flare_alerts = []
    for alert in state.get("alerts", []) or []:
        text = json.dumps(alert).lower()
        if "flare" in text:
            flare_alerts.append(alert)
    return {"goes_flux": sun.get("goes_flux"),
            "flare_class": sun.get("flare_class"),
            "flare_24h_peak": sun.get("flare_24h_peak"),
            "flare_alerts": flare_alerts}


@app.get("/usgs")
def usgs():
    state, err = need_state()
    if err:
        return err
    return state.get("usgs", {})


@app.get("/predictions")
def predictions():
    state, err = need_state()
    if err:
        return err
    out = []
    for zone in state.get("zones", []):
        out.append({"name": zone.get("name"), "status": zone.get("status"),
                    "load": zone.get("load"),
                    "verdict_odin": zone.get("verdict_odin"),
                    "saturation": zone.get("saturation"),
                    "saturation_24h_max": zone.get("saturation_24h_max")})
    return {"updated_utc": state.get("updated_utc"), "predictions": out}


@app.get("/score")
def score():
    state, err = need_state()
    if err:
        return err
    return state.get("score", {})


@app.exception_handler(404)
def not_found(request: Request, exc):
    return JSONResponse(status_code=404,
                        content={"error": "not_found", "path": request.url.path})


@app.exception_handler(StarletteHTTPException)
def http_error(request: Request, exc: StarletteHTTPException):
    """Normalize every framework HTTP error (405, etc.) to the same
    JSON shape as the hand-built errors. No framework default bodies."""
    slugs = {404: "not_found", 405: "method_not_allowed",
             401: "unauthorized", 503: "unavailable"}
    content = {"error": slugs.get(exc.status_code, "http_error"),
               "path": request.url.path}
    if exc.status_code == 405:
        content["method"] = request.method
    return JSONResponse(status_code=exc.status_code, content=content)


@app.exception_handler(Exception)
def unhandled_error(request: Request, exc: Exception):
    """Last-resort handler: log the traceback server-side, return a
    clean 500 JSON. Stack traces never reach clients."""
    _log.exception("unhandled error on %s %s",
                   request.method, request.url.path)
    return JSONResponse(status_code=500,
                        content={"error": "internal_error",
                                 "detail": "internal error"})


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="info")
