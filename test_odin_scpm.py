"""Tests for the fixed Odin-SCPM core (odin_scpm.py).

Covers the 2026-12-03 fixes:
  - base_constant flows through the ground path,
  - the wet-release cliff at saturation 0.8 (by design) with a
    graded leak below it,
  - verdict discipline (codes, geometry-gated Direct, separate
    Thor axis),
  - the original demo case (Dutchsinse target 40.2, -121.4,
    density 58.9) still behaves as v1 did.

Run: python -m unittest test_odin_scpm -v
"""
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import odin_scpm as m


class TestBaseConstantFlowsThroughGroundPath(unittest.TestCase):
    def test_default_matches_v1(self):
        self.assertAlmostEqual(
            m.ground_adjusted_lag(58.9, None), 1450 / 58.9)

    def test_changed_constant_changes_ground_lag(self):
        base = m.ground_adjusted_lag(58.9, None, base_constant=1450)
        doubled = m.ground_adjusted_lag(58.9, None, base_constant=2900)
        self.assertAlmostEqual(doubled, 2.0 * base)
        self.assertNotAlmostEqual(doubled, base)

    def test_changed_constant_with_absorption(self):
        got = m.ground_adjusted_lag(58.9, 1.0, base_constant=2900)
        self.assertAlmostEqual(got, (2900 / 58.9) / 2.0)

    def test_dissipating_still_none(self):
        self.assertIsNone(m.ground_adjusted_lag(5.0, 1.0, base_constant=2900))

    def test_prediction_layer_passes_constant(self):
        zone = m.predict_zone_release(
            "Z", -121.4, 58.9, 1e-6, 0, 0.5, base_constant=2900)
        self.assertAlmostEqual(zone["lag_minutes"], 2900 / 58.9)


class TestWetReleaseCliff(unittest.TestCase):
    def test_at_threshold_is_full(self):
        self.assertEqual(m.wet_release_mode(0.8), "full")

    def test_above_threshold_is_full(self):
        self.assertEqual(m.wet_release_mode(0.95), "full")

    def test_just_below_threshold_is_leak(self):
        self.assertEqual(m.wet_release_mode(0.79), "leak")

    def test_dry_is_leak(self):
        self.assertEqual(m.wet_release_mode(0.0), "leak")

    def test_no_data_is_none(self):
        self.assertIsNone(m.wet_release_mode(None))

    def test_forecast_cliff(self):
        hours, mode = m.forecast_release_window(0.8, [0.1] * 24)
        self.assertEqual((hours, mode), (0, "full"))


class TestGradedLeak(unittest.TestCase):
    def test_dry_leaks_nothing(self):
        self.assertEqual(m.wet_leak_rate(0.0), 0.0)

    def test_leak_rises_with_saturation(self):
        r20 = m.wet_leak_rate(0.2)
        r40 = m.wet_leak_rate(0.4)
        r79 = m.wet_leak_rate(0.79)
        self.assertLess(r20, r40)
        self.assertLess(r40, r79)
        self.assertGreater(r20, 0.0)

    def test_just_below_cliff_leaks_fastest(self):
        self.assertAlmostEqual(m.wet_leak_rate(0.79),
                               0.5 * (0.79 / 0.8) ** 2)

    def test_at_and_above_cliff_no_leak_grade(self):
        self.assertIsNone(m.wet_leak_rate(0.8))
        self.assertIsNone(m.wet_leak_rate(1.0))

    def test_no_data_is_none(self):
        self.assertIsNone(m.wet_leak_rate(None))

    def test_prediction_carries_leak_rate(self):
        zone = m.predict_zone_release("Z", -121.4, 58.9, 1e-6, 0, 0.4)
        self.assertEqual(zone["release"], "leak")
        self.assertAlmostEqual(zone["leak_rate_per_hour"],
                               m.wet_leak_rate(0.4))
        full = m.predict_zone_release("Z", -121.4, 58.9, 1e-6, 0, 0.9)
        self.assertEqual(full["release"], "full")
        self.assertIsNone(full["leak_rate_per_hour"])


