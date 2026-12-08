# 노크 리듬 인식기

2026 마이크로프로세서 텀프로젝트. 버튼을 누르고 3초 안에 장치(상자 뚜껑)를 네 번 두드려서, 간격이 **한 박 - 두 박 - 한 박**이면 초록불(열림), 아니면 빨간불(잠김)을 켜는 라즈베리파이 장치다.

- 과제 안내: https://knock-rhythm-lab-2026.timelessblock2.chatgpt.site/
- 과제 요약: [docs/assignment.md](docs/assignment.md)

## 장치 구성

- 라즈베리파이 4, ADXL345 가속도계(I2C), LED 3개(각 1.3 kΩ 저항), 버튼, LCD 1602(I2C, 레벨 컨버터를 거쳐 연결)
- 부품은 플라스틱 상자에 넣었다. LCD, 버튼, LED는 뚜껑 바깥에, 가속도계는 뚜껑 안쪽에 붙였고, 뚜껑을 두드린다.
- 배선은 [docs/wiring.md](docs/wiring.md)에 있다.

## 동작

| 상태 | LED | 설명 |
|---|---|---|
| 전원 들어옴 (부팅 중) | 3개 모두 | 전원을 꽂고 리눅스가 켜지는 동안 ([자동 실행](docs/autostart.md)을 설치했을 때) |
| 프로그램 시작 | 빨강 → 노랑 → 초록 → 3개 | LED를 하나씩 확인하고 시작을 알림 |
| 잠김 | 빨강 | 시작이 끝난 뒤, 또는 판정 결과가 잠김일 때 |
| 인식 중 | 노랑 | 버튼을 누른 순간부터 3초. 이 동안 두드린다 |
| 열림 | 초록 | 등록 리듬으로 판정됐을 때 |

결과는 다음 버튼을 누를 때까지 유지되고, 프로그램을 다시 켜지 않고 계속 쓸 수 있다. 매 시도마다 노크 횟수, 시각, 간격, 한 박, 판정이 화면에 나온다.

자유 기능으로 **연습 피드백**을 넣었다. LCD를 연결하면 노크를 받는 동안 `LISTENING...`이 뜨고, 판정 뒤에는 윗줄에 리듬 그림(목표 위치와 실제 위치를 픽셀 단위로 표시), 아랫줄에 `PASS  MID -15%`, `FAIL  MID -48%` 같은 문구가 뜬다. LCD가 없어도 기본 동작은 그대로다. 자세한 내용은 [docs/feedback.md](docs/feedback.md).

## 파일 구성

```
rhythm.py      판정 함수 recognize(taps_ms). 센서와 무관한 순수 계산
knock.py       가속도 변화량에서 노크 시각을 뽑는 로직 (임계값 두 개)
adxl345.py     ADXL345 가속도계 I2C 드라이버 (전체 해상도 ±16 g, 1 LSB = 3.9 mg)
config.py      핀 번호, 임계값, 시간 설정
display.py     시도 결과를 화면용 글로 만드는 함수
feedback.py    자유 기능: LCD에 띄울 리듬 그림과 피드백 문구 생성
lcd.py         I2C LCD1602 드라이버
main.py        실물 모드 (버튼 + LED + 센서)
replay.py      재생 모드 (기록된 노크 시각으로 판정만, PC에서 실행 가능)
monitor.py     임계값 정할 때 쓰는 변화량 실시간 표시
stats.py       실험 기록에서 거부율·오승인율 계산
experiment.py  실험 모드: 정해 둔 순서대로 시도를 받고 보고서용 표를 만듦
scripts/       install_autostart.sh: 전원만 넣으면 main.py가 시작되게 등록
data/          과제 예시 표, 자유 기능 검증 입력, 실험 기록
tests/         단위 테스트
docs/          배선, 알고리즘, 튜닝, 실험, 보고서 체크리스트
```

## 실행 방법

### PC에서 (센서 없이)

파이썬 3만 있으면 된다. 추가 설치는 필요 없다.

```bash
python3 replay.py                    # 과제 예시 표(data/examples.csv)로 판정 확인
python3 replay.py 0 180 575 795      # 노크 시각을 직접 넣어서 판정
python3 replay.py --file data/feedback_cases.csv   # LCD 피드백 문구 확인
python3 -m unittest -v               # 테스트 전체 실행
```

### 라즈베리파이에서

처음 한 번만 준비한다. 자세한 내용은 [docs/wiring.md](docs/wiring.md).

```bash
sudo raspi-config                    # Interface Options → I2C → Enable
sudo apt install -y python3-gpiozero python3-smbus2 i2c-tools
i2cdetect -y 1                       # 53이 보이면 센서, 27(또는 3f)이 보이면 LCD 연결 성공
```

실행 명령어:

