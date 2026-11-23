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
        self.button.pin.drive_low()       # 누름 (풀업이라 LOW가 눌린 상태)
        time.sleep(0.1)
        self.button.pin.drive_high()      # 놓음
        time.sleep(0.3)
        self.button.pin.drive_low()       # 입력 중에 한 번 더 눌러도 영향이 없어야 한다
        time.sleep(0.05)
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
                     note="테스트", log_path=log_path, max_attempts=2)
            thread.join()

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


if __name__ == "__main__":
    unittest.main()
