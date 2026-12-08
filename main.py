"""실물 모드: 버튼, LED, 가속도계를 연결한 라즈베리파이에서 실행한다.

    python3 main.py
    python3 main.py --expect open --note "등록 리듬"     # 실험 기록용

자동 실행을 등록하면(scripts/install_autostart.sh) 전원을 넣을 때마다 이 파일이 저절로 실행된다.

동작
  시작 신호(LED 하나씩 → 셋 다) → 빨강(잠김, 기준값 측정 후 대기)
  → 버튼 → 노랑(3초 동안 노크 받기) → 초록(열림) 또는 빨강(잠김)
  결과는 다음 버튼을 누를 때까지 유지되고, 프로그램을 다시 켜지 않고 계속 쓸 수 있다.

LCD가 연결되어 있으면 판정 뒤에 리듬 그림과 피드백을 띄운다 (자유 기능, feedback.py).
LCD가 없거나 통신이 안 되면 LCD 없이 그대로 동작한다.
"""

import argparse
import csv
import os
import signal
import sys
import time
from collections import namedtuple
from datetime import datetime

import config
from display import describe
from feedback import lcd_lines, lcd_screen, pixel_text
from knock import KnockDetector, average, to_relative
from rhythm import recognize

LOG_FIELDS = ["timestamp", "expected", "taps_ms", "result", "note"]
LISTENING_TEXT = "LISTENING..."     # 노크를 받는 동안 LCD에 떠 있는 글


def read_baseline(sensor):
    """가만히 둔 상태에서 BASELINE_S 동안 읽어 축별 평균(기준값)을 구한다."""
    seconds = config.BASELINE_S
    samples = []
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        samples.append(sensor.read_g())
        time.sleep(config.POLL_SLEEP_S)
    return average(samples)


def listen(sensor, baseline, start=None, button=None):
    """노크를 받는다. start(버튼을 누른 시각)부터 WINDOW_S 동안 받는다.

    (노크 시각 리스트, 버튼 진동이라 세지 않은 시각 리스트)를 돌려준다. 시각은 버튼 기준 ms.

    버튼을 누르고 떼는 충격도 장치를 흔들어서 노크처럼 잡힌다. 그래서 버튼이
    눌려 있는 동안과, 뗀 뒤 BUTTON_SETTLE_MS 동안 들어온 진동은 노크로 세지 않는다.
    """
    detector = KnockDetector(baseline, config.THRESHOLD_HIGH_G,
                             config.THRESHOLD_LOW_G, config.DECAY_MS)
    window_ms = config.WINDOW_S * 1000
    if start is None:
        start = time.monotonic()
    was_pressed = True          # 이 함수는 버튼을 누른 직후에 불린다
    released_ms = None          # 버튼을 뗀 시각
    while True:
        xyz = sensor.read_g()
        t_ms = (time.monotonic() - start) * 1000
        if t_ms >= window_ms:
            break

        muted = False               # True면 지금 들어온 진동을 노크로 세지 않는다
        if button is not None:
            pressed = button.is_pressed
            if was_pressed and not pressed:
                released_ms = t_ms
            was_pressed = pressed
            settling = released_ms is not None and t_ms - released_ms < config.BUTTON_SETTLE_MS
            muted = pressed or settling

        detector.update(t_ms, xyz, muted=muted)
        time.sleep(config.POLL_SLEEP_S)
    return detector.taps_ms, detector.ignored_ms


def show(leds, color):
    """현재 상태에 해당하는 LED 하나만 켠다."""
    for name, led in leds.items():
        if name == color:
            led.on()
        else:
            led.off()


def open_lcd():
    """LCD를 연결한다. 못 찾으면 None을 돌려주고, 장치는 LCD 없이 동작한다."""
    if not config.LCD_ENABLED:
        return None
    try:
        from lcd import LCD1602
        return LCD1602(config.I2C_BUS, config.LCD_ADDRESS)
    except (OSError, ImportError) as error:
        print(f"LCD를 쓸 수 없어 LCD 없이 진행합니다: {error}")
        return None


def lcd_show(lcd, line1, line2=""):
    """LCD가 있으면 두 줄을 쓴다. 통신 오류가 나도 장치는 멈추지 않는다."""
    if lcd is None:
        return
    try:
        lcd.show(line1, line2)
    except OSError as error:
        print(f"LCD 쓰기 실패: {error}")


