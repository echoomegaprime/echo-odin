"""Known-answer tests for declustering and the temporal ETAS reference.

Run: python -m pytest test_scoring_decluster_etas.py -q
"""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from odin_scoring import decluster, etas


class TestGardnerKnopoffWindows(unittest.TestCase):
    def test_window_m5_matches_corssa_eq1(self):
        km, days = decluster.gk_window(5.0)
        self.assertAlmostEqual(km, 10 ** (0.1238 * 5 + 0.983), places=9)
        self.assertAlmostEqual(days, 10 ** (0.5409 * 5 - 0.547), places=9)
        self.assertAlmostEqual(km, 39.99, places=1)
        self.assertAlmostEqual(days, 143.7, places=1)

    def test_window_switches_branch_at_6_5(self):
        _, d_low = decluster.gk_window(6.49)
        _, d_high = decluster.gk_window(7.0)
        self.assertAlmostEqual(d_low, 10 ** (0.5409 * 6.49 - 0.547), places=6)
        self.assertAlmostEqual(d_high, 10 ** (0.032 * 7.0 + 2.7389), places=6)


class TestGardnerKnopoffDecluster(unittest.TestCase):
    def setUp(self):
        # (time days, lat, lon, mag); km per degree latitude ~ 111.19
        km = 1.0 / 111.19
        self.cat = [
            (100.0, 0.0, 0.0, 6.0),         # 0 mainshock
            (100.5, 10 * km, 0.0, 4.0),     # 1 aftershock, 10 km
            (101.0, 20 * km, 0.0, 4.0),     # 2 aftershock, 20 km
            (130.0, 0.0, 15 * km, 4.2),     # 3 aftershock, 30 days later
            (100.2, 200 * km, 0.0, 4.5),    # 4 independent: 200 km away
            (700.0, 5 * km, 0.0, 4.0),      # 5 independent: 600 d > 499 d window
            (99.9, 8 * km, 0.0, 4.0),       # 6 foreshock inside the window
            (150.0, 30 * km, 0.0, 5.5),     # 7 dependent: inside M6 window
            (400.0, 0.0, 120.0, 5.0),       # 8 independent far away
        ]

    def test_mainshock_mask(self):
        t, la, lo, m = (np.array(c) for c in zip(*self.cat))
        main = decluster.gardner_knopoff(t, la, lo, m)
        expected = [True, False, False, False, True, True, False, False, True]
        self.assertEqual(list(main), expected)

    def test_dateline_distance(self):
        t = np.array([0.0, 1.0])
        la = np.array([-37.6, -37.6])
        lo = np.array([179.9, -179.9])
        m = np.array([5.0, 4.0])
        main = decluster.gardner_knopoff(t, la, lo, m)
        self.assertEqual(list(main), [True, False])

    def test_empty_catalog(self):
        e = np.array([])
        self.assertEqual(len(decluster.gardner_knopoff(e, e, e, e)), 0)


class TestTemporalETAS(unittest.TestCase):
    def test_zero_productivity_is_poisson(self):
        mdl = etas.TemporalETAS(mu=0.3, k0=0.0, alpha=1.0, c=0.01, p=1.2,
                                mc=4.0)
        ht = np.array([1.0, 2.0])
        hm = np.array([6.0, 5.0])
        self.assertAlmostEqual(mdl.rate(5.0, ht, hm), 0.3)
        self.assertAlmostEqual(mdl.expected(5.0, 7.5, ht, hm), 0.75)

    def test_single_parent_closed_form(self):
        mu, k0, a, c, p, mc = 0.1, 0.5, 1.2, 0.02, 1.3, 4.0
        mdl = etas.TemporalETAS(mu, k0, a, c, p, mc)
        ht, hm = np.array([0.0]), np.array([5.0])
        kappa = k0 * math.exp(a * (5.0 - mc))
        H = lambda tau: 1.0 - (c / (tau + c)) ** (p - 1.0)
        exp_ = mu * 1.0 + kappa * (H(2.0) - H(1.0))
        self.assertAlmostEqual(mdl.expected(1.0, 2.0, ht, hm), exp_, places=10)
        rate = mu + kappa * (p - 1) * c ** (p - 1) * (1.5 + c) ** (-p)
        self.assertAlmostEqual(mdl.rate(1.5, ht, hm), rate, places=10)

    def test_history_after_bin_start_is_ignored(self):
        mdl = etas.TemporalETAS(0.1, 0.5, 1.0, 0.01, 1.2, 4.0)
        a = mdl.expected(1.0, 2.0, np.array([0.5]), np.array([5.0]))
        b = mdl.expected(1.0, 2.0, np.array([0.5, 1.5]), np.array([5.0, 6.0]))
        self.assertAlmostEqual(a, b)

    def test_truncation(self):
        mdl = etas.TemporalETAS(0.1, 0.5, 1.0, 0.01, 1.2, 4.0, tmax_days=365.0)
        old = mdl.expected(400.0, 401.0, np.array([0.0]), np.array([6.0]))
        self.assertAlmostEqual(old, 0.1)

    def test_loglik_matches_brute_force(self):
        mu, k0, a, c, p, mc = 0.2, 0.4, 1.0, 0.05, 1.25, 4.0
        mdl = etas.TemporalETAS(mu, k0, a, c, p, mc)
        t = np.array([1.0, 1.3, 4.0])
        m = np.array([5.0, 4.2, 4.5])
        T0, T1 = 0.0, 6.0
        # Full integral of the intensity over [T0, T1], every event a parent.
        integral = mu * (T1 - T0)
        for ti, mi in zip(t, m):
            kappa = k0 * math.exp(a * (mi - mc))
            integral += kappa * (1 - (c / (T1 - ti + c)) ** (p - 1))
        ll_true = sum(math.log(mdl.rate(t[i], t[:i], m[:i])) for i in range(3)) - integral
        self.assertAlmostEqual(mdl.loglik(t, m, T0, T1), ll_true, places=9)

    def test_branching_ratio(self):
        b = 1.0
        beta = b * math.log(10)
        self.assertAlmostEqual(etas.branching_ratio(0.4, 1.0, b),
                               0.4 * beta / (beta - 1.0))
        self.assertTrue(math.isinf(etas.branching_ratio(0.4, 2.5, b)))

    def test_fit_recovers_simulated_parameters(self):
        rng = np.random.default_rng(20261209)
        true = dict(mu=0.5, k0=0.35, alpha=1.0, c=0.01, p=1.2)
        t, m = etas.simulate(**true, mc=4.0, b=1.0, T=1500.0, rng=rng)
        self.assertGreater(len(t), 1000)
        fit = etas.fit(t, m, mc=4.0, T0=0.0, T1=1500.0, tmax_days=None)
        self.assertLess(abs(fit.mu / true["mu"] - 1.0), 0.25)
        self.assertLess(abs(fit.p - true["p"]), 0.15)
        n_true = etas.branching_ratio(true["k0"], true["alpha"], 1.0)
        n_fit = etas.branching_ratio(fit.k0, fit.alpha, 1.0)
        self.assertLess(abs(n_fit - n_true), 0.12)

    def test_aki_b_value(self):
        rng = np.random.default_rng(7)
        m = 4.0 + rng.exponential(1.0 / math.log(10), size=20000)
        self.assertAlmostEqual(etas.aki_b_value(m, 4.0), 1.0, delta=0.03)


if __name__ == "__main__":
    unittest.main()
