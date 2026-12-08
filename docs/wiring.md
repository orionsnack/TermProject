# 배선과 준비

핀 번호는 과제에서 정해 주지 않아서 이 레포에서 임의로 골랐다. 바꾸려면 `config.py`의 값만 고치면 된다. 센서 연결은 과제 안내에 "수업에서 사용한 방식"을 따르라고 되어 있으니, 수업에서 배운 방식과 다르면 그쪽을 따른다.

배선은 반드시 전원을 끈 상태에서 한다.

## 핀 배치

| 부품 | 부품 쪽 | 라즈베리파이 (BCM) | 헤더 핀 번호 |
|---|---|---|---|
| ADXL345 | 3V3 | 3.3V | 1 |
| ADXL345 | CS | 3.3V | 17 |
| ADXL345 | GND | GND | 6 |
| ADXL345 | SDA | GPIO 2 (SDA) | 3 |
| ADXL345 | SCL | GPIO 3 (SCL) | 5 |
| ADXL345 | SDO | 브레드보드 GND 레일 | - |
| ADXL345 | 5V, VS, INT1, INT2 | 연결 안 함 | - |
| 빨강 LED | 1.3 kΩ 저항 → LED → GND | GPIO 17 | 11 |
| 노랑 LED | 1.3 kΩ 저항 → LED → GND | GPIO 27 | 13 |
| 초록 LED | 1.3 kΩ 저항 → LED → GND | GPIO 22 | 15 |
| 버튼 | 버튼 → GND | GPIO 23 | 16 |
| 공통 GND | 브레드보드 GND 레일 | GND | 9 |
| LCD (자유 기능) | VCC | 5V | 2 |
| LCD (자유 기능) | GND | 브레드보드 GND 레일 | - |
| LCD (자유 기능) | SDA | 레벨 컨버터 HV1 | - |
| LCD (자유 기능) | SCL | 레벨 컨버터 HV2 | - |
| 레벨 컨버터 | LV | 3.3V 줄 | 1 또는 17 |
| 레벨 컨버터 | HV | 5V 줄 | 2 또는 4 |
| 레벨 컨버터 | GND | 브레드보드 GND 레일 | - |
| 레벨 컨버터 | LV1 | 센서 SDA와 같은 브레드보드 줄 (GPIO 2) | 3 |
| 레벨 컨버터 | LV2 | 센서 SCL과 같은 브레드보드 줄 (GPIO 3) | 5 |

라즈베리파이에서 나가는 선은 기본 장치 10가닥(센서 5, LED 3, 버튼 1, 공통 GND 1)에 LCD용 5V 1가닥이 더해져 11가닥이다.

## ADXL345

우리 팀 모듈은 핀이 두 줄이다.

```
한쪽 줄:   5V   3V3  GND  VS   CS
반대쪽 줄: SCL  SDA  SDO  INT2 INT1
```

