"""ADXL345 드라이버 테스트. 실제 I2C 대신 가짜 버스를 끼워 넣는다."""

import importlib
import sys
import types
import unittest
from unittest import mock


class FakeBus:
    """레지스터 값을 딕셔너리에 담아 두는 가짜 I2C 버스."""

    def __init__(self, bus_number):
        self.bus_number = bus_number
        self.registers = {0x00: 0xE5}
        self.data = [0, 0, 0, 0, 0, 0]
        self.closed = False

    def read_byte_data(self, address, register):
        return self.registers[register]

    def write_byte_data(self, address, register, value):
        self.registers[register] = value

    def read_i2c_block_data(self, address, register, length):
        assert register == 0x32 and length == 6
        return list(self.data)

    def close(self):
        self.closed = True


def load_driver():
    """smbus2가 없는 PC에서도 돌도록 가짜 모듈을 넣고 adxl345를 불러온다."""
    fake_module = types.ModuleType("smbus2")
    fake_module.SMBus = FakeBus
    with mock.patch.dict(sys.modules, {"smbus2": fake_module}):
        sys.modules.pop("adxl345", None)
        driver = importlib.import_module("adxl345")
    sys.modules.pop("adxl345", None)
    return driver


class Driver(unittest.TestCase):
    def setUp(self):
        self.driver = load_driver()

    def test_setup_writes_registers(self):
        sensor = self.driver.ADXL345(bus=1, address=0x53, rate_hz=200)
        self.assertEqual(sensor.bus.registers[0x2C], 0x0B)   # 200 Hz
        self.assertEqual(sensor.bus.registers[0x31], 0x0B)   # 전체 해상도, ±16 g
        self.assertEqual(sensor.bus.registers[0x2D], 0x08)   # 측정 모드

    def test_read_converts_to_g(self):
        sensor = self.driver.ADXL345()
        # x = +256 (0x0100) → +1 g, y = -256 (0xFF00) → -1 g, z = +128 → +0.5 g
        sensor.bus.data = [0x00, 0x01, 0x00, 0xFF, 0x80, 0x00]
        x, y, z = sensor.read_g()
        self.assertAlmostEqual(x, 0.9984)
        self.assertAlmostEqual(y, -0.9984)
        self.assertAlmostEqual(z, 0.4992)

    def test_wrong_device_is_rejected(self):
        with mock.patch.object(FakeBus, "read_byte_data", return_value=0x00):
            with self.assertRaises(RuntimeError):
                self.driver.ADXL345()

    def test_unsupported_rate(self):
        with self.assertRaises(ValueError):
            self.driver.ADXL345(rate_hz=123)


if __name__ == "__main__":
    unittest.main()