class TestVerdictDiscipline(unittest.TestCase):
    def test_far_off_axis_cannot_return_direct(self):
        # 90 degrees off the Odin axis, very strong ground absorption.
        label, dev = m.ground_adjusted_verdict(-30.5, 5.0)
        self.assertAlmostEqual(dev, 90.0)
        self.assertNotIn("Direct Match", label)
        self.assertNotIn("Core Odin Axis Corridor", label)
        geo, adj, _ = m.verdict_codes(-30.5, 5.0)
        self.assertEqual(geo, m.GHOST)
        self.assertEqual(adj, m.GRID)

    def test_far_off_axis_label_is_honest(self):
        # The old code claimed "Within 10-Degree Geometric Limit" for
        # a zone 90 degrees away. The fixed label must not.
        label, _ = m.ground_adjusted_verdict(-30.5, 5.0)
        self.assertNotIn("10-Degree Geometric Limit", label)
        self.assertIn("ground-adjusted", label)

    def test_grid_cannot_be_upgraded_to_direct(self):
        # 5 degrees off-axis is Grid geometry; ground cannot make it
        # a corridor Direct.
        geo, adj, dev = m.verdict_codes(-125.5, 5.0)
        self.assertAlmostEqual(dev, 5.0)
        self.assertEqual(geo, m.GRID)
        self.assertEqual(adj, m.GRID)
        label, _ = m.ground_adjusted_verdict(-125.5, 5.0)
        self.assertNotIn("Direct Match", label)

    def test_true_direct_still_fires(self):
        label, dev = m.ground_adjusted_verdict(-121.4, None)
        self.assertAlmostEqual(dev, 0.9)
        self.assertIn("Direct Match: Core Odin Axis Corridor", label)

    def test_downgrade_does_not_claim_direct(self):
        label, _ = m.ground_adjusted_verdict(-121.4, 0.1)
        self.assertNotIn("Direct Match", label)
        geo, adj, _ = m.verdict_codes(-121.4, 0.1)
        self.assertEqual((geo, adj), (m.DIRECT, m.GRID))

    def test_no_ground_data_is_plain_v1(self):
        for lon in (-121.4, -125.5, -30.5):
            fixed, dev = m.ground_adjusted_verdict(lon, None)
            plain, dev2 = m.evaluate_extended_grid_deviation(lon)
            self.assertEqual(fixed, plain)
            self.assertEqual(dev, dev2)

    def test_thor_axis_is_separate(self):
        both = m.axis_verdicts(-121.4, None)
        self.assertEqual(both["odin"]["geometric_code"], m.DIRECT)
        # Thor meridian pinned at +29.5 (Bob, 2026-12-04): Thor now
        # judges by default — the Odin-axis target is Ghost-far from
        # the Thor axis (deviation 150.9 degrees).
        self.assertIsNotNone(both["thor"])
        self.assertEqual(both["thor"]["geometric_code"], m.GHOST)
        self.assertAlmostEqual(both["thor"]["deviation"], 150.9)
        # A target on the pinned Thor axis earns its own Direct by
        # default while sitting Ghost-far from Odin; one inside the
        # 10-degree grid but outside the core earns Grid.
        on_thor = m.axis_verdicts(29.0, None)
        self.assertEqual(on_thor["thor"]["geometric_code"], m.DIRECT)
        self.assertEqual(on_thor["odin"]["geometric_code"], m.GHOST)
        grid_thor = m.axis_verdicts(20.0, None)
        self.assertEqual(grid_thor["thor"]["geometric_code"], m.GRID)
        # Explicit None still holds the Thor slot empty.
        self.assertIsNone(
            m.axis_verdicts(-121.4, None, thor_axis_meridian=None)["thor"])
        # Once a meridian is supplied, Thor judges on its own axis:
        # a target on the Odin axis is far off the Thor axis...
        both = m.axis_verdicts(-121.4, None, thor_axis_meridian=59.5)
        self.assertEqual(both["thor"]["geometric_code"], m.GHOST)
        self.assertEqual(both["odin"]["geometric_code"], m.DIRECT)
        # ...and a target on the Thor axis earns its own Direct
        # while sitting Ghost-far from Odin.
        other = m.axis_verdicts(59.0, None, thor_axis_meridian=59.5)
        self.assertEqual(other["thor"]["geometric_code"], m.DIRECT)
        self.assertEqual(other["odin"]["geometric_code"], m.GHOST)

    def test_prediction_verdict_code_matches_label(self):
        zone = m.predict_zone_release(
            "Far", -30.5, 58.9, 1e-6, 0, 0.5,
            telluric_mV_per_km=500.0, conductivity_S_per_m=0.05)
        self.assertNotEqual(zone["verdict_code"], m.DIRECT)
        self.assertNotIn("Direct Match", zone["verdict"])
        self.assertIn("Ghost", zone["geometric_verdict"])
        # Thor verdict rides along, judged off the pinned +29.5
        # meridian with the same ground step as the Odin call
        # (deviation 60.0 = Ghost geometry, ground-adjusted to Grid).
        expected_thor = m.axis_verdicts(
            -30.5, m.ground_absorption(500.0, 0.05))["thor"]["label"]
        self.assertEqual(zone["thor_verdict"], expected_thor)


