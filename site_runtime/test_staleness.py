"""Staleness guard: age, the 15-minute threshold, the page banner and the fleet alert."""
from datetime import datetime, timedelta, timezone
import http.client
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from http.server import ThreadingHTTPServer

from serve import ROOT, PublicHandler
import staleness
import staleness_watch

NOW = datetime(2026, 12, 9, 6, 19, 28, tzinfo=timezone.utc)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


class AgeTests(unittest.TestCase):
    def test_age_of_the_frozen_snapshot(self):
        # The Dec 9 stall: model state froze at 01:55:19Z and was read at 06:19:28Z.
        self.assertEqual(staleness.age_seconds("2026-12-09T01:55:19Z", NOW), 4 * 3600 + 24 * 60 + 9)

    def test_offset_and_naive_timestamps_are_utc(self):
        self.assertEqual(staleness.age_seconds("2026-12-09T00:19:28-06:00", NOW), 0)
        self.assertEqual(staleness.age_seconds("2026-12-09T06:09:28", NOW), 600)

    def test_unparseable_or_missing_time_has_no_age(self):
        for value in (None, "", "yesterday", 17, "2026-13-40T00:00:00Z"):
            self.assertIsNone(staleness.age_seconds(value, NOW), value)

    def test_future_time_is_clamped_to_zero(self):
        self.assertEqual(staleness.age_seconds(iso(NOW + timedelta(minutes=3)), NOW), 0)

    def test_format_age(self):
        self.assertEqual(staleness.format_age(42), "42 s")
        self.assertEqual(staleness.format_age(14 * 60 + 59), "14 min")
        self.assertEqual(staleness.format_age(4 * 3600 + 24 * 60 + 9), "4 h 24 min")
        self.assertEqual(staleness.format_age(2 * 86400 + 3 * 3600 + 5), "2 d 3 h")


class ThresholdTests(unittest.TestCase):
    def assess_at(self, seconds_old):
        return staleness.assess({"updated_utc": iso(NOW - timedelta(seconds=seconds_old))}, NOW)

    def test_threshold_is_fifteen_minutes(self):
        self.assertEqual(staleness.STALE_AFTER_SECONDS, 900)
        self.assertFalse(self.assess_at(0)["stale"])
        self.assertFalse(self.assess_at(900)["stale"])
        self.assertTrue(self.assess_at(901)["stale"])

    def test_missing_snapshot_or_time_is_stale(self):
        for snapshot in (None, {}, {"updated_utc": "garbage"}, ["not", "a", "dict"]):
            result = staleness.assess(snapshot, NOW)
            self.assertTrue(result["stale"], snapshot)
            self.assertIsNone(result["age_seconds"])
            self.assertIn("STALE", result["banner"])

    def test_assessment_fields(self):
        result = staleness.assess({"updated_utc": "2026-12-09T01:55:19Z"}, NOW)
        self.assertEqual(result["age_seconds"], 15849)
        self.assertEqual(result["age_text"], "4 h 24 min")
        self.assertEqual(result["threshold_seconds"], 900)
        self.assertEqual(result["updated_utc"], "2026-12-09T01:55:19Z")
        self.assertEqual(result["checked_utc"], "2026-12-09T06:19:28Z")