def lcd_message(lcd, text):
    """LCD가 있으면 화면을 지우고 윗줄에 짧은 글을 쓴다."""
    if lcd is None:
        return
    try:
        lcd.message(text)
    except OSError as error:
        print(f"LCD 쓰기 실패: {error}")


def lcd_result(lcd, taps_ms):
    """판정 결과를 LCD에 쓴다. 픽셀 그림을 쓸 때는 글자 그림을 먼저 등록한다."""
    if lcd is None:
        return
    line1, line2, glyphs = lcd_screen(taps_ms, fine=config.LCD_FINE_PICTURE)
    try:
        for number, rows in enumerate(glyphs):
            lcd.define_glyph(number, rows)
        lcd.show(line1, line2)
    except OSError as error:
        print(f"LCD 쓰기 실패: {error}")


def lcd_clear(lcd):
    if lcd is None:
        return
    try:
        lcd.clear()
    except OSError as error:
        print(f"LCD 지우기 실패: {error}")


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


def boot_signal(leds, lcd=None):
    """프로그램이 시작됐음을 알린다. LED를 하나씩 켠 뒤(각 LED 확인) 셋을 같이 켠다."""
    print("시작 신호: LED 확인")
    lcd_show(lcd, "POWER ON", "STARTING...")
    for color in ("red", "yellow", "green"):
        show(leds, color)
        time.sleep(config.BOOT_STEP_S)
    for led in leds.values():
        led.on()
    time.sleep(config.BOOT_ALL_ON_S)


def prepare(sensor, leds, lcd=None):
    """빨간불을 켜고 기준값을 잰다. 기준값을 돌려준다."""
    show(leds, "red")
    lcd_show(lcd, "CALIBRATING", "DON'T TOUCH")
    print(f"기준값 측정 중 ({config.BASELINE_S}초). 장치를 건드리지 마세요.")
    baseline = read_baseline(sensor)
    print("기준값(g): " + ", ".join(f"{v:+.3f}" for v in baseline))
    print(f"임계값(g): 높음 {config.THRESHOLD_HIGH_G} / 낮음 {config.THRESHOLD_LOW_G}")
    return baseline


# 한 번의 시도 결과
#   taps_ms      첫 노크를 0으로 둔 노크 시각 (판정에 쓴 값)
#   opened       열림 여부
#   pressed_taps 버튼을 누른 순간을 0으로 둔 노크 시각
#   blind_ms     버튼 직후 LCD에 안내 글을 쓰느라 센서를 못 읽은 시간
#   ignored_ms   버튼 진동이라 노크로 세지 않은 시각 (버튼 기준)
Attempt = namedtuple("Attempt", "taps_ms opened pressed_taps blind_ms ignored_ms")


def attempt_once(sensor, button, leds, baseline, lcd=None, show_feedback=True):
    """버튼 한 번 → 3초 동안 노크 받기 → 판정 → LED와 LCD 표시. Attempt를 돌려준다.

    show_feedback이 False면 LCD에 리듬 그림과 문구를 띄우지 않는다 (실험용).
    """
    button.wait_for_release()
    button.wait_for_press()
    pressed_at = time.monotonic()             # 3초는 버튼을 누른 이 순간부터 센다

    show(leds, "yellow")
    # LCD는 센서와 같은 I2C 선을 쓴다. LCD에 쓰는 동안에는 센서를 못 읽으므로
    # 안내 글은 버튼을 누른 직후에 한 번만 쓰고, 결과는 판정이 끝난 뒤에 쓴다.
    lcd_message(lcd, LISTENING_TEXT)
    blind_ms = (time.monotonic() - pressed_at) * 1000
    # 입력 중에 버튼을 다시 눌러도 새 시도가 시작되지는 않는다 (그 진동만 무시된다)
    pressed_taps, ignored_ms = listen(sensor, baseline, pressed_at, button)

    taps_ms = to_relative(pressed_taps)       # 첫 노크를 0 ms로
    opened = recognize(taps_ms)
    show(leds, "green" if opened else "red")

    if show_feedback:
        lcd_result(lcd, taps_ms)              # 자유 기능: 리듬 그림과 피드백
    else:
        lcd_show(lcd, "RESULT ON LED", "")
    return Attempt(taps_ms, opened, pressed_taps, blind_ms, ignored_ms)