```bash
python3 main.py                                        # 실물 모드
python3 replay.py --file logs/trials.csv               # 재생 모드 (실물 모드가 남긴 기록을 다시 판정)
python3 monitor.py                                     # 임계값 조정용
python3 experiment.py                                  # 실험: 거부율·오승인율 (등록 10 + 다른 리듬 10)
python3 experiment.py --plan feedback                  # 실험: 자유 기능 검증 (피드백 없이 10 + 있게 10)
python3 stats.py data/experiment-errors-1208-1350.csv  # 기록 파일로 오류율 다시 계산
```

실물 모드와 재생 모드는 같은 `rhythm.recognize()`를 쓴다.

### 명령행 옵션

| 명령 | 옵션 | 뜻 |
|---|---|---|
| `main.py` | `--expect open` / `--expect lock` | 실험용. 이번에 두드릴 리듬의 예상 결과를 기록에 남김 |
| | `--note "메모"` | 실험용. 어떤 리듬인지 기록에 남김 |
| | `--log 경로` | 기록 파일 경로 (기본 `logs/trials.csv`) |
| | `--no-log` | 기록을 남기지 않음 |
| `replay.py` | 노크 시각 (예: `0 180 575 795`) | 그 시각으로 판정하고 LCD에 뜰 문구를 보여 줌 |
| | `--file 경로` | CSV 파일의 시도를 모두 다시 판정 (주지 않으면 `data/examples.csv`) |
| `experiment.py` | `--plan errors` / `--plan feedback` | 오류율 실험 / 자유 기능 검증 (기본 `errors`) |
| | `--n 횟수` | 종류별 횟수 (기본 10). `errors`는 등록 리듬 n번 + 다른 리듬 n번 |
| | `--out 이름` | 결과 파일 이름 (확장자 없이). 주지 않으면 `data/experiment-<계획>-<월일-시분>` |
| `stats.py` | CSV 경로 | 그 파일로 거부율·오승인율 계산 (주지 않으면 `logs/trials.csv`) |
| `monitor.py` | 없음 | 0.2초마다 변화량 최댓값을 보여 줌 ([docs/tuning.md](docs/tuning.md)) |
| `scripts/install_autostart.sh` | 없음 / `--boot-leds` / `--print` / `--remove` | 자동 실행 등록 / 등록 + 부팅 중 LED 표시 / 등록할 내용만 보기 / 해제 |

### 기록 파일

실물 모드와 실험 모드는 시도마다 CSV에 한 줄을 남긴다. 실물 모드는 `logs/trials.csv`(git에 올리지 않음), 실험 모드는 `data/experiment-*.csv`에 쓴다.

| 열 | 내용 |
|---|---|
| `timestamp` | 시도한 시각 |
| `expected` | 예상 결과 (`open`, `lock`, 없으면 빈칸) |
| `taps_ms` | 노크 시각(ms)을 공백으로 구분. 첫 노크가 0. 노크가 없으면 빈칸 |
| `result` | 판정 (`open`, `lock`) |
| `note` | 메모 |

`replay.py --file`은 `taps_ms` 열만 있으면 읽는다. `expected` 열이 있으면 판정과, `lcd1`·`lcd2` 열이 있으면 LCD 두 줄과 비교해서 다른 것을 알려 주고, 하나라도 다르면 종료 코드 1로 끝난다. `stats.py`는 `expected`가 `open`이나 `lock`인 줄만 센다.

| `data/` 파일 | 내용 |
|---|---|
| `examples.csv` | 과제 안내의 예시 표 11건 (재생 모드 기본 입력) |
| `feedback_cases.csv` | 자유 기능 검증 입력 18건 ([docs/feedback.md](docs/feedback.md)) |
| `experiment-errors-1208-1334`, `-1350` (`.csv`, `.md`) | 12월 8일 실험 기록. 보고서에 쓴 두 번 |
| `experiment-errors-1208-1348` (`.csv`, `.md`) | 중간에 멈춘 실험 기록 (보고서 합계에는 넣지 않음) |

### 전원만 넣으면 시작하게 (자동 실행)

한 번 설치하면 원격 셸에 들어가지 않아도 전원 케이블을 꽂기만 하면 장치가 켜진다. 자세한 내용은 [docs/autostart.md](docs/autostart.md).

```bash
./scripts/install_autostart.sh --boot-leds   # 자동 실행 등록 + 부팅 중 LED 표시 (한 번만)
sudo reboot
journalctl -u knocklab -f -o cat             # 터미널 출력 보기 (노크 시각, 간격, 판정)
sudo systemctl stop knocklab                 # 직접 실행하거나 실험하기 전에 멈추기
sudo systemctl start knocklab                # 다시 자동 실행
```

## 설정

배선이나 임계값을 바꿀 때는 `config.py`만 고친다.

