#!/usr/bin/env bash
# MEXC copier — встановлення на Ubuntu. Запуск: bash <(curl -fsSL URL/install.sh)
set -euo pipefail
RAW="https://raw.githubusercontent.com/mdeputat27-lgtm/storybox/claude/kind-gates-2av3uo/mexc-server"
ENVF=/etc/mexc-copier.env

echo "== Встановлюю Node.js"
if ! command -v node >/dev/null || [ "$(node -p 'process.versions.node.split(".")[0]')" -lt 20 ]; then
  apt-get update -qq && apt-get install -y -qq nodejs curl >/dev/null
fi
node --version

echo "== Завантажую копіювальник"
mkdir -p /opt/mexc-copier /var/lib/mexc-copier
curl -fsSL "$RAW/worker.mjs" -o /opt/mexc-copier/worker.mjs
curl -fsSL "$RAW/runner.mjs" -o /opt/mexc-copier/runner.mjs

if [ ! -f "$ENVF" ]; then
  echo "== Введи ключі (символи не показуються — це нормально, просто встав і натисни Enter)"
  ask() { local v; read -rsp "$1: " v </dev/tty; echo; echo "$2=$v" >> "$ENVF"; }
  umask 077; : > "$ENVF"
  ask "MAIN_KEY (API ключ ОСНОВНОГО акаунта)" MAIN_KEY
  ask "MAIN_SECRET (секрет ОСНОВНОГО)" MAIN_SECRET
  ask "COPY_KEY (API ключ ДРУГОГО акаунта)" COPY_KEY
  ask "COPY_SECRET (секрет ДРУГОГО)" COPY_SECRET
  ask "BOT_TOKEN (токен Телеграм-бота)" BOT_TOKEN
  read -rp "OWNER_CHAT (твій Telegram chat id, цифри): " v </dev/tty; echo "OWNER_CHAT=$v" >> "$ENVF"
  read -rp "ACCESS_KEY (пароль для посилань /status, /pause): " v </dev/tty; echo "ACCESS_KEY=$v" >> "$ENVF"
  printf 'LIVE=0\nENTRY_PCT=-1.7\nMAX_ORDERS=3\nUSD_MIN=120\nUSD_MAX=170\nPORT=8080\n' >> "$ENVF"
fi
chmod 600 "$ENVF"

echo "== Перевірка ключів і доступу MEXC"
(cd /opt/mexc-copier && node runner.mjs --check) || true

cat > /etc/systemd/system/mexc-copier.service <<UNIT
[Unit]
Description=MEXC copier
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/opt/mexc-copier
ExecStart=$(command -v node) /opt/mexc-copier/runner.mjs
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now mexc-copier >/dev/null 2>&1
systemctl restart mexc-copier
sleep 3
systemctl --no-pager --lines=5 status mexc-copier || true
echo
echo "Готово. Статус: http://$(curl -fsS https://api.ipify.org):8080/status?key=ТВІЙ_ACCESS_KEY"
echo "Бойовий режим: sed -i 's/^LIVE=.*/LIVE=1/' $ENVF && systemctl restart mexc-copier"
