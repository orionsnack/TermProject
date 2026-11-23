"""임계값을 정할 때 쓰는 도구: 가속도 변화량을 실시간으로 보여 준다.

    python3 monitor.py

0.2초마다 그 구간의 변화량 최댓값(g)을 막대로 그리고,
config.py의 현재 임계값으로 노크가 잡히면 표시한다.
가만히 둘 때, 버튼만 누를 때, 약하게/세게 두드릴 때의 값을 보고 임계값을 정한다.
"""

import time

import config
from adxl345 import ADXL345
from knock import KnockDetector
from main import read_baseline

INTERVAL_S = 0.2
BAR_FULL_G = 1.0    # 막대가 꽉 차는 변화량
BAR_WIDTH = 40


def main():
    sensor = ADXL345(config.I2C_BUS, config.ADXL345_ADDRESS, config.SAMPLE_RATE_HZ)
    try:
        print(f"기준값 측정 중 ({config.BASELINE_S}초). 브레드보드를 건드리지 마세요.")
        baseline = read_baseline(sensor)
        detector = KnockDetector(baseline, config.THRESHOLD_HIGH_G,
                                 config.THRESHOLD_LOW_G, config.DECAY_MS)
        print(f"임계값(g): 높음 {config.THRESHOLD_HIGH_G} / 낮음 {config.THRESHOLD_LOW_G}"
              "   (종료: Ctrl+C)")

        start = time.monotonic()
        next_print = INTERVAL_S
        peak = 0.0
        knocks = 0
        samples = 0
        while True:
            xyz = sensor.read_g()
            t = time.monotonic() - start
            if detector.update(t * 1000, xyz):
                knocks += 1
            peak = max(peak, detector.level)
            samples += 1

            if t >= next_print:
                bar = "#" * min(BAR_WIDTH, round(peak / BAR_FULL_G * BAR_WIDTH))
                mark = f"  노크 {knocks}회" if knocks else ""
                rate = samples / INTERVAL_S
                print(f"{t:6.1f}s  최대 {peak:5.3f} g  {rate:4.0f}회/초  {bar}{mark}")
                next_print += INTERVAL_S
                peak = 0.0
                knocks = 0
                samples = 0
            time.sleep(config.POLL_SLEEP_S)
    except KeyboardInterrupt:
        print("\n종료합니다.")
    finally:
        sensor.close()


if __name__ == "__main__":
    main()
