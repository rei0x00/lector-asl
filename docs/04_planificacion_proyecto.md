---
title: Planificación del Proyecto
process: PP
tags:
  - cmmi
  - cmmi-pp
  - how-to
date: 2026-10-07
type: how-to
description: Incluye organización y roles, estimación de esfuerzo, EDT, cronograma, plan por sprint, recursos y ceremonias.
version: "1.1"
---

# Planificación del Proyecto

## Organización y roles

| Grupo    | Integrante | Rol                        | Responsabilidades                                                                                                                         |
| -------- | ---------- | -------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| Software | P1         | Visión por computadora     | Normalización, reglas de reconocimiento (como librería independiente), filtro de estabilidad, umbral de confianza, calibración, scripts de evaluación e interfaz de retroalimentación (RF09). |
| Software | P2         | Web y orquestador          | Captura de video, extracción de puntos en el navegador, servidor base del orquestador, integración de la librería de P1 y optimización de rendimiento. |
| IoT      | P3         | Hardware y firmware        | Montaje del ESP32-S3, OLED, bocina, cola de audio, desarrollo del cliente WebSocket (conexión y reconexión) y validación de estructuras JSON. |
| IoT      | P4         | Scrum Master y técnico     | Contrato de mensajes, simulador ESP32, servidor WebSocket con detección de caídas, plan/protocolo de pruebas, integración y control de cambios. |

## Estimación de esfuerzo

**Dedicación:** 10 a 15 horas semanales por integrante.

**Esfuerzo total:** 4 personas × 6 semanas × 10–15 h = 240 a 360 horas.

**Base de la estimación:** dedicación declarada por integrante y analogía con proyectos académicos previos del equipo; no se cuenta con datos históricos propios, por lo que el rango se asume con incertidumbre.

**Reducción de alcance:** si la dedicación real es menor, el MVP se reduce a 5–6 letras.

## Estructura de desglose de trabajo

| Paquete | Entregables |
| --- | --- |
| 1. Gestión | Repositorio, plan, contrato de mensajes, actas. |
| 2. Interfaz web | Captura de video, extracción de puntos, retroalimentación. |
| 3. Orquestador y Visión | Servidor local, reglas, filtro, evaluación, comunicación local. |
| 4. Firmware IoT | Montaje, cliente WebSocket, validación JSON, salidas físicas. |
| 5. Calidad y Cierre | Plan e informes de prueba, manual, demo final. |

## Cronograma

| Sprint | Semanas | Objetivo | Hito de salida |
| --- | --- | --- | --- |
| 1 | 1–2 | Cimientos: cada componente funciona de forma aislada y se acuerda el contrato de mensajes. | Demo de componentes por separado. |
| 2 | 3–4 | Integración: el sistema funciona de punta a punta. | Demo de punta a punta y congelamiento de funcionalidades. |
| 3 | 5–6 | Pruebas y corrección de errores. | Sistema estable y demo final. |

## Plan de trabajo por sprint

### Sprint 1: Cimientos (semanas 1–2)

| Persona | Actividades | Producto de trabajo |
| --- | --- | --- |
| P1 | Análisis de los 21 puntos clave. Selección de 5 letras base bien diferenciadas. Creación del stub de librería predictiva (entrada: puntos, salida: letra y confianza). Script de captura de muestras. | Librería predictiva (stub) y script de captura de muestras. |
| P2 | Desarrollo de la captura web y la vista previa. Extracción de puntos en el navegador. Servidor base receptor. | Aplicación web v0.1 y servidor v0.1. |
| P3 | Adquisición de hardware. Implementación del ESP32 vía serial para pruebas locales (OLED y audio). Prueba de conexión sostenida como cliente WebSocket con hardware activo. | Prototipo de hardware y cliente WebSocket v0.1. |
| P4 | Crear el repositorio. Redactar el contrato JSON v1.0. Adaptador de transporte. Crear el servidor WebSocket en el puerto 8000 y validarlo con un simulador de ESP32. | Repositorio, contrato de mensajes v1.0 y simulador de ESP32. |

### Sprint 2: Integración (semanas 3–4)

**Punto de control (semana 3):** si las reglas geométricas no logran la precisión esperada, se activa la integración del modelo preentrenado tras la interfaz unificada.

| Persona | Actividades | Producto de trabajo |
| --- | --- | --- |
| P1 | Reglas v1.0 (8–10 letras). Implementar el filtro de estabilidad y el umbral de confianza. Calibración con 5 usuarios. Script de evaluación. Interfaz web de estado (RF09). | Reglas v1.0, filtro, calibración e interfaz de estado. |
| P2 | Integración formal de la librería de P1 en el orquestador. Medición preliminar de FPS. | Orquestador v1.0 con la librería integrada. |
| P3 | Implementar la cola de reproducción de audio. Descartar caracteres y JSON inválidos. Lógica de reconexión del cliente WebSocket. Montaje final. | Firmware v1.0 y hardware definitivo. |
| P4 | Servidor WebSocket definitivo (latido y estado de red). Medición preliminar de latencia. Redactar el protocolo de pruebas y la integración de red. | Servidor definitivo y protocolo de pruebas. |

### Sprint 3: Verificación, validación y corrección (semanas 5–6)

| Persona | Actividades | Producto de trabajo |
| --- | --- | --- |
| P1 | Reevaluación de precisión y documentación técnica de las limitaciones del modelo. | Informe de precisión y limitaciones. |
| P2 | Corrección de defectos de interfaz y pruebas de rendimiento finales (PR-09). | Interfaz corregida e informe de rendimiento. |
| P3 | Documentación de diagramas de conexiones y hardware final. | Diagramas de conexiones y hardware. |
| P4 | Pruebas de validación con usuarios independientes, prueba de estrés de 30 min (PR-14), consolidación del informe de calidad, grabación del video demo y etiquetado final. | Informe de calidad, video demo y versión etiquetada. |

## Recursos

| Tipo | Detalle |
| --- | --- |
| Hardware | ESP32-S3, pantalla OLED, bocina, protoboard o caja, cables, cámara web. |
| Software | Repositorio Git, navegador web, Python, entorno de desarrollo del ESP32. |
| Humanos | 4 integrantes, según la sección de organización y roles. |

## Ceremonias de seguimiento

| Ceremonia                           | Frecuencia            | Duración  |
| ----------------------------------- | --------------------- | --------- |
| Planificación del sprint | Inicio de cada sprint | 1 h |
| Seguimiento táctico (apoyado en tablero visual) | 3 veces por semana | — |
| Revisión con demo | Fin de cada sprint | 45 min |
| Retrospectiva | Fin de cada sprint | 30 min |
