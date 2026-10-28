"""Punto de integración con el servidor WebSocket del ESP32 (responsable: P4).

El orquestador solo necesita dos operaciones del enlace:

    conectado() -> bool
    async enviar_letra(letra, confianza, ts) -> None   # mensaje "letter" del contrato

P4 implementa una clase con esta forma sobre su servidor WebSocket (puerto
8000, ruta acordada) y la pasa a crear_app(enlace=...). Mientras tanto se usa
EnlaceNulo, que reporta "disconnected" y no envía nada.
"""

from __future__ import annotations

from typing import Protocol


class Enlace(Protocol):
    def conectado(self) -> bool: ...

    async def enviar_letra(self, letra: str, confianza: float, ts: int) -> None: ...


class EnlaceNulo:
    def conectado(self) -> bool:
        return False

    async def enviar_letra(self, letra: str, confianza: float, ts: int) -> None:
        return None
