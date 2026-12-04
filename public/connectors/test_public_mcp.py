import http.client
import json
import tempfile
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from http_transport import TITLES, UI_URI, handle_mcp


def fixture_server(directory):
    snapshot = directory / "snapshot.json"
    quakes = directory / "earthquakes.geojson"
    now = datetime.now(timezone.utc)
    snapshot.write_text(json.dumps({
        "updated_utc": now.isoformat(), "sun": {"kp": 2.3, "not_public": "test-marker"},
        "zones": [{"name": "Midland", "saturation": 0.4}], "score": {"hits": 2, "total": 10, "accuracy": 0.2},
        "usgs": {"quakes_24h_m5plus": [{"mag": 5, "place": "sample", "time_utc": now.isoformat()}]},
    }))
    quakes.write_text(json.dumps({"type": "FeatureCollection", "metadata": {"generated": now.timestamp()*1000},
        "features": [{"id": name, "geometry": {"type": "Point", "coordinates": [120, -10, 33]},
                      "properties": {"mag": magnitude, "place": "fixture", "time": now.timestamp()*1000 + offset}}
                     for name, magnitude, offset in [("filtered", 1, 0), ("older", 4.7, -1000), ("newer", 5.6, 0)]]}))
    class Handler(BaseHTTPRequestHandler):
        def route(self):
            if not handle_mcp(self, snapshot, quakes):
                self.send_error(404)
        do_POST = do_GET = do_DELETE = do_OPTIONS = route
        def log_message(self, *args):
            pass
    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


class PublicMCPTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.server = fixture_server(self.dir)
        thread = Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, params=None, *, headers=None, notification=False):
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notification:
            message["id"] = 7
        conn = http.client.HTTPConnection(*self.server.server_address, timeout=4)
        base = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
        conn.request("POST", "/mcp", json.dumps(message), {**base, **(headers or {})})
        res = conn.getresponse()
        buf = res.read()
        conn.close()
        return res.status, json.loads(buf) if buf else {}

    def call(self, name, args=None):
        status, message = self.request("tools/call", {"name": name, "arguments": args or {}})
        self.assertEqual(status, 200)
        return message

    def test_discovery_tools_resources(self):
        _, res = self.request("initialize", {"protocolVersion": "2025-11-25"})
        self.assertEqual(res["result"]["protocolVersion"], "2025-11-25")
        self.assertEqual(self.request("notifications/initialized", notification=True), (202, {}))
        tools = self.request("tools/list")[1]["result"]["tools"]
        self.assertEqual({t["name"] for t in tools}, set(TITLES))
        for tool in tools:
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            args = {"name": "midland"} if tool["name"] == "odin_zone" else {}
            result = self.call(tool["name"], args)["result"]
            self.assertNotIn("test-marker", json.dumps(result))
            self.assertNotIn("accuracy", result["structuredContent"].get("score", {}))
            self.assertFalse(result.get("isError"))
        entry = self.request("resources/list")[1]["result"]["resources"][0]
        self.assertEqual(entry["uri"], UI_URI)
        widget = self.request("resources/read", {"uri": UI_URI})[1]["result"]["contents"][0]
        self.assertEqual(widget["mimeType"], "text/html;profile=mcp-app")
        self.assertIn("https://odinthor.echo-op.com/globe/odin-globe.js", widget["text"])
        csp = widget["_meta"]["ui"]["csp"]
        self.assertIn("https://odinthor.echo-op.com", csp["resourceDomains"])
        self.assertIn("https://odinthor.echo-op.com", csp["connectDomains"])
        self.assertNotIn("frameDomains", csp)
        self.assertEqual(widget["_meta"]["openai/widgetCSP"]["resource_domains"], csp["resourceDomains"])

    def test_coordinates_alerts_and_geometry(self):
        path = self.dir / "snapshot.json"
        snapshot = json.loads(path.read_text())
        snapshot["usgs"]["quakes_24h_m5plus"][0].update({"lat": -10.4, "lon": 164.9, "private_note": "test-marker"})
        snapshot["alerts"] = ["M-class flare M1.2 peaked", "M5.3 quake near Vanuatu", {"not": "a string"}]
        path.write_text(json.dumps(snapshot))
        status = self.call("odin_status")["result"]["structuredContent"]
        quake = status["usgs"]["quakes_24h_m5plus"][0]
        self.assertEqual((quake["lat"], quake["lon"]), (-10.4, 164.9))
        self.assertNotIn("test-marker", json.dumps(status))
        self.assertEqual(status["alerts"], ["M-class flare M1.2 peaked", "M5.3 quake near Vanuatu"])
        flares = self.call("odin_flares")["result"]["structuredContent"]
        self.assertEqual(flares["flare_alerts"], ["M-class flare M1.2 peaked"])
        axes = self.call("odin_axes")["result"]["structuredContent"]["axes"]
        self.assertEqual((axes["odin"]["meridian"], axes["thor"]["meridian"]), (-120.5, 29.5))
        self.assertEqual((axes["junction"]["latitude"], axes["junction"]["longitude"]), (-78.0, 110.0))
        globe = self.call("odin_gods_eye")["result"]["structuredContent"]
        self.assertEqual(globe["observations"]["matching_event_count"], 2)
        self.assertEqual(globe["axes"]["bands_degrees"], {"direct": 1.2, "grid": 10.0})
        path.unlink()
        self.assertEqual(self.call("odin_axes")["result"]["structuredContent"]["axes"]["thor"]["antipode"], -150.5)

    def test_filter_and_observation_fallback(self):
        data = self.call("odin_usgs", {"limit": 1})["result"]["structuredContent"]
        self.assertEqual(data["matching_event_count"], 2)
        self.assertEqual([e["id"] for e in data["events"]], ["newer"])
        self.assertEqual(data["events"][0]["depth_km"], 33)
        self.assertFalse(data["stale"])
        (self.dir / "earthquakes.geojson").unlink()
        self.assertIn("M5+", self.call("odin_usgs")["result"]["structuredContent"]["source"])
        (self.dir / "snapshot.json").unlink()
        self.assertTrue(self.call("odin_usgs")["result"]["isError"])
        self.assertTrue(self.call("odin_health")["result"]["structuredContent"]["stale"])

    def test_protocol_and_argument_rejections(self):
        self.assertEqual(self.request("write")[1]["error"]["code"], -32601)
        for name, args in [("modify", {}), ("odin_usgs", {"limit": False}), ("odin_zone", {}),
                           ("odin_status", {"url": "ignored"}), ("odin_usgs", {"min_magnitude": 12})]:
            self.assertEqual(self.call(name, args)["error"]["code"], -32602)
        self.assertEqual(self.request("tools/list", headers={"Origin": "https://example.org"})[0], 403)
        self.assertEqual(self.request("tools/list", headers={"MCP-Protocol-Version": "invalid"})[0], 400)
        self.assertEqual(self.request("resources/read", {"uri": "file:///invalid"})[1]["error"]["code"], -32002)
        self.assertEqual(self.request("server/discover")[1]["error"]["code"], -32601)

    def test_stale_snapshot_and_independent_quakes(self):
        path = self.dir / "snapshot.json"
        snapshot = json.loads(path.read_text())
        snapshot["updated_utc"] = "2000-01-01T00:00:00Z"
        path.write_text(json.dumps(snapshot))
        self.assertTrue(self.call("odin_health")["result"]["structuredContent"]["stale"])
        path.unlink()
        self.assertFalse(self.call("odin_usgs")["result"]["structuredContent"]["stale"])
        self.assertTrue(self.call("odin_zone", {"name": "Midland"})["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
