"""Stub de la librería de reconocimiento (responsable: P1).

Interfaz acordada con P1:

    reconocer(puntos, mano) -> (letra, confianza)

    puntos:    lista de 21 tuplas (x, y, z) normalizadas, tal como las entrega
               MediaPipe en el navegador. La imagen NO está espejada: x crece
               hacia la derecha de la imagen de la cámara.
    mano:      exactamente "Left" o "Right" (str), la mano real del usuario.
               El servidor rechaza con 422 cualquier otro valor, así que la
               librería nunca recibe otra cosa.
    letra:     una letra mayúscula ("B") o None si no se reconoce ninguna.
    confianza: número entre 0 y 1.

Opcional: el módulo puede exponer una clase `FiltroEstabilidad` (ver
estabilidad_provisional.py para la forma); si existe, el orquestador la usa en
lugar del filtro provisional.

P1 activa su módulo adaptador sin tocar el orquestador:
    RECONOCEDOR=adaptador_p1 python app.py

Ejemplo de adaptador para una clase ReconocedorASL:

    from reconocedor import ReconocedorASL
    _modelo = ReconocedorASL()

    def reconocer(puntos, mano):
        return _modelo.predecir(puntos, mano)

Este stub nunca reconoce letras; sirve para probar la cadena web -> orquestador.
"""

from __future__ import annotations


def reconocer(puntos: list[tuple[float, float, float]], mano: str) -> tuple[str | None, float]:
    return None, 0.0
