"""Adaptador entre el orquestador (P2) y el módulo de visión de P1.

Activación:
    RECONOCEDOR=adaptador_p1 python app.py

Dónde van los archivos de P1 (el repositorio solo tiene web/, orquestador/,
firmware/ y docs/, así que viven dentro del orquestador):

    orquestador/vision/reconocedor_asl.py
    orquestador/vision/filtroEstabilidad.py
    orquestador/vision/models/mlp_asl.onnx
    orquestador/vision/models/mlp_classes.json

Otra carpeta se puede indicar con la variable de entorno CARPETA_VISION.

Diferencias que resuelve este adaptador (según el README de P1):
  1. Mano: el contrato usa "Left"/"Right"; ReconocedorASL espera
     "izquierda"/"derecha" y trata cualquier otro valor como derecha EN SILENCIO.
  2. Rutas: ReconocedorASL busca el modelo en la carpeta actual; aquí se pasan
     rutas absolutas para que funcione sin importar desde dónde se ejecute.
  3. Filtro: el de P1 devuelve la letra aceptada una sola vez (o None) y necesita
     `actualizar(None)` cuando no hay mano; el orquestador espera
     ResultadoFiltro(letra, estable, nueva) y `reiniciar()`.
  4. Tiempo: se pasa `ahora` = ts del mensaje (Date.now() del navegador) en
     segundos, como recomienda P1, en vez de la hora de llegada al servidor.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from estabilidad_provisional import ResultadoFiltro

CARPETA_VISION = Path(os.environ.get("CARPETA_VISION", Path(__file__).resolve().parent / "vision"))
if str(CARPETA_VISION) not in sys.path:
    sys.path.insert(0, str(CARPETA_VISION))

from filtroEstabilidad import FiltroEstabilidad as _FiltroP1  # noqa: E402
from reconocedor_asl import ReconocedorASL  # noqa: E402

MANOS = {"Right": "derecha", "Left": "izquierda"}

# Valores usados en las pruebas de P1. Los demás parámetros quedan con sus defaults.
SEGUNDOS_MIN = 1.0
UMBRAL_CONFIANZA = 0.8


def _buscar(nombre: str) -> Path:
    for carpeta in (CARPETA_VISION / "models", CARPETA_VISION):
        if (carpeta / nombre).is_file():
            return carpeta / nombre
    raise FileNotFoundError(f"No se encontró {nombre} en {CARPETA_VISION} ni en {CARPETA_VISION / 'models'}")


_modelo: ReconocedorASL | None = None


def _obtener_modelo() -> ReconocedorASL:
    global _modelo
    if _modelo is None:
        _modelo = ReconocedorASL(
            ruta_onnx=str(_buscar("mlp_asl.onnx")),
            ruta_clases=str(_buscar("mlp_classes.json")),
        )
    return _modelo


def reconocer(puntos, mano):
    if mano not in MANOS:  # el orquestador ya lo valida; esto evita el "derecha" silencioso
        raise ValueError(f"mano inválida: {mano!r}")
    letra, confianza = _obtener_modelo().predecir(puntos, mano=MANOS[mano])
    return (letra.upper() if isinstance(letra, str) else None), float(confianza)


class FiltroEstabilidad:
    """Envuelve el filtro de P1 con la forma que espera el orquestador."""

    def __init__(self) -> None:
        self._filtro = _FiltroP1(segundos_min=SEGUNDOS_MIN, umbral_confianza=UMBRAL_CONFIANZA)
        # La web manda UN solo aviso de «sin mano», pero el filtro de P1 pide
        # n_sin_mano fotogramas seguidos sin mano para poder repetir letra.
        self._n_sin_mano = int(getattr(self._filtro, "n_sin_mano", 5))
        self._mostrada: str | None = None
        self._ultimo_ahora: float | None = None

    def actualizar(self, letra, confianza, ts) -> ResultadoFiltro:
        ahora = ts / 1000.0
        self._ultimo_ahora = ahora
        if letra is None:
            aceptada = self._filtro.actualizar(None, ahora=ahora)
        else:
            aceptada = self._filtro.actualizar(letra, confianza, ahora=ahora)

        if aceptada:
            self._mostrada = aceptada
        elif letra != self._mostrada:
            self._mostrada = None  # la seña cambió: deja de mostrarse la letra anterior

        # `nueva` es True solo cuando el filtro de P1 acepta: así llega una vez al ESP32.
        return ResultadoFiltro(self._mostrada, self._mostrada is not None, bool(aceptada))

    def reiniciar(self) -> None:
        for _ in range(self._n_sin_mano):
            if self._ultimo_ahora is None:
                self._filtro.actualizar(None)
            else:
                self._filtro.actualizar(None, ahora=self._ultimo_ahora)
        self._mostrada = None

    def progreso(self) -> float:
        """0.0 a 1.0; para una futura barra de carga en la web (no está en el contrato)."""
        return float(self._filtro.progreso()) if hasattr(self._filtro, "progreso") else 0.0
