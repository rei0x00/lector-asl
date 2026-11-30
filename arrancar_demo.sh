#!/usr/bin/env bash
#
# Arranca la demostración completa sin Wi-Fi:
#   orquestador (HTTP + WebSocket en localhost) + puente serial (ESP32 por USB).
#
# Uso:
#   ./arrancar_demo.sh
#   ./arrancar_demo.sh --puerto /dev/cu.usbserial-0001 --verbose
#   ./arrancar_demo.sh --baud 460800
#
# Los argumentos se pasan al puente serial (ver `python puente_serial.py --help`).
# Ctrl+C detiene los dos procesos de forma ordenada.

set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PYTHON="${PYTHON:-}"
if [[ -z "$PYTHON" ]]; then
  if [[ -x "$RAIZ/orquestador/.venv/bin/python" ]]; then
    PYTHON="$RAIZ/orquestador/.venv/bin/python"
  elif [[ -x "$RAIZ/.venv/bin/python" ]]; then
    PYTHON="$RAIZ/.venv/bin/python"
  else
    PYTHON="python3"
  fi
fi

if ! "$PYTHON" -c "import serial, websockets, starlette, uvicorn, dotenv" >/dev/null 2>&1; then
  echo "[demo] Faltan dependencias de Python en $PYTHON." >&2
  echo "       cd orquestador && python3 -m venv .venv" >&2
  echo "       .venv/bin/pip install -r requirements.txt" >&2
  exit 1
fi

PUERTO="${ORQUESTADOR_PUERTO:-}"
if [[ -z "$PUERTO" && -f "$RAIZ/.env" ]]; then
  PUERTO="$(grep -E '^ORQUESTADOR_PUERTO=' "$RAIZ/.env" 2>/dev/null |
    tail -1 | cut -d= -f2 | tr -d '[:space:]"' || true)"
fi
PUERTO="${PUERTO:-8000}"

LOG_ORQ="$(mktemp "${TMPDIR:-/tmp}/asl-orquestador.XXXXXX")"
PID_ORQ=""
PID_TAIL=""

limpiar() {
  trap - INT TERM EXIT
  if [[ -n "$PID_TAIL" ]]; then
    kill "$PID_TAIL" 2>/dev/null || true
  fi
  if [[ -n "$PID_ORQ" ]]; then
    kill "$PID_ORQ" 2>/dev/null || true
  fi
  wait 2>/dev/null || true
  echo
  echo "[demo] procesos detenidos"
}
trap limpiar INT TERM EXIT

echo "[demo] orquestador: $PYTHON app.py (puerto $PUERTO)"
# El orquestador se lanza primero para que el puente encuentre /ws disponible.
( cd "$RAIZ/orquestador" && exec "$PYTHON" app.py ) >"$LOG_ORQ" 2>&1 &
PID_ORQ=$!

# Espera a que la API responda antes de tocar el puerto serial.
if ! "$PYTHON" - "$PUERTO" <<'PY'
import sys
import time
import urllib.request

puerto = sys.argv[1]
limite = time.time() + 20
while time.time() < limite:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/status", timeout=1) as respuesta:
            if respuesta.status == 200:
                sys.exit(0)
    except Exception:
        time.sleep(0.2)
sys.exit(1)
PY
then
  echo "[demo] El orquestador no respondió en 20 s. Últimas líneas del log:" >&2
  sed 's/^/[orq]    /' "$LOG_ORQ" >&2 || true
  exit 1
fi

echo "[demo] orquestador listo; log en $LOG_ORQ"
echo "[demo] conecta el ESP32 por el conector UART (cable USB). Ctrl+C para salir."
echo

# Sigue el log del orquestador con prefijo mientras el puente ocupa la terminal.
tail -n +1 -f "$LOG_ORQ" 2>/dev/null | awk '{ print "[orq]    " $0; fflush() }' &
PID_TAIL=$!
# Fuera de la tabla de trabajos: el trap lo cierra por PID sin avisos de shell.
disown "$PID_TAIL" 2>/dev/null || true

"$PYTHON" "$RAIZ/orquestador/puente_serial.py" \
  --ws "ws://127.0.0.1:$PUERTO/ws" "$@"
