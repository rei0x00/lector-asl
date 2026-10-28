"""Adaptador entre el orquestador (P2) y el módulo de visión de P1.

Activación:
    RECONOCEDOR=adaptador_p1 python app.py

Dónde busca los archivos de P1 (reconocedor_asl.py, filtroEstabilidad.py,
mlp_asl.onnx, mlp_classes.json), en este orden:

    1. la carpeta indicada en la variable de entorno CARPETA_VISION;
    2. models/ en la raíz del repositorio (donde P1 los subió a develop);
    3. orquestador/vision/.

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

_AQUI = Path(__file__).resolve().parent


def _carpeta_vision() -> Path:
    candidatas = [_AQUI.parent / "models", _AQUI / "vision"]
    if os.environ.get("CARPETA_VISION"):
        candidatas.insert(0, Path(os.environ["CARPETA_VISION"]))
    for carpeta in candidatas:
        if (carpeta / "reconocedor_asl.py").is_file():
            return carpeta.resolve()
    lista = ", ".join(str(c) for c in candidatas)
    raise FileNotFoundError(f"No se encontró reconocedor_asl.py de P1. Se buscó en: {lista}")


CARPETA_VISION = _carpeta_vision()
if str(CARPETA_VISION) not in sys.path:
    sys.path.insert(0, str(CARPETA_VISION))

from filtroEstabilidad import FiltroEstabilidad as _FiltroP1  # noqa: E402
from reconocedor_asl import ReconocedorASL  # noqa: E402

MANOS = {"Right": "derecha", "Left": "izquierda"}

# Valores usados en las pruebas de P1. Los demás parámetros quedan con sus defaults.
SEGUNDOS_MIN = 1.0
UMBRAL_CONFIANZA = 0.8

# Respaldo por si se pierde el aviso de «sin mano» (pestaña en segundo plano,
# fetch que pasa de 1 s): una pausa mayor entre mensajes reinicia el filtro.
PAUSA_REINICIO_S = 1.0

# Marcador para un fotograma con mano pero sin letra (falla o letra inválida del
# reconocedor). Con confianza 0 el filtro de P1 lo cuenta como fotograma malo,
# no como «sin mano», así que no rearma la repetición de la última letra.
SIN_LETRA = "?"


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


# Se carga al importar: si falta mlp_asl.onnx o el modelo no abre, la importación
# falla, el orquestador arranca con el stub y /api/status lo dice (recognizer).
_obtener_modelo()


def reconocer(puntos, mano):
    if mano not in MANOS:  # el orquestador ya lo valida; esto evita el "derecha" silencioso
        raise ValueError(f"mano inválida: {mano!r}")
    letra, confianza = _obtener_modelo().predecir(puntos, mano=MANOS[mano])
    return (letra.upper() if isinstance(letra, str) else None), float(confianza)


class FiltroEstabilidad:
    """Envuelve el filtro de P1 con la forma que espera el orquestador."""

    def __init__(self) -> None:
        self._filtro = _FiltroP1(segundos_min=SEGUNDOS_MIN, umbral_confianza=UMBRAL_CONFIANZA)
        self._n_sin_mano = int(getattr(self._filtro, "n_sin_mano", 5))
        self._mostrada: str | None = None
        # Fotogramas distintos seguidos que se toleran antes de dejar de mostrar la
        # letra (el mismo margen que el filtro de P1 perdona como parpadeo).
        self._tolerancia = int(getattr(self._filtro, "tolerancia", 3))
        self._distintos = 0
        self._ultimo_ahora: float | None = None

    def actualizar(self, letra, confianza, ts) -> ResultadoFiltro:
        ahora = ts / 1000.0
        if self._ultimo_ahora is not None and ahora - self._ultimo_ahora > PAUSA_REINICIO_S:
            self.reiniciar()
        self._ultimo_ahora = ahora
        if letra is None:
            # Hay mano pero no letra: fotograma malo, nunca actualizar(None).
            # actualizar(None) se reserva para «sin mano» (ver reiniciar()).
            aceptada = self._filtro.actualizar(SIN_LETRA, 0.0, ahora=ahora)
        else:
            aceptada = self._filtro.actualizar(letra, confianza, ahora=ahora)

        if aceptada:
            self._mostrada = aceptada
            self._distintos = 0
        elif letra == self._mostrada:
            self._distintos = 0
        elif self._mostrada is not None:
            # Un parpadeo (B×40, C, B×40) no debe borrar la B: el filtro de P1 no la
            # volvería a aceptar porque bloquea repetir la última letra.
            self._distintos += 1
            if self._distintos > self._tolerancia:
                self._mostrada = None
                self._distintos = 0

        # `nueva` es True solo cuando el filtro de P1 acepta: así llega una vez al ESP32.
        return ResultadoFiltro(self._mostrada, self._mostrada is not None, bool(aceptada))

    def reiniciar(self) -> None:
        """La mano salió de cuadro. La web solo avisa tras varios fotogramas
        seguidos sin mano (igual que n_sin_mano de P1), así que aquí se reinicia
        de una vez y se permite repetir la letra (doble L)."""
        if hasattr(self._filtro, "reiniciar"):
            self._filtro.reiniciar()
            self._mostrada = None
            self._distintos = 0
            return
        for _ in range(self._n_sin_mano):
            if self._ultimo_ahora is None:
                self._filtro.actualizar(None)
            else:
                self._filtro.actualizar(None, ahora=self._ultimo_ahora)
        self._mostrada = None

    def progreso(self) -> float:
        """0.0 a 1.0; para una futura barra de carga en la web (no está en el contrato)."""
        return float(self._filtro.progreso()) if hasattr(self._filtro, "progreso") else 0.0
