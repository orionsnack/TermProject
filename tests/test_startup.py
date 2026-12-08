"""전원을 넣었을 때의 동작 테스트.

시작 신호, 기준값 측정 표시, 종료 신호 처리, 자동 실행 스크립트를 확인한다.
"""

import os
import shutil
import signal
import subprocess
import sys
import unittest
from unittest import mock

import config
import main
from tests.test_device import FakeLcd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "install_autostart.sh")


class FakeLed:
    def __init__(self):
        self.is_lit = False

    def on(self):
        self.is_lit = True

    def off(self):
        self.is_lit = False


class StillSensor:
    def read_g(self):
        return (0.0, 0.0, 1.0)


class BootSignal(unittest.TestCase):
    def setUp(self):
        self.leds = {"red": FakeLed(), "yellow": FakeLed(), "green": FakeLed()}
        self.snapshots = []     # time.sleep이 불릴 때마다 켜져 있던 LED

    def lit(self):
        return sorted(name for name, led in self.leds.items() if led.is_lit)

    def fake_sleep(self, seconds):
        self.snapshots.append((self.lit(), seconds))

    def test_one_by_one_then_all(self):
        with mock.patch("time.sleep", self.fake_sleep):
            main.boot_signal(self.leds)
        self.assertEqual(self.snapshots, [
            (["red"], config.BOOT_STEP_S),
            (["yellow"], config.BOOT_STEP_S),
            (["green"], config.BOOT_STEP_S),
            (["green", "red", "yellow"], config.BOOT_ALL_ON_S),
        ])

    def test_ends_in_red_standby(self):
        lcd = FakeLcd()
        with mock.patch("time.sleep", self.fake_sleep), \
                mock.patch.object(config, "BASELINE_S", 0.02):
            main.boot_signal(self.leds, lcd)
            baseline = main.prepare(StillSensor(), self.leds, lcd)
        self.assertEqual(self.lit(), ["red"])
        self.assertEqual(baseline, (0.0, 0.0, 1.0))
        shown = [text for _, action, text in lcd.calls if action == "show"]
        self.assertEqual(shown, [("POWER ON", "STARTING..."), ("CALIBRATING", "DON'T TOUCH")])

    def test_short_enough(self):
        total = 3 * config.BOOT_STEP_S + config.BOOT_ALL_ON_S
        self.assertLess(total, 3.0)


class StopSignal(unittest.TestCase):
    def setUp(self):
        self.previous = signal.getsignal(signal.SIGTERM)

    def tearDown(self):
        signal.signal(signal.SIGTERM, self.previous)

    def test_sigterm_runs_cleanup(self):
        main.exit_on_sigterm()
        cleaned = []
        with self.assertRaises(SystemExit) as caught:
            try:
                os.kill(os.getpid(), signal.SIGTERM)
                for _ in range(1000):      # 신호가 처리될 틈을 준다
                    pass
            finally:
                cleaned.append(True)       # main()의 finally에서 LED를 끄는 자리
        self.assertEqual(caught.exception.code, 0)
        self.assertEqual(cleaned, [True])


@unittest.skipIf(shutil.which("bash") is None, "bash가 없음")
class InstallScript(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run(["bash", SCRIPT, *args], capture_output=True, text=True,
                              cwd=ROOT, env={**os.environ, "PATH": os.path.dirname(sys.executable)
                                             + os.pathsep + os.environ.get("PATH", "")})

    def test_print_shows_service(self):
        result = self.run_script("--print")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        out = result.stdout
        self.assertIn(f"WorkingDirectory={ROOT}", out)
        self.assertIn(f"-u {ROOT}/main.py", out)
        self.assertIn("Restart=on-failure", out)
        self.assertIn("WantedBy=multi-user.target", out)

    def test_print_shows_boot_led_pins_from_config(self):
        out = self.run_script("--print").stdout
        pins = f"{config.PIN_LED_RED},{config.PIN_LED_YELLOW},{config.PIN_LED_GREEN}"
        self.assertIn(f"gpio={pins}=op,dh", out)

    def test_unknown_option(self):
        result = self.run_script("--nope")
        self.assertNotEqual(result.returncode, 0)

    def test_script_is_executable(self):
        self.assertTrue(os.access(SCRIPT, os.X_OK))


if __name__ == "__main__":
    unittest.main()
