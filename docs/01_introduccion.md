---
title: Introducción
process: GEN
tags:
  - cmmi
  - cmmi-gen
  - what-is
date: 2026-10-07
type: what-is
description: Presenta propósito, alcance, exclusiones y ciclo de vida Scrum del proyecto lector de dactilología en American Sign Language (ASL).
version: "1.1"
---

# Introducción

| Campo      | Detalle                                                             |
| ---------- | ------------------------------------------------------------------- |
| Proyecto   | Sistema lector de dactilología en American Sign Language (ASL) con visión por computadora e IoT |
| Producto   | Producto mínimo viable (MVP) |
| Alineación | Documento alineado a CMMI nivel 2, con prácticas seleccionadas de nivel 3 (RSKM, VER/VAL). SAM no aplica. |
| Duración   | 6 semanas (3 sprints de 2 semanas)                                  |
| Equipo     | 4 integrantes                                                       |
| Versión    | 1.1                                                                 |
| Fecha      | 7 de octubre de 2026                                                |

## Propósito

Definir cómo se planificará, ejecutará, controlará y verificará el desarrollo del MVP del sistema lector de dactilología en American Sign Language (ASL), en un periodo de 6 semanas.

## Alcance

El sistema captura video con una cámara web, extrae los 21 puntos clave de la mano, determina la letra dactilológica del alfabeto de American Sign Language (ASL) mediante reglas geométricas (como vía principal) y la presenta en una pantalla OLED y una bocina conectados a un ESP32-S3. Solo se cubre la dactilología estática; quedan fuera las letras con movimiento (J y Z).

Fuera de alcance:

- Entrenamiento profundo de modelos de inteligencia artificial. Los modelos preentrenados operan solo como plan de contingencia.
- Reconocimiento de palabras, frases o señas que requieren movimiento.
- Múltiples lenguas de señas.

**Nota (SAM):** el área de Supplier Agreement Management no aplica, ya que no hay proveedores ni subcontratistas; la compra del hardware es una adquisición directa.

## Ciclo de vida

Desarrollo iterativo con Scrum: 3 sprints de 2 semanas. Los sprints 1 y 2 construyen el producto y el sprint 3 se dedica a verificación, validación y corrección de errores.