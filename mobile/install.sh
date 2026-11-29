#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
APP_USER="$(id -un)"
if [ "$(id -u)" -eq 0 ]; then
  echo "Exécute ce script avec le compte qui fera tourner Mobile AI, pas root."
  exit 1
fi
# The template uses literal systemd paths; reject special characters rather
# than accidentally interpreting systemd specifiers or shell syntax.
if [[ ! "$APP_DIR" =~ ^/[a-zA-Z0-9._/-]+$ || ! "$APP_USER" =~ ^[a-zA-Z0-9_.-]+$ ]]; then
  echo "Chemin ou nom de compte non pris en charge (lettres, chiffres, . _ - /)."
  exit 1
fi
cd "$APP_DIR"
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
unit="$(mktemp)"
trap 'rm -f "$unit"' EXIT
sed -e "s|@APP_DIR@|$APP_DIR|g" -e "s|@APP_USER@|$APP_USER|g" mobile-ai.service > "$unit"
sudo install -m 0644 "$unit" /etc/systemd/system/mobile-ai.service
sudo systemctl daemon-reload
sudo systemctl enable --now mobile-ai.service
sudo systemctl restart mobile-ai.service
echo
echo "MobileAI installé."
echo "Test : curl http://127.0.0.1:8090/api/status"
