"""Integración con el módulo REAL de P1 (models/ en la raíz del repositorio).

Usa los puntos grabados por P1 en models/resultados/*.csv (sesiones reales con
la letra correcta) y los manda al orquestador por HTTP, igual que la web.

Se omite sola si no están los archivos de P1 o si faltan numpy/onnxruntime.
Ejecutar desde orquestador/:  python -m unittest test_integracion_p1 -v
"""

from __future__ import annotations

import csv
import importlib
import os
import sys
import unittest
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

CARPETA_P1 = AQUI.parent / "models"
CARPETA_RESULTADOS = CARPETA_P1 / "resultados"


def _dependencias_listas() -> bool:
    try:
        import numpy  # noqa: F401
        import onnxruntime  # noqa: F401
    except ImportError:
        return False
    return (CARPETA_P1 / "reconocedor_asl.py").is_file() and (CARPETA_P1 / "mlp_asl.onnx").is_file()


def leer_muestras(nombre_csv: str) -> list[tuple[str, list[tuple[float, float, float]]]]:
    """Devuelve [(letra_real, 21 puntos)] de un CSV de 4_evaluar.py."""
    muestras = []
    with open(CARPETA_RESULTADOS / nombre_csv, encoding="utf-8") as f:
        for fila in csv.DictReader(f):
            puntos = [(float(fila[f"x{i}"]), float(fila[f"y{i}"]), float(fila[f"z{i}"])) for i in range(21)]
            muestras.append((fila["letra_real"], puntos))
    return muestras


def a_mensaje(puntos, ts, mano="Right") -> dict:
    return {"ts": ts, "handedness": mano, "points": [{"x": x, "y": y, "z": z} for x, y, z in puntos]}


