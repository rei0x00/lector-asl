---
title: Verificación y Validación
process: VER/VAL
tags:
  - cmmi
  - cmmi-ver-val
  - which-are
date: 2026-10-07
type: which-are
description: Plan de pruebas PR-01 a PR-14, validación con usuarios y criterios de cierre del proyecto.
version: "1.1"
---

# Verificación y Validación

## Plan de pruebas

| ID | Req. | Prueba | Criterio de aceptación | Resp. |
| --- | --- | --- | --- | --- |
| PR-01 | RF01, RF02 | Captura y extracción de puntos clave | Se detectan los 21 puntos con la mano visible. | P2 |
| PR-02 | RF03 | Envío al orquestador | El orquestador recibe los puntos en tiempo real. | P2 |
| PR-03 | RF04 | Precisión de letras | Precisión medida con script automatizado sobre el corpus del MVP (10 letras ASL: B, C, D, F, I, K, L, O, W, Y), con al menos 30 muestras por letra y por usuario de calibración y 20 por letra en validación; precisión = aciertos / total. Meta ideal ≥ 90 % y mínimo aceptable 80 %. | P1 |
| PR-04 | RF05 | Calibración | Calibración con 5 usuarios; los umbrales ajustados se aplican y mejoran el reconocimiento. | P1 |
| PR-05 | RF06 | Filtro de estabilidad | Una letra solo se valida tras 5 fotogramas, supera el umbral de confianza y no se repite. | P1 |
| PR-06 | RF07 | Enlace por el puerto 8000 | El ESP32 se conecta como cliente WebSocket y la comunicación funciona solo por el puerto 8000. | P4 y P3 |
| PR-07 | RF08 | Salida física | La letra aparece en la OLED y suena en la bocina. | P3 |
| PR-08 | RF09 | Interfaz | La web muestra vista previa, letra y estado de conexión del hardware. | P1 |
| PR-09 | RNF01 | Rendimiento | ≥ 30 FPS sostenidos. | P2 |
| PR-10 | RNF02 | Latencia total | ≤ 1.5 s desde la seña hasta la OLED. | P4 |
| PR-11 | RNF03 | Tasa de entrega | ≥ 99 % en 100 envíos. | P3 y P4 |
| PR-12 | RNF04 | Recuperación de conexión | Reconexión en menos de 5 s al reiniciar el ESP32. | P3 y P4 |
| PR-13 | RF08 | JSON inválido | El ESP32 lo descarta y sigue funcionando. | P4 |
| PR-14 | RNF03 | Prueba de estrés | 30 minutos continuos sin desconexiones críticas ni fallos en memoria. | P3 y P4 |

## Validación

Prueba con 3 personas estrictamente distintas a los 5 usuarios involucrados en la calibración, que completan la secuencia de letras del MVP en condiciones de iluminación y fondo diferentes. El conjunto evaluado es el corpus de 10 letras del MVP (B, C, D, F, I, K, L, O, W, Y), con al menos 20 muestras por letra y por validador. Esta prueba garantiza la objetividad de la medición y confirma que el sistema cumple su propósito para quien lo usa, además de cumplir las especificaciones.

## Criterios de cierre del proyecto

- Todas las pruebas PR-01 a PR-14 ejecutadas.
- Cero defectos de prioridad alta abiertos.
- Documentación entregada: manual de uso, diagrama final e informe de pruebas.
- Demo final ensayada dos veces.