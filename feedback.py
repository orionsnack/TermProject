"""자유 기능: 연습 피드백. LCD(16글자 x 2줄)에 띄울 내용을 만든다.

윗줄   두드린 리듬을 그린 그림. 한 박이 글자 3칸(= 15픽셀)이 되게 맞춘다.
       글자로 그리면   X--X-----X--X   (X = 노크, - = 쉬는 구간)
       픽셀로 그리면 같은 폭 안에서 5배 촘촘하게, 목표 위치와 나란히 보인다.
아랫줄 통과 여부(PASS / FAIL)와, 가장 많이 어긋난 간격이 얼마나 길거나 짧았는지.
       예) PASS  MID -15%   FAIL  MID -48%   (-는 짧음, +는 김)

판정 자체는 rhythm.recognize()에 맡기고, 여기서는 보여 줄 내용만 만든다.
센서나 LCD를 쓰지 않으므로 PC에서 그대로 실행하고 테스트할 수 있다.
"""

from rhythm import BEATS, TAP_COUNT, TOLERANCE_PERCENT, intervals, is_valid, recognize

LCD_WIDTH = 16
COLUMNS_PER_BEAT = 3     # 16칸 안에 한 박-두 박-한 박(4박)이 들어가는 가장 큰 값
PIXELS_PER_COLUMN = 5    # LCD 글자 한 칸은 가로 5픽셀
PIXELS_PER_BEAT = COLUMNS_PER_BEAT * PIXELS_PER_COLUMN    # 한 박 = 15픽셀
LCD_PIXELS = LCD_WIDTH * PIXELS_PER_COLUMN                # 화면 폭 = 80픽셀

# 등록 리듬을 정확히 쳤을 때 노크가 찍히는 픽셀: 0, 15, 45, 60
TARGET_PIXELS = tuple(sum(BEATS[:i]) * PIXELS_PER_BEAT for i in range(TAP_COUNT))


def positions(taps_ms, units_per_beat):
    """노크 네 번의 가로 위치. 첫 노크가 0이고 한 박이 units_per_beat 칸이다."""
    gaps = intervals(taps_ms)
    beat = (gaps[0] + gaps[2]) / 2
    first = taps_ms[0]

    result = []
    for tap in taps_ms:
        position = int((tap - first) / beat * units_per_beat + 0.5)   # 반올림
        if result and position <= result[-1]:
            position = result[-1] + 1      # 너무 가까운 두 노크가 겹치지 않게
        result.append(position)
    return result


# ── 윗줄: 글자로 그리기 (한 칸 = 한 박의 1/3) ─────────────────────────

def rhythm_line(taps_ms):
    """노크 위치를 X로, 그 사이를 -로 그린다."""
    columns = positions(taps_ms, COLUMNS_PER_BEAT)
    cells = ["-"] * (columns[-1] + 1)
    for column in columns:
        cells[column] = "X"
    line = "".join(cells)
    if len(line) > LCD_WIDTH:               # 화면보다 길면 잘라 내고 끝에 > 표시
        line = line[:LCD_WIDTH - 1] + ">"
    return line


# ── 윗줄: 픽셀로 그리기 (한 픽셀 = 한 박의 1/15) ──────────────────────

def pixel_positions(taps_ms):
    """노크 네 번의 가로 위치를 픽셀로. 정확히 치면 TARGET_PIXELS와 같다."""
    return positions(taps_ms, PIXELS_PER_BEAT)


def glyph(tick_pixels, has_target):
    """글자 한 칸(가로 5 x 세로 8 픽셀)의 그림. 줄마다 5비트 숫자 하나, 모두 8개.

        0~1번 줄  목표 위치 표시 (칸의 맨 왼쪽 픽셀)
        2번 줄    비움
        3~6번 줄  실제 노크 위치 (세로 막대)
        7번 줄    바닥 선

    목표와 실제가 같은 픽셀이면 위아래로 한 줄에 놓이고, 어긋나면 옆으로 벌어져 보인다.
    """
    rows = [0] * 8
    if has_target:
        rows[0] = rows[1] = 0b10000
    for pixel in tick_pixels:
        for row in (3, 4, 5, 6):
            rows[row] |= 0b10000 >> pixel
    rows[7] = 0b11111
    return tuple(rows)


