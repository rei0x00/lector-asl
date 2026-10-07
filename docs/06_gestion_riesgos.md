---
title: Gestión de Riesgos
process: RSKM
tags:
  - cmmi
  - cmmi-rskm
  - which-are
date: 2026-10-07
type: which-are
description: Tabla de riesgos con probabilidad, impacto, mitigación y responsable, revisada en cada retrospectiva.
version: "1.1"
---

# Gestión de Riesgos

| ID | Riesgo | Prob. | Impacto | Mitigación | Resp. |
| --- | --- | --- | --- | --- | --- |
| R1 | El hardware llega tarde | Media | Alto | Pedirlo en la semana 1. Mientras tanto, usar un simulador del ESP32. | P3 |
| R2 | Algunas letras se confunden entre sí | Alta | Medio | Reducir el alfabeto. Es mejor 8 letras confiables que 15 inestables. | P1 |
| R3 | Sobrecarga operativa de miembros técnicos | Media | Alto | P4 monitorea la carga y absorbe tareas de integración y pruebas. Se recorta la interfaz antes que las reglas. | P4 |
| R4 | Se retrasa la integración | Media | Alto | Empezarla en la semana 3 con mensajes simulados. | P4 |
| R5 | Incumplimiento de 30 FPS en hardware estándar | Media | Medio | Medición en el Sprint 2 y ajustar la resolución o el requerimiento. | P2 |
| R6 | Ausencia de un integrante | Baja | Alto | P1 y P2 se cubren entre sí, y P3 y P4 también. | P4 |
| R7 | Mala iluminación en la demo | Media | Medio | Probar en el lugar de la demo antes del cierre. | Todos |
| R8 | Ruptura de integración por cambios en la API predictiva | Media | Alto | Congelar la API de la librería en el Sprint 1. | P1 |
| R9 | Inestabilidad del cliente ESP32 con periféricos activos | Media | Alto | Probar la conexión sostenida con hardware activo y una lógica de reconexión robusta. | P3 y P4 |
| R10 | Conflicto dual de P4 (Scrum Master y técnico) | Media | Alto | Delegar tareas técnicas a P3. | P4 |
| R11 | Las reglas geométricas no alcanzan la precisión mínima | Media | Alto | Activar el plan B (modelo preentrenado) en el Sprint 2. | P1 |
| R12 | Discrepancias de espejado entre MediaPipe y Python | Media | Medio | Validar el espejado con pruebas cruzadas entre ambas implementaciones. | P1 y P2 |
| R13 | Bloqueos de red local o puertos durante la demo final | Media | Alto | Usar una red propia y verificar que el puerto 8000 esté libre durante la demo. | P4 |

Todos los riesgos se revisan en cada retrospectiva y se actualizan sus probabilidades y estados.