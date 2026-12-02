# 전원만 넣으면 시작하기

원격 셸로 들어가서 `python3 main.py`를 치지 않아도, 라즈베리파이에 전원 케이블을 꽂기만 하면 장치가 켜지고 빨간불(잠김)로 대기하게 만든다.

## 전원을 넣으면 일어나는 일

| 순서 | 언제 | LED | LCD | 누가 하는 일인가 |
|---|---|---|---|---|
| 1 | 전원을 넣고 몇 초 안 | 3개 모두 켜짐 | (아직 초기화 전) | 펌웨어가 `config.txt`를 읽고 LED 핀 3개를 켠다 |
| 2 | 리눅스가 켜지는 동안 (수십 초) | 3개 계속 켜짐 | | 아무 프로그램도 안 돈다. 1번에서 켠 상태가 유지된다 |
| 3 | 리눅스가 다 켜진 뒤 | 잠깐 꺼졌다가 빨강 → 노랑 → 초록 차례로 0.3초씩 | `POWER ON` / `STARTING...` | systemd가 `main.py`를 실행하고, `main.py`가 LED를 하나씩 확인한다 |
| 4 | | 3개 같이 1초 | | 프로그램 시작이 끝났다는 표시 |
| 5 | | 빨강 | `CALIBRATING` / `DON'T TOUCH` | 기준값 0.5초 측정. 이때 브레드보드를 건드리지 않는다 |
| 6 | | 빨강 | `READY` / `PRESS BUTTON` | 잠김 상태로 버튼을 기다린다 |

정리하면 **3개 켜짐 = 전원 들어옴(부팅 중)**, **하나씩 깜빡임 = 프로그램 시작**, **빨강 = 잠김 대기**다.

리눅스가 켜지는 시간은 라즈베리파이 모델과 SD 카드에 따라 다르다. 직접 재 보고 발표 때 말할 수 있게 적어 둔다: (직접 적기) 초

## 왜 세 단계로 나눴나

리눅스가 다 켜지기 전에는 `main.py`를 실행할 수 없다. 그래서 그 전에 할 일과 뒤에 할 일을 나눴다.

| 단계 | 방법 | 파일 |
|---|---|---|
| 전원 직후 표시 | 펌웨어 설정 `gpio=17,27,22=op,dh` | `/boot/firmware/config.txt` |
| 부팅 후 프로그램 실행 | 리눅스 서비스 관리자 systemd에 등록 | `/etc/systemd/system/knocklab.service` |
| 시작 표시, 잠김 대기 | `boot_signal()`, `prepare()` | `main.py` |

### 1. config.txt: 리눅스보다 먼저 LED 켜기

