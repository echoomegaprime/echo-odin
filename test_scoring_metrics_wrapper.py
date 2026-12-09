"""Known-answer tests for the scoring metrics and the unchanged-model wrapper.

Run: python -m pytest test_scoring_metrics_wrapper.py -q
"""
import math
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from odin_scoring import metrics, scoreboard, wrapper

UTC = timezone.utc


class TestMolchan(unittest.TestCase):
    def test_point_and_binomial_p(self):
        r = metrics.molchan_point(hits=3, n_events=10, tau=0.1)
        self.assertAlmostEqual(r["nu"], 0.7)
        self.assertAlmostEqual(r["gain"], 3.0)
        p = 1 - sum(math.comb(10, k) * 0.1 ** k * 0.9 ** (10 - k) for k in range(3))
        self.assertAlmostEqual(r["p_value"], p, places=12)

    def test_zero_hits_p_is_one(self):
        r = metrics.molchan_point(hits=0, n_events=5, tau=0.2)
        self.assertEqual(r["p_value"], 1.0)
        self.assertEqual(r["gain"], 0.0)

    def test_no_events(self):
        r = metrics.molchan_point(hits=0, n_events=0, tau=0.2)
        self.assertIsNone(r["nu"])
        self.assertIsNone(r["p_value"])

    def test_rate_weighted_alarm_fraction(self):
        tau = metrics.alarm_fraction([1.0, 0.5, 0.0], [1.0, 2.0, 1.0])
        self.assertAlmostEqual(tau, 0.5)

    def test_molchan_curve_perfect_and_useless(self):
        ref = np.ones(10)
        events = [2, 7]
        perfect = np.zeros(10)
        perfect[[2, 7]] = 1.0
        tau, nu = metrics.molchan_curve(perfect, ref, events)
        # alarm on the two event bins first: tau 0.2 with nu 0
        self.assertTrue(any(abs(a - 0.2) < 1e-12 and b == 0.0
                            for a, b in zip(tau, nu)))
        self.assertEqual(tau[0], 0.0)
        self.assertEqual(nu[0], 1.0)
        self.assertEqual(tau[-1], 1.0)
        self.assertEqual(nu[-1], 0.0)


class TestLikelihood(unittest.TestCase):
    def test_bernoulli(self):
        ll = metrics.bernoulli_loglik([0.5, 0.2], [1, 0])
        self.assertAlmostEqual(ll, math.log(0.5) + math.log(0.8))

    def test_rhoades_closed_form(self):
        # 4 events, 2 inside alarm where A = 2 x B; N_A - N_B = 0.6
        log_ratio = [math.log(2), math.log(2), 0.0, 0.0]
        r = metrics.rhoades_ig(log_ratio, expected_a=3.6, expected_b=3.0)
        x = np.array(log_ratio) - 0.6 / 4
        self.assertAlmostEqual(r["ig_per_eq"], (2 * math.log(2) - 0.6) / 4)
        t = x.mean() / (x.std(ddof=1) / math.sqrt(4))
        self.assertAlmostEqual(r["t_stat"], t)
        self.assertEqual(r["n"], 4)

    def test_rhoades_constant_difference_has_no_t(self):
        r = metrics.rhoades_ig([0.0, 0.0], expected_a=1.0, expected_b=1.5)
        self.assertAlmostEqual(r["ig_per_eq"], 0.25)
        self.assertIsNone(r["t_stat"])

    def test_gain_mle(self):
        # hits h, reference expectation inside alarm E: G* = h / E
        self.assertAlmostEqual(metrics.oracle_gain(hits=3, expected_in_alarm=1.5), 2.0)

    def test_reliability_table(self):
        rows = metrics.reliability_table([0.01, 0.02, 0.5, 0.6], [0, 0, 1, 0],
                                         edges=[0.0, 0.1, 1.0])
        self.assertEqual(rows[0]["n"], 2)
        self.assertEqual(rows[0]["observed"], 0)
        self.assertEqual(rows[1]["n"], 2)
        self.assertEqual(rows[1]["observed"], 1)
        self.assertAlmostEqual(rows[1]["mean_forecast"], 0.55)


