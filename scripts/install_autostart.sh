#!/bin/bash
# 라즈베리파이에 전원을 넣으면 main.py가 저절로 실행되게 한다.
#
#   ./scripts/install_autostart.sh              자동 실행 등록 + 지금 바로 시작
#   ./scripts/install_autostart.sh --boot-leds  위에 더해, 부팅 중에도 LED 3개가 켜져 있게 설정
#   ./scripts/install_autostart.sh --print      등록할 내용만 보여 줌 (아무것도 바꾸지 않음)
#   ./scripts/install_autostart.sh --remove     자동 실행 해제
#
# sudo를 붙이지 말고 일반 사용자로 실행한다. 필요한 곳에서만 sudo 비밀번호를 묻는다.

set -e

SERVICE=knocklab
UNIT_PATH="/etc/systemd/system/$SERVICE.service"
PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
RUN_USER="${SUDO_USER:-$(id -un)}"
PYTHON="$(command -v python3)"
BOOT_MARK="# knocklab: 부팅 중 LED 표시"

# systemd에 등록할 내용. 전원을 넣고 리눅스가 다 켜지면 main.py를 실행한다.
unit_file() {
    cat <<EOF
[Unit]
Description=Knock rhythm recognizer (microprocessor term project)

[Service]
Type=simple
User=$RUN_USER
WorkingDirectory=$PROJECT_DIR
ExecStart=$PYTHON -u $PROJECT_DIR/main.py
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
}

# config.txt에 넣을 줄. 리눅스보다 먼저 펌웨어가 읽어서, 전원을 넣자마자 LED 3개를 켠다.
boot_leds_line() {
    (cd "$PROJECT_DIR" && "$PYTHON" -c \
        'import config; print(f"gpio={config.PIN_LED_RED},{config.PIN_LED_YELLOW},{config.PIN_LED_GREEN}=op,dh")')
}

config_txt_path() {
    if [ -f /boot/firmware/config.txt ]; then
        echo /boot/firmware/config.txt      # Raspberry Pi OS Bookworm 이후
    else
        echo /boot/config.txt               # 그 이전
    fi
}

case "$1" in
    --print)
        echo "# $UNIT_PATH 에 쓸 내용"
        unit_file
        echo
        echo "# --boot-leds 를 주면 $(config_txt_path) 끝에 붙일 줄"
        echo "$BOOT_MARK"
        boot_leds_line
        exit 0
        ;;
    --remove)
        sudo systemctl disable --now "$SERVICE" 2>/dev/null || true
        sudo rm -f "$UNIT_PATH"
        sudo systemctl daemon-reload
        echo "자동 실행을 해제했습니다."
        CONFIG_TXT="$(config_txt_path)"
        if grep -qF "$BOOT_MARK" "$CONFIG_TXT" 2>/dev/null; then
            echo "부팅 중 LED 설정은 남아 있습니다. 지우려면 $CONFIG_TXT 에서"
            echo "'$BOOT_MARK' 줄과 그 아래 gpio= 줄을 지우세요."
        fi
        exit 0
        ;;
    ""|--boot-leds)
        ;;
    *)
        echo "모르는 옵션: $1  (--print, --boot-leds, --remove 중 하나)"
        exit 1
        ;;
esac

if [ "$(id -u)" -eq 0 ] && [ -z "$SUDO_USER" ]; then
    echo "root가 아닌 일반 사용자로 실행하세요."
    exit 1
fi

# GPIO와 I2C를 쓰려면 사용자가 gpio, i2c 그룹에 있어야 한다.
for group in gpio i2c; do
    if ! id -nG "$RUN_USER" | tr ' ' '\n' | grep -qx "$group"; then
        echo "주의: $RUN_USER 사용자가 $group 그룹에 없습니다. 자동 실행이 실패할 수 있습니다."
        echo "      sudo usermod -aG $group $RUN_USER  후 재부팅하세요."
    fi
done

# 지금 손으로 돌리고 있는 main.py, experiment.py가 있으면 핀이 겹쳐서 시작이 실패한다.
# (이미 자동 실행 중이면 그 main.py는 아래 restart가 알아서 바꿔 끼우므로 검사하지 않는다)
if ! systemctl is-active --quiet "$SERVICE" 2>/dev/null \
        && pgrep -u "$RUN_USER" -f "python.*(main|experiment)\.py" >/dev/null; then
    echo "지금 main.py 또는 experiment.py가 실행 중입니다. Ctrl+C로 끄고 다시 실행하세요."
    exit 1
fi

unit_file | sudo tee "$UNIT_PATH" >/dev/null
sudo systemctl daemon-reload
sudo systemctl enable "$SERVICE"
sudo systemctl restart "$SERVICE"
echo "자동 실행을 등록하고 시작했습니다. 다음 부팅부터는 전원만 넣으면 됩니다."

if [ "$1" = "--boot-leds" ]; then
    CONFIG_TXT="$(config_txt_path)"
    if grep -qF "$BOOT_MARK" "$CONFIG_TXT"; then
        echo "부팅 중 LED 설정은 이미 $CONFIG_TXT 에 있습니다."
    else
        sudo cp "$CONFIG_TXT" "$CONFIG_TXT.bak-knocklab"
        printf '\n%s\n%s\n' "$BOOT_MARK" "$(boot_leds_line)" | sudo tee -a "$CONFIG_TXT" >/dev/null
        echo "$CONFIG_TXT 에 부팅 중 LED 설정을 넣었습니다 (원본: $CONFIG_TXT.bak-knocklab)."
        echo "재부팅하면 적용됩니다: sudo reboot"
    fi
fi

echo
echo "실행 화면 보기:  journalctl -u $SERVICE -f -o cat"
echo "잠깐 멈추기:     sudo systemctl stop $SERVICE"
echo "다시 시작:       sudo systemctl start $SERVICE"
