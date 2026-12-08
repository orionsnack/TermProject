"""실험 모드 테스트: 계획, 집계, 보고서 표, 그리고 가짜 장치로 처음부터 끝까지."""

import csv
import os
import tempfile
import threading
import time
import unittest
from unittest import mock

import config
import experiment
from experiment import make_plan, report_markdown, summarize, trials
from tests.test_device import FakeLcd, FakeSensor

try:
    from gpiozero import LED, Button, Device
    from gpiozero.pins.mock import MockFactory
except ImportError:
    Device = None

REGISTERED = [0, 200, 600, 800]
EVEN = [0, 200, 400, 600]
FIVE = [0, 200, 600, 800, 1000]
NOW = experiment.datetime(2026, 12, 1, 14, 0)


class Plan(unittest.TestCase):
    def test_errors_plan_counts(self):
        plan = make_plan("errors", 10)
        self.assertEqual([(b.note, b.expected, b.count) for b in plan],
                         [("등록 리듬", "open", 10), ("같은 간격", "lock", 5),
                          ("노크 5회", "lock", 5)])

    def test_empty_block_is_dropped(self):
        self.assertEqual([b.note for b in make_plan("errors", 1)], ["등록 리듬", "같은 간격"])

    def test_other_rhythms_add_up_to_n(self):
        for n in range(1, 30):
            plan = make_plan("errors", n)
            self.assertEqual(sum(b.count for b in plan if b.expected == "lock"), n)

    def test_feedback_plan(self):
        plan = make_plan("feedback", 8)
        self.assertEqual([(b.note, b.feedback, b.count) for b in plan],
                         [("피드백 없음", False, 8), ("피드백 있음", True, 8)])

    def test_lcd_labels_fit(self):
        for name in ("errors", "feedback"):
            for number, block, _ in trials(make_plan(name, 50)):
                self.assertLessEqual(len(experiment.lcd_prompt(number, 150, block)[0]), 16)

    def test_trials_numbering(self):
        plan = make_plan("errors", 2)
        self.assertEqual([(n, b.note, i) for n, b, i in trials(plan)],
                         [(1, "등록 리듬", 1), (2, "등록 리듬", 2),
                          (3, "같은 간격", 1), (4, "노크 5회", 1)])


class Summary(unittest.TestCase):
    def setUp(self):
        self.plan = make_plan("errors", 4)
        reg, even, five = self.plan
        self.results = [
            (reg, REGISTERED, True), (reg, REGISTERED, True), (reg, [0, 150, 600, 800], False),
            (reg, REGISTERED, True),
            (even, EVEN, False), (even, [0, 190, 560, 770], True),
            (five, FIVE, False), (five, FIVE, False),
        ]

    def test_rates(self):
        summary = summarize(self.plan, self.results)
        self.assertEqual(summary["rejection"], (1, 4))
        self.assertEqual(summary["false_accept"], (1, 4))
        self.assertEqual([(r["tries"], r["opened"], r["locked"]) for r in summary["rows"]],
                         [(4, 3, 1), (2, 1, 1), (2, 0, 2)])

    def test_unexpected_attempts(self):
        summary = summarize(self.plan, self.results)
        self.assertEqual([(b.note, taps) for b, taps in summary["unexpected"]],
                         [("등록 리듬", [0, 150, 600, 800]), ("같은 간격", [0, 190, 560, 770])])

    def test_markdown_has_numbers_and_formula(self):
        summary = summarize(self.plan, self.results)
        text = report_markdown("errors", self.plan, summary, NOW, NOW, True)
        self.assertIn("| 등록 리듬 | 4 | 3 | 1 |", text)
        self.assertIn("1 ÷ 4 × 100 = **25.0%**", text)
        self.assertIn("예상과 다르게 판정된 시도", text)
        self.assertIn("150", text)                      # 예상과 다른 시도의 간격이 들어 있다
        self.assertIn(f"높음 {config.THRESHOLD_HIGH_G} g", text)
        self.assertNotIn("중간에 멈춘", text)

    def test_markdown_when_everything_expected(self):
        plan = make_plan("errors", 1)
        results = [(plan[0], REGISTERED, True), (plan[1], EVEN, False)]
        text = report_markdown("errors", plan, summarize(plan, results), NOW, NOW, True)
        self.assertIn("개발 중 발견하고 해결한 문제로 대신", text)

    def test_markdown_partial_run(self):
        plan = make_plan("errors", 3)
        results = [(plan[0], REGISTERED, True)]
        text = report_markdown("errors", plan, summarize(plan, results), NOW, NOW, False)
        self.assertIn("중간에 멈춘", text)
        self.assertIn("0 ÷ 0 × 100 = **시도 없음**", text)

    def test_feedback_markdown(self):
        plan = make_plan("feedback", 2)
        results = [(plan[0], REGISTERED, False), (plan[0], REGISTERED, True),
                   (plan[1], REGISTERED, True), (plan[1], REGISTERED, True)]
        text = report_markdown("feedback", plan, summarize(plan, results), NOW, NOW, True)
        self.assertIn("피드백 없음 거부율 = 1 ÷ 2 × 100 = **50.0%**", text)
        self.assertIn("피드백 있음 거부율 = 0 ÷ 2 × 100 = **0.0%**", text)
        self.assertIn("순서 효과", text)