def print_attempt(title, attempt, lcd=None):
    """한 번의 시도를 터미널에 자세히 찍는다."""
    print(describe(attempt.taps_ms, title=title))
    print("  LCD: {} | {}".format(*lcd_lines(attempt.taps_ms)))
    if pixel_text(attempt.taps_ms):
        print(f"  LCD 눈금(픽셀): {pixel_text(attempt.taps_ms)}")
    if lcd is not None:
        print(f"  (버튼 직후 {attempt.blind_ms:.0f} ms는 LCD에 안내 글을 쓰느라 노크를 받지 않음)")
    if attempt.ignored_ms:
        times = ", ".join(f"{t:.0f}" for t in attempt.ignored_ms)
        print(f"  (버튼 진동이라 노크로 세지 않음: {len(attempt.ignored_ms)}회,"
              f" 버튼 누르고 {times} ms)")
    if attempt.pressed_taps:
        print(f"  (첫 노크는 버튼을 누르고 {attempt.pressed_taps[0]:.0f} ms 뒤)")


def run(sensor, button, leds, expected="", note="", log_path=None, max_attempts=None,
        lcd=None):
    """장치의 전체 동작. 하드웨어 객체를 받아서 돌기 때문에 가짜 장치로도 시험할 수 있다."""
    baseline = prepare(sensor, leds, lcd)
    lcd_show(lcd, "READY", "PRESS BUTTON")

    attempt = 0
    while max_attempts is None or attempt < max_attempts:
        print(f"\n버튼을 누르면 {config.WINDOW_S:g}초 동안 노크를 받습니다. (종료: Ctrl+C)")
        result = attempt_once(sensor, button, leds, baseline, lcd)
        attempt += 1
        print_attempt(f"시도 {attempt}", result, lcd)
        if log_path:
            append_log(log_path, expected, result.taps_ms, result.opened, note)


def parse_args():
    parser = argparse.ArgumentParser(description="노크 리듬 인식기 (실물 모드)")
    parser.add_argument("--expect", choices=["open", "lock"], default="",
                        help="실험용: 이번 실행에서 두드릴 리듬의 예상 결과")
    parser.add_argument("--note", default="", help="실험용: 어떤 리듬인지 메모")
    parser.add_argument("--log", default=config.LOG_PATH, help="기록 파일 경로")
    parser.add_argument("--no-log", action="store_true", help="기록을 남기지 않음")
    return parser.parse_args()


SERVICE_NAME = "knocklab"     # scripts/install_autostart.sh가 등록하는 자동 실행 이름


def open_hardware():
    """센서, 버튼, LED, LCD를 연다. 라즈베리파이에서만 동작한다."""
    # 라즈베리파이 전용 라이브러리는 여기서 불러온다.
    # (이 파일의 다른 함수는 PC에서도 불러서 테스트할 수 있게 하려고)
    from gpiozero import LED, Button
    from adxl345 import ADXL345

    try:
        sensor = ADXL345(config.I2C_BUS, config.ADXL345_ADDRESS, config.SAMPLE_RATE_HZ)
        leds = {
            "red": LED(config.PIN_LED_RED),
            "yellow": LED(config.PIN_LED_YELLOW),
            "green": LED(config.PIN_LED_GREEN),
        }
        button = Button(config.PIN_BUTTON, pull_up=True)
    except Exception as error:
        message = str(error).lower()
        if "busy" in message or "in use" in message:
            print("GPIO 핀을 다른 프로그램이 쓰고 있습니다. 자동 실행 중이면 먼저 멈추세요:\n"
                  f"    sudo systemctl stop {SERVICE_NAME}")
        raise
    return sensor, button, leds, open_lcd()


def exit_on_sigterm():
    """종료 신호(SIGTERM)를 받으면 Ctrl+C처럼 정리하고 끝낸다.

    자동 실행을 멈출 때(systemctl stop)나 라즈베리파이를 끌 때 이 신호가 온다.
    따로 처리하지 않으면 finally가 실행되지 않아 LED와 LCD가 켜진 채로 남는다.
    """
    signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(0))


def close_hardware(sensor, leds, lcd):
    for led in leds.values():
        led.off()
    lcd_clear(lcd)
    if lcd is not None:
        lcd.close()
    sensor.close()


def main():
    args = parse_args()
    exit_on_sigterm()
    sensor, button, leds, lcd = open_hardware()
    try:
        boot_signal(leds, lcd)
        run(sensor, button, leds, expected=args.expect, note=args.note,
            log_path=None if args.no_log else args.log, lcd=lcd)
    except KeyboardInterrupt:
        print("\n종료합니다.")
    finally:
        close_hardware(sensor, leds, lcd)


if __name__ == "__main__":
    main()
