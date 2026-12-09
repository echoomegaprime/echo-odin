"""Known-answer tests for catalogue handling, B2 input hygiene and the
legacy regression.

Run: python -m pytest test_scoring_inputs.py -q
"""
import glob
import gzip
import io
import json
import math
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from odin_scoring import catalog, hygiene, legacy

UTC = timezone.utc

COMCAT_CSV = (
    "time,latitude,longitude,depth,mag,magType,nst,gap,dmin,rms,net,id,updated,"
    "place,type,horizontalError,depthError,magError,magNst,status,locationSource,magSource\n"
    "2026-12-06T23:30:47.120Z,39.6,-119.9,8.1,4.25,ml,20,50,0.1,0.2,nn,nn00927872,"
    "2026-12-07T01:00:00.000Z,\"10 km N of Somewhere, NV\",earthquake,1,1,0.1,10,reviewed,nn,nn\n"
    "2026-12-06T23:30:49.000Z,39.62,-119.88,10.0,4.2,mb,30,40,0.1,0.3,us,us6000ug6n,"
    "2026-12-07T02:00:00.000Z,\"11 km N of Somewhere, NV\",earthquake,2,2,0.1,12,reviewed,us,us\n"
    "2026-12-06T23:03:52.330Z,38.81,-122.82,2.0,1.63,md,30,40,0.01,0.05,nc,nc75474626,"
    "2026-12-07T00:00:00.000Z,\"4 km W of Cobb, CA\",earthquake,0.2,0.4,0.1,10,automatic,nc,nc\n"
)


class TestCatalog(unittest.TestCase):
    def test_query_url(self):
        url = catalog.comcat_query_url(
            datetime(2021, 11, 21, tzinfo=UTC), datetime(2022, 11, 21, tzinfo=UTC),
            40.2, -121.4, 500, 2.5)
        self.assertEqual(
            url,
            "https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv"
            "&eventtype=earthquake&orderby=time-asc&limit=20000"
            "&starttime=2021-11-21T00:00:00&endtime=2022-11-21T00:00:00"
            "&latitude=40.2&longitude=-121.4&maxradiuskm=500&minmagnitude=2.5")

    def test_parse_csv(self):
        ev = catalog.parse_comcat_csv(COMCAT_CSV)
        self.assertEqual(len(ev), 3)
        self.assertEqual(ev[0]["id"], "nn00927872")
        self.assertEqual(ev[0]["time"], datetime(2026, 12, 6, 23, 30, 47, 120000, tzinfo=UTC))
        self.assertAlmostEqual(ev[2]["mag"], 1.63)
        self.assertEqual(ev[2]["status"], "automatic")

    def test_haversine(self):
        self.assertAlmostEqual(catalog.haversine_km(0, 0, 0, 1), 111.195, places=2)

    def test_dedup_cross_network(self):
        ev = catalog.parse_comcat_csv(COMCAT_CSV)
        kept, dropped = catalog.dedup(ev)
        self.assertEqual(sorted(e["id"] for e in kept), ["nc75474626", "nn00927872"])
        self.assertEqual(dropped, [("us6000ug6n", "nn00927872")])

    def test_dedup_keeps_separate_events(self):
        ev = catalog.parse_comcat_csv(COMCAT_CSV)
        ev[1]["time"] = ev[0]["time"] + timedelta(seconds=60)
        kept, dropped = catalog.dedup(ev)
        self.assertEqual(len(kept), 3)
        self.assertEqual(dropped, [])

    def test_nearest_zone(self):
        ev = catalog.parse_comcat_csv(COMCAT_CSV)
        tagged = catalog.tag_nearest_zone(ev)
        self.assertEqual(tagged[2]["zone"], "California target")
        far = dict(ev[2], latitude=0.0, longitude=0.0)
        self.assertIsNone(catalog.tag_nearest_zone([far])[0]["zone"])

    def test_mc_floors(self):
        self.assertEqual(catalog.MC_FLOOR, {
            "Vanuatu": 4.0, "Japan Izu/Bonin": 4.0, "NZ Hikurangi": 4.0,
            "Midland": 2.5, "California target": 2.5})

    def test_time_chunks_cover_range(self):
        a = datetime(2020, 11, 21, tzinfo=UTC)
        b = datetime(2026, 12, 9, 7, tzinfo=UTC)
        ch = catalog.time_chunks(a, b, max_days=366)
        self.assertEqual(ch[0][0], a)
        self.assertEqual(ch[-1][1], b)
        for (s0, e0), (s1, _) in zip(ch, ch[1:]):
            self.assertEqual(e0, s1)
        self.assertTrue(all((e - s).days <= 366 for s, e in ch))

    def test_cache_records_manifest_and_reuses(self):
        calls = []

        def fake(url):
            calls.append(url)
            return b"payload-" + url.encode()

        with tempfile.TemporaryDirectory() as d:
            c = catalog.Cache(d, fetcher=fake)
            a = c.get("https://example.org/x?q=1", "x.csv")
            b = c.get("https://example.org/x?q=1", "x.csv")
            self.assertEqual(a, b)
            self.assertEqual(len(calls), 1)
            man = c.manifest()
            self.assertEqual(len(man), 1)
            self.assertEqual(man[0]["url"], "https://example.org/x?q=1")
            import hashlib
            self.assertEqual(man[0]["sha256"], hashlib.sha256(a).hexdigest())