class BannerTests(unittest.TestCase):
    def test_stale_banner_states_the_age(self):
        banner = staleness.assess({"updated_utc": "2026-12-09T01:55:19Z"}, NOW)["banner"]
        self.assertTrue(banner.startswith("STALE"))
        self.assertIn("4 h 24 min", banner)
        self.assertIn("2026-12-09T01:55:19Z", banner)

    def test_fresh_snapshot_has_no_banner(self):
        self.assertIsNone(staleness.assess({"updated_utc": iso(NOW)}, NOW)["banner"])

    def test_page_shows_the_server_banner_and_keeps_a_local_fallback(self):
        html = (ROOT / "public" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="stale-banner"', html)
        self.assertIn('role="alert"', html)
        self.assertIn("s.freshness", html)
        self.assertIn("STALE_AFTER_MS = 15 * 60 * 1000", html)


class ServedSnapshotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = TemporaryDirectory()
        d = Path(cls.tmp.name)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), PublicHandler)
        cls.server.snapshot = d / "snapshot.json"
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

    def get_snapshot(self):
        client = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        try:
            client.request("GET", "/snapshot.json")
            response = client.getresponse()
            return response.status, response.read(), response.headers
        finally:
            client.close()

    def test_stale_snapshot_is_served_with_a_stale_freshness_block(self):
        self.server.snapshot.write_text(json.dumps({"updated_utc": "2026-12-09T01:55:19Z", "zones": []}))
        status, body, headers = self.get_snapshot()
        self.assertEqual(status, 200)
        self.assertEqual(headers["Cache-Control"], "no-store")
        data = json.loads(body)
        self.assertEqual(data["zones"], [])
        self.assertTrue(data["freshness"]["stale"])
        self.assertIn("STALE", data["freshness"]["banner"])
        self.assertGreater(data["freshness"]["age_seconds"], 900)

    def test_fresh_snapshot_is_served_fresh(self):
        now = iso(datetime.now(timezone.utc))
        self.server.snapshot.write_text(json.dumps({"updated_utc": now, "zones": []}))
        data = json.loads(self.get_snapshot()[1])
        self.assertFalse(data["freshness"]["stale"])
        self.assertIsNone(data["freshness"]["banner"])

    def test_unreadable_snapshot_is_passed_through_unchanged(self):
        self.server.snapshot.write_text("{not json")
        status, body, _ = self.get_snapshot()
        self.assertEqual((status, body), (200, b"{not json"))


class FakeSender:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def send(self, body):
        if self.fail:
            raise OSError("delivery failed")
        self.sent.append(body)


class WatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.state = Path(self.tmp.name) / "watch-state.json"

    def tearDown(self):
        self.tmp.cleanup()

    def run_at(self, now, snapshot, senders):
        def fetch():
            if isinstance(snapshot, Exception):
                raise snapshot
            return snapshot
        return staleness_watch.run_once(fetch, senders, self.state, now, "https://odinthor.example/")

    def test_fresh_snapshot_sends_nothing(self):
        sender = FakeSender()
        self.assertIsNone(self.run_at(NOW, {"updated_utc": iso(NOW - timedelta(minutes=5))}, [sender]))
        self.assertEqual(sender.sent, [])

    def test_stale_snapshot_alerts_after_two_checks_then_hourly_then_recovers(self):
        sender = FakeSender()
        frozen = {"updated_utc": "2026-12-09T01:55:19Z"}
        self.assertIsNone(self.run_at(NOW, frozen, [sender]))  # first stale check: confirm first
        self.assertEqual(sender.sent, [])
        self.assertEqual(self.run_at(NOW + timedelta(minutes=5), frozen, [sender]), "alert")
        self.assertEqual(len(sender.sent), 1)
        self.assertIn("STALE", sender.sent[0])
        self.assertIn("4 h 29 min", sender.sent[0])
        self.assertIn("https://odinthor.example/", sender.sent[0])
        self.assertIsNone(self.run_at(NOW + timedelta(minutes=10), frozen, [sender]))
        self.assertEqual(self.run_at(NOW + timedelta(minutes=65), frozen, [sender]), "realert")
        self.assertEqual(len(sender.sent), 2)
        later = NOW + timedelta(minutes=70)
        self.assertEqual(self.run_at(later, {"updated_utc": iso(later)}, [sender]), "recover")
        self.assertIn("RECOVERED", sender.sent[-1])
        self.assertIsNone(self.run_at(later + timedelta(minutes=5), {"updated_utc": iso(later)}, [sender]))
        self.assertEqual(len(sender.sent), 3)

    def test_one_late_tick_does_not_flap(self):
        sender = FakeSender()
        late = {"updated_utc": iso(NOW - timedelta(minutes=16))}
        self.assertIsNone(self.run_at(NOW, late, [sender]))
        later = NOW + timedelta(minutes=5)
        self.assertIsNone(self.run_at(later, {"updated_utc": iso(later)}, [sender]))
        self.assertEqual(sender.sent, [])  # no alert, and no recovery for an alert never sent

    def test_stale_checks_must_be_consecutive(self):
        sender, frozen = FakeSender(), {"updated_utc": "2026-12-09T01:55:19Z"}
        t1, t2, t3 = (NOW + timedelta(minutes=m) for m in (5, 10, 15))
        self.assertIsNone(self.run_at(NOW, frozen, [sender]))
        self.assertIsNone(self.run_at(t1, {"updated_utc": iso(t1)}, [sender]))
        self.assertIsNone(self.run_at(t2, frozen, [sender]))
        self.assertEqual(self.run_at(t3, frozen, [sender]), "alert")
        self.assertEqual(len(sender.sent), 1)

    def test_confirmation_count_is_configurable(self):
        sender = FakeSender()
        frozen = {"updated_utc": "2026-12-09T01:55:19Z"}
        action = staleness_watch.run_once(lambda: frozen, [sender], self.state, NOW,
                                          "https://odinthor.example/", confirm_checks=1)
        self.assertEqual(action, "alert")
        self.assertEqual(staleness_watch.CONFIRM_CHECKS, 2)

    def test_unreachable_snapshot_alerts_after_two_checks(self):
        sender = FakeSender()
        self.assertIsNone(self.run_at(NOW, TimeoutError("timed out"), [sender]))
        self.assertEqual(self.run_at(NOW + timedelta(minutes=5), TimeoutError("timed out"), [sender]), "alert")
        self.assertIn("unreachable", sender.sent[0])
        self.assertIn("TimeoutError", sender.sent[0])

    def test_failed_delivery_is_retried_on_the_next_run(self):
        frozen = {"updated_utc": "2026-12-09T01:55:19Z"}
        broken, healthy = FakeSender(fail=True), FakeSender()
        self.assertIsNone(self.run_at(NOW, frozen, [broken]))
        self.assertEqual(self.run_at(NOW + timedelta(minutes=5), frozen, [broken]), "alert")
        self.assertEqual(self.run_at(NOW + timedelta(minutes=10), frozen, [broken, healthy]), "realert")
        self.assertEqual(len(healthy.sent), 1)
        self.assertIsNone(self.run_at(NOW + timedelta(minutes=15), frozen, [healthy]))

    def test_esh_sender_addresses_lyra(self):
        calls = []
        sender = staleness_watch.EshSender(["esh"], runner=lambda argv, **kw: calls.append((argv, kw)))
        sender.send("OdinThor STALE")
        argv, kwargs = calls[0]
        self.assertEqual(argv, ["esh", "msg", "send", "--to", "lyra", "--body", "OdinThor STALE",
                                "--ref", "odinthor-staleness"])
        self.assertTrue(kwargs["check"])
        self.assertGreater(kwargs["timeout"], 0)

    def test_senders_from_environment(self):
        env = {"ODIN_ESH_CMD": '["python", "-m", "esh"]', "ODIN_FLEET_ALERT_CMD": '["fleet-alert", "--odin"]'}
        kinds = [type(s).__name__ for s in staleness_watch.senders_from_env(env)]
        self.assertEqual(kinds, ["LogSender", "EshSender", "CommandSender"])
        self.assertEqual([type(s).__name__ for s in staleness_watch.senders_from_env({})], ["LogSender"])
        with self.assertRaises(ValueError):
            staleness_watch.senders_from_env({"ODIN_ESH_CMD": "python -m esh"})


if __name__ == "__main__":
    unittest.main()
