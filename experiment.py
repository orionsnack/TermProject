"""실험 모드: 정해 둔 순서대로 시도를 받고, 끝나면 보고서용 표를 만든다.

    python3 experiment.py                    # 오류율 실험 (등록 리듬 10번 + 다른 리듬 10번)
    python3 experiment.py --n 20             # 종류별 횟수를 늘려서
    python3 experiment.py --plan feedback    # 자유 기능 검증 (피드백 없이 10번 + 있게 10번)

LCD와 터미널이 다음에 무엇을 두드릴지 알려 주므로, 버튼을 누르고 시키는 대로 치면 된다.
예상 결과(열림/잠김)는 계획에 미리 정해져 있어서 따로 적을 필요가 없다.

끝나면(중간에 Ctrl+C로 멈춰도) 두 파일이 생긴다.
    data/experiment-<날짜시각>.csv   시도마다 한 줄 (replay.py, stats.py로 다시 볼 수 있음)
    data/experiment-<날짜시각>.md    보고서에 옮길 표, 거부율·오승인율, 예상과 다르게 나온 시도
"""

import argparse
import os
import time
from datetime import datetime

import config
from display import describe
from main import (append_log, attempt_once, close_hardware, exit_on_sigterm, lcd_show,
                  open_hardware, prepare, print_attempt)
from stats import percent

RESULT_HOLD_S = 2.5     # 결과를 보여 준 뒤 다음 안내로 넘어가기 전 기다리는 시간


class Block:
    """같은 리듬을 여러 번 두드리는 한 묶음."""

    def __init__(self, note, lcd_label, expected, count, how, feedback=True):
        self.note = note              # 기록에 남는 이름 (한글)
        self.lcd_label = lcd_label    # LCD에 띄울 이름 (영어, 10글자 이하)
        self.expected = expected      # "open" 또는 "lock"
        self.count = count
        self.how = how                # 어떻게 두드리는지 (터미널 안내와 보고서에 씀)
        self.feedback = feedback      # False면 LCD 피드백과 터미널의 자세한 결과를 숨김


def make_plan(name, n):
    """실험 계획. 블록 목록을 돌려준다. 횟수가 0인 블록은 뺀다."""
    return [block for block in _plan_blocks(name, n) if block.count > 0]


def _plan_blocks(name, n):
    if name == "errors":
        return [
            Block("등록 리듬", "REGISTERED", "open", n,
                  "한 박 - 두 박 - 한 박 (똑똑, 쉬고, 똑똑)"),
            Block("같은 간격", "EVEN GAPS", "lock", n - n // 2,
                  "네 번을 같은 간격으로 (가운데 간격을 한 박으로 바꿈)"),
            Block("노크 5회", "5 KNOCKS", "lock", n // 2,
                  "등록 리듬 뒤에 한 번 더 (노크 횟수를 바꿈)"),
        ]
    if name == "feedback":
        return [
            Block("피드백 없음", "NO HINT", "open", n,
                  "등록 리듬. LCD에는 결과만, 간격 정보는 보여 주지 않음", feedback=False),
            Block("피드백 있음", "WITH HINT", "open", n,
                  "등록 리듬. LCD 피드백을 보면서 고쳐 가며 침"),
        ]
    raise ValueError(f"모르는 계획: {name}")


def trials(plan):
    """계획을 시도 하나하나로 편다: (전체 순번, 블록, 블록 안 순번)."""
    number = 0
    for block in plan:
        for index in range(block.count):
            number += 1
            yield number, block, index + 1


# ── 결과 정리 (PC에서도 테스트할 수 있는 순수 계산) ──────────────────