class TestHygiene(unittest.TestCase):
    def test_hampel_flags_single_tick_spike(self):
        x = np.array([1.1, 0.9, 1.0, 1.2, 1.09, 113.96, 0.83, 1.0, 0.95, 1.05, 1.0])
        out = hygiene.hampel_outliers(x, half_window=3, k=3.0)
        self.assertEqual(list(np.where(out)[0]), [5])

    def test_hampel_keeps_sustained_plateau(self):
        x = np.r_[np.ones(20), np.full(30, 12.0), np.ones(20)]
        out = hygiene.hampel_outliers(x, half_window=7, k=3.0)
        self.assertFalse(out[20:50].any())

    def test_sustained_crossing_needs_15_minute_median(self):
        t0 = datetime(2026, 12, 6, 22, 0, tzinfo=UTC)
        times = [t0 + timedelta(minutes=i) for i in range(60)]
        spike = np.ones(60)
        spike[30] = 74.1
        self.assertEqual(hygiene.sustained_crossings(times, spike), [])
        plateau = np.ones(60)
        plateau[30:50] = 12.0
        cr = hygiene.sustained_crossings(times, plateau)
        self.assertEqual(cr[0][0], t0 + timedelta(minutes=37))
        self.assertAlmostEqual(cr[0][1], 12.0)

    def test_sustained_needs_enough_valid_samples(self):
        t0 = datetime(2026, 12, 6, 22, 0, tzinfo=UTC)
        times = [t0 + timedelta(minutes=i) for i in range(30)]
        x = np.full(30, np.nan)
        x[[10, 11, 12]] = 20.0
        self.assertEqual(hygiene.sustained_crossings(times, x), [])

    def test_parse_ace(self):
        txt = (
            "#   header\n"
            "2026 11 26  0106   61370    3960    0       16.6      400.8     2.17e+05\n"
            "2026 11 26  0107   61370    4020    0       74.1      365.0     4.13e+04\n"
            "2026 11 26  0108   61370    4080    3    -9999.9    -9999.9    -1.00e+05\n")
        rows = hygiene.parse_ace_swepam_1m(txt)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]["time"], datetime(2026, 11, 26, 1, 7, tzinfo=UTC))
        self.assertAlmostEqual(rows[1]["density"], 74.1)
        self.assertEqual(rows[2]["status"], 3)
        self.assertTrue(math.isnan(rows[2]["density"]))

    def test_valid_sweeps(self):
        d = np.array([1.0, -9999.0, 0.0, 2.0, 3.0, 4.0])
        v = np.array([400.0, 400.0, 400.0, 100.0, 400.0, 400.0])
        t = np.array([1e5, 1e5, 1e5, 1e5, -9999.99, 1e5])
        fl = np.array([0, 0, 0, 0, 0, 8])
        ok = hygiene.valid_sweeps(d, v, t, fl)
        self.assertEqual(list(ok), [True, False, False, False, False, False])

    def test_rtsw_active_only(self):
        rows = [{"time_tag": "2026-12-09T06:55:00", "active": True, "source": "SOLAR1", "proton_density": 1.3},
                {"time_tag": "2026-12-09T06:55:00", "active": False, "source": "ACE", "proton_density": 40.0}]
        act = hygiene.rtsw_active(rows)
        self.assertEqual([r["source"] for r in act], ["SOLAR1"])

    def test_read_swips_l2_roundtrip(self):
        from scipy.io import netcdf_file
        buf = io.BytesIO()
        f = netcdf_file(buf, "w")
        f.createDimension("sweep", 3)
        f.createDimension("coordinate", 3)
        epoch = datetime(1958, 1, 1, tzinfo=UTC)
        t = f.createVariable("sweep_start_time", "d", ("sweep",))
        base = (datetime(2026, 12, 8, 0, 0, 25, tzinfo=UTC) - epoch).total_seconds() * 1e6
        t[:] = [base, base + 60e6, base + 120e6]
        n = f.createVariable("proton_n_uncorr", "f", ("sweep",))
        n[:] = [1.0, 2.0, -9999.0]
        v = f.createVariable("proton_v_uncorr_gse", "f", ("sweep", "coordinate"))
        v[:] = [[-400.0, 0.0, 0.0], [-300.0, 400.0, 0.0], [-9999.0, -9999.0, -9999.0]]
        tt = f.createVariable("proton_t_uncorr", "f", ("sweep",))
        tt[:] = [1e5, 1e5, -9999.0]
        fl = f.createVariable("flags", "i", ("sweep",))
        fl[:] = [0, 0, 11]
        f.flush()
        raw = buf.getvalue()
        f.close()
        rec = hygiene.read_swips_l2(gzip.compress(raw))
        self.assertEqual(rec["time"][0], datetime(2026, 12, 8, 0, 0, tzinfo=UTC))
        self.assertAlmostEqual(rec["density"][1], 2.0)
        self.assertAlmostEqual(rec["speed"][1], 500.0, places=3)
        self.assertEqual(list(rec["valid"]), [True, True, False])