@unittest.skipIf(Device is None, "gpiozero가 설치되어 있지 않음")
class EndToEnd(unittest.TestCase):
    """가짜 센서와 모의 핀으로 실험 한 번을 처음부터 끝까지 돌린다."""

    def setUp(self):
        Device.pin_factory = MockFactory()
        self.leds = {"red": LED(config.PIN_LED_RED), "yellow": LED(config.PIN_LED_YELLOW),
                     "green": LED(config.PIN_LED_GREEN)}
        self.button = Button(config.PIN_BUTTON, pull_up=True)
        self.sensor = FakeSensor()
        self.lcd = FakeLcd()

    def tearDown(self):
        for led in self.leds.values():
            led.close()
        self.button.close()

    def press(self, knock_times_ms, window_s, hold_s):
        self.sensor.knock_times_ms = knock_times_ms
        self.sensor.pressed_at = time.monotonic()
        self.button.pin.drive_low()
        time.sleep(0.05)
        self.button.pin.drive_high()
        time.sleep(window_s + hold_s + 0.15)

    def run_plan(self, plan_name, n, knocks):
        plan = make_plan(plan_name, n)
        window_s, hold_s = 1.5, 0.1
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(config, "WINDOW_S", window_s), \
                mock.patch.object(config, "BASELINE_S", 0.1), \
                mock.patch.object(experiment, "RESULT_HOLD_S", hold_s):
            out_base = os.path.join(folder, "exp")

            def user():
                time.sleep(0.4)
                for k in knocks:
                    self.press(k, window_s, hold_s)

            thread = threading.Thread(target=user)
            thread.start()
            summary = experiment.run_experiment(self.sensor, self.button, self.leds, plan,
                                                plan_name, out_base, self.lcd)
            thread.join()
            with open(out_base + ".csv", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            with open(out_base + ".md", encoding="utf-8") as f:
                markdown = f.read()
        return plan, summary, rows, markdown

    def test_errors_plan(self):
        # 시점은 버튼 기준 ms. 등록 리듬 2번 → 같은 간격 → 노크 5회 순서로 친다.
        # 두 번째 등록 리듬은 일부러 같은 간격으로 쳐서 '예상과 다름'을 만든다.
        plan, summary, rows, markdown = self.run_plan("errors", 2, [
            [300, 500, 900, 1100], [300, 550, 800, 1050],
            [300, 550, 800, 1050], [250, 450, 850, 1050, 1250]])

        self.assertEqual([(r["expected"], r["note"], r["result"]) for r in rows],
                         [("open", "등록 리듬", "open"), ("open", "등록 리듬", "lock"),
                          ("lock", "같은 간격", "lock"), ("lock", "노크 5회", "lock")])
        self.assertEqual(len(rows[3]["taps_ms"].split()), 5)
        self.assertEqual(summary["rejection"], (1, 2))
        self.assertEqual(summary["false_accept"], (0, 2))
        self.assertIn("1 ÷ 2 × 100 = **50.0%**", markdown)
        self.assertIn("0 ÷ 2 × 100 = **0.0%**", markdown)
        self.assertEqual(len(summary["unexpected"]), 1)

        prompts = [text for _, action, text in self.lcd.calls if action == "show"]
        self.assertIn(("1/4 REGISTERED", "PRESS BUTTON"), prompts)
        self.assertIn(("3/4 EVEN GAPS", "PRESS BUTTON"), prompts)
        self.assertIn(("4/4 5 KNOCKS", "PRESS BUTTON"), prompts)
        self.assertEqual(prompts[-1], ("EXPERIMENT DONE", "4/4 TRIALS"))

    def test_feedback_plan_hides_hint(self):
        _, _, rows, _ = self.run_plan("feedback", 1, [[300, 500, 900, 1100], [300, 500, 900, 1100]])
        self.assertEqual([r["note"] for r in rows], ["피드백 없음", "피드백 있음"])
        shows = [text for _, action, text in self.lcd.calls if action == "show"]
        first = shows.index(("1/2 NO HINT", "PRESS BUTTON"))
        second = shows.index(("2/2 WITH HINT", "PRESS BUTTON"))
        self.assertEqual(shows[first + 1], ("RESULT ON LED", ""))           # 피드백 없음: 결과만
        self.assertTrue(shows[second + 1][1].startswith("PASS"))           # 피드백 있음: 문구


if __name__ == "__main__":
    unittest.main()
