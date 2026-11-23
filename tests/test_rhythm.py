"""recognize() 테스트. PC에서 실행: python3 -m unittest -v"""

import unittest

from rhythm import beat_ms, intervals, recognize


def taps_from_gaps(*gaps):
    """간격 세 개 → 첫 노크가 0인 시각 리스트."""
    taps = [0]
    for gap in gaps:
        taps.append(taps[-1] + gap)
    return taps


class ExampleTable(unittest.TestCase):
    """과제 안내 페이지의 예시 표."""

    def test_row1_open(self):
        self.assertTrue(recognize([0, 180, 575, 795]))

    def test_row2_middle_too_short(self):
        self.assertFalse(recognize(taps_from_gaps(180, 300, 220)))

    def test_row3_slower_tempo_open(self):
        self.assertTrue(recognize(taps_from_gaps(320, 640, 320)))

    def test_worked_example_numbers(self):
        gaps = intervals([0, 180, 575, 795])
        self.assertEqual(gaps, [180, 395, 220])
        self.assertEqual(beat_ms(gaps), 200)


class InvalidInput(unittest.TestCase):
    """빈 입력, 잘못된 횟수, 중복·역순 시각은 모두 잠김."""

    def test_empty(self):
        self.assertFalse(recognize([]))

    def test_none(self):
        self.assertFalse(recognize(None))

    def test_wrong_count(self):
        self.assertFalse(recognize([0]))
        self.assertFalse(recognize([0, 200]))
        self.assertFalse(recognize([0, 200, 600]))
        self.assertFalse(recognize([0, 200, 600, 800, 1000]))

    def test_five_taps_with_good_prefix(self):
        # 앞의 네 번이 맞아도 한 번 더 두드리면 잠김
        self.assertFalse(recognize([0, 200, 600, 800, 2000]))

    def test_duplicate_time(self):
        self.assertFalse(recognize([0, 200, 200, 800]))
        self.assertFalse(recognize([0, 0, 400, 600]))

    def test_reversed_time(self):
        self.assertFalse(recognize([0, 600, 200, 800]))
        self.assertFalse(recognize([800, 600, 200, 0]))

    def test_not_numbers(self):
        self.assertFalse(recognize(["0", "200", "600", "800"]))
        self.assertFalse(recognize([0, 200, None, 800]))


class Boundary(unittest.TestCase):
    """±20 % 경계값은 포함, 1 ms라도 벗어나면 잠김."""

    def test_first_last_exactly_on_boundary(self):
        # 한 박 200 → 첫·마지막 허용 범위 160~240
        self.assertTrue(recognize(taps_from_gaps(160, 400, 240)))
        self.assertTrue(recognize(taps_from_gaps(240, 400, 160)))

    def test_first_last_just_outside(self):
        self.assertFalse(recognize(taps_from_gaps(159, 400, 241)))
        self.assertFalse(recognize(taps_from_gaps(241, 400, 159)))

    def test_middle_exactly_on_boundary(self):
        # 한 박 200 → 가운데 허용 범위 320~480
        self.assertTrue(recognize(taps_from_gaps(200, 320, 200)))
        self.assertTrue(recognize(taps_from_gaps(200, 480, 200)))

    def test_middle_just_outside(self):
        self.assertFalse(recognize(taps_from_gaps(200, 319, 200)))
        self.assertFalse(recognize(taps_from_gaps(200, 481, 200)))

    def test_half_millisecond_beat(self):
        # 첫 간격 + 마지막 간격이 홀수면 한 박이 x.5가 된다 (여기선 62.5)
        # 가운데 목표 125 → 허용 범위 100~150
        self.assertTrue(recognize(taps_from_gaps(62, 100, 63)))
        self.assertTrue(recognize(taps_from_gaps(62, 150, 63)))
        self.assertFalse(recognize(taps_from_gaps(62, 99, 63)))
        self.assertFalse(recognize(taps_from_gaps(62, 151, 63)))

    def test_matches_definition_for_many_inputs(self):
        # 정의를 분수로 그대로 계산한 결과와 전부 같은지 확인
        from fractions import Fraction
        for first in range(100, 300, 7):
            for last in range(100, 300, 11):
                beat = Fraction(first + last, 2)
                for middle in range(150, 700, 13):
                    expected = all(
                        abs(gap - target) <= target * Fraction(20, 100)
                        for gap, target in ((first, beat), (middle, 2 * beat), (last, beat)))
                    self.assertEqual(recognize(taps_from_gaps(first, middle, last)), expected,
                                     msg=f"{first}·{middle}·{last}")


class Tempo(unittest.TestCase):
    """빠르기가 달라도 비율이 한 박 - 두 박 - 한 박이면 열림."""

    def test_fast_and_slow(self):
        self.assertTrue(recognize(taps_from_gaps(100, 200, 100)))
        self.assertTrue(recognize(taps_from_gaps(500, 1000, 500)))

    def test_even_spacing_is_locked(self):
        self.assertFalse(recognize(taps_from_gaps(200, 200, 200)))

    def test_long_short_long_is_locked(self):
        self.assertFalse(recognize(taps_from_gaps(400, 200, 400)))

    def test_first_tap_not_zero(self):
        # 간격만 쓰기 때문에 첫 시각이 0이 아니어도 결과는 같다
        self.assertTrue(recognize([100, 280, 675, 895]))


if __name__ == "__main__":
    unittest.main()
