---
title: Estándares de Codificación
process: GEN
tags:
  - cmmi
  - cmmi-gen
  - how-to
date: 2026-10-07
type: how-to
description: Define los estándares de codificación del equipo.
version: "1.1"
---

# Estándares de Codificación

## Convenciones generales

- Nombres descriptivos en el idioma del dominio; evitar abreviaturas ambiguas.
- Mensajes de commit en presente y con prefijo del área (`web:`, `orquestador:`, `firmware:`).
- Todo archivo nuevo se acompaña de una prueba o de una instrucción de verificación manual.

## Por lenguaje o componente

| Lenguaje / componente | Formato | Linter |
| --- | --- | --- |
| JavaScript (web) | Prettier | ESLint |
| Python (orquestador y scripts) | Black | Ruff |
| Firmware ESP32-S3 (C/C++) | clang-format | clang-tidy |