@unittest.skipUnless(_dependencias_listas(), "faltan los archivos de P1 en models/ o numpy/onnxruntime")
class PruebasIntegracionModuloReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.pop("CARPETA_VISION", None)
        sys.modules.pop("adaptador_p1", None)
        cls.adaptador = importlib.import_module("adaptador_p1")
        from reconocedor_asl import ReconocedorASL

        cls.directo = ReconocedorASL(
            ruta_onnx=str(CARPETA_P1 / "mlp_asl.onnx"), ruta_clases=str(CARPETA_P1 / "mlp_classes.json")
        )
        cls.csvs = sorted(p.name for p in CARPETA_RESULTADOS.glob("*erecha*.csv"))

    def _bien_reconocida(self, letra_real, puntos) -> bool:
        letra, confianza = self.directo.predecir(puntos, mano="derecha")
        return letra == letra_real and confianza >= 0.8

    def crear_app(self, enlace=None):
        from app import crear_app

        os.environ["RECONOCEDOR"] = "adaptador_p1"
        try:
            return crear_app(enlace=enlace)
        finally:
            del os.environ["RECONOCEDOR"]

    def test_encuentra_models_en_la_raiz_sin_configurar_nada(self):
        self.assertEqual(self.adaptador.CARPETA_VISION, CARPETA_P1.resolve())

    def test_adaptador_da_lo_mismo_que_llamar_a_p1_directo(self):
        self.assertTrue(self.csvs, "no hay CSV de mano derecha")
        for nombre in self.csvs:
            for letra_real, puntos in leer_muestras(nombre)[::10]:
                with self.subTest(csv=nombre, letra=letra_real):
                    self.assertEqual(
                        self.adaptador.reconocer(puntos, "Right"), self.directo.predecir(puntos, mano="derecha")
                    )

    def test_letra_sostenida_por_http_se_acepta_una_vez_y_llega_al_esp32(self):
        from test_orquestador import EnlaceFalso, post_json

        muestras = leer_muestras(self.csvs[0])
        # Primera letra que el modelo reconoce bien con confianza alta en esa sesión.
        letra, puntos = next((l, p) for l, p in muestras if self._bien_reconocida(l, p))
        enlace = EnlaceFalso()
        app = self.crear_app(enlace)
        respuestas = [post_json(app, a_mensaje(puntos, 10_000 + 33 * i))[1] for i in range(45)]  # ~1.5 s a 30 FPS

        self.assertIsNone(respuestas[0]["letter"])
        self.assertEqual(respuestas[-1]["letter"], letra)
        self.assertTrue(respuestas[-1]["stable"])
        self.assertEqual(enlace.enviadas, [letra])  # una sola vez (PR-05)

        # Mano fuera de cuadro y la misma seña otra vez: se acepta de nuevo (doble letra).
        post_json(app, {"ts": 11_600, "handedness": None, "points": []})
        for i in range(45):
            post_json(app, a_mensaje(puntos, 11_700 + 33 * i))
        self.assertEqual(enlace.enviadas, [letra, letra])

    def test_un_parpadeo_no_borra_la_letra_mostrada(self):
        # Caso de la revisión de P1: B×40, C, B×40 → la B se sigue mostrando.
        filtro = self.adaptador.FiltroEstabilidad()
        secuencia = ["B"] * 40 + ["C"] + ["B"] * 40
        resultados = [filtro.actualizar(l, 0.95, 1000 + 33 * i) for i, l in enumerate(secuencia)]
        self.assertTrue(all(r.letra == "B" for r in resultados[35:]))
        self.assertEqual(sum(r.nueva for r in resultados), 1)

    def test_fallas_del_reconocedor_no_reenvian_la_letra(self):
        # Seguimiento de P1: fallas = fotogramas malos, no «sin mano».
        filtro = self.adaptador.FiltroEstabilidad()
        secuencia = ["B"] * 40 + [None] * 8 + ["B"] * 40
        ts = [1000 + 33 * i for i in range(len(secuencia))]
        nuevas = [filtro.actualizar(l, 0.95 if l else 0.0, t).nueva for l, t in zip(secuencia, ts)]
        self.assertEqual(sum(nuevas), 1)

    def test_pausa_larga_rearma_la_doble_letra(self):
        # Seguimiento de P1: si se pierde el «sin mano» (pestaña oculta), una pausa
        # mayor a PAUSA_REINICIO_S reinicia el filtro.
        filtro = self.adaptador.FiltroEstabilidad()
        nuevas = [filtro.actualizar("L", 0.95, 1000 + 33 * i).nueva for i in range(40)]
        nuevas += [filtro.actualizar("L", 0.95, 5000 + 33 * i).nueva for i in range(40)]
        self.assertEqual(sum(nuevas), 2)

    def test_pausa_corta_no_rearma(self):
        filtro = self.adaptador.FiltroEstabilidad()
        nuevas = [filtro.actualizar("L", 0.95, 1000 + 33 * i).nueva for i in range(40)]
        nuevas += [filtro.actualizar("L", 0.95, 2800 + 33 * i).nueva for i in range(40)]  # 0.5 s de hueco
        self.assertEqual(sum(nuevas), 1)

    def test_cambio_sostenido_si_borra_la_letra_mostrada(self):
        filtro = self.adaptador.FiltroEstabilidad()
        secuencia = ["B"] * 40 + ["C"] * 5
        resultados = [filtro.actualizar(l, 0.95, 1000 + 33 * i) for i, l in enumerate(secuencia)]
        self.assertEqual(resultados[39].letra, "B")
        self.assertIsNone(resultados[-1].letra)

    def test_mano_contraria_no_acepta_letras(self):
        # R12: si la web mandara la mano invertida, el reconocedor voltea x y falla.
        from test_orquestador import EnlaceFalso, post_json

        letra, puntos = next((l, p) for l, p in leer_muestras(self.csvs[0]) if self._bien_reconocida(l, p))
        enlace = EnlaceFalso()
        app = self.crear_app(enlace)
        for i in range(45):
            post_json(app, a_mensaje(puntos, 10_000 + 33 * i, mano="Left"))
        self.assertNotIn(letra, enlace.enviadas)

    def test_status_dice_que_usa_el_modulo_de_p1(self):
        from test_orquestador import llamar
        import json

        _, cuerpo = llamar(self.crear_app(), "GET", "/api/status")
        self.assertEqual(json.loads(cuerpo)["recognizer"], "adaptador_p1")

    def test_cambio_de_letra_por_http(self):
        from test_orquestador import EnlaceFalso, post_json

        bien = [(l, p) for l, p in leer_muestras(self.csvs[0]) if self._bien_reconocida(l, p)]
        primera = bien[0]
        segunda = next(m for m in bien if m[0] != primera[0])
        enlace = EnlaceFalso()
        app = self.crear_app(enlace)
        ts = 50_000
        for letra, puntos in (primera, segunda):
            for _ in range(45):
                post_json(app, a_mensaje(puntos, ts))
                ts += 33
        self.assertEqual(enlace.enviadas, [primera[0], segunda[0]])


if __name__ == "__main__":
    unittest.main()
