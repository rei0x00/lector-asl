# Servidor WebSocket de pruebas (Sprint 1 — P4)

Sustituto del orquestador durante el Sprint 1. Permite validar el contrato de
mensajes JSON v1.0 (`docs/03_arquitectura.md`) con el ESP32-S3 o su simulador
antes de que exista el orquestador real.

Escucha en el **puerto 8000** (RF07) y, por defecto, en todas las interfaces
(`0.0.0.0`) para que el ESP32-S3 pueda conectarse desde la red local.

## 1. Requisitos

- Python 3.10 o posterior.
- Dependencias: `pip install -r requirements.txt`.

## 2. Ejecución

```bash
python3 servidor_ws.py
# o con interfaz/puerto explícitos
python3 servidor_ws.py --host 0.0.0.0 --port 8000
```

Al arrancar, el servidor imprime la **IP de la LAN** a la que debe apuntar el
ESP32 (`ORQUESTADOR_HOST`):

```text
ESP32 -> ORQUESTADOR_HOST=192.168.1.50 puerto 8000
Comandos: letter <X> | auto | latencia | error | kill | status | ip | salir
```

La bitácora imprime cada evento con su marca de tiempo en milisegundos
(conexión, `hello`, `ping`/`pong`, letras, caídas y errores).

## 3. Comandos

| Comando | Descripción | Prueba |
| --- | --- | --- |
| `letter <X>` | Envía una letra del MVP (`B C D F I K L O W Y`). | — |
| `auto` | Envía 100 letras y reporta la tasa de entrega. | PR-11 (≥ 99 %) |
| `latencia` | Mide la ida y vuelta `letter` → `pong` (min/max/media). | base de PR-10 |
| `error` | Envía `{"type":"error","reason":"invalid_json"}`. | PR-13 |
| `kill` | Corta la conexión para forzar la reconexión del cliente. | PR-12 |
| `status` | Muestra el estado del enlace y la última letra. | PR-06 |
| `ip` | Muestra la IP local a la que debe apuntar el ESP32. | — |
| `salir` | Cierra el servidor. | — |

## 4. Contrato implementado

### WebSocket (ESP32 ↔ servidor, puerto 8000)

| Mensaje | Dirección | Payload |
| --- | --- | --- |
| `hello` | ESP32 → servidor | `{"type":"hello","role":"esp32","version":"1.0"}` |
| `letter` | servidor → ESP32 | `{"type":"letter","letter":"B","confidence":0.9,"ts":123}` |
| `ping` | servidor → ESP32 | `{"type":"ping","ts":123}` |
| `pong` | ESP32 → servidor | `{"type":"pong","ts":123}` |
| `error` | servidor → ESP32 | `{"type":"error","reason":"invalid_json"}` |

### HTTP

| Método y ruta | Respuesta |
| --- | --- |
| `GET /api/status` | `{"esp32":"connected"\|"disconnected","lastLetter":"B"\|null,"ts":123}` |

## 5. Latido y detección de caídas

- El servidor envía `ping` cada **2 s**.
- Si no llega `pong` en **3 s**, o el socket se cierra, el cliente pasa a
  `disconnected` con registro en bitácora (RNF04).

## 6. Pruebas automatizadas

```bash
pip install -r requirements.txt pytest pytest-asyncio
pytest
```

`tests/test_contrato.py` valida los cinco mensajes del contrato, el rechazo de
JSON inválido y `GET /api/status`, sin depender del hardware.

## 7. Modo no interactivo (para pruebas con hardware)

```bash
# Ejecuta comandos y cierra tras N segundos; el prefijo +N retrasa un comando.
python3 servidor_ws.py --comando "+15 status" --comando "auto" --duracion 60
```

## 8. Nota sobre arduinoWebSockets

La librería WebSockets para Arduino abre una sonda HTTP antes del handshake y
envía `Connection: keep-alive`. El servidor tolera ambos casos (`normalizar_handshake`)
respondiendo 200 a la sonda y normalizando el header; sin esto, Python responde 426.

## 9. Verificación manual rápida

1. Ejecuta el servidor: `python3 servidor_ws.py`.
2. Conecta el ESP32 o un simulador (`hello`).
3. Escribe `letter B` → el cliente debe recibirla.
4. Escribe `status` → debe mostrar `esp32=connected`.
5. Escribe `kill` → el cliente debe reconectarse en menos de 5 s (PR-12).
6. Consulta `curl http://<IP>:8000/api/status` → JSON del contrato HTTP.

## 10. Resultados con hardware (ESP32-S3, 19 oct 2026)

| Prueba | Resultado |
| --- | --- |
| PR-06 (enlace Wi-Fi, puerto 8000) | ✅ conexión desde `192.168.1.12` y `hello` correcto |
| PR-11 (tasa de entrega) | ✅ 100/100 = 100 %, 0 descartadas |
| PR-12 (reconexión tras `kill`) | ✅ ~0.4 s (< 5 s de RNF04) |
| PR-13 (JSON inválido) | ✅ se descarta y el enlace continúa |
| Latitud `ping`/`pong` | ✅ 9.5–160 ms, `ts` sin desbordamiento |
| `GET /api/status` | ✅ `{"esp32":"connected","lastLetter":...,"ts":...}` |
