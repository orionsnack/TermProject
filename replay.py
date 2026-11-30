"""재생 모드: 기록된 노크 시각으로 판정만 다시 해 본다. 센서 없이 PC에서 실행된다.

    python3 replay.py                          # 과제 예시 표 (data/examples.csv)
    python3 replay.py 0 180 575 795            # 노크 시각을 직접 입력
    python3 replay.py --file logs/trials.csv   # 실물 모드가 남긴 기록을 다시 판정
    python3 replay.py --file data/feedback_cases.csv   # LCD 피드백 문구 확인

CSV 파일에는 taps_ms 열이 있어야 한다 (시각을 공백으로 구분, 노크가 없으면 빈칸).
expected 열(open / lock)이 있으면 판정과 비교해서 일치 여부를 알려 준다.
lcd1, lcd2 열이 있으면 LCD에 띄울 두 줄과 비교한다.
"""

import argparse
import csv
import sys

from display import describe
from feedback import lcd_lines, pixel_text
from rhythm import recognize

DEFAULT_FILE = "data/examples.csv"


def parse_taps(text):
    """'0 180 575 795' 또는 '0,180,575,795' → [0, 180, 575, 795]"""
    taps = []
    for word in text.replace(",", " ").split():
        value = float(word)
        taps.append(int(value) if value.is_integer() else value)
    return taps


def replay_file(path):
    """파일의 모든 시도를 판정한다. (전체 수, 판정이 예상과 다른 수, LCD 문구가 다른 수)."""
    total = 0
    mismatched = 0
    lcd_mismatched = 0
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            total += 1
            taps_ms = parse_taps(row.get("taps_ms") or "")
            title = f"{total}번" + (f" {row['note']}" if row.get("note") else "")
            print(describe(taps_ms, title=title))
            line1, line2 = lcd_lines(taps_ms)
            print(f"  LCD: {line1} | {line2}")
            if pixel_text(taps_ms):
                print(f"  LCD 눈금(픽셀): {pixel_text(taps_ms)}")

            if row.get("lcd2"):
                if (line1, line2) == (row.get("lcd1") or "", row["lcd2"]):
                    print("  LCD 문구 일치")
                else:
                    lcd_mismatched += 1
                    print(f"  LCD 문구 다름 (예상: {row.get('lcd1')} | {row['lcd2']})")

            expected = (row.get("expected") or "").strip()
            if expected in ("open", "lock"):
                actual = "open" if recognize(taps_ms) else "lock"
                if actual == expected:
                    print("  예상과 일치")
                else:
                    mismatched += 1
                    print(f"  예상과 다름 (예상: {expected})")
            print()
    return total, mismatched, lcd_mismatched


def main():
    parser = argparse.ArgumentParser(description="노크 리듬 인식기 (재생 모드)")
    parser.add_argument("taps", nargs="*", help="노크 시각(ms). 예: 0 180 575 795")
    parser.add_argument("--file", help="taps_ms 열이 있는 CSV 파일")
    args = parser.parse_args()

    if args.taps:
        taps_ms = parse_taps(" ".join(args.taps))
        print(describe(taps_ms, title="입력"))
        print("  LCD: {} | {}".format(*lcd_lines(taps_ms)))
        if pixel_text(taps_ms):
            print(f"  LCD 눈금(픽셀): {pixel_text(taps_ms)}")
        return 0

    total, mismatched, lcd_mismatched = replay_file(args.file or DEFAULT_FILE)
    print(f"총 {total}건, 예상과 다른 판정 {mismatched}건, 예상과 다른 LCD 문구 {lcd_mismatched}건")
    return 1 if mismatched or lcd_mismatched else 0


if __name__ == "__main__":
    sys.exit(main())
