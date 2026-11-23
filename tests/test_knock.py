"""노크 검출 테스트. 실제 센서 대신 수식으로 만든 가짜 진동을 넣는다."""

import math
import unittest

from knock import KnockDetector, average, change, to_relative
from rhythm import recognize

BASELINE = (0.0, 0.0, 1.0)    # 평평하게 놓인 센서: z축에 중력 1 g
SAMPLE_MS = 5                 # 200 Hz
HIGH, LOW, DECAY_MS = 0.25, 0.08, 20.0


def ringing(t_ms, knock_times_ms, amplitude=1.0, decay_ms=12.0, period_ms=14.0):
    """두드릴 때마다 생기는, 흔들리면서 줄어드는 z축 진동."""
    z = 0.0
    for t0 in knock_times_ms:
        dt = t_ms - t0
        if dt >= 0:
            z += amplitude * math.exp(-dt / decay_ms) * math.cos(2 * math.pi * dt / period_ms)
    return z


def run_detector(knock_times_ms, duration_ms=3000, decay_ms=DECAY_MS, amplitude=1.0,
                 period_ms=14.0):
    detector = KnockDetector(BASELINE, HIGH, LOW, decay_ms)
    for t_ms in range(0, duration_ms, SAMPLE_MS):
        z = ringing(t_ms, knock_times_ms, amplitude, period_ms=period_ms)
        detector.update(t_ms, (0.0, 0.0, 1.0 + z))
    return detector.taps_ms


class Helpers(unittest.TestCase):
    def test_average(self):
        self.assertEqual(average([(0, 0, 1), (2, 4, 3)]), (1.0, 2.0, 2.0))

    def test_average_needs_samples(self):
        with self.assertRaises(ValueError):
            average([])

    def test_change_is_distance_from_baseline(self):
        self.assertEqual(change((0, 0, 1), (0, 0, 1)), 0.0)
        self.assertAlmostEqual(change((3, 4, 1), (0, 0, 1)), 5.0)

    def test_to_relative(self):
        self.assertEqual(to_relative([]), [])
        self.assertEqual(to_relative([412.3, 611.9, 1012.2, 1213.0]), [0, 200, 600, 801])

    def test_low_must_be_below_high(self):
        with self.assertRaises(ValueError):
            KnockDetector(BASELINE, 0.1, 0.1)


class Counting(unittest.TestCase):
    def test_still_is_zero(self):
        self.assertEqual(run_detector([]), [])

    def test_small_noise_is_zero(self):
        # 임계값보다 작은 흔들림은 세지 않는다
        self.assertEqual(run_detector([500], amplitude=0.2), [])

    def test_one_knock_counts_once(self):
        self.assertEqual(len(run_detector([500])), 1)

    def test_hard_knock_counts_once(self):
        self.assertEqual(len(run_detector([500], amplitude=4.0)), 1)

    def test_two_fast_knocks_count_twice(self):
        self.assertEqual(len(run_detector([500, 650])), 2)

    def test_ringing_double_counts_without_envelope(self):
        # 진동 주기가 20 ms면 5 ms 뒤 샘플이 마침 0을 지나는 순간에 걸린다.
        # 포락선(decay_ms)을 끄면 그 순간 '낮은 임계값 아래'로 보고 다시 세어서
        # 노크 한 번이 여러 번이 된다. 포락선을 켜면 한 번으로 센다.
        zero_crossing = dict(amplitude=4.0, period_ms=20.0)
        self.assertGreater(len(run_detector([500], decay_ms=0.0, **zero_crossing)), 1)
        self.assertEqual(len(run_detector([500], decay_ms=DECAY_MS, **zero_crossing)), 1)

    def test_knock_time_is_first_crossing(self):
        taps = run_detector([500])
        self.assertTrue(500 <= taps[0] <= 500 + SAMPLE_MS)


class EndToEnd(unittest.TestCase):
    """가짜 진동 → 노크 검출 → 리듬 판정."""

    def test_registered_rhythm_opens(self):
        taps = to_relative(run_detector([400, 600, 1000, 1200]))
        self.assertEqual(len(taps), 4)
        self.assertTrue(recognize(taps))

    def test_even_rhythm_locks(self):
        taps = to_relative(run_detector([400, 700, 1000, 1300]))
        self.assertEqual(len(taps), 4)
        self.assertFalse(recognize(taps))

    def test_three_knocks_lock(self):
        self.assertFalse(recognize(to_relative(run_detector([400, 600, 1000]))))


if __name__ == "__main__":
    unittest.main()
