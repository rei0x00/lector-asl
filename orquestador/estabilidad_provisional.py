"""Filtro de estabilidad provisional (RF06). Responsable final: P1.

Se usa solo si el módulo de P1 (variable RECONOCEDOR) no trae su propia clase
`FiltroEstabilidad`. P1 debe exponer una clase con esta misma forma:

    FiltroEstabilidad()                          # sin argumentos
    .actualizar(letra, confianza, ts) -> ResultadoFiltro(letra, estable, nueva)
    .reiniciar()                                 # la mano salió de cuadro

Regla, por TIEMPO y no por fotogramas (no depende del FPS ni de los
fotogramas que la web omite): una letra se valida si se mantiene `duracion_ms`
con confianza >= `umbral`, y se envía al ESP32 una sola vez hasta que cambie
o la mano se retire (PR-05).

`ts` es el del mensaje (Date.now() del navegador). Solo se usan diferencias
entre ts, así que no importa si el reloj del navegador y el del servidor no
coinciden. Una pausa mayor a `pausa_reinicio_ms` entre mensajes reinicia el
filtro como respaldo, por si se pierde el mensaje de «sin mano».
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ResultadoFiltro:
    letra: str | None
    estable: bool
    nueva: bool  # True solo en el mensaje en que la letra debe enviarse al ESP32


class FiltroEstabilidad:
    def __init__(self, duracion_ms: int = 1000, umbral: float = 0.8, pausa_reinicio_ms: int = 500) -> None:
        self.duracion_ms = duracion_ms
        self.umbral = umbral
        self.pausa_reinicio_ms = pausa_reinicio_ms
        self._candidata: str | None = None
        self._desde: int | None = None
        self._ultima_enviada: str | None = None
        self._ts_anterior: int | None = None

    def reiniciar(self) -> None:
        self._candidata = None
        self._desde = None
        self._ultima_enviada = None
        self._ts_anterior = None

    def actualizar(self, letra: str | None, confianza: float, ts: int) -> ResultadoFiltro:
        if self._ts_anterior is not None and ts - self._ts_anterior > self.pausa_reinicio_ms:
            self.reiniciar()
        self._ts_anterior = ts

        if letra is None or confianza < self.umbral:
            self._candidata = None
            self._desde = None
            return ResultadoFiltro(None, False, False)

        if letra != self._candidata:
            self._candidata = letra
            self._desde = ts

        if ts - self._desde < self.duracion_ms:
            return ResultadoFiltro(None, False, False)

        nueva = letra != self._ultima_enviada
        self._ultima_enviada = letra
        return ResultadoFiltro(letra, True, nueva)
