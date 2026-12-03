# Lector de dactilología en ASL con visión por computadora e IoT

Documentación del proyecto académico de la Universidad de Guanajuato: un sistema lector de dactilología en **American Sign Language (ASL)** que combina visión por computadora en el navegador con hardware IoT. La documentación sigue el modelo **CMMI nivel 2** (con prácticas seleccionadas de nivel 3 en RSKM y VER/VAL) y está unificada en la versión **1.1**. La fuente original del plan es `raw/PLAN_PROYECTO_FSI_TRADUCTOR_ASL.pdf` (v1.2).

## Descripción

El producto mínimo viable (MVP) reconoce **deletreo** (letras sueltas) del alfabeto de ASL mediante una cámara web y muestra el resultado en una pantalla OLED y una bocina conectadas a un ESP32-S3.

- **Letras del MVP:** B, C, D, F, I, K, L, O, W, Y.
- **Fuera de alcance:** letras con movimiento (J y Z), reconocimiento de palabras o frases, múltiples lenguas de señas y entrenamiento de modelos (los modelos preentrenados son solo contingencia).
- **Ciclo de vida:** 3 sprints de 2 semanas (6 semanas en total), con Scrum.

## Configuración (.env)

Un único archivo `.env` en la raíz configura los tres componentes:

```bash
cp .env.example .env   # editar WIFI_SSID, WIFI_PASS y ORQUESTADOR_HOST
```

| Variable | Componente | Uso |
| --- | --- | --- |
| `ORQUESTADOR_BIND`, `ORQUESTADOR_PUERTO` | orquestador / ESP32 | Interfaz y puerto del servidor HTTP + WebSocket. |
| `RECONOCEDOR`, `CARPETA_VISION` | orquestador | Librería de visión y carpeta de modelos de P1. |
| `ESP32_INTERVALO_PING_S`, `ESP32_TIMEOUT_PONG_S` | orquestador | Latido y detección de caídas del ESP32. |
| `PUENTE_SERIAL_PUERTO`, `PUENTE_SERIAL_BAUD`, `PUENTE_WS_URL` | puente serial | Puerto USB del ESP32 y WebSocket local (demo sin Wi-Fi). |
| `PUENTE_INTERVALO_PING_S`, `PUENTE_TIMEOUT_PONG_S`, `PUENTE_COLA_LETRAS`, `PUENTE_VIDA_LETRA_S` | puente serial | Latido al ESP32 y cola corta de letras. |
| `WEB_API_BASE`, `WEB_INTERVALO_ESTADO_MS`, `WEB_LIMITE_ENVIO_MS` | web | URLs y tiempos; el orquestador los inyecta en `GET /config.js` y `GET /api/config`. |
| `WEB_ORIGINES` | orquestador | Orígenes permitidos por CORS si la web se sirve en otro puerto (p. ej. `http://localhost:5500`). |
| `WIFI_SSID`, `WIFI_PASS` | ESP32 (solo entorno `-ws`) | Credenciales Wi-Fi. |
| `ORQUESTADOR_HOST`, `RUTA_WS` | ESP32 (solo entorno `-ws`) | IP del PC y ruta WebSocket (`/ws`). |

La web consulta `GET /api/status` **desde que carga la página**, sin esperar a
pulsar «Iniciar cámara», y toma sus URLs de `GET /config.js` o `GET /api/config`.
El orquestador habilita CORS para cualquier origen mientras `WEB_ORIGINES` esté
vacío, así que `npx serve .` desde `web/` funciona sin configurar nada. Si el
backend está en otra IP, pon `WEB_API_BASE=http://<IP>:8000`. Para restringir
quién puede llamar a la API, define `WEB_ORIGINES` con la lista de orígenes.

**No abras `web/index.html` con doble clic (`file://`)**: el navegador bloquea
los módulos ES y los `fetch` en ese esquema. Usa siempre un servidor HTTP
(`http://localhost:8000`, `npx serve .` o Live Server).

`.env` está ignorado por git. También hay ejemplos por componente
(`orquestador/.env.example`, `web/.env.example`, `firmware/esp32/.env.example`).
Las variables de entorno del sistema tienen prioridad sobre el archivo.

## Demo rápida (sin Wi-Fi)

Con el ESP32-S3 conectado por el **conector UART** (cable USB):

```bash
cp .env.example .env
cd orquestador && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && cd ..
./arrancar_demo.sh
```

El script levanta el orquestador y el puente serial, y lo detiene todo con
`Ctrl+C`. Abre **http://localhost:8000** para usar la cámara. Si el puerto no se
detecta solo: `./arrancar_demo.sh --puerto /dev/cu.usbserial-0001`.

## Arquitectura

```mermaid
flowchart LR
    A[Cámara web] --> B["JavaScript + MediaPipe<br/>(21 puntos clave en el navegador)"]
    B -->|"HTTP POST /api/landmarks"| C[Orquestador Python<br/>puerto 8000]
    C --> D["Reglas geométricas +<br/>filtro de estabilidad"]
    D -->|"WebSocket /ws (localhost)"| P["Puente serial<br/>pyserial"]
    P -->|"USB serial (UART)"| E[ESP32-S3]
    E --> F[Pantalla OLED]
    E --> G[Bocina]
```

El enlace Wi-Fi + WebSocket sigue disponible compilando el entorno
`esp32-s3-devkitc-1-ws`; en ese caso el ESP32 se conecta directo a `/ws`.

