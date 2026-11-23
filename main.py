"""실물 모드: 버튼, LED, 가속도계를 연결한 라즈베리파이에서 실행한다.

    python3 main.py
    python3 main.py --expect open --note "등록 리듬"     # 실험 기록용

동작
  빨강(잠김) → 버튼 → 노랑(3초 동안 노크 받기) → 초록(열림) 또는 빨강(잠김)
  결과는 다음 버튼을 누를 때까지 유지되고, 프로그램을 다시 켜지 않고 계속 쓸 수 있다.
"""

import argparse
import csv
import os
import time
from datetime import datetime

import config
from display import describe
from knock import KnockDetector, average, to_relative
from rhythm import recognize

LOG_FIELDS = ["timestamp", "expected", "taps_ms", "result", "note"]


def read_baseline(sensor):
    """가만히 둔 상태에서 BASELINE_S 동안 읽어 축별 평균(기준값)을 구한다."""
    seconds = config.BASELINE_S
    samples = []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        samples.append(sensor.read_g())
        time.sleep(config.POLL_SLEEP_S)
    return average(samples)


def listen(sensor, baseline):
    """WINDOW_S 동안 노크를 받아 시각 리스트(버튼을 누른 순간 기준, ms)를 돌려준다."""
    detector = KnockDetector(baseline, config.THRESHOLD_HIGH_G,
                             config.THRESHOLD_LOW_G, config.DECAY_MS)
    window_ms = config.WINDOW_S * 1000
    start = time.monotonic()
    while True:
        xyz = sensor.read_g()
        t_ms = (time.monotonic() - start) * 1000
        if t_ms >= window_ms:
            break
        if t_ms >= config.IGNORE_AFTER_BUTTON_MS:
            detector.update(t_ms, xyz)
        time.sleep(config.POLL_SLEEP_S)
    return detector.taps_ms


def show(leds, color):
    """현재 상태에 해당하는 LED 하나만 켠다."""
    for name, led in leds.items():
        if name == color:
            led.on()
        else:
            led.off()


def append_log(path, expected, taps_ms, opened, note):
    """시도 하나를 CSV 한 줄로 남긴다. replay.py와 stats.py가 이 파일을 읽는다."""
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    is_new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=LOG_FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow({
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "expected": expected,
            "taps_ms": " ".join(str(t) for t in taps_ms),
            "result": "open" if opened else "lock",
            "note": note,
        })


def run(sensor, button, leds, expected="", note="", log_path=None, max_attempts=None):
    """장치의 전체 동작. 하드웨어 객체를 받아서 돌기 때문에 가짜 장치로도 시험할 수 있다."""
    show(leds, "red")
    print(f"기준값 측정 중 ({config.BASELINE_S}초). 브레드보드를 건드리지 마세요.")
    baseline = read_baseline(sensor)
    print("기준값(g): " + ", ".join(f"{v:+.3f}" for v in baseline))
    print(f"임계값(g): 높음 {config.THRESHOLD_HIGH_G} / 낮음 {config.THRESHOLD_LOW_G}")

    attempt = 0
    while max_attempts is None or attempt < max_attempts:
        print(f"\n버튼을 누르면 {config.WINDOW_S:g}초 동안 노크를 받습니다. (종료: Ctrl+C)")
        button.wait_for_release()
        button.wait_for_press()

        show(leds, "yellow")
        pressed_taps = listen(sensor, baseline)   # 입력 중에는 버튼을 보지 않으므로 다시 눌러도 영향 없음

        taps_ms = to_relative(pressed_taps)       # 첫 노크를 0 ms로
        opened = recognize(taps_ms)
        show(leds, "green" if opened else "red")

        attempt += 1
        print(describe(taps_ms, title=f"시도 {attempt}"))
        if pressed_taps:
            print(f"  (첫 노크는 버튼을 누르고 {pressed_taps[0]:.0f} ms 뒤)")
        if log_path:
            append_log(log_path, expected, taps_ms, opened, note)


def parse_args():
    parser = argparse.ArgumentParser(description="노크 리듬 인식기 (실물 모드)")
    parser.add_argument("--expect", choices=["open", "lock"], default="",
                        help="실험용: 이번 실행에서 두드릴 리듬의 예상 결과")
    parser.add_argument("--note", default="", help="실험용: 어떤 리듬인지 메모")
    parser.add_argument("--log", default=config.LOG_PATH, help="기록 파일 경로")
    parser.add_argument("--no-log", action="store_true", help="기록을 남기지 않음")
    return parser.parse_args()


def main():
    args = parse_args()

    # 라즈베리파이 전용 라이브러리는 여기서 불러온다.
    # (이 파일의 다른 함수는 PC에서도 불러서 테스트할 수 있게 하려고)
    from gpiozero import LED, Button
    from adxl345 import ADXL345

    sensor = ADXL345(config.I2C_BUS, config.ADXL345_ADDRESS, config.SAMPLE_RATE_HZ)
    leds = {
        "red": LED(config.PIN_LED_RED),
        "yellow": LED(config.PIN_LED_YELLOW),
        "green": LED(config.PIN_LED_GREEN),
    }
    button = Button(config.PIN_BUTTON, pull_up=True)

    try:
        run(sensor, button, leds, expected=args.expect, note=args.note,
            log_path=None if args.no_log else args.log)
    except KeyboardInterrupt:
        print("\n종료합니다.")
    finally:
        for led in leds.values():
            led.off()
        sensor.close()


if __name__ == "__main__":
    main()
