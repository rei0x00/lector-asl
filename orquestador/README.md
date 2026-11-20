# Web y orquestador (P2) · Lector de dactilología ASL

Web v0.5 (captura, MediaPipe, envío y grabación de puntos) y orquestador v1.1
(servidor en el puerto 8000 con el módulo de visión de P1 integrado). Los comandos se ejecutan desde la raíz del repositorio salvo que se indique otra carpeta.

## Requisitos

- Python **3.10 o superior** (probado con 3.11, 3.13 y 3.14).
- Chrome o Edge. La cámara solo funciona en `localhost` o HTTPS.
- Internet en la primera carga (MediaPipe y el modelo vienen del CDN).

## Ejecutar

```bash
cp .env.example .env               # desde la raíz: editar si hace falta
cd orquestador
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

El orquestador lee `.env` de la raíz (y `orquestador/.env` si existe). De ahí
sale el puerto (`ORQUESTADOR_PUERTO`), la interfaz (`ORQUESTADOR_BIND`), el
módulo de visión (`RECONOCEDOR`, `CARPETA_VISION`), el latido del ESP32
(`ESP32_INTERVALO_PING_S`, `ESP32_TIMEOUT_PONG_S`) y la configuración pública
de la web (`WEB_*`, servida en `GET /config.js`).

Abrir **http://localhost:8000** y pulsar «Iniciar cámara».

Al arrancar, la consola dice qué librería se usa:
- `Librería de reconocimiento: adaptador_p1 (módulo de visión de P1)`: reconoce letras.
- `No se pudo cargar el módulo de P1 (...)`: falta `models/` o falta instalar
  `numpy`/`onnxruntime`. La web funciona, pero la letra se queda en «–».
  También se ve en http://localhost:8000/api/status (campo `recognizer`).

## Pruebas

```bash
cd orquestador && python -m unittest -v                     # 48 pruebas (8 de enlace WS, 4 de .env y 11 con el modelo real de P1)
python -m unittest test_enlace_esp32 test_config_env -v     # solo enlace WS y configuración, sin hardware
cd web && node --test pruebas.mjs                            # 8 pruebas
python orquestador/enviar_puntos_prueba.py      # PR-02 sin cámara (servidor encendido)
```

## Grabar puntos para medir precisión (P1)

En la web: escribir la letra esperada, pulsar «Grabar», hacer la seña y pulsar
«Detener y descargar». Se descarga `puntos_<letra>_<fecha>.jsonl`, una línea por
fotograma con mano:

```json
{"ts": 1760999999123, "handedness": "Right", "points": [{"x":0.41,"y":0.62,"z":-0.03}, "... 21"],
 "label": "B", "mediapipeHandedness": "Left", "handednessScore": 0.97,
 "mirroredInput": false, "source": "tasks-vision 0.10.14"}
```

Leerlo en Python:

```python
import json
with open("puntos_B_....jsonl") as f:
    for linea in f:
        r = json.loads(linea)
        puntos = [(p["x"], p["y"], p["z"]) for p in r["points"]]
```

## Integración

### Módulo de visión de P1 (activo por defecto)

No hay que configurar nada: `adaptador_p1.py` busca los archivos de P1 en `models/`
(raíz del repositorio), luego en `orquestador/vision/`, o en la carpeta que indique la
variable `CARPETA_VISION`. Para forzar otra librería: `RECONOCEDOR=nombre_modulo`.

El adaptador:
- traduce la mano del contrato (`Right`/`Left`) a la de P1 (`derecha`/`izquierda`);
  cualquier otro valor da error en vez de tratarse como derecha en silencio;
- pasa rutas absolutas a `mlp_asl.onnx` y `mlp_classes.json`;
- usa el filtro de estabilidad de P1 (1.0 s y 5 fotogramas, umbral 0.8) con el `ts`
  del mensaje como `ahora`;
- al recibir «sin mano» llama a `reiniciar()` del filtro de P1. La web solo lo manda
  tras 5 fotogramas seguidos sin mano (igual que `n_sin_mano` de P1);
- si el reconocedor falla en un fotograma, lo pasa como fotograma malo (confianza 0),
  no como «sin mano», para no reenviar la última letra;
- si pasan más de 1 s entre mensajes (pestaña oculta, aviso perdido), reinicia el filtro;
- carga el modelo al arrancar: si falta, el servidor usa el stub desde el inicio.

El envío al ESP32 tiene un límite de 0.3 s para no retrasar la respuesta a la web
(valor por acordar con P4).

`test_integracion_p1.py` reproduce los CSV reales de `models/resultados/` por HTTP:
el adaptador da exactamente lo mismo que llamar a P1 directo, una letra sostenida
llega una sola vez al ESP32 y la doble letra funciona.

### Enlace WebSocket con el ESP32 (P4)

`app.py` levanta HTTP y WebSocket en el **mismo puerto 8000**:

| Ruta | Uso |
| --- | --- |
| `POST /api/landmarks` | puntos de la web (contrato HTTP v1.0) |
| `GET /api/status` | estado del ESP32 (`esp32`) y última letra estable |
| `GET /api/config` | configuración pública de la web en JSON (para otro origen) |
| `GET /config.js` | la misma configuración como script para la web en mismo origen |
| `WS /ws` | enlace con el ESP32: `hello`, `letter`, `ping`, `pong`, `error` |

La web consulta `/api/status` desde que carga la página, sin esperar a pulsar
«Iniciar cámara». CORS está habilitado para cualquier origen mientras
`WEB_ORIGINES` esté vacío (ideal para `npx serve`/Live Server); si se define,
solo se aceptan esos orígenes. `WEB_API_BASE` sirve cuando el backend está en
otra IP. Ver `web/README.md`.

`enlace_esp32.py` implementa `Enlace` (`conectado()`, `enviar_letra()`) y el
latido: `ping` cada 2 s, cierre del enlace si no llega `pong` en 3 s (RNF04).
El estado del ESP32 solo pasa a `connected` después del `hello` válido.

El firmware se conecta a `ws://<ORQUESTADOR_HOST>:8000/ws` (ruta definida en
`firmware/esp32/lib/configuracion/configuracion.h`). `GET /ws` responde 200 a la
sonda HTTP de arduinoWebSockets.

#### Simulador del ESP32 (sin placa)

Con el orquestador en marcha, en otra terminal:

```bash
python simulador_esp32.py                       # ws://127.0.0.1:8000/ws
python simulador_esp32.py --host 192.168.1.50   # ESP32 en otra máquina
python simulador_esp32.py --duracion 60 --verbose
```

Manda el `hello`, responde los `pong` e imprime cada `letter` que recibe.
Debe verse `{"esp32":"connected",...}` en `/api/status` mientras está activo.

También queda disponible `firmware/servidor_pruebas/servidor_ws.py` como
herramienta aislada para probar el firmware sin el orquestador.

## Propuesta de contrato v1.1 (pendiente de aprobar con P4)

- Mensaje de «sin mano» por la misma ruta: `POST /api/landmarks` con
  `{"ts": <ms>, "handedness": null, "points": []}`. La web lo manda una vez, tras
  5 fotogramas seguidos sin mano; el orquestador reinicia el filtro.
- Errores: 400 si el cuerpo no es JSON; 422 con `{"error": "..."}` si no cumple el contrato.
- `handedness` es la mano real del usuario. Prueba R12 (P1, 2026-10-26): con el video
  sin espejar, MediaPipe JS ya la da correcta, así que la web no la invierte.
- `GET /api/status` agrega `recognizer`: la librería activa (`adaptador_p1` o
  `reconocimiento_stub`), para notar si el módulo de P1 no se cargó.