| Componente | Tecnología | Responsabilidad |
| --- | --- | --- |
| Interfaz web | JavaScript + MediaPipe | Captura de video y extracción de los 21 puntos clave de la mano en el navegador, sin transmitir imágenes. |
| Orquestador | Python | Recibe los puntos por HTTP (`POST /api/landmarks`, `GET /api/status`), aplica las reglas de reconocimiento y el filtro de estabilidad, y envía la letra validada por WebSocket (escucha exclusiva en el puerto 8000). |
| Puente serial | Python (pyserial + websockets) | Mantiene el puerto USB del ESP32 y un WebSocket local; filtra el diagnóstico y conserva el enlace sin reconexiones. |
| Firmware IoT | ESP32-S3 | Cliente serial (UART) o WebSocket, muestra la letra en la OLED y reproduce el audio en la bocina. |

### Objetivos medibles

| Métrica | Objetivo |
| --- | --- |
| Rendimiento | ≥ 30 FPS |
| Latencia seña → hardware | ≤ 1.5 s |
| Entrega en el enlace | ≥ 99 % en 100 envíos |
| Reconexión tras caída | < 5 s |
| Precisión de letras | ≥ 90 % (mínimo aceptable 80 %) |

## Equipo

| ID | Integrante | Rol | Contacto |
| --- | --- | --- | --- |
| P1 | Mauricio Gael Zavala Saucedo | Visión por computadora | [mg.zavalazaucedo@ugto.mx](mailto:mg.zavalazaucedo@ugto.mx) |
| P2 | Fernando Garza Ramírez | Web y orquestador | [f.garza.ramirez@ugto.mx](mailto:f.garza.ramirez@ugto.mx) |
| P3 | Iker Elian Muñoz Tolentino | Hardware y firmware | [ie.munoztolentino@ugto.mx](mailto:ie.munoztolentino@ugto.mx) |
| P4 | Salvador Lopez Horta | Scrum Master y técnico | [s.lopezhorta@ugto.mx](mailto:s.lopezhorta@ugto.mx) |

Detalle de responsabilidades en [00_datos_equipo.md](00_datos_equipo.md).

## Índice de documentos

| Archivo | Process (CMMI) | Contenido |
| --- | --- | --- |
| [00_datos_equipo.md](docs/00_datos_equipo.md) | GEN | Integrantes, roles, responsabilidades y contacto. |
| [01_introduccion.md](docs/01_introduccion.md) | GEN | Propósito, alcance (ASL, dactilología estática) y ciclo de vida. |
| [02_gestion_requerimientos.md](docs/02_gestion_requerimientos.md) | REQM | Requerimientos RF/RNF, matriz de trazabilidad y control de cambios. |
| [03_arquitectura.md](docs/03_arquitectura.md) | GEN | Despliegue, componentes, contrato de mensajes y flujo. |
| [04_planificacion_proyecto.md](docs/04_planificacion_proyecto.md) | PP | Roles, estimación, EDT, cronograma y plan por sprint. |
| [05_seguimiento_proyecto.md](docs/05_seguimiento_proyecto.md) | PMC | Tablero, revisiones de hito y acciones correctivas. |
| [06_gestion_riesgos.md](docs/06_gestion_riesgos.md) | RSKM | Riesgos R1–R13. |
| [07_gestion_configuracion.md](docs/07_gestion_configuracion.md) | CM | Repositorio, ramas, integración y versiones. |
| [08_aseguramiento_calidad.md](docs/08_aseguramiento_calidad.md) | PPQA | Revisión por pares, auditoría y severidad de defectos. |
| [09_medicion_analisis.md](docs/09_medicion_analisis.md) | MA | Métricas y objetivos. |
| [10_verificacion_validacion.md](docs/10_verificacion_validacion.md) | VER/VAL | Plan de pruebas PR-01–PR-14, validación y cierre. |
| [11_productos_trabajo.md](docs/11_productos_trabajo.md) | GEN | Productos de trabajo y su sprint. |
| [a_estandares_codificacion.md](docs/a_estandares_codificacion.md) | GEN | Convenciones de código y herramientas. |
| [b_glosario.md](docs/b_glosario.md) | GEN | Términos y siglas. |
| [c_referencias.md](docs/c_referencias.md) | GEN | Referencias y fuentes. |


## Módulo de visión (P1)

Reconocedor de letras ASL a partir de los 21 puntos de mano de MediaPipe.

**Alcance**
- El modelo funciona con **mano derecha**.
- Accuracy medida con mano derecha (con la regla de D): Mau 89.7 %, Fernando 96.7 %, Iker 92.0 %. 
- Limitación conocida: la K varía según la persona (distancia pulgar–dedo medio).

**Uso**
- API: `from reconocedor_asl import ReconocedorASL`, luego `ReconocedorASL().predecir(puntos)` con los 21 puntos crudos. El parámetro `mano` es opcional.
- Prueba en vivo: `python 3_prueba_envivo.py`
- Evaluación y CSV: `python 4_evaluar.py`
- Reevaluación sin cámara: `python 5_revaluar.py resultados/ARCHIVO.csv`

**Archivos**
- `reconocedor_asl.py`, `mlp_asl.onnx`, `mlp_classes.json`: vía principal
- `models/hand_landmarker.task`: modelo de MediaPipe
- `extra_random_forest/`: modelo alterno, solo como extra
- `resultados/`: CSV de evidencia

**Atribución:** `modelo nocontextdoruk/asl-landmark-mlp`, entrenado con ASL-HG, licencia CC BY-NC 4.0.