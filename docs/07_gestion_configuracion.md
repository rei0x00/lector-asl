---
title: Gestión de Configuración
process: CM
tags:
  - cmmi
  - cmmi-cm
  - how-to
date: 2026-10-07
type: how-to
description: Reglas de repositorio, ramas, integración, versiones y elementos bajo control de configuración.
version: "1.1"
---

# Gestión de Configuración

| Elemento | Regla |
| --- | --- |
| Repositorio | Único repositorio Git con carpetas separadas: `web/`, `orquestador/`, `firmware/` y `docs/`. |
| Ramas | `main` (estable), `develop` (integración) y una rama por tarea. |
| Integración | Todo cambio llega a `develop` median revisión de otro integrante. |
| Versiones | Una etiqueta al final de cada sprint (`v0.1`, `v1.0`, `v1.1`). |
| Elementos bajo control | Código, contrato de mensajes, plan de pruebas, lista de defectos y documentación. |