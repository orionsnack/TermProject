"""자유 기능: 연습 피드백. LCD(16글자 x 2줄)에 띄울 두 줄을 만든다.

윗줄   두드린 리듬을 글자로 그린 그림.  X = 노크, - = 쉬는 구간, 한 박 = 3칸
       등록 리듬을 정확히 치면  X--X-----X--X  가 나온다.
아랫줄 통과 여부와, 가장 많이 어긋난 간격이 얼마나 길거나 짧았는지.

판정 자체는 rhythm.recognize()에 맡기고, 여기서는 보여 줄 글자만 만든다.
센서나 LCD를 쓰지 않으므로 PC에서 그대로 실행하고 테스트할 수 있다.
"""

from rhythm import TAP_COUNT, TOLERANCE_PERCENT, intervals, is_valid, recognize

LCD_WIDTH = 16
COLUMNS_PER_BEAT = 3   # 16칸 안에 한 박-두 박-한 박(4박)이 들어가는 가장 큰 값


def rhythm_line(taps_ms):
    """노크 네 번의 위치를 X로, 그 사이를 -로 그린다. 한 박이 3칸이 되게 맞춘다."""
    gaps = intervals(taps_ms)
    beat = (gaps[0] + gaps[2]) / 2
    first = taps_ms[0]

    columns = []
    for tap in taps_ms:
        column = int((tap - first) / beat * COLUMNS_PER_BEAT + 0.5)   # 반올림
        if columns and column <= columns[-1]:
            column = columns[-1] + 1        # 너무 가까운 두 노크가 한 칸에 겹치지 않게
        columns.append(column)

    cells = ["-"] * (columns[-1] + 1)
    for column in columns:
        cells[column] = "X"
    line = "".join(cells)
    if len(line) > LCD_WIDTH:               # 화면보다 길면 잘라 내고 끝에 > 표시
        line = line[:LCD_WIDTH - 1] + ">"
    return line


def rounded_percent(part, whole):
    """part / whole 를 반올림한 정수 %. 노크 시각이 정수면 오차 없이 계산된다."""
    return int((200 * abs(part) + whole) // (2 * whole))


def feedback_line(taps_ms):
    """통과 여부와, 가장 많이 어긋난 간격 하나를 알려 준다.

    한 박 = (첫 간격 + 마지막 간격) / 2 이므로 어긋나는 방식은 두 가지뿐이다.
      가운데 간격이 두 박보다 길거나 짧다          → MID
      첫 간격과 마지막 간격의 길이가 서로 다르다   → 더 긴 쪽을 1ST 또는 3RD로 표시
    """
    first, middle, last = intervals(taps_ms)
    two_beats = first + last                 # 한 박의 2배 = 가운데 간격의 목표

    # 두 값 모두 '목표에서 벗어난 비율'의 분자다. 분모는 둘 다 two_beats.
    #   가운데: (middle - 두 박) / 두 박
    #   첫 간격: (first - 한 박) / 한 박 = (first - last) / (first + last)
    middle_error = middle - two_beats
    edge_error = first - last

    if abs(middle_error) >= abs(edge_error):
        name, error = "MID", middle_error
    else:
        name, error = ("1ST", edge_error) if edge_error > 0 else ("3RD", -edge_error)
    percent = rounded_percent(error, two_beats)

    if recognize(taps_ms):
        if percent == 0:
            return "PASS  PERFECT"
        sign = "+" if error > 0 else "-"
        return f"PASS  {name} {sign}{min(percent, TOLERANCE_PERCENT)}%"

    # 잠김인데 반올림 때문에 20 %로 보이면 헷갈리므로 최소 21 %로 표시한다.
    percent = max(percent, TOLERANCE_PERCENT + 1)
    return f"{name} {percent}% {'LONG' if error > 0 else 'SHORT'}"


def lcd_lines(taps_ms):
    """한 번의 시도에 대해 LCD 윗줄과 아랫줄 문자열을 돌려준다 (각각 16글자 이하)."""
    try:
        taps = list(taps_ms)
    except TypeError:
        taps = []

    if len(taps) != TAP_COUNT:
        knocks = "KNOCK" if len(taps) == 1 else "KNOCKS"
        return "LOCKED", f"{len(taps)} {knocks} NEED {TAP_COUNT}"[:LCD_WIDTH]
    if not is_valid(taps):
        return "LOCKED", "BAD TIME ORDER"
    return rhythm_line(taps), feedback_line(taps)[:LCD_WIDTH]
