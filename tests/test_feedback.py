"""LCD 피드백 문구 테스트. LCD 없이 PC에서 실행된다."""

import random
import unittest

from feedback import (LCD_PIXELS, LCD_WIDTH, TARGET_PIXELS, feedback_line, fine_picture,
                      lcd_lines, lcd_screen, pixel_positions, pixel_text, rhythm_line)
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


def draw(line, glyphs):
    """픽셀 그림을 다시 풀어서 (목표 표시가 있는 픽셀들, 노크 막대가 있는 픽셀들)을 돌려준다."""
    targets, ticks = [], []
    for column, char in enumerate(line):
        if ord(char) >= 8:
            continue                      # > 같은 보통 글자
        rows = glyphs[ord(char)]
        for pixel in range(5):
            bit = 0b10000 >> pixel
            if rows[0] & bit:
                targets.append(column * 5 + pixel)
            if rows[3] & bit:
                ticks.append(column * 5 + pixel)
    return targets, ticks


class PixelPicture(unittest.TestCase):
    """윗줄을 픽셀로 그리기: 한 박이 15픽셀."""

    def test_target_pixels(self):
        self.assertEqual(TARGET_PIXELS, (0, 15, 45, 60))

    def test_exact_rhythm_sits_on_targets(self):
        self.assertEqual(pixel_positions(taps_from_gaps(200, 400, 200)), [0, 15, 45, 60])
        self.assertEqual(pixel_positions(taps_from_gaps(320, 640, 320)), [0, 15, 45, 60])

    def test_real_attempts(self):
        # 열림(가운데 15 % 짧음)과 잠김(같은 간격)
        self.assertEqual(pixel_positions([0, 483, 1324, 1828]), [0, 15, 40, 56])
        self.assertEqual(pixel_positions([0, 207, 445, 697]), [0, 14, 29, 46])

    def test_finer_than_text_picture(self):
        # 가운데가 10 % 짧은 것과 20 % 짧은 것은 글자 그림에서는 같지만 픽셀 그림에서는 다르다
        ten, twenty = taps_from_gaps(200, 360, 200), taps_from_gaps(200, 320, 200)
        self.assertEqual(rhythm_line(ten), rhythm_line(twenty))
        self.assertNotEqual(pixel_positions(ten), pixel_positions(twenty))

    def test_drawing_matches_positions(self):
        for taps in ([0, 200, 600, 800], [0, 483, 1324, 1828], [0, 207, 445, 697],
                     [0, 310, 810, 1000], [0, 200, 720, 920]):
            line, glyphs = fine_picture(taps)
            targets, ticks = draw(line, glyphs)
            self.assertEqual(len(line), LCD_WIDTH)
            self.assertEqual(targets, list(TARGET_PIXELS))
            self.assertEqual(ticks, pixel_positions(taps))

    def test_every_cell_has_floor_line(self):
        line, glyphs = fine_picture([0, 200, 600, 800])
        self.assertTrue(all(glyphs[ord(char)][7] == 0b11111 for char in line))

    def test_off_screen_knock_shows_marker(self):
        line, glyphs = fine_picture(taps_from_gaps(100, 900, 100))
        self.assertEqual(line[-1], ">")
        _, ticks = draw(line, glyphs)
        self.assertEqual(ticks, [0, 15])          # 화면 안에 들어온 두 번만 그려진다

    def test_never_needs_more_than_eight_glyphs(self):
        rng = random.Random(11)
        for _ in range(5000):
            taps = taps_from_gaps(*(rng.randint(1, 1500) for _ in range(3)))
            line, glyphs = fine_picture(taps)
            self.assertLessEqual(len(glyphs), 8, msg=taps)
            self.assertEqual(len(line), LCD_WIDTH, msg=taps)
            _, ticks = draw(line, glyphs)
            self.assertEqual(ticks, [p for p in pixel_positions(taps) if p < LCD_PIXELS
                                     and not (line[-1] == ">" and p >= LCD_PIXELS - 5)], msg=taps)

    def test_screen_switch(self):
        taps = [0, 207, 445, 697]
        self.assertEqual(lcd_screen(taps, fine=False), ("X--X--X--X", "FAIL  MID -48%", []))
        line1, line2, glyphs = lcd_screen(taps, fine=True)
        self.assertEqual((line1, glyphs), fine_picture(taps))
        self.assertEqual(line2, "FAIL  MID -48%")

    def test_wrong_count_has_no_picture(self):
        self.assertEqual(lcd_screen([0, 200, 600], fine=True), ("FAIL", "3 KNOCKS NEED 4", []))
        self.assertEqual(lcd_screen(None, fine=True), ("FAIL", "0 KNOCKS NEED 4", []))

    def test_pixel_text(self):
        self.assertEqual(pixel_text([0, 483, 1324, 1828]), "0, 15, 40, 56 (목표 0, 15, 45, 60)")
        self.assertEqual(pixel_text([0, 200, 600]), "")
        self.assertEqual(pixel_text(None), "")


