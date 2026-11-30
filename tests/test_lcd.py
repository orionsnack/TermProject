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
        self.glyph_memory = {}    # 사용자 정의 글자 메모리 주소 → 5비트 줄
        self.glyph_cursor = None  # None이면 화면 메모리에 쓰는 중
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
            if self.glyph_cursor is not None:
                self.glyph_memory[self.glyph_cursor] = byte
                self.glyph_cursor += 1
            else:
                self.memory[self.cursor] = chr(byte)
                self.cursor += 1
        else:
            self.commands.append(byte)
            if byte == 0x01:
                self.memory.clear()
                self.cursor = 0
                self.glyph_cursor = None
            elif byte & 0x80:
                self.cursor = byte & 0x7F
                self.glyph_cursor = None
            elif byte & 0x40:
                self.glyph_cursor = byte & 0x3F

    def glyph(self, number):
        return tuple(self.glyph_memory.get(number * 8 + row, 0) for row in range(8))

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

    def test_message_clears_and_writes_first_line_only(self):
        self.lcd.show("X--X-----X--X", "PASS  MID -15%")
        with mock.patch("time.sleep"):
            self.lcd.message("LISTENING...")
        self.assertEqual(self.bus.line(0x00), "LISTENING...    ")
        self.assertEqual(self.bus.line(0x40), " " * 16)

    def test_message_is_much_shorter_than_show(self):
        def count_writes(action):
            with mock.patch.object(self.bus, "write_byte", wraps=self.bus.write_byte) as spy, \
                    mock.patch("time.sleep"):
                action()
            return spy.call_count
        quick = count_writes(lambda: self.lcd.message("LISTENING..."))
        full = count_writes(lambda: self.lcd.show("LISTENING...", ""))
        self.assertLess(quick, full / 2)

    def test_define_glyph_then_show(self):
        rows = (0b10000, 0b10000, 0, 0b00100, 0b00100, 0b00100, 0b00100, 0b11111)
        self.lcd.define_glyph(0, (0, 0, 0, 0, 0, 0, 0, 0b11111))
        self.lcd.define_glyph(3, rows)
        self.lcd.show(chr(3) + chr(0) * 15, "MID 21% SHORT")
        self.assertEqual(self.bus.glyph(3), rows)
        self.assertEqual(self.bus.glyph(0), (0, 0, 0, 0, 0, 0, 0, 0b11111))
        # 글자 그림을 등록한 뒤에도 글자는 화면 메모리에 제대로 들어가야 한다
        self.assertEqual(self.bus.memory[0], chr(3))
        self.assertEqual(self.bus.memory[1], chr(0))
        self.assertEqual(self.bus.line(0x40), "MID 21% SHORT   ")

    def test_fine_picture_round_trip(self):
        # feedback.py가 만든 그림을 LCD에 보내고, 가짜 LCD 메모리에서 다시 읽어 비교한다
        from feedback import fine_picture
        line, glyphs = fine_picture([0, 483, 1324, 1828])
        for number, rows in enumerate(glyphs):
            self.lcd.define_glyph(number, rows)
        self.lcd.show(line, "PASS  MID -15%")
        ticks = []
        for column in range(16):
            rows = self.bus.glyph(ord(self.bus.memory[column]))
            ticks += [column * 5 + p for p in range(5) if rows[3] & (0b10000 >> p)]
        self.assertEqual(ticks, [0, 15, 40, 56])

    def test_clear(self):
        self.lcd.show("READY", "PRESS BUTTON")
        with mock.patch("time.sleep"):
            self.lcd.clear()
        self.assertEqual(self.bus.line(0x00), " " * 16)
        self.assertEqual(self.bus.line(0x40), " " * 16)


if __name__ == "__main__":
    unittest.main()