class TestDemoCase(unittest.TestCase):
    def test_demo_numbers(self):
        lag = m.calculate_charging_speed(58.9)
        self.assertAlmostEqual(lag, 1450 / 58.9)
        verdict, dev = m.evaluate_extended_grid_deviation(-121.4)
        self.assertAlmostEqual(dev, 0.9)
        self.assertIn("Direct Match", verdict)
        anti_lat, anti_lon = m.calculate_antipodal_pair(40.2, -121.4)
        self.assertAlmostEqual(anti_lat, -40.2)
        self.assertAlmostEqual(anti_lon, 58.6)

    def test_demo_main_runs(self):
        here = os.path.dirname(os.path.abspath(__file__))
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run(
                [sys.executable, os.path.join(here, "odin_scpm.py")],
                capture_output=True, text=True, cwd=tmp, timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Direct Match: Core Odin Axis Corridor", proc.stdout)
        self.assertIn("24.62 minutes", proc.stdout)
        self.assertIn("40.2°S, 58.6°E", proc.stdout)


class TestTelluricReference(unittest.TestCase):
    """telluric_ref is a measured quiet-day value (finding F7, PR #14).

    SWPC Empirical EMTF 3D geoelectric field, CONUS median on two quiet
    reads (2026-12-08T20:27 1.83 mV/km, 2026-12-09T06:26 1.11 mV/km):
    about 1.5 mV/km. The old 100 mV/km was 30-100x the measured
    quiet range (1-6 mV/km).
    """

    def test_typical_ground_scores_one(self):
        self.assertAlmostEqual(m.ground_absorption(1.5, 0.01), 1.0)

    def test_measured_quiet_values(self):
        # California target grid point 2.9 mV/km, Midland 0.93 mV/km.
        self.assertAlmostEqual(m.ground_absorption(2.9, 0.01), 2.9 / 1.5)
        self.assertAlmostEqual(m.ground_absorption(0.93, 0.01), 0.62)

    def test_quiet_range_is_not_all_downgrade(self):
        # With the old 100 mV/km every quiet reading (1-6 mV/km) fell in
        # the < 0.25 downgrade band; now typical ground sits near 1.0.
        for e in (1.0, 1.5, 3.0, 6.0):
            self.assertGreaterEqual(m.ground_absorption(e, 0.01), 0.25)

    def test_reference_still_overridable(self):
        self.assertAlmostEqual(
            m.ground_absorption(100.0, 0.01, telluric_ref=100.0), 1.0)


class TestUnchangedRules(unittest.TestCase):
    def test_density_threshold(self):
        self.assertIsNone(m.calculate_charging_speed(9.99))
        self.assertIsNotNone(m.calculate_charging_speed(10.0))

    def test_hold_cap_42_days(self):
        self.assertEqual(m.capacitor_hold_days(0.001), 42.0)
        self.assertAlmostEqual(m.capacitor_hold_days(0.01), 42.0)
        self.assertAlmostEqual(m.capacitor_hold_days(0.02), 21.0)

    def test_polar_share(self):
        self.assertAlmostEqual(m.polar_absorption_share(0), 0.9)
        self.assertAlmostEqual(m.polar_absorption_share(9), 0.0)

    def test_flare_units(self):
        self.assertAlmostEqual(m.flare_charge_units(1e-6), 1.0)
        self.assertAlmostEqual(m.flare_charge_units(1.1e-5), 11.0)


if __name__ == "__main__":
    unittest.main()