class TestLegacyRegression(unittest.TestCase):
    def test_dataset_old_rule_reproduces_two_of_ten(self):
        res = legacy.dataset_score(os.path.join(HERE, "odin-data-2026-12-03.md"))
        self.assertEqual(res["n"], 10)
        self.assertEqual(res["hits"], 2)
        self.assertEqual(
            [q["time"].strftime("%Y-%m-%dT%H:%MZ") for q in res["hit_quakes"]],
            ["2026-11-26T01:48Z", "2026-11-26T02:09Z"])

    def test_ledger_old_counts(self):
        snaps = sorted(glob.glob(os.path.join(HERE, "results", "inputs",
                                              "odin-live-ledger_snapshot_*.jsonl")))
        self.assertTrue(snaps, "frozen ledger snapshot missing")
        counts = legacy.ledger_counts(snaps[-1])
        self.assertEqual(counts["rows"], 446)
        self.assertEqual(counts["outcomes"], {"hit": 1, "no_prediction": 445})
        self.assertEqual(counts["hit_ids"], ["nc75474626"])

    def test_ledger_hit_was_not_prospective(self):
        snaps = sorted(glob.glob(os.path.join(HERE, "results", "inputs",
                                              "odin-live-ledger_snapshot_*.jsonl")))
        rows = legacy.read_ledger(snaps[-1])
        hit = [r for r in rows if r["outcome"] == "hit"][0]
        chk = legacy.prospective_check(hit)
        self.assertFalse(chk["quake_after_record"])
        self.assertAlmostEqual(chk["quake_minus_record_min"], -(2 + 54 / 60), places=3)


if __name__ == "__main__":
    unittest.main()
