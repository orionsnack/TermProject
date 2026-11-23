"""한 번의 시도를 화면에 보여 줄 글로 만든다. 실물 모드와 재생 모드가 같이 쓴다."""

from rhythm import (BEATS, TAP_COUNT, beat_ms, intervals, is_valid, recognize,
                    tolerance_range, within_tolerance)

GAP_NAMES = ("첫", "가운데", "마지막")


def num(value):
    """200.0 → '200', 187.5 → '187.5'"""
    return f"{value:g}"


def result_text(opened):
    return "열림 (초록불)" if opened else "잠김 (빨간불)"


def describe(taps_ms, title="시도"):
    """노크 횟수, 시각, 간격, 한 박, 허용 범위, 판정을 여러 줄 글로 돌려준다."""
    try:
        taps = list(taps_ms)
    except TypeError:
        taps = []

    opened = recognize(taps_ms)
    lines = [f"[{title}] 노크 {len(taps)}회"]
    if taps:
        lines.append("  노크 시각(ms): " + ", ".join(num(t) for t in taps))

    if len(taps) != TAP_COUNT:
        lines.append(f"  판정: {result_text(opened)}")
        lines.append(f"  이유: 노크가 {TAP_COUNT}회가 아님")
        return "\n".join(lines)

    if not is_valid(taps):
        lines.append(f"  판정: {result_text(opened)}")
        lines.append("  이유: 노크 시각이 중복되었거나 순서가 뒤바뀜")
        return "\n".join(lines)

    gaps = intervals(taps)
    beat = beat_ms(gaps)
    one_low, one_high = tolerance_range(1, beat)
    two_low, two_high = tolerance_range(2, beat)
    lines.append("  간격(ms): " + " · ".join(num(g) for g in gaps))
    lines.append(f"  한 박: {num(beat)} ms")
    lines.append(f"  허용 범위: 첫·마지막 {num(one_low)}~{num(one_high)} ms"
                 f" / 가운데 {num(two_low)}~{num(two_high)} ms")
    lines.append(f"  판정: {result_text(opened)}")

    for name, gap, beats in zip(GAP_NAMES, gaps, BEATS):
        if not within_tolerance(gap, beats * beat):
            lines.append(f"  이유: {name} 간격 {num(gap)} ms가 허용 범위 밖")
    return "\n".join(lines)
