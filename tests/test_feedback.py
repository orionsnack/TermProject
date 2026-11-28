"""LCD 피드백 문구 테스트. LCD 없이 PC에서 실행된다."""

import random
import unittest

from feedback import LCD_WIDTH, feedback_line, lcd_lines, rhythm_line
from rhythm import recognize


def taps_from_gaps(*gaps):
    taps = [0]
    for gap in gaps:
        taps.append(taps[-1] + gap)
    return taps


class Picture(unittest.TestCase):
    """윗줄: 한 박이 3칸인 리듬 그림."""

    def test_exact_rhythm(self):
        self.assertEqual(rhythm_line(taps_from_gaps(200, 400, 200)), "X--X-----X--X")

    def test_tempo_does_not_change_picture(self):
        self.assertEqual(rhythm_line(taps_from_gaps(320, 640, 320)), "X--X-----X--X")

    def test_even_spacing_looks_shorter(self):
        self.assertEqual(rhythm_line(taps_from_gaps(207, 238, 252)), "X--X--X--X")

    def test_long_middle_looks_longer(self):
        self.assertEqual(rhythm_line(taps_from_gaps(200, 520, 200)), "X--X-------X--X")

    def test_too_long_is_cut_with_marker(self):
        line = rhythm_line(taps_from_gaps(100, 900, 100))
        self.assertEqual(line, "X--X----------->")
        self.assertEqual(len(line), LCD_WIDTH)

    def test_close_knocks_do_not_overlap(self):
        # 첫 간격이 아주 짧아도 X 네 개가 모두 보여야 한다
        self.assertEqual(rhythm_line(taps_from_gaps(10, 400, 390)).count("X"), 4)


class Message(unittest.TestCase):
    """아랫줄: 통과 여부와 가장 많이 어긋난 간격."""

    def test_perfect(self):
        self.assertEqual(feedback_line(taps_from_gaps(200, 400, 200)), "PASS  PERFECT")

    def test_pass_shows_margin(self):
        # 실제 장치에서 열렸던 시도: 가운데가 두 박보다 14.8 % 짧음
        self.assertEqual(feedback_line([0, 483, 1324, 1828]), "PASS  MID -15%")

    def test_middle_short(self):
        # 실제 장치에서 잠겼던 시도: 같은 간격으로 네 번
        self.assertEqual(feedback_line([0, 207, 445, 697]), "MID 48% SHORT")
        self.assertEqual(feedback_line(taps_from_gaps(180, 300, 220)), "MID 25% SHORT")

    def test_middle_long(self):
        self.assertEqual(feedback_line(taps_from_gaps(200, 520, 200)), "MID 30% LONG")

    def test_first_longer_than_last(self):
        self.assertEqual(feedback_line(taps_from_gaps(310, 500, 190)), "1ST 24% LONG")

    def test_last_longer_than_first(self):
        self.assertEqual(feedback_line(taps_from_gaps(190, 500, 310)), "3RD 24% LONG")

    def test_boundary_pass_shows_20(self):
        self.assertEqual(feedback_line(taps_from_gaps(200, 320, 200)), "PASS  MID -20%")
        self.assertEqual(feedback_line(taps_from_gaps(200, 480, 200)), "PASS  MID +20%")
        self.assertEqual(feedback_line(taps_from_gaps(300, 500, 200)), "PASS  1ST +20%")

    def test_just_outside_never_shows_20(self):
        # 20.25 % 벗어남. 반올림하면 20이지만 잠김이므로 21로 보여 준다
        self.assertEqual(feedback_line(taps_from_gaps(200, 319, 200)), "MID 21% SHORT")
        self.assertEqual(feedback_line(taps_from_gaps(200, 481, 200)), "MID 21% LONG")


class WrongCount(unittest.TestCase):
    def test_no_knock(self):
        self.assertEqual(lcd_lines([]), ("LOCKED", "0 KNOCKS NEED 4"))
        self.assertEqual(lcd_lines(None), ("LOCKED", "0 KNOCKS NEED 4"))

    def test_one_knock(self):
        self.assertEqual(lcd_lines([0]), ("LOCKED", "1 KNOCK NEED 4"))

    def test_three_and_five(self):
        self.assertEqual(lcd_lines([0, 200, 600]), ("LOCKED", "3 KNOCKS NEED 4"))
        self.assertEqual(lcd_lines([0, 200, 600, 800, 1000]), ("LOCKED", "5 KNOCKS NEED 4"))

    def test_bad_order(self):
        self.assertEqual(lcd_lines([0, 200, 200, 800]), ("LOCKED", "BAD TIME ORDER"))
        self.assertEqual(lcd_lines([0, 600, 200, 800]), ("LOCKED", "BAD TIME ORDER"))


class AlwaysConsistent(unittest.TestCase):
    """아무 입력이나 넣어도 화면 폭을 넘지 않고, 문구가 실제 판정과 어긋나지 않는다."""

    def test_random_inputs(self):
        rng = random.Random(2026)
        for _ in range(5000):
            taps = taps_from_gaps(*(rng.randint(1, 1500) for _ in range(3)))
            line1, line2 = lcd_lines(taps)
            self.assertLessEqual(len(line1), LCD_WIDTH, msg=taps)
            self.assertLessEqual(len(line2), LCD_WIDTH, msg=taps)
            self.assertEqual(line2.startswith("PASS"), recognize(taps), msg=taps)
            self.assertTrue(line1.isascii() and line2.isascii(), msg=taps)

    def test_fail_never_reports_within_tolerance(self):
        rng = random.Random(7)
        for _ in range(5000):
            taps = taps_from_gaps(*(rng.randint(100, 600) for _ in range(3)))
            if recognize(taps):
                continue
            percent = int(feedback_line(taps).split()[1].rstrip("%"))
            self.assertGreater(percent, 20, msg=taps)


if __name__ == "__main__":
    unittest.main()
