# CLAUDE.md — Guía para agentes de IA

Guía canónica para que un agente de IA consulte y edite esta documentación de forma correcta. Léela antes de trabajar en el repositorio.

## Qué es este repositorio

- Bóveda de Obsidian con la documentación de un proyecto académico: **lector de dactilología en American Sign Language (ASL)** mediante visión por computadora e IoT.
- La documentación sigue el formato del modelo **CMMI** (nivel 2, con prácticas seleccionadas de nivel 3).
- Idioma de toda la documentación: **español**.
- Versión unificada de los documentos `.md`: **1.1**.
- Fuente original del plan: `raw/PLAN_PROYECTO_FSI_TRADUCTOR_ASL.pdf` (v1.2). `raw/main.pdf` no es legible como texto.

## Índice de documentos

| Archivo | Process (CMMI) | Contenido |
| --- | --- | --- |
| `README.md` | GEN | Presentación del proyecto en GitHub: descripción, arquitectura, equipo e índice. |
| `00_datos_equipo.md` | GEN | Integrantes, roles, responsabilidades y contacto. |
| `01_introduccion.md` | GEN | Propósito, alcance (ASL, dactilología estática) y ciclo de vida. |
| `02_gestion_requerimientos.md` | REQM | Requerimientos RF/RNF, matriz de trazabilidad y control de cambios. |
| `03_arquitectura.md` | GEN | Despliegue, componentes, contrato de mensajes y flujo. |
| `04_planificacion_proyecto.md` | PP | Roles, estimación, EDT, cronograma y plan por sprint. |
| `05_seguimiento_proyecto.md` | PMC | Tablero, revisiones de hito y acciones correctivas. |
| `06_gestion_riesgos.md` | RSKM | Riesgos R1–R13. |
| `07_gestion_configuracion.md` | CM | Repositorio, ramas, integración y versiones. |
| `08_aseguramiento_calidad.md` | PPQA | Revisión por pares, auditoría y severidad de defectos. |
| `09_medicion_analisis.md` | MA | Métricas y objetivos. |
| `10_verificacion_validacion.md` | VER/VAL | Plan de pruebas PR-01–PR-14, validación y cierre. |
| `11_productos_trabajo.md` | GEN | Productos de trabajo y su sprint. |
| `a_estandares_codificacion.md` | GEN | Convenciones de código y herramientas. |
| `b_glosario.md` | GEN | Términos y siglas. |
| `c_referencias.md` | GEN | Referencias y fuentes. |

## Convenciones de los archivos

- Cada documento abre con **frontmatter YAML**: `title`, `process`, `tags`, `date`, `type`, `description`, `version`. Excepción: `README.md` es markdown puro (sin frontmatter) para presentarlo en GitHub.
- `tags` incluye `cmmi`, `cmmi-<process>` y el `type`.
- `type` es uno de: `what-is`, `which-are`, `how-to`.
- Nomenclatura: capítulos `NN_tema.md`; anexos `a_`, `b_`, `c_`.
- Al modificar el contenido de un documento, **actualiza su campo `version`** (actualmente todos en `1.1`) y su `description` si cambia el alcance.
- No inventar URLs. Las fuentes viven en `c_referencias.md`.

## Datos canónicos (fuente de verdad)

- **Producto:** MVP de un lector de dactilología (deletreo) en **ASL**. Solo letras estáticas; quedan fuera las letras con movimiento (**J y Z**) y el reconocimiento de palabras o frases.
- **Arquitectura:** la web (JavaScript + MediaPipe) extrae los 21 puntos clave de la mano en el navegador y los envía por **HTTP** al orquestador Python; el orquestador reconoce la letra, aplica el filtro de estabilidad y la envía por **WebSocket** al **ESP32-S3**, que la muestra en una OLED y la reproduce en una bocina.
- **Puerto:** el orquestador escucha en el **puerto 8000**, exclusivamente.
- **Contrato:** HTTP `POST /api/landmarks` y `GET /api/status`; WebSocket `hello`, `letter`, `ping`/`pong`, `error`. Detalle en `03_arquitectura.md`.
- **Letras del MVP:** B, C, D, F, I, K, L, O, W, Y.
- **CMMI:** nivel 2 con prácticas seleccionadas de nivel 3 (RSKM, VER/VAL). SAM no aplica (sin proveedores; compra directa de hardware).
- **Equipo y roles:** P1 visión por computadora; P2 web y orquestador; P3 hardware y firmware; P4 Scrum Master y técnico.
- **Objetivos medibles:** ≥ 30 FPS; latencia ≤ 1.5 s; ≥ 99 % de entrega en 100 envíos; reconexión < 5 s; precisión de letras ≥ 90 % (mínimo aceptable 80 %).

## Reglas para agentes

- Respetar los identificadores y mantener la **trazabilidad**: `RF01–RF09`, `RNF01–RNF04`, `PR-01–PR-14`, `R1–R13`, `P1–P4`.
- Si cambias un requerimiento, actualiza su fila en la matriz de trazabilidad de `02_gestion_requerimientos.md` y la prueba correspondiente en `10_verificacion_validacion.md`.
- No añadir áreas CMMI no declaradas sin actualizar antes `01_introduccion.md`.
- Mantener el idioma **español** y el estilo de tablas existente.
