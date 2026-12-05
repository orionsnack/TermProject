"""장치 전체 동작 테스트: 가짜 센서 + gpiozero의 모의(mock) 핀.

실제 시간으로 돌기 때문에 몇 초 걸린다. gpiozero가 없으면 건너뛴다.
"""

import os
import tempfile
import threading
import time
import unittest
from unittest import mock

import config
import main
from tests.test_knock import ringing

try:
    from gpiozero import LED, Button, Device
    from gpiozero.pins.mock import MockFactory
except ImportError:
    Device = None


class FakeLcd:
    """화면에 쓴 내용과 쓴 시각을 기록만 하는 LCD."""

    def __init__(self):
        self.calls = []     # (시각, 동작, 내용)

    def show(self, line1, line2=""):
        self.calls.append((time.monotonic(), "show", (line1, line2)))

    def message(self, text):
        self.calls.append((time.monotonic(), "message", text))

    def define_glyph(self, number, rows):
        self.calls.append((time.monotonic(), "glyph", number))

    def clear(self):
        self.calls.append((time.monotonic(), "clear", None))


class FakeSensor:
    """버튼을 누른 시각을 기준으로 정해진 때에 진동을 내는 센서."""

    def __init__(self):
        self.pressed_at = None
        self.knock_times_ms = []

    def read_g(self):
        if self.pressed_at is None:
            return (0.0, 0.0, 1.0)
        t_ms = (time.monotonic() - self.pressed_at) * 1000
        return (0.0, 0.0, 1.0 + ringing(t_ms, self.knock_times_ms))


