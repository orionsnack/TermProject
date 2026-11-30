"""I2C LCD1602 드라이버 (PCF8574 백팩이 붙은 16x2 문자 LCD). 라즈베리파이에서만 쓴다.

LCD는 원래 선이 여러 개 필요한데, 뒷면의 PCF8574 칩이 I2C로 받은 1바이트를
출력 핀 8개로 내보내 준다. 그 8개가 LCD에 아래처럼 연결된 보드를 가정한다
(가장 흔한 배치).

    비트 0 = RS (0: 명령, 1: 글자)     비트 1 = RW (항상 0, 쓰기)
    비트 2 = EN (1→0으로 떨어질 때 LCD가 값을 읽음)
    비트 3 = 백라이트                  비트 4~7 = 데이터 D4~D7

데이터 선이 4개뿐이라 1바이트를 위 4비트, 아래 4비트 두 번에 나눠 보낸다.
"""

import time

from smbus2 import SMBus

RS = 0x01
EN = 0x04
BACKLIGHT = 0x08

CLEAR = 0x01                 # 화면 지우기
SET_GLYPH = 0x40             # 사용자 정의 글자를 저장할 위치 지정 (글자 번호 x 8을 더한다)
ENTRY_MODE = 0x06            # 글자를 쓸 때마다 커서를 오른쪽으로
DISPLAY_ON = 0x0C            # 화면 켜기, 커서 숨김
FOUR_BIT_TWO_LINES = 0x28    # 4비트 모드, 2줄
LINE_START = (0x80, 0xC0)    # 윗줄과 아랫줄의 첫 칸 위치

WIDTH = 16


class LCD1602:
    def __init__(self, bus=1, address=0x27):
        self.address = address
        self.bus = SMBus(bus)

        # 전원을 켠 직후에는 8비트 모드다. 4비트 모드로 바꾸는 정해진 순서.
        time.sleep(0.05)
        for nibble in (0x30, 0x30, 0x30, 0x20):
            self._pulse(nibble)
            time.sleep(0.005)
        self._command(FOUR_BIT_TWO_LINES)
        self._command(DISPLAY_ON)
        self._command(ENTRY_MODE)
        self.clear()

    def _pulse(self, bits):
        """데이터 4비트(+RS)를 올려놓고 EN을 올렸다 내려서 LCD가 읽게 한다."""
        value = bits | BACKLIGHT
        self.bus.write_byte(self.address, value)
        self.bus.write_byte(self.address, value | EN)
        self.bus.write_byte(self.address, value)

    def _send(self, byte, rs):
        self._pulse((byte & 0xF0) | rs)            # 위 4비트
        self._pulse(((byte << 4) & 0xF0) | rs)     # 아래 4비트

    def _command(self, byte):
        self._send(byte, 0)

    def _write(self, text):
        """현재 위치부터 글자를 쓴다. chr(0)~chr(7)은 define_glyph로 등록한 글자다."""
        for char in text:
            code = ord(char)
            if not (code < 8 or 0x20 <= code < 0x7F):
                code = ord("?")        # 한글처럼 LCD에 없는 글자
            self._send(code, RS)

    def clear(self):
        self._command(CLEAR)
        time.sleep(0.002)      # 지우기는 다른 명령보다 오래 걸린다

    def message(self, text):
        """화면을 지우고 윗줄에 짧은 글만 쓴다. 두 줄을 다 채우는 show()보다 빨리 끝난다."""
        self.clear()
        self._write(text[:WIDTH])

    def define_glyph(self, number, rows):
        """직접 그린 글자를 등록한다. number는 0~7, rows는 줄마다 5비트 숫자 8개.

        등록한 글자는 chr(number)를 써서 화면에 찍는다.
        """
        self._command(SET_GLYPH | (number << 3))
        for row in rows:
            self._send(row & 0x1F, RS)

    def show(self, line1, line2=""):
        """두 줄을 쓴다. 16글자보다 짧으면 빈칸으로 채워서 이전 글자를 덮는다."""
        for start, text in zip(LINE_START, (line1, line2)):
            self._command(start)
            self._write(text[:WIDTH].ljust(WIDTH))

    def close(self):
        self.bus.close()