def summarize(plan, results):
    """results: (블록, 노크 시각, 열림 여부) 목록. 블록별 집계와 두 오류율을 돌려준다."""
    rows = []
    for block in plan:
        mine = [opened for b, _, opened in results if b is block]
        opened = sum(mine)
        rows.append({"block": block, "tries": len(mine), "opened": opened,
                     "locked": len(mine) - opened})

    registered = [r for r in rows if r["block"].expected == "open"]
    others = [r for r in rows if r["block"].expected == "lock"]
    reg_tries = sum(r["tries"] for r in registered)
    reg_locked = sum(r["locked"] for r in registered)
    oth_tries = sum(r["tries"] for r in others)
    oth_opened = sum(r["opened"] for r in others)

    unexpected = [(b, taps) for b, taps, opened in results
                  if opened != (b.expected == "open")]
    return {
        "rows": rows,
        "rejection": (reg_locked, reg_tries),        # 등록 리듬이 잠긴 횟수 / 시도
        "false_accept": (oth_opened, oth_tries),     # 다른 리듬이 열린 횟수 / 시도
        "unexpected": unexpected,
    }


def report_markdown(plan_name, plan, summary, started, finished, complete):
    """보고서에 옮겨 쓸 수 있는 마크다운."""
    lines = [f"# 실험 기록 ({started:%Y-%m-%d %H:%M})", ""]
    if not complete:
        lines += ["> 중간에 멈춘 실험이다. 계획한 시도를 다 하지 않았다.", ""]

    lines += [
        "## 조건",
        "",
        f"- 기간: {started:%H:%M:%S} ~ {finished:%H:%M:%S}",
        f"- 노크 검출 임계값: 높음 {config.THRESHOLD_HIGH_G} g / 낮음 {config.THRESHOLD_LOW_G} g,"
        f" 변화량 유지 시간 상수 {config.DECAY_MS:g} ms",
        f"- 센서 출력 속도 {config.SAMPLE_RATE_HZ} Hz, 입력 시간 {config.WINDOW_S:g} 초,"
        f" 허용 오차 ±20 %",
        "- 센서 고정 방법: (직접 적기)",
        "- 두드린 위치: (직접 적기, 사진 첨부)",
        "- 두드린 사람: (직접 적기)",
        "",
        "## 시험한 리듬",
        "",
        "| 구분 | 두드린 방법 | 예상 | 시도 |",
        "|---|---|---|---|",
    ]
    for row in summary["rows"]:
        b = row["block"]
        lines.append(f"| {b.note} | {b.how} | {'열림' if b.expected == 'open' else '잠김'} "
                     f"| {row['tries']} |")

    lines += ["", "## 결과", "", "| 구분 | 시도 | 열림 | 잠김 |", "|---|---|---|---|"]
    for row in summary["rows"]:
        lines.append(f"| {row['block'].note} | {row['tries']} | {row['opened']} "
                     f"| {row['locked']} |")
    lines.append("")

    if plan_name == "errors":
        locked, tries = summary["rejection"]
        opened, others = summary["false_accept"]
        lines += [
            f"- 거부율 = 등록 리듬이 잠긴 횟수 ÷ 등록 리듬 시도 × 100 = {locked} ÷ {tries} × 100"
            f" = **{percent(locked, tries)}**",
            f"- 오승인율 = 다른 리듬이 열린 횟수 ÷ 다른 리듬 시도 × 100 = {opened} ÷ {others} × 100"
            f" = **{percent(opened, others)}**",
        ]
    else:
        for row in summary["rows"]:
            lines.append(f"- {row['block'].note} 거부율 = {row['locked']} ÷ {row['tries']} × 100"
                         f" = **{percent(row['locked'], row['tries'])}**")
        lines += ["", "피드백 없음을 먼저 했으므로, 뒤에 한 쪽이 연습이 더 된 상태다 (순서 효과)."
                  " 차이가 전부 피드백 덕분이라고 말할 수는 없다."]

    lines += ["", "## 예상과 다르게 판정된 시도", ""]
    if summary["unexpected"]:
        lines.append("보고서 4번(오류 원인과 개선 방안)에 하나를 골라 쓴다.")
        lines.append("")
        for block, taps in summary["unexpected"]:
            lines += ["```", describe(taps, title=f"{block.note} (예상: "
                      f"{'열림' if block.expected == 'open' else '잠김'})"), "```", ""]
    else:
        lines += ["없음. 보고서 4번은 개발 중 발견하고 해결한 문제로 대신 쓸 수 있다.", ""]

    lines += ["## 해석", "", "(직접 적기: 두 비율이 무엇을 뜻하는지, 왜 그렇게 나왔는지)", ""]
    return "\n".join(lines)