- 센서는 상자 뚜껑 안쪽에 절연 테이프로 붙이고, 쓰는 핀마다 점퍼선으로 브레드보드에 연결했다.
- 전원은 모듈의 3V3 핀에 3.3V(1번)를 넣는다. 모듈의 5V 핀은 쓰지 않고, 5V와 3V3에 동시에 전원을 넣지 않는다.
- CS는 3.3V(17번)에 연결한다. CS가 HIGH여야 I2C 모드로 동작하고, 비워 두면 `i2cdetect`에 안 잡힐 수 있다.
- SDO는 GND 레일에 연결한다. SDO가 LOW면 I2C 주소가 `0x53`, HIGH면 `0x1D`다. `config.py`의 `ADXL345_ADDRESS`와 맞아야 한다.
- VS, INT1, INT2는 비워 둔다. VS는 참고한 판매처 문서에 설명이 없어서 연결하지 않았다. 수업 자료에 VS 연결이 나오면 그쪽을 따른다.
- 이 배선은 같은 핀 배열을 가진 모듈의 판매처 안내([ShillehTek ADXL345 매뉴얼](https://shillehtek.com/blogs/shillehtek-product-manuals/shillehtek-adxl345-pre-soldered-3-axis-digital-angle-acceleration-sensor-module-manual))를 따른 것이다. 실제 장치에서 `i2cdetect`에 `53`으로 잡히고 정상 동작하는 것을 확인했다.
- 센서는 단단히 고정한다. 헐겁게 붙어 있으면 노크 한 번에 센서가 따로 덜컹거려서 여러 번으로 세어질 수 있다. 채점 항목에도 "안정적인 센서 고정"이 있다.

## LCD (자유 기능)

I2C 백팩(핀 4개: GND, VCC, SDA, SCL)이 붙은 16x2 LCD 기준이다. LCD는 5V로 동작하고 라즈베리파이의 GPIO는 3.3V 기준이라, 수업(5주차 I2C)에서 배운 대로 SDA와 SCL은 레벨 컨버터를 거쳐 연결한다.

- VCC는 헤더 2번(5V)에 연결한다. 이 종류의 LCD는 5V로 동작한다.
- GND는 브레드보드 GND 레일에 연결한다.
- SDA와 SCL은 레벨 컨버터의 HV1, HV2에 꽂는다. 같은 채널의 LV1, LV2는 센서의 SDA 핀, SCL 핀이 꽂힌 브레드보드 줄에 각각 연결한다. I2C는 여러 장치가 같은 두 선을 나눠 쓰므로, 3.3V 쪽에는 라즈베리파이와 센서가, 5V 쪽에는 LCD가 놓인다.
- 레벨 컨버터의 LV에는 3.3V, HV에는 5V, GND에는 GND 레일을 연결한다. LV와 HV를 바꿔 꽂지 않는다.
- 연결 후 `i2cdetect -y 1`에 `53`(센서)과 `27`(LCD)이 같이 보여야 한다. `3f`로 보이면 `config.py`의 `LCD_ADDRESS`를 `0x3F`로 바꾼다.
- 백라이트는 켜졌는데 글자가 안 보이면 LCD 뒷면의 파란 가변저항을 돌려 명암을 맞춘다.
- 처음에는 LCD의 SDA와 SCL을 센서 줄에 바로 꽂았는데, 5V 쪽으로 풀업되는 LCD 신호가 3.3V용 GPIO에 그대로 걸리는 문제가 있어 레벨 컨버터를 넣는 것으로 바꿨다 (12.08).
- 참고: [SunFounder I2C LCD1602 안내](https://docs.sunfounder.com/projects/sf-components/en/latest/component_i2c_lcd.html)

## LED

LED마다 GPIO 핀을 따로 쓴다.

```
GPIO 핀 ── 1.3 kΩ ── LED 긴 다리(+)   LED 짧은 다리(-) ── GND
```

저항은 실물에 꽂은 값 1.3 kΩ(색띠 갈-주-검-갈-갈)이다. 수업 실습은 220 Ω, 과제 안내의 예시는 330 Ω이었다. 값이 커서 LED가 조금 어둡지만 상태를 구분하는 데는 충분하다.

## 버튼

```
GPIO 23 ── 버튼 ── GND
```

외부 저항은 달지 않는다. 코드에서 내부 풀업을 켜기 때문에 평소엔 HIGH, 누르면 LOW가 된다 (`Button(pin, pull_up=True)`).

버튼은 센서에서 멀리 둔다. 버튼을 누르는 충격이 노크로 잡힐 수 있어서다.

## 라즈베리파이 준비

아래 명령은 Raspberry Pi OS 기준으로 적었고, 이 레포를 만든 시점에 실제 라즈베리파이에서 돌려 보지는 못했다. OS 버전에 따라 패키지 이름이 다를 수 있다.

1. I2C 켜기

   ```bash
   sudo raspi-config        # Interface Options → I2C → Enable
   ```

2. 라이브러리 설치

   ```bash
   sudo apt install -y python3-gpiozero python3-smbus2 i2c-tools
   ```

   apt 대신 가상환경을 쓴다면 `pip install -r requirements.txt`.

3. 센서 확인

   ```bash
   i2cdetect -y 1
   ```

   표에 `53`이 보이면 연결된 것이다.

## 첫 동작 확인

과제 안내의 확인 순서를 그대로 따른다.

1. `python3 main.py` 실행 → 빨강만 켜지는지
2. 버튼을 누름 → 3초 동안 노랑만 켜지는지
3. 아무것도 안 두드림 → 화면에 `노크 0회`, 빨강
4. 가볍게 한 번 두드림 → `노크 1회`, 빨강
5. 버튼만 눌렀는데 1회 이상이 나오면 → 버튼 위치를 옮기거나 [tuning.md](tuning.md)대로 임계값 조정

## 자주 나는 문제

| 증상 | 확인할 것 |
|---|---|
| `i2cdetect`에 아무것도 안 보임 | CS가 3.3V(17번)에 연결됐는지, I2C가 켜져 있는지, SDA/SCL이 바뀌지 않았는지, 3V3 핀이 1번에 연결됐는지 |
| `53` 대신 `1d`가 보임 | SDO가 HIGH로 읽힘. SDO를 GND 레일에 연결하거나 `ADXL345_ADDRESS`를 `0x1D`로 변경 |
| `ADXL345가 아닌 장치입니다` | 주소가 맞는 다른 장치가 연결됨. 센서 종류 확인 |
| `Remote I/O error` | 점퍼선 접촉 불량, 주소 불일치 (`0x53` / `0x1D`) |
| LED가 안 켜짐 | LED 방향(긴 다리가 GPIO 쪽), 핀 번호가 BCM 기준인지 |
| `LCD를 쓸 수 없어 LCD 없이 진행합니다` | `i2cdetect`에 `27`이나 `3f`가 보이는지, `LCD_ADDRESS`가 그 값과 같은지, VCC가 2번(5V)인지 |
| LCD 백라이트만 켜지고 글자가 없음 | 뒷면 가변저항으로 명암 조절 |
| LCD를 단 뒤 센서(`53`)가 사라짐 | SDA와 SCL을 서로 바꿔 꽂지 않았는지, 센서 선이 SDA 줄과 SCL 줄에 그대로 있는지 |
| LCD(`27`)만 안 보임 | LCD 선이 HV1, HV2에 꽂혔는지, 컨버터의 HV에 5V와 GND가 연결됐는지, LV와 HV 방향이 바뀌지 않았는지 |
| 버튼을 눌러도 반응 없음 | 버튼이 GND에 연결됐는지, 버튼 다리 방향(대각선 다리 사용) |