class Message(unittest.TestCase):
    """아랫줄: 통과 여부와 가장 많이 어긋난 간격."""

    def test_perfect(self):
        self.assertEqual(feedback_line(taps_from_gaps(200, 400, 200)), "PASS  PERFECT")

    def test_pass_shows_margin(self):
        # 실제 장치에서 열렸던 시도: 가운데가 두 박보다 14.8 % 짧음
        self.assertEqual(feedback_line([0, 483, 1324, 1828]), "PASS  MID -15%")

    def test_middle_short(self):
        # 실제 장치에서 잠겼던 시도: 같은 간격으로 네 번
        self.assertEqual(feedback_line([0, 207, 445, 697]), "FAIL  MID -48%")
        self.assertEqual(feedback_line(taps_from_gaps(180, 300, 220)), "FAIL  MID -25%")

    def test_middle_long(self):
        self.assertEqual(feedback_line(taps_from_gaps(200, 520, 200)), "FAIL  MID +30%")

    def test_first_longer_than_last(self):
        self.assertEqual(feedback_line(taps_from_gaps(310, 500, 190)), "FAIL  1ST +24%")

    def test_last_longer_than_first(self):
        self.assertEqual(feedback_line(taps_from_gaps(190, 500, 310)), "FAIL  3RD +24%")

    def test_boundary_pass_shows_20(self):
        self.assertEqual(feedback_line(taps_from_gaps(200, 320, 200)), "PASS  MID -20%")
        self.assertEqual(feedback_line(taps_from_gaps(200, 480, 200)), "PASS  MID +20%")
        self.assertEqual(feedback_line(taps_from_gaps(300, 500, 200)), "PASS  1ST +20%")

    def test_just_outside_never_shows_20(self):
        # 20.25 % 벗어남. 반올림하면 20이지만 잠김이므로 21로 보여 준다
        self.assertEqual(feedback_line(taps_from_gaps(200, 319, 200)), "FAIL  MID -21%")
        self.assertEqual(feedback_line(taps_from_gaps(200, 481, 200)), "FAIL  MID +21%")


class WrongCount(unittest.TestCase):
    def test_no_knock(self):
        self.assertEqual(lcd_lines([]), ("FAIL", "0 KNOCKS NEED 4"))
        self.assertEqual(lcd_lines(None), ("FAIL", "0 KNOCKS NEED 4"))

    def test_one_knock(self):
        self.assertEqual(lcd_lines([0]), ("FAIL", "1 KNOCK NEED 4"))

    def test_three_and_five(self):
        self.assertEqual(lcd_lines([0, 200, 600]), ("FAIL", "3 KNOCKS NEED 4"))
        self.assertEqual(lcd_lines([0, 200, 600, 800, 1000]), ("FAIL", "5 KNOCKS NEED 4"))

    def test_bad_order(self):
        self.assertEqual(lcd_lines([0, 200, 200, 800]), ("FAIL", "BAD TIME ORDER"))
        self.assertEqual(lcd_lines([0, 600, 200, 800]), ("FAIL", "BAD TIME ORDER"))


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
            self.assertEqual(line2.startswith("FAIL"), not recognize(taps), msg=taps)
            self.assertTrue(line1.isascii() and line2.isascii(), msg=taps)

    def test_fail_never_reports_within_tolerance(self):
        rng = random.Random(7)
        for _ in range(5000):
            taps = taps_from_gaps(*(rng.randint(100, 600) for _ in range(3)))
            if recognize(taps):
                continue
            verdict, _, amount = feedback_line(taps).split()
            self.assertEqual(verdict, "FAIL", msg=taps)
            self.assertGreater(int(amount.strip("+-%")), 20, msg=taps)


if __name__ == "__main__":
    unittest.main()
