"""Public site journey with a local HTTP client and deterministic feed fixtures."""
import hashlib
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from http.server import ThreadingHTTPServer

from serve import ROOT, PublicHandler, project_quakes


class SiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        d = Path(cls.tmp.name)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), PublicHandler)
        cls.server.snapshot = d / "snapshot.json"
        cls.server.snapshot.write_text('{"zones":[],"sun":{},"score":{},"usgs":{}}')
        cls.server.quakes = d / "earthquakes.geojson"
        cls.server.quakes.write_text('{"type":"FeatureCollection","metadata":{"generated":100},"features":[]}')
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()
        cls.tmp.cleanup()

    def request(self, path, method="GET", body=None, headers=None):
        client = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            client.request(method, path, body, headers or {})
            response = client.getresponse()
            return response.status, response.read(), response.headers
        finally:
            client.close()

    def test_home_links_and_pages(self):
        status, html, _ = self.request("/")
        self.assertEqual(status, 200)
        for page in ("/globe/", "/plugins/"):
            self.assertIn(f'href="{page}"'.encode(), html)
            self.assertEqual(self.request(page)[0], 200)
        self.assertNotIn(b"lyra-inject", html.lower())
        self.assertNotIn(b'"token":', html.lower())
        self.assertEqual(self.request("/plugins")[0], 308)
        self.assertEqual(self.request("/snapshot.json")[2]["Cache-Control"], "no-store")
        self.assertEqual(self.request("/earthquakes.geojson")[2]["Content-Type"], "application/geo+json")
        self.assertIn(b'src="/globe/?embed=1"', html)

    def test_globe_assets_are_public_and_cacheable(self):
        status, page, headers = self.request("/globe/")
        self.assertEqual(status, 200)
        self.assertIn(b"odin-globe.js", page)
        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")
        status, body, headers = self.request("/globe/odin-globe.js")
        self.assertEqual((status, headers["Content-Type"]), (200, "text/javascript"))
        self.assertIn(b"Three.js Authors", body)
        status, _, headers = self.request("/globe/tex/earth-day-2k.jpg")
        self.assertEqual((status, headers["Content-Type"]), (200, "image/jpeg"))
        self.assertEqual(headers["Access-Control-Allow-Origin"], "*")
        self.assertIn("max-age=604800", headers["Cache-Control"])
        for path in ("/snapshot.json", "/earthquakes.geojson"):
            _, _, headers = self.request(path)
            self.assertEqual((headers["Access-Control-Allow-Origin"], headers["Cache-Control"]), ("*", "no-store"))
        self.assertNotIn("Access-Control-Allow-Origin", self.request("/")[2])

    def test_release_hashes(self):
        status, sums, _ = self.request("/downloads/SHA256SUMS.txt")
        self.assertEqual(status, 200)
        for line in sums.decode().splitlines():
            checksum, filename = line.split(maxsplit=1)
            status, body, _ = self.request("/downloads/" + filename.lstrip("*"))
            self.assertEqual(status, 200)
            self.assertEqual(hashlib.sha256(body).hexdigest(), checksum)

    def test_scope(self):
        for path in ("/server.py", "/connectors/http_transport.py", "/globe/%2e%2e/index.html", "/.git/config"):
            self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request("/", headers={"Host": "other.example"})[0], 421)
        self.assertEqual(self.request("/plugins/", "POST")[0], 405)

    def test_mcp_transport(self):
        msg = {"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{}, "clientInfo":{"name":"journey","version":"1"}}}
        headers = {"Content-Type":"application/json","Accept":"application/json, text/event-stream"}
        status, body, _ = self.request("/mcp", "POST", json.dumps(msg), headers)
        self.assertEqual(status, 200)
        self.assertIn("serverInfo", json.loads(body)["result"])

    def test_feed_retains_source_time_and_coordinates(self):
        feature = {"type":"Feature", "id":"test1","geometry":{"type":"Point","coordinates":[110,-10,32]},
                   "properties":{"type":"earthquake","mag":4,"place":"Example","time":12,"unpublished_field":True}}
        collection = {"type":"FeatureCollection","metadata":{"generated":123456},"features":[feature]}
        result = project_quakes(collection)
        self.assertEqual(result["metadata"]["generated"],123456)
        published = result["features"][0]
        self.assertEqual(published["geometry"],feature["geometry"])
        self.assertNotIn("unpublished_field",published["properties"])
        self.assertEqual(published["properties"]["url"],"https://earthquake.usgs.gov/earthquakes/eventpage/test1")
        collection["features"]=[]
        self.assertEqual(project_quakes(collection)["metadata"]["count"],0)
        with self.assertRaises(ValueError):
            project_quakes({})