def fine_picture(taps_ms):
    """윗줄을 픽셀 단위로 그린다. (16글자 문자열, 글자 그림 목록)을 돌려준다.

    문자열의 각 글자는 chr(번호)이고, 번호는 글자 그림 목록에서의 순서다.
    LCD가 직접 만든 글자를 8개까지만 기억하므로 같은 그림은 한 번만 넣는다.
    (노크가 든 칸 최대 4종 + 목표만 있는 칸 + 빈 칸 = 최대 6종)
    """
    ticks = pixel_positions(taps_ms)
    glyphs = []
    line = ""
    for column in range(LCD_WIDTH):
        left = column * PIXELS_PER_COLUMN
        inside = [p - left for p in ticks if left <= p < left + PIXELS_PER_COLUMN]
        rows = glyph(inside, has_target=left in TARGET_PIXELS)
        if rows not in glyphs:
            glyphs.append(rows)
        line += chr(glyphs.index(rows))
    if ticks[-1] >= LCD_PIXELS:             # 화면 밖으로 나간 노크가 있으면 끝에 > 표시
        line = line[:-1] + ">"
    return line, glyphs


def pixel_text(taps_ms):
    """터미널에 찍을 픽셀 위치 설명. 그림을 그릴 수 없는 입력이면 빈 문자열."""
    if not is_valid(taps_ms):
        return ""
    actual = ", ".join(str(p) for p in pixel_positions(list(taps_ms)))
    target = ", ".join(str(p) for p in TARGET_PIXELS)
    return f"{actual} (목표 {target})"


# ── 아랫줄: 문구 ──────────────────────────────────────────────────────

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

    sign = "+" if error > 0 else "-"         # +는 목표보다 김, -는 짧음

    if recognize(taps_ms):
        if percent == 0:
            return "PASS  PERFECT"
        return f"PASS  {name} {sign}{min(percent, TOLERANCE_PERCENT)}%"

    # 잠김인데 반올림 때문에 20 %로 보이면 헷갈리므로 최소 21 %로 표시한다.
    percent = max(percent, TOLERANCE_PERCENT + 1)
    return f"FAIL  {name} {sign}{percent}%"


# ── 두 줄 합치기 ──────────────────────────────────────────────────────

def lcd_lines(taps_ms):
    """글자만 쓴 두 줄 (각각 16글자 이하). 터미널 출력과 기록, 테스트에 쓴다."""
    try:
        taps = list(taps_ms)
    except TypeError:
        taps = []

    if len(taps) != TAP_COUNT:
        knocks = "KNOCK" if len(taps) == 1 else "KNOCKS"
        return "FAIL", f"{len(taps)} {knocks} NEED {TAP_COUNT}"[:LCD_WIDTH]
    if not is_valid(taps):
        return "FAIL", "BAD TIME ORDER"
    return rhythm_line(taps), feedback_line(taps)[:LCD_WIDTH]


def lcd_screen(taps_ms, fine=True):
    """LCD에 보낼 내용: (윗줄, 아랫줄, 등록할 글자 그림 목록).

    fine이 True이고 노크가 네 번이면 윗줄을 픽셀 그림으로 바꾼다.
    그 밖에는 lcd_lines()와 같고 글자 그림 목록은 비어 있다.
    """
    line1, line2 = lcd_lines(taps_ms)
    if fine and is_valid(taps_ms):
        line1, glyphs = fine_picture(list(taps_ms))
        return line1, line2, glyphs
    return line1, line2, []