@unittest.skipIf(Device is None, "gpiozero가 설치되어 있지 않음")
class DeviceFlow(unittest.TestCase):
    def setUp(self):
        Device.pin_factory = MockFactory()
        self.leds = {"red": LED(config.PIN_LED_RED),
                     "yellow": LED(config.PIN_LED_YELLOW),
                     "green": LED(config.PIN_LED_GREEN)}
        self.button = Button(config.PIN_BUTTON, pull_up=True)
        self.sensor = FakeSensor()
        self.lcd = FakeLcd()
        self.presses = []  # 버튼을 누른 시각
        self.seen = []    # (설명, 켜진 LED 이름들)

    def tearDown(self):
        for led in self.leds.values():
            led.close()
        self.button.close()

    def lit(self):
        return sorted(name for name, led in self.leds.items() if led.is_lit)

    def press(self, knock_times_ms):
        """버튼을 눌렀다 놓고, 입력 중과 판정 뒤의 LED 상태를 기록한다."""
        self.seen.append(("대기", self.lit()))
        self.sensor.knock_times_ms = knock_times_ms
        self.sensor.pressed_at = time.monotonic()
        self.presses.append(self.sensor.pressed_at)
        self.button.pin.drive_low()       # 누름 (풀업이라 LOW가 눌린 상태)
        time.sleep(0.1)
        self.button.pin.drive_high()      # 놓음
        time.sleep(1.15)
        self.button.pin.drive_low()       # 노크를 다 친 뒤, 입력 시간 안에 한 번 더 눌러도
        time.sleep(0.05)                  # 새 시도가 시작되지 않아야 한다
        self.button.pin.drive_high()
        self.seen.append(("입력 중", self.lit()))
        time.sleep(config.WINDOW_S + 0.2)
        self.seen.append(("판정 후", self.lit()))

    def test_open_then_lock_without_restart(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(config, "WINDOW_S", 1.5), \
                mock.patch.object(config, "BASELINE_S", 0.1):
            log_path = os.path.join(folder, "trials.csv")

            def user():
                time.sleep(0.5)                       # 기준값 측정이 끝나길 기다림
                self.press([300, 500, 900, 1100])     # 등록 리듬
                self.press([])                        # 버튼만 누름

            thread = threading.Thread(target=user)
            thread.start()
            main.run(self.sensor, self.button, self.leds, expected="open",
                     note="테스트", log_path=log_path, max_attempts=2, lcd=self.lcd)
            thread.join()
            window_s = config.WINDOW_S

            self.assertEqual(self.seen, [
                ("대기", ["red"]),          # 전원을 켠 직후
                ("입력 중", ["yellow"]),
                ("판정 후", ["green"]),     # 등록 리듬 → 열림
                ("대기", ["green"]),        # 다음 버튼 전까지 결과 유지
                ("입력 중", ["yellow"]),
                ("판정 후", ["red"]),       # 노크 없음 → 잠김
            ])

            with open(log_path, encoding="utf-8") as f:
                lines = f.read().splitlines()
            self.assertEqual(lines[0], "timestamp,expected,taps_ms,result,note")
            self.assertEqual(len(lines), 3)
            self.assertTrue(lines[1].endswith(",open,테스트"))
            self.assertTrue(lines[2].endswith(",open,,lock,테스트"))

        # LCD: 기준값 측정 → 대기 안내 → (듣는 중 안내 → 결과) 두 번
        calls = [(action, text) for _, action, text in self.lcd.calls if action != "glyph"]
        self.assertEqual(calls[0], ("show", ("CALIBRATING", "DON'T TOUCH")))
        self.assertEqual(calls[1], ("show", ("READY", "PRESS BUTTON")))
        calls = calls[1:]
        self.assertEqual([action for action, _ in calls[1:]],
                         ["message", "show", "message", "show"])
        self.assertEqual(calls[1][1], "LISTENING...")
        self.assertEqual(calls[3][1], "LISTENING...")
        first_result, second_result = calls[2][1], calls[4][1]
        self.assertEqual(len(first_result[0]), 16)             # 픽셀 그림은 16칸을 다 쓴다
        self.assertTrue(first_result[1].startswith("PASS"))
        self.assertEqual(second_result, ("FAIL", "0 KNOCKS NEED 4"))

        # 글자 그림은 결과를 쓰기 직전에만 등록한다 (첫 시도에서만, 0번부터 차례로)
        glyph_numbers = [text for _, action, text in self.lcd.calls if action == "glyph"]
        self.assertEqual(glyph_numbers, list(range(len(glyph_numbers))))
        self.assertGreater(len(glyph_numbers), 0)

        # 안내 글은 버튼을 누른 직후에 쓰고, 그 뒤 노크를 받는 동안에는 LCD를 건드리지 않는다
        for pressed_at in self.presses:
            messages = [at for at, action, _ in self.lcd.calls
                        if action == "message" and pressed_at <= at < pressed_at + 0.2]
            self.assertEqual(len(messages), 1)
            during = [action for at, action, _ in self.lcd.calls
                      if pressed_at + 0.2 < at < pressed_at + window_s - 0.1]
            self.assertEqual(during, [])

    def test_button_vibration_is_not_counted(self):
        # 버튼을 누를 때(5 ms)와 뗄 때(105 ms) 생긴 진동 + 등록 리듬 네 번
        with mock.patch.object(config, "WINDOW_S", 1.5), \
                mock.patch.object(config, "BASELINE_S", 0.1):
            def user():
                time.sleep(0.4)
                self.sensor.knock_times_ms = [5, 105, 300, 500, 900, 1100]
                self.sensor.pressed_at = time.monotonic()
                self.button.pin.drive_low()
                time.sleep(0.1)
                self.button.pin.drive_high()

            thread = threading.Thread(target=user)
            thread.start()
            baseline = main.prepare(self.sensor, self.leds)
            attempt = main.attempt_once(self.sensor, self.button, self.leds, baseline)
            thread.join()

        self.assertEqual(len(attempt.taps_ms), 4, msg=attempt)
        self.assertTrue(attempt.opened)
        self.assertEqual(len(attempt.ignored_ms), 2, msg=attempt)
        self.assertEqual(self.lit(), ["green"])

    def test_window_is_counted_from_button_press(self):
        # LCD에 안내 글을 쓰는 데 시간이 걸려도 3초(여기서는 0.6초)는 버튼을 누른 순간부터다
        class SlowLcd(FakeLcd):
            def message(self, text):
                time.sleep(0.15)
                super().message(text)

        with mock.patch.object(config, "WINDOW_S", 0.6):
            pressed_at = time.monotonic()
            SlowLcd().message("LISTENING...")
            taps, ignored = main.listen(self.sensor, (0.0, 0.0, 1.0), pressed_at)
            elapsed = time.monotonic() - pressed_at
        self.assertAlmostEqual(elapsed, 0.6, delta=0.05)


if __name__ == "__main__":
    unittest.main()
