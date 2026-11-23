"""ADXL345 가속도계를 I2C로 읽는다. 라즈베리파이에서만 쓴다.

수업에서 다른 라이브러리로 센서를 읽었다면 이 파일만 바꾸면 된다.
나머지 코드는 read_g()가 (x, y, z)를 g 단위로 돌려준다는 것만 안다.
"""

import struct

from smbus2 import SMBus

# 레지스터 주소 (ADXL345 데이터시트 Register Map)
REG_DEVID = 0x00
REG_BW_RATE = 0x2C
REG_POWER_CTL = 0x2D
REG_DATA_FORMAT = 0x31
REG_DATAX0 = 0x32        # 여기서부터 X0, X1, Y0, Y1, Z0, Z1 여섯 바이트

DEVICE_ID = 0xE5         # DEVID 레지스터에서 항상 읽히는 값
MEASURE = 0x08           # POWER_CTL: 측정 모드
FULL_RES_16G = 0x0B      # DATA_FORMAT: 전체 해상도, ±16 g
G_PER_LSB = 0.0039       # 전체 해상도에서 1 LSB = 3.9 mg

RATE_CODES = {100: 0x0A, 200: 0x0B, 400: 0x0C, 800: 0x0D}


class ADXL345:
    def __init__(self, bus=1, address=0x53, rate_hz=200):
        if rate_hz not in RATE_CODES:
            raise ValueError(f"지원하는 출력 속도: {sorted(RATE_CODES)}")
        self.address = address
        self.bus = SMBus(bus)

        device_id = self.bus.read_byte_data(address, REG_DEVID)
        if device_id != DEVICE_ID:
            raise RuntimeError(
                f"ADXL345가 아닌 장치입니다 (DEVID=0x{device_id:02X}). "
                "배선과 I2C 주소를 확인하세요.")

        self.bus.write_byte_data(address, REG_BW_RATE, RATE_CODES[rate_hz])
        self.bus.write_byte_data(address, REG_DATA_FORMAT, FULL_RES_16G)
        self.bus.write_byte_data(address, REG_POWER_CTL, MEASURE)

    def read_g(self):
        """현재 가속도 (x, y, z)를 g 단위로 돌려준다."""
        data = self.bus.read_i2c_block_data(self.address, REG_DATAX0, 6)
        x, y, z = struct.unpack("<hhh", bytes(data))   # 리틀엔디언 16비트 부호 있는 정수 3개
        return (x * G_PER_LSB, y * G_PER_LSB, z * G_PER_LSB)

    def close(self):
        self.bus.close()