| 항목 | 기본값 | 뜻 |
|---|---|---|
| `PIN_LED_RED` / `YELLOW` / `GREEN` | 17 / 27 / 22 | LED 핀 (BCM 번호) |
| `PIN_BUTTON` | 23 | 시작 버튼 핀 (내부 풀업) |
| `I2C_BUS` | 1 | 센서와 LCD가 쓰는 I2C 버스 |
| `ADXL345_ADDRESS` | 0x53 | 가속도계 주소. SDO가 3.3V에 묶여 있으면 0x1D |
| `SAMPLE_RATE_HZ` | 200 | 센서 출력 속도 (100 / 200 / 400 / 800) |
| `POLL_SLEEP_S` | 0.001 | 센서를 다시 읽기 전에 쉬는 시간 |
| `BOOT_STEP_S` | 0.3 | 시작 신호에서 LED를 하나씩 켜는 간격 |
| `BOOT_ALL_ON_S` | 1.0 | 시작 신호에서 LED 셋을 같이 켜 두는 시간 |
| `WINDOW_S` | 3.0 | 노크를 받는 시간 |
| `BASELINE_S` | 0.5 | 시작할 때 기준값을 재는 시간 (이때 장치를 건드리지 않는다) |
| `BUTTON_SETTLE_MS` | 100 | 버튼이 눌린 동안과 뗀 뒤 이 시간은 노크로 세지 않음 (버튼 진동 대책) |
| `THRESHOLD_HIGH_G` | 0.25 | 이 변화량을 넘으면 노크 한 번 |
| `THRESHOLD_LOW_G` | 0.08 | 이 아래로 내려와야 다음 노크를 받음 |
| `DECAY_MS` | 20 | 변화량 감쇠 시간 상수 (잔진동 대책) |
| `LOG_PATH` | logs/trials.csv | 실물 모드의 기록 파일 |
| `LCD_ENABLED` | True | False면 LCD를 쓰지 않음 |
| `LCD_ADDRESS` | 0x27 | LCD의 I2C 주소. `i2cdetect`에 3f로 보이면 0x3F |
| `LCD_FINE_PICTURE` | True | 리듬 그림을 픽셀 단위로 그림. False면 `X`와 `-`로 그림 |

임계값은 우리 장치에서 잰 값으로 정했다. 장치나 센서 고정 방법이 바뀌면 [docs/tuning.md](docs/tuning.md)의 순서대로 다시 맞춘다.

## 문서

| 문서 | 내용 |
|---|---|
| [docs/assignment.md](docs/assignment.md) | 과제 요약 (일정, 평가 기준, 제출물) |
| [docs/wiring.md](docs/wiring.md) | 부품, 배선, 라즈베리파이 준비 |
| [docs/algorithm.md](docs/algorithm.md) | 노크 검출과 리듬 판정 설명, 계산 예시 |
| [docs/tuning.md](docs/tuning.md) | 임계값 정하는 순서, 증상별 대처 |
| [docs/experiment.md](docs/experiment.md) | 거부율·오승인율 실험 방법 |
| [docs/autostart.md](docs/autostart.md) | 전원만 넣으면 시작하게 하는 방법과 원리 |
| [docs/feedback.md](docs/feedback.md) | 자유 기능(연습 피드백) 설명, 검증 방법 |
| [docs/report-checklist.md](docs/report-checklist.md) | 보고서·제출물 체크리스트, 확인이 필요한 사항 |

## 검증 상태

| 항목 | 상태 |
|---|---|
| `recognize()` (예시 표, 경계값, 잘못된 입력) | PC 테스트 통과 |
| 노크 검출 로직 | 수식으로 만든 가짜 진동으로 테스트 통과 |
| 버튼 → 노랑 → 판정 → LED 흐름 | 가짜 센서 + gpiozero 모의 핀으로 테스트 통과 |
| ADXL345 드라이버 | 실물에서 동작 확인 (11.23) |
| 임계값 (0.25 g / 0.08 g) | `monitor.py`로 잰 값으로 정함. 약한 노크는 1회, 빠른 노크 두 번은 2회, 버튼만 누르면 0회로 세는 것 확인 (12.08) |
| 피드백 문구 (`feedback.py`) | PC 테스트 통과 |
| LCD 드라이버 (`lcd.py`) | 픽셀 그림, `LISTENING...`, `PASS`/`FAIL` 문구까지 실물에서 동작 (12.02) |
| 시작 신호, 종료 처리 | 가짜 장치로 실제 프로세스를 띄워 확인 |
| 자동 실행 (`install_autostart.sh --boot-leds`) | 실물에서 설치 후 전원 직후 LED 3개 → 하나씩 → 빨강 대기 → 정상 동작 확인 (12.02) |
| LCD 연결 (레벨 컨버터 경유) | `i2cdetect`에 `27`, `53`이 보이고 판정 화면이 정상으로 뜨는 것 확인 (12.08) |
| 실험 (12.08) | 두 번 실험해 등록 리듬 20번 중 19번 열림, 실제로 다른 리듬을 친 19번 모두 잠김. 기록은 `data/experiment-errors-1208-1334`, `-1350` |
