# Servidor WebSocket de pruebas (Sprint 1 — P4)

Sustituto del orquestador durante el Sprint 1. Permite validar el contrato de
mensajes JSON v1.0 (`docs/03_arquitectura.md`) con el ESP32-S3 o su simulador
antes de que exista el orquestador real.

**Nota:** el orquestador real ya sirve el contrato por WebSocket en `ws://<host>:8000/ws`.
Este servidor se conserva como herramienta aislada para probar el firmware sin
levantar la web ni el reconocedor; no sustituye al orquestador en la integración.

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
Comandos: letter <X> | aleatorio [N] [ms] | aleatorio continuo [ms] | auto | latencia | error | kill | status | ip | salir
```

La bitácora imprime cada evento con su marca de tiempo en milisegundos
(conexión, `hello`, `ping`/`pong`, letras, caídas y errores).

## 3. Comandos

| Comando | Descripción | Prueba |
| --- | --- | --- |
| `letter <X>` | Envía una letra del MVP (`B C D F I K L O W Y`). | — |
| `aleatorio [N] [ms]` | Envía `N` letras aleatorias del MVP (20 por defecto) cada `ms` (200 por defecto) y reporta la entrega. | apoyo a PR-07 / PR-11 |
| `aleatorio continuo [ms]` | Envía letras aleatorias sin fin, hasta `Ctrl+C` o hasta que caiga el cliente. | apoyo a PR-07 / PR-14 |
| `auto` | Envía 100 letras y reporta la tasa de entrega. | PR-11 (≥ 99 %) |
| `latencia` | Mide la ida y vuelta `letter` → `pong` (min/max/media). | base de PR-10 |
| `error` | Envía `{"type":"error","reason":"invalid_json"}`. | PR-13 |
| `kill` | Corta la conexión para forzar la reconexión del cliente. | PR-12 |
| `status` | Muestra el estado del enlace y la última letra. | PR-06 |
| `ip` | Muestra la IP local a la que debe apuntar el ESP32. | — |
| `salir` | Cierra el servidor. | — |

### 3.1 Envío de letras aleatorias

Las letras aleatorias salen del mismo corpus del MVP (`B C D F I K L O W Y`) y
viajan como mensajes `letter` del contrato v1.0, con `confidence` aleatoria en
`[0.80, 0.99]` y `ts` en milisegundos. El ESP32 no distingue este envío de uno
del orquestador real: los muestra en la OLED y los reproduce en la bocina.

```bash
# 25 letras, una cada 150 ms, y se detiene solo
aleatorio 25 150

# Envío continuo cada 500 ms hasta Ctrl+C
aleatorio continuo 500
```

La bitácora reporta el inicio, cada letra enviada y un resumen al terminar:

```text
[1794324435427] aleatorio_iniciado modo=finito cantidad=4 intervalo_ms=10
[1794324435472] reporte_aleatorio objetivo=4 enviadas=4 descartadas=0 tasa=100.0% letras_vistas=BIOY
```

Si el ESP32 no está conectado, el comando no envía nada y registra
`aleatorio_omitido motivo=esp32_desconectado`. Los argumentos no numéricos se
descartan con un aviso y se usa el valor por defecto, sin abortar el servidor.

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
5. Escribe `aleatorio 10 200` → el cliente debe recibir 10 letras del corpus MVP.
6. Escribe `kill` → el cliente debe reconectarse en menos de 5 s (PR-12).
7. Consulta `curl http://<IP>:8000/api/status` → JSON del contrato HTTP.

## 10. Resultados con hardware (ESP32-S3, 19 oct 2026)

| Prueba | Resultado |
| --- | --- |
| PR-06 (enlace Wi-Fi, puerto 8000) | ✅ conexión desde `192.168.1.12` y `hello` correcto |
| PR-11 (tasa de entrega) | ✅ 100/100 = 100 %, 0 descartadas |
| PR-12 (reconexión tras `kill`) | ✅ ~0.4 s (< 5 s de RNF04) |
| PR-13 (JSON inválido) | ✅ se descarta y el enlace continúa |
| Latitud `ping`/`pong` | ✅ 9.5–160 ms, `ts` sin desbordamiento |
| `GET /api/status` | ✅ `{"esp32":"connected","lastLetter":...,"ts":...}` |
| `aleatorio` (envío aleatorio) | ⏳ pendiente de validación con la placa |

## 11. Verificación automatizada del envío aleatorio

Las pruebas de `tests/test_contrato.py` cubren el comando `aleatorio` sin
hardware: que las letras pertenezcan al corpus del MVP, que el mensaje cumpla
el contrato (`type`, `letter`, `confidence`, `ts`) y que sin conexión no se
envíe nada.
