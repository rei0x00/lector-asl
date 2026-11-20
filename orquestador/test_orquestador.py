"""Pruebas del orquestador v0.1. Ejecutar desde orquestador/: python -m unittest -v

Llaman a la aplicación ASGI directamente, sin abrir el puerto, por lo que
solo requieren starlette.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import tempfile
import time
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import crear_app  # noqa: E402
from estabilidad_provisional import FiltroEstabilidad  # noqa: E402


def puntos_validos() -> list[dict]:
    return [{"x": i / 21, "y": 0.5, "z": -0.01} for i in range(21)]


def solicitud(ts: int = 1000, mano: str = "Right", puntos=None) -> dict:
    return {"ts": ts, "handedness": mano, "points": puntos if puntos is not None else puntos_validos()}


def llamar(app, metodo: str, ruta: str, cuerpo: bytes = b"") -> tuple[int, bytes]:
    """Ejecuta una solicitud HTTP contra una app ASGI y devuelve (estado, cuerpo)."""

    async def ejecutar():
        alcance = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": metodo,
            "scheme": "http",
            "path": ruta,
            "raw_path": ruta.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [(b"content-type", b"application/json"), (b"host", b"localhost")],
            "client": ("127.0.0.1", 50000),
            "server": ("localhost", 8000),
        }
        enviado = False
        estado = {}
        partes = []

        async def recibir():
            nonlocal enviado
            if not enviado:
                enviado = True
                return {"type": "http.request", "body": cuerpo, "more_body": False}
            # Un cliente real sigue conectado mientras llega la respuesta. Devolver
            # http.disconnect aquí hace que Starlette 1.10 cancele FileResponse.
            await asyncio.Event().wait()

        async def emitir(mensaje):
            if mensaje["type"] == "http.response.start":
                estado["codigo"] = mensaje["status"]
            elif mensaje["type"] == "http.response.body":
                partes.append(mensaje.get("body", b""))

        await app(alcance, recibir, emitir)
        return estado["codigo"], b"".join(partes)

    return asyncio.run(ejecutar())


def post_json(app, datos) -> tuple[int, dict]:
    codigo, cuerpo = llamar(app, "POST", "/api/landmarks", json.dumps(datos).encode())
    return codigo, json.loads(cuerpo)


class EnlaceFalso:
    def __init__(self, conectado: bool = True) -> None:
        self._conectado = conectado
        self.enviadas: list[str] = []

    def conectado(self) -> bool:
        return self._conectado

    async def enviar_letra(self, letra, confianza, ts) -> None:
        self.enviadas.append(letra)


class PruebasContratoHTTP(unittest.TestCase):
    def setUp(self):
        self.app = crear_app(reconocer=lambda p, m: (None, 0.0))

    def test_respuesta_con_campos_del_contrato(self):
        codigo, datos = post_json(self.app, solicitud())
        self.assertEqual(codigo, 200)
        self.assertEqual(set(datos), {"letter", "confidence", "stable", "esp32"})
        self.assertIsNone(datos["letter"])
        self.assertFalse(datos["stable"])
        self.assertEqual(datos["esp32"], "disconnected")

    def test_rechaza_json_invalido(self):
        codigo, cuerpo = llamar(self.app, "POST", "/api/landmarks", b"{no es json")
        self.assertEqual(codigo, 400)

    def test_rechaza_solicitudes_fuera_del_contrato(self):
        casos = {
            "20 puntos": solicitud(puntos=puntos_validos()[:20]),
            "mano inválida": solicitud(mano="Ambas"),
            "ts negativo": solicitud(ts=-5),
            "punto sin z": solicitud(puntos=[{"x": 0, "y": 0}] * 21),
            "coordenada texto": solicitud(puntos=[{"x": "0", "y": 0, "z": 0}] * 21),
            "cuerpo lista": [1, 2, 3],
            "mano null con puntos": solicitud(mano=None),
            "sin mano sin lista vacía": {"ts": 1, "handedness": None},
        }
        for nombre, datos in casos.items():
            with self.subTest(nombre):
                codigo, respuesta = post_json(self.app, datos)
                self.assertEqual(codigo, 422)
                self.assertIn("error", respuesta)

    def test_estado(self):
        codigo, cuerpo = llamar(self.app, "GET", "/api/status")
        datos = json.loads(cuerpo)
        self.assertEqual(codigo, 200)
        self.assertEqual(set(datos), {"esp32", "lastLetter", "ts", "recognizer"})
        self.assertEqual(datos["recognizer"], "personalizada")
        self.assertIsNone(datos["lastLetter"])

    def test_metodo_no_permitido(self):
        codigo, _ = llamar(self.app, "GET", "/api/landmarks")
        self.assertEqual(codigo, 405)


class PruebasIntegracionLibreria(unittest.TestCase):
    def test_letra_estable_tras_1_segundo_y_un_solo_envio(self):
        enlace = EnlaceFalso()
        app = crear_app(reconocer=lambda p, m: ("B", 0.95), enlace=enlace)
        # 40 mensajes cada 33 ms (~1.3 s); estable a partir de ts - inicio >= 1000 ms
        respuestas = [post_json(app, solicitud(ts=1000 + 33 * i))[1] for i in range(40)]

        self.assertTrue(all(r["letter"] is None for r in respuestas[:31]))  # 30*33 = 990 ms
        self.assertEqual(respuestas[31]["letter"], "B")  # 31*33 = 1023 ms
        self.assertTrue(respuestas[39]["stable"])
        self.assertEqual(respuestas[31]["esp32"], "connected")
        self.assertEqual(enlace.enviadas, ["B"])  # no se repite (PR-05)

        _, estado = llamar(app, "GET", "/api/status")
        self.assertEqual(json.loads(estado)["lastLetter"], "B")

    def test_estabilidad_no_depende_del_fps(self):
        # A 10 FPS (fotogramas omitidos) también se valida a ~1 s, no al 5.º mensaje.
        app = crear_app(reconocer=lambda p, m: ("C", 0.9))
        letras = [post_json(app, solicitud(ts=100 * i))[1]["letter"] for i in range(12)]
        self.assertEqual(letras.index("C"), 10)

    def test_sin_mano_reinicia_y_permite_letra_doble(self):
        enlace = EnlaceFalso()
        app = crear_app(reconocer=lambda p, m: ("L", 0.9), enlace=enlace)
        for i in range(35):
            post_json(app, solicitud(ts=33 * i))
        codigo, datos = post_json(app, {"ts": 1200, "handedness": None, "points": []})
        self.assertEqual(codigo, 200)
        self.assertEqual(set(datos), {"letter", "confidence", "stable", "esp32"})
        self.assertIsNone(datos["letter"])
        for i in range(35):  # sin pausa > 500 ms: solo el mensaje de «sin mano» reinicia
            post_json(app, solicitud(ts=1210 + 33 * i))
        self.assertEqual(enlace.enviadas, ["L", "L"])

    def test_sin_mano_no_llama_a_la_libreria(self):
        llamadas = []
        app = crear_app(reconocer=lambda p, m: llamadas.append(1) or (None, 0.0))
        post_json(app, {"ts": 5, "handedness": None, "points": []})
        self.assertEqual(llamadas, [])

    def test_baja_confianza_no_valida(self):
        enlace = EnlaceFalso()
        app = crear_app(reconocer=lambda p, m: ("B", 0.5), enlace=enlace)
        for i in range(10):
            _, datos = post_json(app, solicitud(ts=1000 + 33 * i))
        self.assertIsNone(datos["letter"])
        self.assertEqual(enlace.enviadas, [])

    def test_la_libreria_recibe_21_tuplas_y_la_mano(self):
        recibido = {}

        def reconocer(puntos, mano):
            recibido["puntos"], recibido["mano"] = puntos, mano
            return None, 0.0

        post_json(crear_app(reconocer=reconocer), solicitud(mano="Left"))
        self.assertEqual(len(recibido["puntos"]), 21)
        self.assertEqual(len(recibido["puntos"][0]), 3)
        self.assertEqual(recibido["mano"], "Left")

    def test_falla_de_la_libreria_no_tumba_el_servidor(self):
        def reconocer(puntos, mano):
            raise RuntimeError("falla simulada")

        codigo, datos = post_json(crear_app(reconocer=reconocer), solicitud())
        self.assertEqual(codigo, 200)
        self.assertIsNone(datos["letter"])

    def test_letra_invalida_de_la_libreria_se_ignora(self):
        codigo, datos = post_json(crear_app(reconocer=lambda p, m: ("bb", 0.99)), solicitud())
        self.assertEqual(codigo, 200)
        self.assertIsNone(datos["letter"])


class PruebasRobustez(unittest.TestCase):
    def test_esp32_lento_no_retrasa_la_respuesta(self):
        class EnlaceLento(EnlaceFalso):
            async def enviar_letra(self, letra, confianza, ts):
                await asyncio.sleep(2)

        app = crear_app(reconocer=lambda p, m: ("B", 0.95), enlace=EnlaceLento())
        for i in range(31):
            post_json(app, solicitud(ts=1000 + 33 * i))
        inicio = time.perf_counter()
        _, datos = post_json(app, solicitud(ts=1000 + 33 * 31))  # aquí se acepta la B
        self.assertLess(time.perf_counter() - inicio, 1.0)
        self.assertEqual(datos["letter"], "B")

    def test_falla_del_filtro_no_da_500(self):
        class FiltroRoto:
            def actualizar(self, letra, confianza, ts):
                raise RuntimeError("falla simulada del filtro")

            def reiniciar(self):
                pass

        codigo, datos = post_json(crear_app(reconocer=lambda p, m: ("B", 0.9), filtro=FiltroRoto()), solicitud())
        self.assertEqual(codigo, 200)
        self.assertIsNone(datos["letter"])


class PruebasFiltroProvisional(unittest.TestCase):
    def test_pausa_larga_reinicia_como_respaldo(self):
        filtro = FiltroEstabilidad(duracion_ms=60, umbral=0.8, pausa_reinicio_ms=500)
        nuevas = [ts for ts in (0, 33, 66, 1000, 1033, 1066) if filtro.actualizar("L", 0.9, ts).nueva]
        self.assertEqual(nuevas, [66, 1066])


class PruebasModuloP1(unittest.TestCase):
    def test_usa_reconocer_y_filtro_del_modulo_indicado(self):
        codigo_modulo = (
            "from estabilidad_provisional import ResultadoFiltro\n"
            "def reconocer(puntos, mano):\n    return 'A', 0.99\n"
            "class FiltroEstabilidad:\n"
            "    def reiniciar(self): pass\n"
            "    def actualizar(self, letra, confianza, ts):\n"
            "        return ResultadoFiltro(letra, True, True)\n"
        )
        with tempfile.TemporaryDirectory() as carpeta:
            Path(carpeta, "adaptador_prueba.py").write_text(codigo_modulo)
            sys.path.insert(0, carpeta)
            os.environ["RECONOCEDOR"] = "adaptador_prueba"
            try:
                _, datos = post_json(crear_app(), solicitud())
            finally:
                del os.environ["RECONOCEDOR"]
                sys.path.remove(carpeta)
        self.assertEqual(datos["letter"], "A")  # su filtro valida al primer mensaje

    def test_status_dice_que_cayo_al_stub_si_no_hay_modulo_de_p1(self):
        # None en sys.modules hace que `import adaptador_p1` lance ImportError.
        with mock.patch.dict(sys.modules, {"adaptador_p1": None}):
            os.environ.pop("RECONOCEDOR", None)
            app = crear_app()
        _, cuerpo = llamar(app, "GET", "/api/status")
        self.assertEqual(json.loads(cuerpo)["recognizer"], "reconocimiento_stub")


class PruebasWeb(unittest.TestCase):
    def test_sirve_index(self):
        codigo, cuerpo = llamar(crear_app(reconocer=lambda p, m: (None, 0.0)), "GET", "/")
        self.assertEqual(codigo, 200)
        self.assertIn(b"Lector de dactilolog", cuerpo)
        self.assertGreater(len(cuerpo), 1000)  # el index completo, no un cuerpo vacío

    def test_sin_carpeta_web_la_api_sigue_funcionando(self):
        with tempfile.TemporaryDirectory() as vacia:
            app = crear_app(reconocer=lambda p, m: (None, 0.0), carpeta_web=Path(vacia) / "no-existe")
            codigo, _ = post_json(app, solicitud())
            self.assertEqual(codigo, 200)


if __name__ == "__main__":
    unittest.main()
