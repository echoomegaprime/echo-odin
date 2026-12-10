#!/usr/bin/env python3
"""Odin MCP server — read-only tools over the live Odin SCPM API.

A dependency-free Model Context Protocol server (JSON-RPC 2.0 over stdio,
newline-delimited messages) built only on the Python standard library.
It mirrors the Odin HTTP API (odin_api.py on QUENCH) as MCP tools so any
MCP client — Claude, ChatGPT (via tunnel/hosted bridge), Grok, Gemini,
Codex, Qwen Code — can ask Odin what the Sun is doing, which zones are
loaded, what USGS recorded, and how the model's score stands.

Configuration (environment variables only; no secrets in files):
  ODIN_API_BASE   Base URL of the Odin API.
                  Default: http://100.74.111.86:8977 (Tailscale).
                  Also known: http://192.168.1.211:8977 (LAN),
                  http://127.0.0.1:8977 (on QUENCH itself).
  ODIN_API_KEY    Optional. If set, sent as "Authorization: Bearer <key>".
                  The Odin API currently requires no key; this exists so a
                  future key-gated deployment needs no code change.
  ODIN_TIMEOUT_S  Per-request HTTP timeout in seconds. Default 20.

Every tool is read-only: the server only ever issues HTTP GET requests.
HTTP is done with a proxy-free opener on purpose — the Odin API lives on
the LAN/tailnet and must be reached directly, never through a proxy.

Protocol notes: stdout carries protocol messages only; all diagnostics
go to stderr. Supported methods: initialize, ping, tools/list,
tools/call, resources/list, resources/read, resources/templates/list.
Notifications are accepted and ignored.

In-chat UI (MCP Apps): the server also serves one UI resource,
ui://odin/gods-eye (MIME text/html;profile=mcp-app), per the MCP Apps
extension (io.modelcontextprotocol/ui, spec 2026-01-26). The tools
odin_status, odin_zones and odin_gods_eye link to it via
_meta.ui.resourceUri. Hosts that support MCP Apps render the view in
the chat (inline / fullscreen / widescreen); every other host simply
gets the tools' normal text results — the UI is pure addition, the
nine data tools behave exactly as before.
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

SERVER_NAME = "odin-mcp-server"
SERVER_VERSION = "0.2.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

UI_URI = "ui://odin/gods-eye"
UI_MIME = "text/html;profile=mcp-app"
_HERE = os.path.dirname(os.path.abspath(__file__))
_APP_HTML_PATH = os.path.join(_HERE, "odin_gods_eye_app.html")


def load_app_html():
    """Read the God's-eye app HTML shipped beside this server."""
    try:
        with open(_APP_HTML_PATH, "r", encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        return (
            "<!DOCTYPE html><html><body><p>Odin God's Eye app file "
            f"missing: {e}</p></body></html>"
        )


APP_HTML = load_app_html()

RESOURCES = [
    {
        "uri": UI_URI,
        "name": "Odin God's Eye",
        "description": "In-chat God's-eye dashboard for Odin: world map with the Odin corridor, the five watch zones, the Sun strip and the recorded score. Rendered by MCP Apps hosts; harmless to ignore elsewhere.",
        "mimeType": UI_MIME,
        "_meta": {"ui": {"prefersBorder": True}},
    }
]

API_BASE = os.environ.get("ODIN_API_BASE", "http://100.74.111.86:8977").rstrip("/")
API_KEY = os.environ.get("ODIN_API_KEY", "").strip()
try:
    TIMEOUT_S = float(os.environ.get("ODIN_TIMEOUT_S", "20"))
except ValueError:
    TIMEOUT_S = 20.0

# Direct connection, never via an environment proxy: the API is LAN/tailnet.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def log(*args):
    print("[odin-mcp]", *args, file=sys.stderr, flush=True)


def api_get(path):
    """GET a path from the Odin API. Returns (status, parsed_json_or_text)."""
    url = API_BASE + path
    req = urllib.request.Request(url, method="GET")
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", f"{SERVER_NAME}/{SERVER_VERSION}")
    if API_KEY:
        req.add_header("Authorization", f"Bearer {API_KEY}")
    try:
        with _OPENER.open(req, timeout=TIMEOUT_S) as resp:
            body = resp.read().decode("utf-8", "replace")
            return resp.status, _parse(body)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace") if e.fp else ""
        return e.code, _parse(body)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise RuntimeError(f"Odin API unreachable at {url}: {e}") from e


def _parse(body):
    try:
        return json.loads(body)
    except (ValueError, TypeError):
        return body


TOOLS = [
    {
        "name": "odin_health",
        "description": "Check whether the Odin API is up and how fresh the state it serves is (state age, staleness and sample flags). Check this before trusting numbers from the other tools.",
        "path": "/health",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "odin_status",
        "description": "Get the full live Odin state document in one call: sun, all zones, USGS, score and alerts, exactly as the monitor last wrote it.",
        "path": "/status",
        "ui": True,
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "odin_gods_eye",
        "description": "Open the Odin's God's Eye in-chat view (MCP Apps): the world map with the Odin corridor, the five watch zones pulsing with load and saturation, the Sun strip and the score. Returns the same full state as odin_status as text, so hosts without app support still get the data.",
        "path": "/status",
        "ui": True,
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "odin_sun",
        "description": "Get the current Sun picture: GOES X-ray flux, current flare class, 24h flare peak, solar wind density and speed, Kp index, and polar absorption share.",
        "path": "/sun",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "odin_zones",
        "description": "List every tracked watch zone with its load, saturation, status and Odin-axis verdict (Direct, Grid or Ghost). A load of null means unknown, not zero.",
        "path": "/zones",
        "ui": True,
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "odin_zone",
        "description": "Get one tracked zone by name (case-insensitive), e.g. 'Midland', 'Vanuatu', 'NZ Hikurangi', 'Japan Izu/Bonin', 'California target'.",
        "path": "/zones/{name}",
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Zone name as tracked by Odin."}
            },
            "required": ["name"],
            "additionalProperties": False,
        },
    },
    {
        "name": "odin_flares",
        "description": "Get the current flare picture: flare class, GOES flux, 24h peak flare, and any flare alerts the monitor has raised.",
        "path": "/flares",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "odin_usgs",
        "description": "Get the USGS picture: M5+ earthquakes worldwide in the last 24 hours, the 7-day M5+ count, and quakes near the tracked zones in the last 24 hours.",
        "path": "/usgs",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "odin_predictions",
        "description": "Get the per-zone prediction view: each zone's status, load, Odin verdict, current saturation and highest saturation expected in the next 24 hours (0.8 is the full-release line).",
        "path": "/predictions",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "odin_score",
        "description": "Get the Odin scoring loop's record: hits, total predictions scored, and accuracy, judged under the dataset's own rules (flare-first ordering, M5+, inside the predicted lag window).",
        "path": "/score",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
]

