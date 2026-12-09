"""Fixed-rate monitor ticks: slots on a fixed epoch grid, never drifting, skipping overruns."""
import unittest

import odin_monitor


class FakeClock:
    def __init__(self, start):
        self.now = float(start)
        self.sleeps = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        assert seconds >= 0, seconds
        self.sleeps.append(seconds)
        self.now += seconds


def scripted_tick(clock, durations, started, fail_at=()):
    """A tick that records its start time and takes the next scripted duration."""
    durations = list(durations)

    def tick():
        started.append(clock.now)
        clock.now += durations.pop(0)
        if len(started) in fail_at:
            raise RuntimeError("feed down")
    return tick


class NextSlotTests(unittest.TestCase):
    def test_slots_lie_on_the_epoch_grid(self):
        self.assertEqual(odin_monitor.next_slot(1000.0, 300), 1200.0)
        self.assertEqual(odin_monitor.next_slot(1199.9, 300), 1200.0)
        self.assertEqual(odin_monitor.next_slot(0.5, 300), 300.0)

    def test_a_time_on_a_slot_waits_for_the_following_slot(self):
        self.assertEqual(odin_monitor.next_slot(1200.0, 300), 1500.0)

    def test_custom_epoch(self):
        self.assertEqual(odin_monitor.next_slot(1000.0, 300, epoch=50.0), 1250.0)


class FixedRateTests(unittest.TestCase):
    def run_ticks(self, start, durations, count, fail_at=()):
        clock, started, lines = FakeClock(start), [], []
        tick = scripted_tick(clock, durations, started, fail_at)
        odin_monitor.run_fixed_rate(tick, 300, clock=clock.time, sleep=clock.sleep,
                                    max_ticks=count, log=lines.append)
        return started, lines

    def test_ticks_start_on_five_minute_slots_without_drift(self):
        # The old loop slept 300 s after the work, so 40 s ticks drifted to 1000, 1340, 1680 ...
        started, _ = self.run_ticks(1000.0, [40] * 4, 4)
        self.assertEqual(started, [1000.0, 1200.0, 1500.0, 1800.0])

    def test_an_overrun_skips_to_the_next_free_slot(self):
        started, lines = self.run_ticks(1000.0, [10, 700, 10, 10], 4)
        self.assertEqual(started, [1000.0, 1200.0, 2100.0, 2400.0])
        self.assertTrue(any("skipped 2 slot" in line for line in lines), lines)

    def test_a_failed_tick_keeps_the_schedule(self):
        started, lines = self.run_ticks(1000.0, [5, 5, 5], 3, fail_at=(2,))
        self.assertEqual(started, [1000.0, 1200.0, 1500.0])
        self.assertTrue(any("tick failed: feed down" in line for line in lines), lines)

    def test_monitor_serve_uses_the_fixed_rate_loop(self):
        calls = []
        original = odin_monitor.run_fixed_rate
        odin_monitor.run_fixed_rate = lambda tick, interval, **kw: calls.append((tick, interval))
        try:
            monitor = odin_monitor.Monitor.__new__(odin_monitor.Monitor)
            monitor.serve(300)
        finally:
            odin_monitor.run_fixed_rate = original
        self.assertEqual(calls, [(monitor.tick, 300)])


if __name__ == "__main__":
    unittest.main()
