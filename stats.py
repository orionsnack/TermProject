"""실험 기록에서 거부율과 오승인율을 계산한다.

    python3 stats.py                    # logs/trials.csv
    python3 stats.py data/실험기록.csv

거부율(%)   = 등록 리듬이 잠긴 횟수 / 등록 리듬 전체 시도 × 100
오승인율(%) = 다른 리듬이 열린 횟수 / 다른 리듬 전체 시도 × 100

기록할 때 --expect open(등록 리듬) 또는 --expect lock(다른 리듬)을 준 시도만 센다.
"""

import csv
import sys

import config


def count(rows):
    """(시도, 열림, 잠김) 횟수."""
    opened = sum(1 for r in rows if r["result"] == "open")
    return len(rows), opened, len(rows) - opened


def percent(part, whole):
    return f"{part / whole * 100:.1f}%" if whole else "시도 없음"


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else config.LOG_PATH
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    registered = [r for r in rows if r.get("expected") == "open"]
    others = [r for r in rows if r.get("expected") == "lock"]
    unlabeled = len(rows) - len(registered) - len(others)

    print(f"기록 파일: {path}")
    print(f"{'구분':<10}{'시도':>6}{'열림':>6}{'잠김':>6}")
    tries, opened, locked = count(registered)
    print(f"{'등록 리듬':<10}{tries:>6}{opened:>6}{locked:>6}   거부율 {percent(locked, tries)}")
    tries, opened, locked = count(others)
    print(f"{'다른 리듬':<10}{tries:>6}{opened:>6}{locked:>6}   오승인율 {percent(opened, tries)}")

    # 메모(--note)별로 나눠서 보기: 어떤 종류의 리듬에서 오류가 났는지 확인용
    notes = []
    for r in registered + others:
        if r.get("note") and r["note"] not in notes:
            notes.append(r["note"])
    if notes:
        print("\n메모별")
        for note in notes:
            group = [r for r in registered + others if r.get("note") == note]
            tries, opened, locked = count(group)
            print(f"  {note}: 시도 {tries}, 열림 {opened}, 잠김 {locked}")

    if unlabeled:
        print(f"\n--expect 없이 기록된 {unlabeled}건은 계산에서 뺐습니다.")


if __name__ == "__main__":
    main()
