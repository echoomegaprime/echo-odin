"""Serve the OdinThor public site and its read-only MCP connector."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import logging
import math
import os
from pathlib import Path
import re
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
from urllib.request import Request, urlopen
import mimetypes
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "public" / "connectors"))
from http_transport import handle_mcp
from staleness import assess

LOG = logging.getLogger("odinthor.public")
FEED = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"
PUBLIC_HOSTS = {"odinthor.echo-op.com", "localhost", "127.0.0.1"}
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


def project_quakes(data):
    """Publish the fields used for the event map and keep the source clock."""
    if data.get("type") != "FeatureCollection" or not isinstance(data.get("features"), list):
        raise ValueError("USGS FeatureCollection required")
    generated = data["metadata"]["generated"]
    if type(generated) not in (float, int) or not math.isfinite(generated) or generated < 1:
        raise ValueError("USGS generation time required")
    features = []
    for item in data["features"]:
        props = item["properties"]
        event_id = item["id"]
        coords = item["geometry"]["coordinates"]
        if item["geometry"]["type"] != "Point" or not SAFE_ID.fullmatch(event_id):
            continue
        if len(coords) < 3 or not all(type(v) in (float, int) and math.isfinite(v) for v in coords[:3]):
            continue
        if not (-180 <= coords[0] <= 180 and -90 <= coords[1] <= 90):
            continue
        props = {key: props.get(key) for key in ("mag", "place", "time", "updated", "status", "type", "title")}
        props["url"] = "https://earthquake.usgs.gov/earthquakes/eventpage/" + event_id
        features.append({"type": "Feature", "id": event_id, "properties": props,
                         "geometry": {"type": "Point", "coordinates": coords[:3]}})
    if data["features"] and not features:
        raise ValueError("USGS events had no usable geometry")
    return {"type": "FeatureCollection", "metadata": {"generated": generated,
            "count": len(features), "title": "USGS magnitude 2.5+ earthquakes, past day"},
            "features": features}


def update_feed(cache):
    request = Request(FEED, headers={"User-Agent": "OdinThor/1.0 (+https://odinthor.echo-op.com/)"})
    with urlopen(request, timeout=15) as response:
        raw = response.read(8_000_001)
    if len(raw) > 8_000_000:
        raise ValueError("USGS feed exceeds maximum size")
    projected = project_quakes(json.loads(raw))
    cache.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=cache.parent, delete=False) as writer:
        path = Path(writer.name)
        try:
            json.dump(projected, writer, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            writer.flush()
            os.fsync(writer.fileno())
        except BaseException:
            writer.close()
            path.unlink(missing_ok=True)
            raise
    try:
        path.replace(cache)
    finally:
        path.unlink(missing_ok=True)
    LOG.info("feed_refreshed events=%d generated_ms=%d", len(projected["features"]), projected["metadata"]["generated"])


def feed_loop(cache):
    while True:
        try:
            update_feed(cache)
        except Exception as exc:
            LOG.warning("feed_refresh_failed source=usgs previous_retained=true error=%s", type(exc).__name__)
        time.sleep(300)


def snapshot_with_freshness(raw, now=None):
    """Add the server's freshness verdict so every reader sees the same age and banner.

    An unreadable snapshot is passed through unchanged; the page then reports that
    the refresh is unavailable."""
    try:
        data = json.loads(raw)
    except ValueError:
        return raw
    if not isinstance(data, dict):
        return raw
    data["freshness"] = assess(data, now or datetime.now(timezone.utc))
    return json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8")


def cache_policy(path, live):
    """Live feeds are never cached; textures are stable; everything else revalidates."""
    if live:
        return "no-store"
    if path.startswith("/globe/tex/"):
        return "public, max-age=604800"
    if path == "/globe/odin-globe.js":
        return "public, max-age=3600"
    return "no-cache"


class PublicHandler(BaseHTTPRequestHandler):
    server_version = "OdinThor/1"
    sys_version = ""

    def log_message(self, fmt, *args):
        # Log the HTTP method, status and route class only. Exclude queries and headers.
        route = urlsplit(self.path).path.split("/")[1:2]
        label = route[0] if route and route[0] in {"globe", "plugins", "mcp", "assets", "downloads", "snapshot.json", "earthquakes.geojson"} else "page"
        LOG.info("request method=%s route=%s status=%s", self.command[:10], label, getattr(self, "_status", "-"))

    def send_response(self, code, message=None):
        self._status = code
        super().send_response(code, message)

    def dispatch(self):
        host = (self.headers.get("Host") or "").partition(":")[0].lower()
        if host not in PUBLIC_HOSTS:
            self.send_error(421)
            return
        if handle_mcp(self, self.server.snapshot, self.server.quakes):
            return
        if self.command not in {"GET", "HEAD"}:
            self.send_error(405)
            return
        path = unquote(urlsplit(self.path).path)
        if path in {"/globe", "/plugins"}:
            self.send_response(308)
            self.send_header("Location", path + "/")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        route = {"": ROOT / "public" / "index.html", "index.html": ROOT / "public" / "index.html",
                 "snapshot.json": self.server.snapshot, "earthquakes.geojson": self.server.quakes}
        fname = route.get(path.removeprefix("/"))
        if fname is None:
            segments = path.lstrip("/").split("/")
            locations = {"assets": ROOT / "assets", "globe": ROOT / "public" / "globe",
                         "plugins": ROOT / "public" / "plugins", "downloads": ROOT / "public" / "connectors" / "downloads"}
            directory = locations.get(segments[0])
            if not directory or len(segments) < 2 or any(s.startswith(".") or "\\" in s or "\x00" in s for s in segments):
                self.send_error(404)
                return
            relative = segments[1:]
            if not relative[-1]:
                relative[-1] = "index.html"
            fname = directory.joinpath(*relative).resolve()
            if not fname.is_relative_to(directory.resolve()):
                self.send_error(404)
                return
        if not fname.is_file():
            self.send_error(503 if fname in (self.server.quakes, self.server.snapshot) else 404)
            return
        mime = {".geojson": "application/geo+json", ".mcpb": "application/octet-stream",
                ".js": "text/javascript", ".mjs": "text/javascript"}.get(fname.suffix, mimetypes.guess_type(fname.name)[0] or "application/octet-stream")
        payload = snapshot_with_freshness(fname.read_bytes()) if fname == self.server.snapshot else None
        with fname.open("rb") as stream:
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(payload) if payload is not None else os.fstat(stream.fileno()).st_size))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", cache_policy(path, fname in (self.server.quakes, self.server.snapshot)))
            if path in ("/snapshot.json", "/earthquakes.geojson") or path.startswith("/globe/"):
                # Public, credential-free data and globe assets: the in-chat MCP app loads
                # them from a host sandbox origin, and WebGL textures need CORS to upload.
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
            if path.startswith("/downloads/") and fname.suffix != ".txt":
                self.send_header("Content-Disposition", 'attachment; filename="' + fname.name + '"')
            self.end_headers()
            if self.command == "GET":
                if payload is not None:
                    self.wfile.write(payload)
                else:
                    shutil.copyfileobj(stream, self.wfile)

    do_GET = do_HEAD = do_POST = do_OPTIONS = do_DELETE = dispatch


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--quake-cache", type=Path, required=True)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    with ThreadingHTTPServer(("127.0.0.1", args.port), PublicHandler) as server:
        server.snapshot, server.quakes = args.snapshot.resolve(), args.quake_cache.resolve()
        threading.Thread(target=feed_loop, args=(server.quakes,), daemon=True).start()
        LOG.info("server_started port=%d", args.port)
        server.serve_forever()