class TestWrapper(unittest.TestCase):
    T = datetime(2026, 11, 26, 1, 7, tzinfo=UTC)

    def test_charging_reading_opens_clipped_window_per_zone(self):
        ticks = [wrapper.Tick(self.T, density=74.1, flux=None, kp=None)]
        wins = wrapper.alarm_windows(ticks)
        self.assertEqual(sorted({w.zone for w in wins}),
                         sorted(z["name"] for z in wrapper.ZONES))
        lag = 1450 / 74.1
        w = wins[0]
        self.assertAlmostEqual(w.lag_minutes, lag)
        self.assertEqual(w.start, self.T)  # T + lag - 60 < T: clipped
        self.assertEqual(w.end, self.T + timedelta(minutes=lag + 60))

    def test_unclipped_variant(self):
        ticks = [wrapper.Tick(self.T, density=74.1, flux=None, kp=None)]
        w = wrapper.alarm_windows(ticks, prospective=False)[0]
        self.assertEqual(w.start, self.T + timedelta(minutes=1450 / 74.1 - 60))

    def test_below_threshold_and_missing_open_nothing(self):
        ticks = [wrapper.Tick(self.T, 9.99, None, None),
                 wrapper.Tick(self.T, None, None, None)]
        self.assertEqual(wrapper.alarm_windows(ticks), [])

    def test_bin_coverage(self):
        t0 = datetime(2026, 12, 1, tzinfo=UTC)
        w = wrapper.Window("Midland", t0, t0 + timedelta(minutes=30),
                           t0 + timedelta(minutes=90), 30.0, 48.3, None)
        f = wrapper.bin_coverage([w], t0, n_bins=3, bin_minutes=60)
        self.assertEqual(list(np.round(f, 12)), [0.5, 0.5, 0.0])

    def test_overlapping_windows_are_not_double_counted(self):
        t0 = datetime(2026, 12, 1, tzinfo=UTC)
        w1 = wrapper.Window("Midland", t0, t0, t0 + timedelta(minutes=40), 1, 1, None)
        w2 = wrapper.Window("Midland", t0, t0 + timedelta(minutes=20),
                            t0 + timedelta(minutes=50), 1, 1, None)
        f = wrapper.bin_coverage([w1, w2], t0, n_bins=1, bin_minutes=60)
        self.assertAlmostEqual(f[0], 50 / 60)

    def test_hybrid_expected_and_probability(self):
        ref = np.array([0.1, 0.1, 0.1])
        f = np.array([0.0, 1.0, 0.5])
        lam = wrapper.hybrid_expected(ref, f, gain=2.0)
        self.assertEqual(list(np.round(lam, 12)), [0.1, 0.2, 0.15])
        self.assertAlmostEqual(wrapper.probability(0.2), 1 - math.exp(-0.2))

    def test_prereg_gain(self):
        g = wrapper.prereg_gain(events=536, events_with_quake=15,
                                quakes_per_year=147, window_hours=2.0)
        self.assertAlmostEqual(g, 15 / (536 * (1 - math.exp(-147 * 2 / 8760))))
        self.assertAlmostEqual(wrapper.G_PREREG, g)
        self.assertAlmostEqual(g, 0.848, places=3)

    def test_event_in_alarm(self):
        w = wrapper.Window("Midland", self.T, self.T, self.T + timedelta(minutes=80),
                           20, 74.1, None)
        self.assertTrue(wrapper.in_alarm(self.T + timedelta(minutes=41), [w]))
        self.assertFalse(wrapper.in_alarm(self.T - timedelta(minutes=3), [w]))

    def test_zones_match_engine(self):
        import odin_engine
        self.assertEqual(
            [(z["name"], z["latitude"], z["longitude"]) for z in odin_engine.ZONES],
            [(z["name"], z["latitude"], z["longitude"]) for z in wrapper.ZONES])


class TestScoreboard(unittest.TestCase):
    def test_headline_is_information_gain_not_percentage(self):
        row = scoreboard.row(
            label="B1 baseline", version="abc1234", period="L", targets="full M>=Mc",
            n_events=12, hits=1, misses=11, false_alarms=6, tau=0.02, nu=11 / 12,
            gain=4.2, p_molchan=0.21, ig_vs_etas=-0.013, ig_t_p=0.4,
            ig_vs_poisson=0.002, hit_ids=["us1"], miss_ids=["us2"])
        md = scoreboard.render_markdown([row])
        header = md.splitlines()[0]
        self.assertIn("IG/eq vs ETAS", header)
        self.assertLess(header.index("IG/eq vs ETAS"), header.index("Hits"))
        self.assertNotIn("%", header)
        self.assertIn("us2", md)  # misses listed with the same prominence


if __name__ == "__main__":
    unittest.main()
