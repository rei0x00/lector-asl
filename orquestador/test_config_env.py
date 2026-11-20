"""Pruebas de la configuración leída desde el .env (sin hardware).

Ejecutar desde orquestador/: python -m unittest test_config_env -v
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import app  # noqa: E402
from test_orquestador import llamar  # noqa: E402


def cabeceras_con_origen(aplicacion, origen: str) -> dict[str, str]:
    """Ejecuta GET /api/status con un header Origin y devuelve las cabeceras."""

    async def ejecutar():
        alcance = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/api/status",
            "raw_path": b"/api/status",
            "query_string": b"",
            "root_path": "",
            "headers": [(b"host", b"localhost"), (b"origin", origen.encode())],
            "client": ("127.0.0.1", 50000),
            "server": ("localhost", 8000),
        }
        enviado = False
        cabeceras: list[tuple[bytes, bytes]] = []

        async def recibir():
            nonlocal enviado
            if not enviado:
                enviado = True
                return {"type": "http.request", "body": b"", "more_body": False}
            await asyncio.Event().wait()

        async def emitir(mensaje):
            if mensaje["type"] == "http.response.start":
                cabeceras.extend(mensaje["headers"])

        await aplicacion(alcance, recibir, emitir)
        return {clave.decode().lower(): valor.decode() for clave, valor in cabeceras}

    return asyncio.run(ejecutar())


class PruebasConfiguracionEnv(unittest.TestCase):
    def test_valores_por_defecto(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                app.configuracion_web(),
                {
                    "apiBase": "",
                    "urlPuntos": "/api/landmarks",
                    "urlEstado": "/api/status",
                    "intervaloEstadoMs": 1000,
                    "limiteEnvioMs": 1000,
                },
            )

    def test_api_base_personalizada_quitando_barra_final(self):
        variables = {"WEB_API_BASE": "http://192.168.1.50:8000/", "WEB_INTERVALO_ESTADO_MS": "2500"}
        with mock.patch.dict(os.environ, variables, clear=True):
            configuracion = app.configuracion_web()
        self.assertEqual(configuracion["apiBase"], "http://192.168.1.50:8000")
        self.assertEqual(configuracion["urlPuntos"], "http://192.168.1.50:8000/api/landmarks")
        self.assertEqual(configuracion["urlEstado"], "http://192.168.1.50:8000/api/status")
        self.assertEqual(configuracion["intervaloEstadoMs"], 2500)

    def test_valor_no_numerico_cae_al_defecto(self):
        with mock.patch.dict(os.environ, {"WEB_LIMITE_ENVIO_MS": "no es numero"}, clear=True):
            self.assertEqual(app.configuracion_web()["limiteEnvioMs"], 1000)

    def test_config_js_se_sirve_como_javascript(self):
        aplicacion = app.crear_app(reconocer=lambda puntos, mano: (None, 0.0))
        codigo, cuerpo = llamar(aplicacion, "GET", "/config.js")
        self.assertEqual(codigo, 200)
        self.assertIn(b"window.ASL_CONFIG", cuerpo)

    def test_api_config_devuelve_el_mismo_json(self):
        aplicacion = app.crear_app(reconocer=lambda puntos, mano: (None, 0.0))
        codigo, cuerpo = llamar(aplicacion, "GET", "/api/config")
        self.assertEqual(codigo, 200)
        self.assertEqual(json.loads(cuerpo)["urlEstado"], "/api/status")

    def test_cors_permitivo_por_defecto(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            aplicacion = app.crear_app(reconocer=lambda puntos, mano: (None, 0.0))
            cabeceras = cabeceras_con_origen(aplicacion, "http://localhost:3000")
        self.assertEqual(cabeceras.get("access-control-allow-origin"), "*")

    def test_cors_restringe_si_se_define_web_origines(self):
        variables = {"WEB_ORIGINES": "http://localhost:3000"}
        with mock.patch.dict(os.environ, variables, clear=True):
            aplicacion = app.crear_app(reconocer=lambda puntos, mano: (None, 0.0))
            permitido = cabeceras_con_origen(aplicacion, "http://localhost:3000")
            bloqueado = cabeceras_con_origen(aplicacion, "http://otro:4000")
        self.assertEqual(permitido.get("access-control-allow-origin"), "http://localhost:3000")
        self.assertNotIn("access-control-allow-origin", bloqueado)


if __name__ == "__main__":
    unittest.main()
