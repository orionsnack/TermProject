"""가속도 변화량으로 노크를 검출한다.

센서에서 읽은 (x, y, z) 값만 받아서 계산하므로 센서 없이도 테스트할 수 있다.

검출 방법
1. 기준값: 가만히 둔 상태에서 잰 축별 평균 (중력과 센서 오프셋이 들어 있다).
2. 변화량: 현재 값과 기준값의 차이를 세 축으로 합친 크기 (단위 g).
3. 높은 임계값을 처음 넘는 순간을 노크 한 번으로 기록한다.
4. 변화량이 낮은 임계값 아래로 내려간 뒤에만 다음 노크를 받는다.
   한 번 두드린 뒤 남는 잔진동을 여러 번으로 세지 않기 위해서다.
5. 버튼을 누르고 떼는 동안처럼 '세면 안 되는 구간'의 샘플은 muted로 넘긴다.
   그 구간에서 높은 임계값을 넘은 진동은 노크 대신 무시 목록에 남기고,
   다른 진동과 똑같이 낮은 임계값 아래로 내려와야 다음 노크를 받는다.
   그래서 버튼 진동의 꼬리가 구간이 끝난 뒤에 노크로 잡히는 일도 없다.
"""

import math


def average(samples):
    """(x, y, z) 샘플 여러 개의 축별 평균. 기준값 계산에 쓴다."""
    samples = list(samples)
    if not samples:
        raise ValueError("기준값을 구할 샘플이 없습니다")
    n = len(samples)
    return tuple(sum(s[axis] for s in samples) / n for axis in range(3))


def change(xyz, baseline):
    """기준값에서 얼마나 벗어났는지 (세 축 차이의 유클리드 크기)."""
    return math.sqrt(sum((v - b) ** 2 for v, b in zip(xyz, baseline)))


class KnockDetector:
    """임계값 두 개(히스테리시스)로 노크 시각을 기록한다."""

    def __init__(self, baseline, high, low, decay_ms=0.0):
        if not low < high:
            raise ValueError("낮은 임계값은 높은 임계값보다 작아야 합니다")
        self.baseline = baseline
        self.high = high          # 이 값을 넘으면 노크
        self.low = low            # 이 값 아래로 내려와야 다음 노크 허용
        self.decay_ms = decay_ms  # 직전 변화량이 약 37 %(1/e)로 줄어드는 시간 (0이면 사용 안 함)
        self.level = 0.0          # 현재 변화량
        self.armed = True         # True면 다음 노크를 받을 준비가 된 상태
        self.taps_ms = []         # 기록된 노크 시각
        self.ignored_ms = []      # muted 구간에서 노크처럼 보였지만 세지 않은 진동의 시각
        self._last_t = None

    def update(self, t_ms, xyz, muted=False):
        """샘플 하나를 처리한다. 이번 샘플에서 새 노크가 잡혔으면 True.

        muted가 True면 노크로 세지 않는다. 변화량과 다음 노크를 받을 준비 상태는
        평소처럼 갱신하므로, 구간이 끝난 뒤에도 진동이 잦아들어야 다음 노크를 받는다.
        """
        raw = change(xyz, self.baseline)

        # 진동은 +와 - 사이를 오가서, 아직 흔들리는 중에도 변화량이 순간적으로
        # 0 근처까지 떨어진다. 그 순간에 '낮은 임계값 아래'로 잘못 판단하지 않도록
        # 직전 값을 decay_ms 시간 상수로 줄인 값과 지금 값 중 큰 쪽을 쓴다 (포락선).
        if self.decay_ms > 0 and self._last_t is not None:
            held = self.level * math.exp(-(t_ms - self._last_t) / self.decay_ms)
            self.level = max(raw, held)
        else:
            self.level = raw
        self._last_t = t_ms

        if self.armed and self.level > self.high:
            self.armed = False
            if muted:
                self.ignored_ms.append(t_ms)
                return False
            self.taps_ms.append(t_ms)
            return True
        if not self.armed and self.level < self.low:
            self.armed = True
        return False


def to_relative(taps_ms):
    """첫 노크를 0 ms로 두고 정수 ms로 맞춘다. recognize()의 입력 형태."""
    if not taps_ms:
        return []
    first = taps_ms[0]
    return [round(t - first) for t in taps_ms]
