#!/usr/bin/env bash
# Startar Pi-appen. Körs av systemd-tjänsten lennart.service.
#
# Den virtuella miljön .venv används om den finns och fungerar. Den skapas vid deploy
# (scripts/pi-deploy.sh) med --system-site-packages, så paketen från apt (picamera2,
# spidev, lgpio, PIL och numpy) syns även där, och den har dessutom onnxruntime för
# igenkänningen. Annars används systemets Python som förut, så att stationen alltid startar.
set -euo pipefail
cd "$(dirname "$0")"
PYTHON=/usr/bin/python3
# Kontrollen läser in kamerabiblioteket och numpy, så att en trasig eller avvikande miljö
# aldrig hindrar stationen från att starta.
if [ -x .venv/bin/python ] && .venv/bin/python -c "import numpy, picamera2" 2>/dev/null; then
  PYTHON=.venv/bin/python
fi
exec "$PYTHON" -u main.py
