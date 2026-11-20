"""Pruebas del adaptador con un módulo FALSO que imita el README de P1.

No usan el modelo real: comprueban que el adaptador traduce la mano, pasa rutas
absolutas, usa el ts como `ahora` y avisa la falta de mano como pide P1.
Cuando P1 suba su módulo, hay que repetir la integración con el real.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_orquestador import EnlaceFalso, post_json, solicitud  # noqa: E402

RECONOCEDOR_FALSO = '''
LLAMADAS = []
class ReconocedorASL:
    def __init__(self, ruta_onnx="mlp_asl.onnx", ruta_clases="mlp_classes.json"):
        open(ruta_onnx).close(); open(ruta_clases).close()   # falla si la ruta es mala
        self.ruta_onnx = ruta_onnx
    def predecir(self, puntos, mano="derecha"):
        LLAMADAS.append(mano)
        return "L", 0.95
'''

# Filtro simplificado con las reglas del README: misma letra >= segundos_min y
# >= n_frames, una sola vez; repetir requiere n_sin_mano llamadas con None.
FILTRO_FALSO = '''
class FiltroEstabilidad:
    def __init__(self, segundos_min=1.0, n_frames=5, umbral_confianza=0.8, n_sin_mano=5):
        self.segundos_min, self.n_frames, self.umbral = segundos_min, n_frames, umbral_confianza
        self.n_sin_mano = n_sin_mano
        self.candidata, self.desde, self.cuenta = None, None, 0
        self.aceptada, self.sin_mano = None, 0
        self.tiempos = []
    def actualizar(self, letra, confianza=0.0, ahora=None):
        self.tiempos.append(ahora)
        if letra is None:
            self.sin_mano += 1
            if self.sin_mano >= self.n_sin_mano:
                self.aceptada = None
            self.candidata, self.cuenta = None, 0
            return None
        self.sin_mano = 0
        if confianza < self.umbral:
            return None
        if letra != self.candidata:
            self.candidata, self.desde, self.cuenta = letra, ahora, 0
        self.cuenta += 1
        if ahora - self.desde >= self.segundos_min and self.cuenta >= self.n_frames and letra != self.aceptada:
            self.aceptada = letra
            return letra
        return None
    def progreso(self):
        return 0.5
'''


class PruebasAdaptadorP1(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        vision = Path(self.carpeta.name)
        (vision / "models").mkdir()
        (vision / "models" / "mlp_asl.onnx").write_bytes(b"x")
        (vision / "models" / "mlp_classes.json").write_text(json.dumps(["B", "L"]))
        (vision / "reconocedor_asl.py").write_text(RECONOCEDOR_FALSO)
        (vision / "filtroEstabilidad.py").write_text(FILTRO_FALSO)
        os.environ["CARPETA_VISION"] = str(vision)
        os.environ["RECONOCEDOR"] = "adaptador_p1"
        for nombre in ("adaptador_p1", "reconocedor_asl", "filtroEstabilidad"):
            sys.modules.pop(nombre, None)
        self.adaptador = importlib.import_module("adaptador_p1")
        self.reconocedor = sys.modules["reconocedor_asl"]

    def tearDown(self):
        sys.path.remove(os.environ["CARPETA_VISION"])
        del os.environ["CARPETA_VISION"], os.environ["RECONOCEDOR"]
        for nombre in ("adaptador_p1", "reconocedor_asl", "filtroEstabilidad"):
            sys.modules.pop(nombre, None)
        self.carpeta.cleanup()

    def crear_app(self, enlace=None):
        from app import crear_app

        return crear_app(enlace=enlace)

    def test_sin_modelo_cae_al_stub_desde_el_arranque(self):
        (Path(os.environ["CARPETA_VISION"]) / "models" / "mlp_asl.onnx").unlink()
        for nombre in ("adaptador_p1", "reconocedor_asl", "filtroEstabilidad"):
            sys.modules.pop(nombre, None)
        with self.assertRaises(FileNotFoundError):
            importlib.import_module("adaptador_p1")  # falla al importar, no en el primer fotograma

        from app import crear_app
        from test_orquestador import llamar

        del os.environ["RECONOCEDOR"]
        try:
            app = crear_app()
        finally:
            os.environ["RECONOCEDOR"] = "adaptador_p1"
        _, cuerpo = llamar(app, "GET", "/api/status")
        self.assertEqual(json.loads(cuerpo)["recognizer"], "reconocimiento_stub")

    def test_traduce_la_mano_del_contrato(self):
        self.adaptador.reconocer([(0, 0, 0)] * 21, "Right")
        self.adaptador.reconocer([(0, 0, 0)] * 21, "Left")
        self.assertEqual(self.reconocedor.LLAMADAS, ["derecha", "izquierda"])
        with self.assertRaises(ValueError):
            self.adaptador.reconocer([(0, 0, 0)] * 21, "Izquierda")

    def test_carga_el_modelo_con_ruta_absoluta(self):
        self.adaptador.reconocer([(0, 0, 0)] * 21, "Right")
        self.assertTrue(Path(self.adaptador._modelo.ruta_onnx).is_absolute())

    def test_orquestador_usa_el_filtro_de_p1_y_el_ts_como_ahora(self):
        enlace = EnlaceFalso()
        app = self.crear_app(enlace)
        respuestas = [post_json(app, solicitud(ts=10_000 + 100 * i))[1] for i in range(15)]
        self.assertIsNone(respuestas[9]["letter"])   # 0.9 s
        self.assertEqual(respuestas[10]["letter"], "L")  # 1.0 s
        self.assertEqual(respuestas[14]["letter"], "L")  # se sigue mostrando
        self.assertEqual(enlace.enviadas, ["L"])  # pero se envía una vez
        filtro = app.state.orquestador._filtro._filtro
        self.assertEqual(filtro.tiempos[0], 10.0)  # ts en segundos

    def test_un_aviso_de_sin_mano_permite_la_doble_l(self):
        enlace = EnlaceFalso()
        app = self.crear_app(enlace)
        for i in range(12):
            post_json(app, solicitud(ts=100 * i))
        post_json(app, {"ts": 1250, "handedness": None, "points": []})
        for i in range(12):
            post_json(app, solicitud(ts=1300 + 100 * i))
        self.assertEqual(enlace.enviadas, ["L", "L"])
        filtro = app.state.orquestador._filtro._filtro
        self.assertNotIn(None, filtro.tiempos)  # nunca mezcla con time.monotonic()


if __name__ == "__main__":
    unittest.main()
