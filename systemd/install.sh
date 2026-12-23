#!/usr/bin/env bash
set -euo pipefail

APPDIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SERVICE_NAME="telegram-guard"
UNIT_SRC="$APPDIR/systemd/telegram-guard.service"
UNIT_DST="/etc/systemd/system/${SERVICE_NAME}.service"
RUN_USER="${SUDO_USER:-$(whoami)}"

echo "==> Telegram Guard bot dir: $APPDIR"
echo "==> Will run as user:       $RUN_USER"

if [ ! -f "$APPDIR/.env" ]; then
  echo "!! No .env found at $APPDIR/.env"
  echo "   Copy .env.example to .env and set BOT_TOKEN/OWNER_ID first:"
  echo "     cp \"$APPDIR/.env.example\" \"$APPDIR/.env\" && nano \"$APPDIR/.env\""
  exit 1
fi

if [ "$(id -u)" -ne 0 ]; then
  echo "!! Please run this script with sudo:"
  echo "     sudo bash \"$APPDIR/systemd/install.sh\""
  exit 1
fi

echo "==> Installing Python dependencies (as $RUN_USER)..."
sudo -u "$RUN_USER" python3 -m pip install --user --break-system-packages -r "$APPDIR/requirements.txt" >/dev/null 2>&1 \
  || sudo -u "$RUN_USER" python3 -m pip install --user -r "$APPDIR/requirements.txt"

echo "==> Writing systemd unit to $UNIT_DST"
sed -e "s#__USER__#${RUN_USER}#g" -e "s#__APPDIR__#${APPDIR}#g" "$UNIT_SRC" > "$UNIT_DST"

echo "==> Reloading systemd, enabling + starting the service..."
systemctl daemon-reload
systemctl enable "$SERVICE_NAME"
systemctl restart "$SERVICE_NAME"

sleep 2
echo
echo "==> Status:"
systemctl --no-pager status "$SERVICE_NAME" || true

cat <<EOF

✅ Done. The bot now:
  - starts automatically on every boot (systemctl enable)
  - restarts automatically if it ever crashes (Restart=always)

Useful commands:
  sudo systemctl status  $SERVICE_NAME    # check it's running
  sudo systemctl restart $SERVICE_NAME    # restart after config/code changes
  sudo systemctl stop    $SERVICE_NAME    # stop it
  sudo journalctl -u $SERVICE_NAME -f     # live logs
EOF
