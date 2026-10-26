# Web y orquestador (P2) · Lector de dactilología ASL

Web v0.2 (captura, MediaPipe, envío y grabación de puntos) y orquestador v0.3
(servidor base receptor). Los comandos se ejecutan desde la raíz del repositorio salvo que se indique otra carpeta.

## Requisitos

- Python **3.10 o superior** (probado con 3.11, 3.13 y 3.14).
- Chrome o Edge. La cámara solo funciona en `localhost` o HTTPS.
- Internet en la primera carga (MediaPipe y el modelo vienen del CDN).

## Ejecutar

```bash
cd orquestador
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Abrir **http://localhost:8000** y pulsar «Iniciar cámara».

## Pruebas

```bash
cd orquestador && python -m unittest discover -s tests -v   # 21 pruebas
cd web && node --test pruebas.mjs                            # 7 pruebas
python orquestador/herramientas/enviar_puntos_prueba.py      # PR-02 sin cámara (servidor encendido)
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

- **P1:** su módulo expone `reconocer(puntos, mano) -> (letra, confianza)` y,
  opcionalmente, una clase `FiltroEstabilidad` (ver `estabilidad_provisional.py`).
  Se activa con `RECONOCEDOR=nombre_modulo python app.py`.
- **P4:** su servidor WebSocket implementa `conectado()` y `enviar_letra()`
  (ver `enlace_esp32.py`) y se pasa a `crear_app(enlace=...)`.

## Activar el módulo de visión de P1

1. Copiar sus archivos a `orquestador/vision/` (`reconocedor_asl.py`, `filtroEstabilidad.py`,
   `models/mlp_asl.onnx`, `models/mlp_classes.json`).
2. Instalar también sus dependencias: `pip install -r orquestador/vision/requirements.txt`
   (`onnxruntime`, `numpy`).
3. Ejecutar: `RECONOCEDOR=adaptador_p1 python app.py`
   (Windows PowerShell: `$env:RECONOCEDOR="adaptador_p1"; python app.py`).

`adaptador_p1.py` traduce la mano (`Right`→`derecha`), pasa rutas absolutas al modelo,
usa el `ts` del mensaje como `ahora` del filtro y convierte el aviso de «sin mano»
en las llamadas `actualizar(None)` que pide el filtro de P1.

## Propuesta de contrato v1.1 (pendiente de aprobar con P4)

- Mensaje de «sin mano» por la misma ruta: `POST /api/landmarks` con
  `{"ts": <ms>, "handedness": null, "points": []}`. La web lo manda una vez cuando
  la mano sale de cuadro; el orquestador reinicia el filtro.
- Errores: 400 si el cuerpo no es JSON; 422 con `{"error": "..."}` si no cumple el contrato.
- `handedness` es la mano real del usuario (la web corrige la etiqueta de MediaPipe).
