---
title: Arquitectura
process: GEN
tags:
  - cmmi
  - cmmi-gen
  - what-is
date: 2026-10-07
type: what-is
description: Despliegue, componentes, contrato de mensajes y flujo de interacción del sistema lector de dactilología en ASL.
version: "1.1"
---

# Arquitectura

## Despliegue de la infraestructura

El sistema se despliega en el equipo local y un nodo IoT. El enlace por defecto
es **serial por USB** (conector UART del ESP32-S3), para no depender de la red
local ni de datos móviles; el enlace Wi-Fi + WebSocket queda como alternativa.

- **Equipo local:** el navegador ejecuta la web con MediaPipe y se comunica con
  el orquestador Python por HTTP en `localhost:8000`. El **puente serial**
  (`orquestador/puente_serial.py`) mantiene el puerto del ESP32 y un WebSocket
  local contra el orquestador.
- **Nodo IoT:** el ESP32-S3 se conecta por el conector UART (cable USB) al
  puente, que le reenvía las letras, y controla la pantalla OLED y la bocina.

```mermaid
flowchart LR
    subgraph PC[Equipo local]
        Cam[Cámara web] --> Web[Navegador<br/>web + MediaPipe]
        Web -- "HTTP POST /api/landmarks<br/>GET /api/status" --> Orq[Orquestador Python<br/>puerto 8000<br/>HTTP + WebSocket]
        Orq -- "HTTP JSON" --> Web
        Orq <-->|"WebSocket /ws<br/>127.0.0.1"| Puente[Puente serial<br/>puente_serial.py]
    end
    subgraph IoT[Nodo IoT]
        ESP[ESP32-S3<br/>transporte serial] --> OLED[Pantalla OLED]
        ESP --> Boc[Bocina]
    end
    Puente -- "USB serial<br/>JSON por líneas" --> ESP
```

## Componentes de software

| Componente | Tecnología | Responsable | Responsabilidad |
| --- | --- | --- | --- |
| Web (frontend) | JavaScript + MediaPipe HandLandmarker | P2 | Captura de video, extracción de los 21 puntos clave en el navegador, vista previa, envío de puntos al orquestador y visualización del estado (RF01, RF02, RF03, RF09). |
| Librería de reconocimiento | Python (interfaz única: puntos → letra + confianza) | P1 | Reglas geométricas como vía principal; modelo preentrenado como plan B tras la misma interfaz (RF04, RF05, RF06). |
| Orquestador | Python (servidor HTTP + WebSocket en el puerto 8000) | P2 y P4 | Recibe los puntos, invoca la librería, aplica el filtro de estabilidad, distribuye la letra al ESP32 y gestiona latido, estado y reconexión (RF03, RF06, RNF04). |
| Contrato de mensajes | JSON v1.0 | P4 | Define todos los mensajes intercambiados por HTTP y por el enlace serial/WebSocket. |
| Puente serial | Python (`pyserial` + `websockets`) | P2 y P4 | Mantiene el puerto del ESP32 y un WebSocket local; filtra el diagnóstico, cachea el `hello` y conserva las letras si el enlace se recupera. |
| Firmware | C/C++ (ESP-IDF) | P3 | Cliente serial (UART) o WebSocket, validación de JSON, cola de audio y control de la OLED (RF07, RF08). |
| Simulador ESP32 | Python | P4 | Sustituye al hardware hasta su llegada, para probar el orquestador (R1). |

## Contrato de mensajes

### HTTP (web ↔ orquestador)

| Método y ruta | Solicitud | Respuesta |
| --- | --- | --- |
| `POST /api/landmarks` | `{ "ts": <ms>, "handedness": "Left"\|"Right", "points": [{"x":..,"y":..,"z":..}, ... 21] }` | `{ "letter": "B"\|null, "confidence": <0-1>, "stable": <bool>, "esp32": "connected"\|"disconnected" }` |
| `GET /api/status` | — | `{ "esp32": "connected"\|"disconnected", "lastLetter": "B"\|null, "ts": <ms> }` |

`letter` es `null` mientras no exista una letra estable.

### WebSocket (`ws://<host>:8000/ws`)

El orquestador sirve la ruta `/ws` en el mismo puerto 8000 que la web y la API
HTTP. El cliente es el **puente serial** o, en el modo Wi-Fi, el propio ESP32;
la ruta HTTP `/ws` responde 200 a la sonda que hace arduinoWebSockets antes del
handshake.

| Mensaje | Dirección | Payload |
| --- | --- | --- |
| `hello` | ESP32 → orquestador | `{ "type": "hello", "role": "esp32", "version": "1.0" }` |
| `letter` | orquestador → ESP32 | `{ "type": "letter", "letter": "B", "confidence": <0-1>, "ts": <ms> }` |
| `ping` | orquestador → ESP32 | `{ "type": "ping", "ts": <ms> }` |
| `pong` | ESP32 → orquestador | `{ "type": "pong", "ts": <ms> }` |
| `error` | orquestador → ESP32 | `{ "type": "error", "reason": "invalid_json" }` |

**Reglas:** la letra solo se envía cuando supera el filtro de estabilidad (RF06); el ESP32 descarta JSON inválido o letras desconocidas y continúa funcionando (PR-13). El enlace solo se considera conectado tras el `hello` con `role: "esp32"`; el orquestador envía `ping` cada 2 s y cierra la conexión si no recibe `pong` en 3 s, para que el firmware reconecte en menos de 5 s (RNF04). Solo se atiende un ESP32 a la vez.

### Serial (puente ↔ ESP32)

El mismo contrato viaja por el puerto serial como una línea JSON terminada en
`\n` (115200 8N1). El firmware y el puente solo procesan las líneas que empiezan
por `{`; el diagnóstico del monitor (`[APP]`, `[POST]`…) se ignora en ambos
sentidos. El puente manda un `ping` cada segundo para que el firmware sepa que
hay enlace; si no llega ningún JSON en 5 s, el ESP32 se marca desconectado. Si
el orquestador reinicia, el puente reenvía el último `hello` cacheado y el ESP32
no necesita reconectar.

## Flujo de interacción general

```mermaid
sequenceDiagram
    participant C as Cámara
    participant W as Web (navegador)
    participant O as Orquestador (Python, :8000)
    participant L as Librería de reconocimiento
    participant E as ESP32-S3
    C->>W: fotogramas de video
    W->>W: MediaPipe → 21 puntos clave
    W->>O: POST /api/landmarks (points)
    O->>L: puntos clave
    L-->>O: letra + confianza
    O->>O: filtro de estabilidad (5 fotogramas + umbral)
    alt letter estable
        O->>E: letter (WebSocket o puente serial)
        E->>E: validar JSON
        E->>E: OLED + cola de audio
    end
    O-->>W: {letter, confidence, stable, esp32}
```

1. La cámara entrega fotogramas a la web.
2. MediaPipe extrae los 21 puntos normalizados de la mano en el navegador.
3. La web envía los puntos al orquestador con `POST /api/landmarks`.
4. El orquestador invoca la librería de reconocimiento y obtiene `{letter, confidence}`.
5. El orquestador aplica el filtro de estabilidad (5 fotogramas + umbral, RF06).
6. Si la letra es estable, la envía al ESP32 por WebSocket o por el puente serial (`letter`).
7. El ESP32 valida el JSON y actualiza la OLED y la cola de audio.
8. El orquestador responde a la web con `{letter, confidence, stable, esp32}`.
9. Un latido (`ping`/`pong`) mantiene el enlace. En Wi-Fi la reconexión ocurre en menos de 5 s (RNF04); en serial no hay reconexión.
