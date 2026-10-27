"""Contrato de mensajes v1.0: parte HTTP entre la web y el orquestador.

Valida POST /api/landmarks y construye las respuestas de /api/landmarks y
/api/status exactamente con los campos definidos en el contrato (sección 3.3.1).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

NUM_PUNTOS = 21
MANOS_VALIDAS = ("Left", "Right")


class ErrorContrato(ValueError):
    """La solicitud no cumple el contrato de mensajes v1.0."""


@dataclass(frozen=True)
class SolicitudPuntos:
    ts: int  # Date.now() del navegador: ms desde 1970, reloj del cliente
    mano: str | None  # None solo en el mensaje de «sin mano»
    puntos: tuple[tuple[float, float, float], ...]

    @property
    def sin_mano(self) -> bool:
        return self.mano is None


def _es_numero(valor: object) -> bool:
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


def validar_solicitud_puntos(datos: object) -> SolicitudPuntos:
    """Convierte el JSON recibido en una SolicitudPuntos o lanza ErrorContrato."""
    if not isinstance(datos, dict):
        raise ErrorContrato("el cuerpo debe ser un objeto JSON")

    ts = datos.get("ts")
    if not _es_numero(ts) or ts < 0:
        raise ErrorContrato("'ts' debe ser un tiempo en milisegundos (número no negativo)")

    mano = datos.get("handedness")
    # Propuesta v1.1: {"ts": ..., "handedness": null, "points": []} = la mano salió de cuadro.
    if mano is None and datos.get("points") == []:
        return SolicitudPuntos(ts=int(ts), mano=None, puntos=())
    if mano not in MANOS_VALIDAS:
        raise ErrorContrato("'handedness' debe ser 'Left' o 'Right'")

    puntos = datos.get("points")
    if not isinstance(puntos, list) or len(puntos) != NUM_PUNTOS:
        raise ErrorContrato(f"'points' debe ser una lista de {NUM_PUNTOS} puntos")

    convertidos = []
    for indice, punto in enumerate(puntos):
        if not isinstance(punto, dict) or not all(_es_numero(punto.get(eje)) for eje in "xyz"):
            raise ErrorContrato(f"el punto {indice} debe tener 'x', 'y' y 'z' numéricos")
        convertidos.append((float(punto["x"]), float(punto["y"]), float(punto["z"])))

    return SolicitudPuntos(ts=int(ts), mano=mano, puntos=tuple(convertidos))


def _estado_esp32(conectado: bool) -> str:
    return "connected" if conectado else "disconnected"


def respuesta_puntos(letra: str | None, confianza: float, estable: bool, esp32_conectado: bool) -> dict:
    """Respuesta de POST /api/landmarks. `letter` es null mientras no haya letra estable."""
    return {
        "letter": letra if estable else None,
        "confidence": round(min(max(float(confianza), 0.0), 1.0), 3),
        "stable": bool(estable),
        "esp32": _estado_esp32(esp32_conectado),
    }


def respuesta_estado(esp32_conectado: bool, ultima_letra: str | None, ts: int, libreria: str | None = None) -> dict:
    """Respuesta de GET /api/status.

    `recognizer` es un campo adicional (propuesta v1.1): dice qué librería de
    reconocimiento está activa, para notar si se cargó el stub por error.
    """
    respuesta = {"esp32": _estado_esp32(esp32_conectado), "lastLetter": ultima_letra, "ts": ts}
    if libreria is not None:
        respuesta["recognizer"] = libreria
    return respuesta
