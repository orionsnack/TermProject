"""노크 리듬 판정.

등록 리듬은 노크 네 번이고, 세 간격이 한 박 - 두 박 - 한 박이다.
센서나 GPIO를 쓰지 않는 순수 계산이라 PC에서도 그대로 실행된다.
실물 모드(main.py)와 재생 모드(replay.py)가 같은 recognize()를 쓴다.
"""

TAP_COUNT = 4            # 등록 리듬의 노크 횟수
BEATS = (1, 2, 1)        # 세 간격의 목표 길이 (박 단위)
TOLERANCE_PERCENT = 20   # 허용 오차 ±20 %, 경계값 포함


def is_valid(taps_ms):
    """노크 시각 리스트가 판정 가능한 형태인지 확인한다.

    정확히 네 개의 숫자이고, 뒤로 갈수록 커져야 한다.
    빈 입력, 횟수가 다른 입력, 중복 시각, 역순 시각은 모두 False.
    """
    try:
        taps = list(taps_ms)
    except TypeError:            # None처럼 리스트가 아닌 입력
        return False
    if len(taps) != TAP_COUNT:
        return False
    for t in taps:
        if isinstance(t, bool) or not isinstance(t, (int, float)):
            return False
    # a < b 가 하나라도 거짓이면 중복(a == b)이거나 역순(a > b)이다.
    return all(a < b for a, b in zip(taps, taps[1:]))


def intervals(taps_ms):
    """연속한 두 노크의 시간 차. 노크 네 번이면 간격 세 개."""
    taps = list(taps_ms)
    return [b - a for a, b in zip(taps, taps[1:])]


def beat_ms(gaps):
    """한 박 = (첫 간격 + 마지막 간격) / 2."""
    return (gaps[0] + gaps[-1]) / 2


def tolerance_range(beats, beat):
    """목표가 beats 박인 간격의 허용 범위 (최소, 최대). 화면 표시용."""
    target = beats * beat
    return (target * (100 - TOLERANCE_PERCENT) / 100,
            target * (100 + TOLERANCE_PERCENT) / 100)


def within_tolerance(gap, target):
    """간격 gap이 목표 길이 target의 ±20 % 안에 있는지. 경계값은 포함.

        |gap - target| <= 0.20 * target

    0.2는 이진수로 정확히 표현되지 않는 수라서, 양변에 100을 곱해
    정수 비율(20 대 100)로 비교한다. 노크 시각이 정수 ms면 한 박은
    x.0 또는 x.5로 떨어지므로 이 비교에는 반올림이 전혀 끼어들지 않는다.
    """
    return 100 * abs(gap - target) <= TOLERANCE_PERCENT * target


def recognize(taps_ms):
    """노크 시각 리스트(ms)가 등록 리듬이면 True(열림), 아니면 False(잠김).

    taps_ms: 첫 노크를 0 ms로 한 노크 시각 리스트. 예) [0, 180, 575, 795]
    """
    # 1) 노크가 정확히 네 번이고 시간 순서가 맞는지
    if not is_valid(taps_ms):
        return False

    # 2) 세 간격
    gaps = intervals(taps_ms)

    # 3) 한 박 = (첫 간격 + 마지막 간격) / 2
    beat = beat_ms(gaps)

    # 4) 첫·마지막 간격은 한 박, 가운데 간격은 두 박과 비교
    return all(within_tolerance(gap, beats * beat)
               for gap, beats in zip(gaps, BEATS))
