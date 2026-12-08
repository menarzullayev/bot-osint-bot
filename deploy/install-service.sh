#!/usr/bin/env bash
set -euo pipefail

SERVICE_NAME="osint-story-monitor"
PROJECT_DIR="/home/nsn/Telegram/project01/osint_bot"
UNIT_SRC="${PROJECT_DIR}/deploy/${SERVICE_NAME}.service"
UNIT_DST="${HOME}/.config/systemd/user/${SERVICE_NAME}.service"

mkdir -p "${HOME}/.config/systemd/user"
cp "${UNIT_SRC}" "${UNIT_DST}"

# Eski qo'lda ishlayotgan processlarni to'xtatish
pkill -f "python3 ${PROJECT_DIR}/src/osint_bot/runtime/run_all.py" 2>/dev/null || true
sleep 1

systemctl --user daemon-reload
systemctl --user enable "${SERVICE_NAME}.service"
systemctl --user restart "${SERVICE_NAME}.service"

# Login bo'lmasa ham bootda ishlashi uchun
if command -v loginctl >/dev/null 2>&1; then
  sudo loginctl enable-linger "${USER}" 2>/dev/null || loginctl enable-linger "${USER}" 2>/dev/null || true
fi

echo "✅ ${SERVICE_NAME} o'rnatildi va ishga tushirildi."
echo ""
echo "Foydali buyruqlar:"
echo "  systemctl --user status ${SERVICE_NAME}"
echo "  systemctl --user restart ${SERVICE_NAME}"
echo "  journalctl --user -u ${SERVICE_NAME} -f"