라즈베리파이는 PC의 BIOS 대신 `config.txt`라는 설정 파일을 쓰고, 이 파일은 CPU와 리눅스가 시작되기 전에 읽힌다 ([Raspberry Pi 문서](https://www.raspberrypi.com/documentation/computers/config_txt.html)). 여기에 `gpio` 줄을 넣으면 부팅할 때 핀의 모드와 값을 정할 수 있다.

```
gpio=17,27,22=op,dh
```

- `17,27,22`: 빨강, 노랑, 초록 LED 핀 (`config.py`의 번호에서 자동으로 만든다)
- `op`: 출력(output)으로 설정
- `dh`: 높은 전압으로 내보냄(driving high) → LED가 켜진다

리눅스는 이 핀을 따로 건드리지 않으므로 `main.py`가 실행될 때까지 켜진 채로 있다.

### 2. systemd: 부팅이 끝나면 main.py 실행

systemd는 라즈베리파이 OS가 부팅할 때 여러 프로그램을 차례로 실행하는 관리자다. 여기에 `knocklab`이라는 이름으로 등록한다. `scripts/install_autostart.sh`가 만드는 내용은 이렇다 (사용자 이름과 폴더는 설치할 때 자동으로 채워진다).

```ini
[Unit]
Description=Knock rhythm recognizer (microprocessor term project)

[Service]
Type=simple
User=sshssh031105
WorkingDirectory=/home/sshssh031105/raspberry/TermProject
ExecStart=/usr/bin/python3 -u /home/sshssh031105/raspberry/TermProject/main.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
```

| 줄 | 뜻 |
|---|---|
| `User` | 이 사용자 권한으로 실행. root가 아니어도 `gpio`, `i2c` 그룹이면 핀과 센서를 쓸 수 있다 |
| `WorkingDirectory` | 이 폴더에서 실행. `logs/trials.csv`가 여기에 쌓인다 |
| `ExecStart` | 실행할 명령. `-u`는 출력을 모아 두지 않고 바로 내보내서 로그에 즉시 보이게 한다 |
| `Restart=on-failure`, `RestartSec=3` | 에러로 꺼지면 3초 뒤 다시 실행 |
| `WantedBy=multi-user.target` | 부팅이 기본 단계까지 끝나면 실행 |

### 3. main.py: 시작 신호와 잠김 대기

```python
def main():
    exit_on_sigterm()                      # 종료 신호를 받으면 정리하고 끝냄
    sensor, button, leds, lcd = open_hardware()
    try:
        boot_signal(leds, lcd)             # LED 하나씩 → 셋 다 (시작 표시)
        run(...)                           # prepare(): 빨강 + 기준값 측정 → 대기
    finally:
        close_hardware(sensor, leds, lcd)  # LED, LCD 끄기
```

- `boot_signal()`: LED를 하나씩 켜서 세 개가 다 살아 있는지 보여 주고, 셋을 같이 1초 켠다.
- `prepare()`: 빨강을 켜고 기준값을 잰다. 그 뒤 `READY`를 띄우고 버튼을 기다린다.
- `exit_on_sigterm()`: `systemctl stop`이나 `sudo poweroff`를 하면 프로그램에 SIGTERM 신호가 온다. 이걸 처리하지 않으면 `finally`가 실행되지 않아 LED가 켜진 채로 남는다. 받으면 정상 종료하도록 바꿔서 `finally`에서 LED와 LCD를 끈다.

### 소리는 왜 안 썼나

실습 키트의 스피커로 소리를 낼 수도 있지만, 스피커는 GPIO 핀에 바로 물리기에는 전류가 커서 트랜지스터 같은 구동 회로가 더 필요하다. 또 소리가 나는 진동이 센서에 잡힐 수 있다. LED는 이미 달려 있어서 배선을 바꿀 필요가 없다.

## 설치 (한 번만)

라즈베리파이 원격 셸에서:

```bash
cd ~/raspberry/TermProject
git pull
./scripts/install_autostart.sh --boot-leds
sudo reboot
```

- `sudo`를 앞에 붙이지 않는다. 스크립트가 필요한 곳에서만 비밀번호를 묻는다.
- `--boot-leds`를 빼면 1번 단계(전원 직후 LED 켜기)는 빼고 자동 실행만 등록한다.
- 설치하기 전에 다른 창에서 돌리던 `main.py`는 Ctrl+C로 끈다. 같은 핀을 두 프로그램이 쓸 수 없다.
- 무엇을 바꾸는지 미리 보려면 `./scripts/install_autostart.sh --print`.

재부팅 뒤에는 전원 케이블을 뽑았다가 다시 꽂아서 위 표의 순서대로 되는지 확인한다.

## 터미널 출력 보기

자동으로 실행되면 터미널 창이 없으니 출력(노크 시각, 간격, 판정)이 systemd 로그로 간다. 판정 결과는 LED로 보이므로 시연에는 필요 없고(채점 항목의 "화면 표시"는 LED 상황별 표시를 뜻한다고 12.02에 확인), 간격을 자세히 보거나 문제를 찾을 때 라즈베리파이 커넥트 원격 셸에서 이걸 띄운다.

```bash
journalctl -u knocklab -f -o cat
```

`python3 main.py`로 직접 돌릴 때와 같은 내용이 실시간으로 나온다. 빠져나오려면 Ctrl+C (프로그램은 계속 돈다).

## 직접 실행하거나 실험할 때

자동 실행이 핀을 쓰고 있으면 `main.py`, `experiment.py`, `monitor.py`를 직접 실행할 수 없다 (`GPIO busy` 같은 오류). 잠깐 멈추고 쓴 뒤 다시 켠다.

```bash
sudo systemctl stop knocklab       # 멈추기 (LED가 꺼진다)
python3 experiment.py              # 직접 실행
sudo systemctl start knocklab      # 다시 자동 실행 (재부팅해도 된다)
```

코드를 고쳐서 `git pull`을 받은 뒤에도 `sudo systemctl restart knocklab`을 해야 새 코드로 돈다.

## 자동 실행 해제

```bash
./scripts/install_autostart.sh --remove
```

`--boot-leds`로 넣은 `config.txt` 줄은 남으니, 지우려면 안내대로 `config.txt`에서 해당 두 줄을 지운다. 원본은 `config.txt.bak-knocklab`으로 남아 있다.

## 안 될 때

| 증상 | 뜻 | 확인할 것 |
|---|---|---|
| 부팅이 끝나도 LED 3개가 계속 켜져 있음 | `main.py`가 실행되지 않음 | `systemctl status knocklab`, `journalctl -u knocklab -n 50` |
| 빨강 → 노랑 → 초록이 몇 초마다 반복 | `main.py`가 에러로 꺼졌다가 3초 뒤 재시작을 반복 | `journalctl -u knocklab -n 50`으로 에러 확인. 센서 선이 빠졌을 때 흔하다 |
| 전원을 넣어도 LED가 안 켜지고, 부팅 뒤에 하나씩 켜짐 | `config.txt` 설정이 안 들어감 | `grep -A1 knocklab /boot/firmware/config.txt`. 없으면 `--boot-leds`로 다시 설치 |
| `GPIO busy` 또는 `in use` | 자동 실행과 직접 실행이 겹침 | `sudo systemctl stop knocklab` |
| `Permission denied` | 사용자가 `gpio`, `i2c` 그룹에 없음 | `groups`로 확인, `sudo usermod -aG gpio,i2c $USER` 후 재부팅 |

## 확인한 것과 못 한 것

- 확인: `main.py`를 실제 프로세스로 띄워서(가짜 센서와 모의 핀) 시작 신호 → 기준값 측정 → 대기까지 가는 것, SIGTERM을 보내면 정리하고 정상 종료(코드 0)하는 것. 서비스 파일이 systemd 형식 검사(`systemd-analyze verify`)를 통과하는 것.
- 실물 확인 (12.02): `--boot-leds`로 설치하고 재부팅했을 때 전원 직후 LED 3개 점등 → 하나씩 → 빨강 대기까지 위 표 순서대로 되고, 그 뒤 버튼과 판정도 정상 동작했다.
- 참고: `config.txt`의 `gpio` 줄이 일부 환경에서 적용되지 않았다는 보고가 있다(주로 I2C 핀 같은 0~5번 핀). 다른 라즈베리파이로 옮겼을 때 전원 직후 LED가 안 켜지면 이 단계만 빼도 나머지는 그대로 동작한다.

## 설명할 수 있어야 하는 것

- 전원 직후에는 `main.py`가 아직 실행 전인데, LED는 누가 켜는가?
- 부팅이 끝나면 `main.py`는 누가, 어떻게 실행하는가?
- 부팅 중 켜진 LED가 잠깐 꺼졌다가 하나씩 켜지는 이유는?
- `sudo systemctl stop knocklab`을 하면 LED가 꺼지는 이유는? 신호 처리를 안 하면 어떻게 되는가?
- 센서 선이 빠진 채로 전원을 넣으면 어떻게 되는가?
- 기준값은 언제 재는가? 부팅할 때 브레드보드를 건드리고 있으면 어떻게 되는가?
