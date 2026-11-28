"""LCD 드라이버 테스트. 실제 LCD 대신, 받은 신호를 다시 글자로 풀어 보는 가짜 LCD를 쓴다.

가짜 LCD는 lcd.py가 가정한 핀 배치(비트 0 RS, 비트 2 EN, 비트 4~7 데이터)로 신호를
해석한다. 그래서 이 테스트는 '보낸 순서와 값이 그 배치에서 맞는지'까지만 확인한다.
실제 보드의 배치가 같은지는 실물로 봐야 한다.
"""

import importlib
import sys
import types
import unittest
from unittest import mock


class FakeLcdBus:
    """PCF8574 + HD44780을 흉내 낸다. EN이 1에서 0으로 떨어질 때 4비트를 읽는다."""

    def __init__(self, bus_number):
        self.last = 0
        self.four_bit = False
        self.high_nibble = None
        self.cursor = 0
        self.memory = {}          # LCD 메모리 주소 → 글자
        self.commands = []
        self.backlight_always_on = True
        self.closed = False

    def write_byte(self, address, value):
        if not value & 0x08:
            self.backlight_always_on = False
        if self.last & 0x04 and not value & 0x04:      # EN 하강
            self._nibble(value >> 4, value & 0x01)
        self.last = value

    def _nibble(self, nibble, rs):
        if not self.four_bit:                          # 초기화 중: 한 번에 4비트짜리 명령
            if nibble == 0x2:
                self.four_bit = True
            return
        if self.high_nibble is None:
            self.high_nibble = nibble
            return
        byte = (self.high_nibble << 4) | nibble
        self.high_nibble = None
        if rs:
            self.memory[self.cursor] = chr(byte)
            self.cursor += 1
        else:
            self.commands.append(byte)
            if byte == 0x01:
                self.memory.clear()
                self.cursor = 0
            elif byte & 0x80:
                self.cursor = byte & 0x7F

    def line(self, start):
        return "".join(self.memory.get(start + i, " ") for i in range(16))

    def close(self):
        self.closed = True


def load_driver():
    fake_module = types.ModuleType("smbus2")
    fake_module.SMBus = FakeLcdBus
    with mock.patch.dict(sys.modules, {"smbus2": fake_module}):
        sys.modules.pop("lcd", None)
        driver = importlib.import_module("lcd")
    sys.modules.pop("lcd", None)
    return driver


class Driver(unittest.TestCase):
    def setUp(self):
        with mock.patch("time.sleep"):
            self.lcd = load_driver().LCD1602(bus=1, address=0x27)
        self.bus = self.lcd.bus

    def test_setup(self):
        self.assertTrue(self.bus.four_bit)
        self.assertEqual(self.bus.commands, [0x28, 0x0C, 0x06, 0x01])
        self.assertTrue(self.bus.backlight_always_on)

    def test_show_two_lines(self):
        self.lcd.show("X--X--X--X", "MID 48% SHORT")
        self.assertEqual(self.bus.line(0x00), "X--X--X--X      ")
        self.assertEqual(self.bus.line(0x40), "MID 48% SHORT   ")

    def test_shorter_text_erases_old_text(self):
        self.lcd.show("X--X-----X--X", "PASS  MID -15%")
        self.lcd.show("LOCKED", "3 KNOCKS NEED 4")
        self.assertEqual(self.bus.line(0x00), "LOCKED          ")
        self.assertEqual(self.bus.line(0x40), "3 KNOCKS NEED 4 ")

    def test_long_text_is_cut(self):
        self.lcd.show("0123456789ABCDEFGHIJ", "")
        self.assertEqual(self.bus.line(0x00), "0123456789ABCDEF")

    def test_unsupported_character(self):
        self.lcd.show("가", "")
        self.assertEqual(self.bus.line(0x00), "?" + " " * 15)

    def test_clear(self):
        self.lcd.show("READY", "PRESS BUTTON")
        with mock.patch("time.sleep"):
            self.lcd.clear()
        self.assertEqual(self.bus.line(0x00), " " * 16)
        self.assertEqual(self.bus.line(0x40), " " * 16)


if __name__ == "__main__":
    unittest.main()
