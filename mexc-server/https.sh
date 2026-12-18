#!/usr/bin/env bash
# HTTPS for the MEXC copier: name <ip-with-dashes>.sslip.io + Caddy (free certificate) → 127.0.0.1:8080.
# Run on the server: bash /root/h.sh   (safe to run again)
set -euo pipefail
IP=$(curl -fsS https://api.ipify.org)
HOST="${IP//./-}.sslip.io"
echo "Ім'я сервера: $HOST"

if ! command -v caddy >/dev/null; then
  echo "Встановлюю Caddy…"
  apt-get update -qq
  apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https curl gnupg >/dev/null
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/gpg.key | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt > /etc/apt/sources.list.d/caddy-stable.list
  chmod o+r /usr/share/keyrings/caddy-stable-archive-keyring.gpg /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -qq
  apt-get install -y -qq caddy >/dev/null
fi

cat > /etc/caddy/Caddyfile <<CADDY
$HOST {
	reverse_proxy 127.0.0.1:8080
}
CADDY

if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then ufw allow 80/tcp >/dev/null; ufw allow 443/tcp >/dev/null; fi
systemctl enable caddy >/dev/null 2>&1 || true
systemctl restart caddy

KEY=$(grep -E '^ACCESS_KEY=' /etc/mexc-copier.env | cut -d= -f2-)
echo "Чекаю сертифікат…"
for i in $(seq 1 30); do
  if curl -fsS -m 10 "https://$HOST/status?key=$KEY" >/dev/null 2>&1; then
    echo "✅ Готово: https://$HOST/status?key=ВАШ_КЛЮЧ"
    exit 0
  fi
  sleep 4
done
echo "❌ HTTPS не запрацював. Надішліть скрін цього:"
journalctl -u caddy --no-pager -n 15
exit 1