TOOLS_BY_NAME = {t["name"]: t for t in TOOLS}


def tool_list_result():
    tools = []
    for t in TOOLS:
        entry = {
            "name": t["name"],
            "description": t["description"],
            "inputSchema": t["inputSchema"],
            "annotations": {"readOnlyHint": True, "destructiveHint": False, "openWorldHint": False},
        }
        if t.get("ui"):
            # MCP Apps link: nested key per spec 2026-01-26, plus the
            # legacy flat key some hosts still read.
            entry["_meta"] = {"ui": {"resourceUri": UI_URI}, "ui/resourceUri": UI_URI}
        tools.append(entry)
    return {"tools": tools}


def resource_list_result():
    return {"resources": RESOURCES}


def resource_read_result(uri):
    if uri != UI_URI:
        return None, f"Unknown resource: {uri}"
    return {
        "contents": [
            {
                "uri": UI_URI,
                "mimeType": UI_MIME,
                "text": APP_HTML,
                "_meta": {
                    "ui": {
                        "csp": {"connectDomains": [], "resourceDomains": []},
                        "prefersBorder": True,
                    }
                },
            }
        ]
    }, None


def tool_call_result(name, arguments):
    tool = TOOLS_BY_NAME.get(name)
    if tool is None:
        return None, f"Unknown tool: {name}"
    path = tool["path"]
    if "{name}" in path:
        zone = (arguments or {}).get("name")
        if not zone or not isinstance(zone, str):
            return None, "odin_zone requires a non-empty string argument 'name'."
        path = path.replace("{name}", urllib.parse.quote(zone, safe=""))
    try:
        status, payload = api_get(path)
    except RuntimeError as e:
        return None, str(e)
    if status >= 400:
        detail = payload if isinstance(payload, str) else json.dumps(payload)
        return None, f"Odin API returned HTTP {status} for {path}: {detail}"
    text = payload if isinstance(payload, str) else json.dumps(payload, indent=2)
    result = {"content": [{"type": "text", "text": text}], "isError": False}
    if isinstance(payload, dict):
        # Machine-readable copy for app views and structured consumers;
        # the text content above remains the model's view.
        result["structuredContent"] = payload
    return result, None


def handle(request):
    """Return a JSON-RPC response dict, or None for notifications."""
    method = request.get("method", "")
    req_id = request.get("id")
    params = request.get("params") or {}

    if req_id is None:
        # Notification (e.g. notifications/initialized): accept and ignore.
        return None

    if method == "initialize":
        result = {
            "protocolVersion": params.get("protocolVersion") or DEFAULT_PROTOCOL_VERSION,
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = tool_list_result()
    elif method == "resources/list":
        result = resource_list_result()
    elif method == "resources/templates/list":
        result = {"resourceTemplates": []}
    elif method == "resources/read":
        result, error_text = resource_read_result(params.get("uri", ""))
        if error_text is not None:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": error_text},
            }
    elif method == "tools/call":
        result, error_text = tool_call_result(params.get("name", ""), params.get("arguments") or {})
        if error_text is not None:
            # Tool-level errors are reported as tool results, per MCP practice.
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": error_text}], "isError": True},
            }
    else:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def main():
    log(f"starting; ODIN_API_BASE={API_BASE}; key {'set' if API_KEY else 'not set'}")
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    for raw in stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            request = json.loads(line.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            log("dropping unparseable line:", e)
            continue
        try:
            response = handle(request)
        except Exception as e:  # never let one bad request kill the server
            log("handler error:", e)
            response = {
                "jsonrpc": "2.0",
                "id": request.get("id"),
                "error": {"code": -32603, "message": f"Internal error: {e}"},
            }
        if response is not None:
            stdout.write((json.dumps(response) + "\n").encode("utf-8"))
            stdout.flush()
    log("stdin closed; exiting")
    return 0


if __name__ == "__main__":
    sys.exit(main())
