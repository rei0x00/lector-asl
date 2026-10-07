---
title: Gestión de Requerimientos
process: REQM
tags:
  - cmmi
  - cmmi-reqm
  - which-are
date: 2026-10-07
type: which-are
description: Contiene los requerimientos funcionales y no funcionales, la matriz de trazabilidad y el control de cambios.
version: "1.1"
---

# Gestión de Requerimientos

## Requerimientos funcionales

| Código | Nombre | Descripción |
| --- | --- | --- |
| RF01 | Captura de video | El sistema capturará el flujo de video continuo mediante la cámara web del ordenador. |
| RF02 | Extracción de puntos clave | El sistema extraerá los 21 puntos clave de la mano a partir del video, localmente en el navegador y sin transmitir imágenes. |
| RF03 | Comunicación interna | La aplicación web enviará los puntos clave al orquestador en tiempo real. |
| RF04 | Reconocimiento de letras | El orquestador invocará un módulo independiente para determinar la letra dactilológica del alfabeto de American Sign Language (ASL). |
| RF05 | Calibración | El sistema permitirá capturar muestras de referencia del equipo para ajustar los umbrales de reconocimiento, sin entrenar un modelo. |
| RF06 | Filtro de estabilidad | El orquestador validará una letra solo si se mantiene durante 5 fotogramas consecutivos y supera el umbral de confianza predefinido. |
| RF07 | Comunicación Wi-Fi | El ESP32-S3 se conectará como cliente WebSocket al orquestador, el cual escuchará exclusivamente en el puerto 8000 (el uso serial es exclusivo para desarrollo). |
| RF08 | Despliegue físico | El ESP32-S3 recibirá la letra, la mostrará en la pantalla OLED y reproducirá el sonido correspondiente en la bocina. |
| RF09 | Retroalimentación en la interfaz | La aplicación web mostrará la vista previa de la cámara, la letra detectada y el estado de conexión del hardware. |

## Requerimientos no funcionales

| Código | Nombre | Descripción |
| --- | --- | --- |
| RNF01 | Rendimiento | El procesamiento de visión artificial y el reconocimiento de letras se ejecutarán a un mínimo de 30 fotogramas por segundo (FPS). Se realizará una medición preliminar en la semana 3. |
| RNF02 | Latencia | El tiempo total desde la seña física hasta la salida en el hardware no superará 1.5 segundos. Medición preliminar en la semana 3. |
| RNF03 | Confiabilidad de enlace | El enlace con el ESP32-S3 entregará al menos el 99 % de las letras validadas en una prueba de 100 envíos consecutivos y soportará 30 minutos de operación continua. |
| RNF04 | Recuperación de conexión | Ante una interrupción del enlace, el sistema se reconectará automáticamente en menos de 5 segundos. |

**Nota:** el RNF04 y los valores del 99 % y de 5 segundos son propuestos y deben ajustarse a lo que el equipo pueda demostrar.

## Matriz de trazabilidad

La matriz enlaza cada requerimiento con su sprint de implementación y su prueba de verificación, para garantizar la trazabilidad bidireccional.

| Requerimiento | Sprint | Responsable | Prueba       |
| ------------- | ------ | ----------- | ------------ |
| RF01, RF02    | 1      | P2                        | PR-01        |
| RF03          | 1 y 2  | P2                        | PR-02        |
| RF04, RF05    | 1 y 2  | P1                        | PR-03, PR-04 |
| RF06          | 2      | P1                        | PR-05        |
| RF07          | 1 y 2  | P4 (servidor), P3 (cliente) | PR-06      |
| RF08          | 1 y 2  | P3                        | PR-07, PR-13 |
| RF09          | 2      | P1 (apoyo de P2)          | PR-08        |
| RNF01         | 2 y 3  | P2                        | PR-09        |
| RNF02         | 2 y 3  | P4                        | PR-10        |
| RNF03         | 3      | P3 y P4                   | PR-11, PR-14 |
| RNF04         | 2 y 3  | P3 (cliente), P4 (servidor) | PR-12      |

## Control de cambios en requerimientos

Los requerimientos se congelan al terminar el Sprint 2. Cualquier cambio posterior requiere la aprobación del líder técnico (P4), limitada a requerimientos base y contrato de mensajes, junto con una evaluación de impacto. Cada cambio se registra en la bitácora de cambios, indicando su impacto en tiempo y pruebas.