# ── 실물 진행 ─────────────────────────────────────────────────────────

def lcd_prompt(number, total, block):
    return f"{number}/{total} {block.lcd_label}"[:16], "PRESS BUTTON"


def run_experiment(sensor, button, leds, plan, plan_name, out_base, lcd=None):
    """계획대로 시도를 받는다. 시도마다 CSV에 바로 쓰고, 끝나면 마크다운을 쓴다."""
    total = sum(block.count for block in plan)
    csv_path, md_path = out_base + ".csv", out_base + ".md"
    folder = os.path.dirname(out_base)
    if folder:
        os.makedirs(folder, exist_ok=True)

    started = datetime.now()
    results = []
    complete = False
    try:
        baseline = prepare(sensor, leds, lcd)
        current = None
        for number, block, index in trials(plan):
            if block is not current:
                current = block
                print(f"\n=== {block.note}: {block.count}번 ===")
                print(f"    {block.how}")
                print(f"    예상 결과: {'열림' if block.expected == 'open' else '잠김'}")
            lcd_show(lcd, *lcd_prompt(number, total, block))
            print(f"\n[{number}/{total}] {block.note} {index}/{block.count}:"
                  " 버튼을 누르고 두드리세요.")

            attempt = attempt_once(sensor, button, leds, baseline, lcd,
                                   show_feedback=block.feedback)
            results.append((block, attempt.taps_ms, attempt.opened))
            append_log(csv_path, block.expected, attempt.taps_ms, attempt.opened, block.note)

            matched = attempt.opened == (block.expected == "open")
            verdict = (f"{'열림' if attempt.opened else '잠김'}"
                       f" ({'예상대로' if matched else '예상과 다름'})")
            if block.feedback:
                print_attempt(f"{number}/{total}", attempt, lcd)
                print(f"  → {verdict}")
            else:
                print(f"  → {verdict}")      # 피드백 없는 조건: 간격 정보를 보여 주지 않는다
            time.sleep(RESULT_HOLD_S)
        complete = True
    finally:
        summary = summarize(plan, results)
        with open(md_path, "w", encoding="utf-8") as f:
            f.write(report_markdown(plan_name, plan, summary, started, datetime.now(), complete))
        print(f"\n기록: {csv_path}")
        print(f"보고서용 표: {md_path}")
        lcd_show(lcd, "EXPERIMENT DONE" if complete else "STOPPED",
                 f"{len(results)}/{total} TRIALS")
    return summary


def parse_args():
    parser = argparse.ArgumentParser(description="노크 리듬 인식기 (실험 모드)")
    parser.add_argument("--plan", choices=["errors", "feedback"], default="errors",
                        help="errors: 거부율·오승인율, feedback: 자유 기능 검증")
    parser.add_argument("--n", type=int, default=10,
                        help="종류별 횟수. errors는 등록 리듬 n번 + 다른 리듬 n번")
    parser.add_argument("--out", default=None, help="결과 파일 이름 (확장자 없이)")
    return parser.parse_args()


def main():
    args = parse_args()
    if args.n < 1:
        raise SystemExit("--n은 1 이상이어야 합니다")
    plan = make_plan(args.plan, args.n)
    out_base = args.out or os.path.join(
        "data", f"experiment-{args.plan}-{datetime.now():%m%d-%H%M}")

    exit_on_sigterm()
    sensor, button, leds, lcd = open_hardware()
    try:
        summary = run_experiment(sensor, button, leds, plan, args.plan, out_base, lcd)
        if args.plan == "errors":
            print("거부율 {} / 오승인율 {}".format(percent(*summary["rejection"]),
                                                percent(*summary["false_accept"])))
    except KeyboardInterrupt:
        print("\n중간에 멈췄습니다. 지금까지 한 시도는 저장했습니다.")
    finally:
        close_hardware(sensor, leds, lcd)


if __name__ == "__main__":
    main()
