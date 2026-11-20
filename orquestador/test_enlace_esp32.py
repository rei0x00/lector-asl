"""Pruebas del enlace WebSocket con el ESP32-S3, sin hardware ni red.

Usan un doble del WebSocket de Starlette para validar el contrato v1.0, el
latido (ping/pong) y la detección de caídas. Ejecutar desde orquestador/:
    python -m unittest test_enlace_esp32 -v
"""

from __future__ import annotations

import asyncio
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from enlace_esp32 import EnlaceWebSocket  # noqa: E402

HELLO = json.dumps({"type": "hello", "role": "esp32", "version": "1.0"})


class WebSocketFalso:
    """Doble mínimo del WebSocket de Starlette."""

    def __init__(self, mensajes: tuple[str, ...] = ()) -> None:
        self.entrantes: asyncio.Queue[str | None] = asyncio.Queue()
        for mensaje in mensajes:
            self.entrantes.put_nowait(mensaje)
        self.enviados: list[dict] = []
        self.cerrado = False

    async def accept(self) -> None:
        return None

    async def iter_text(self):
        while True:
            mensaje = await self.entrantes.get()
            if mensaje is None:
                return
            yield mensaje

    async def send_json(self, datos: dict) -> None:
        self.enviados.append(datos)

    async def close(self, code: int = 1000) -> None:
        self.cerrado = True
        self.entrantes.put_nowait(None)

    def terminar(self) -> None:
        self.entrantes.put_nowait(None)

    def de_tipo(self, tipo: str) -> list[dict]:
        return [m for m in self.enviados if m.get("type") == tipo]


class PruebasEnlaceWebSocket(unittest.TestCase):
    def test_hello_marca_conectado(self):
        async def caso():
            ws = WebSocketFalso((HELLO,))
            enlace = EnlaceWebSocket(intervalo_ping_s=10, timeout_pong_s=10)
            tarea = asyncio.create_task(enlace.manejar(ws))
            await asyncio.sleep(0.05)
            self.assertTrue(enlace.conectado())
            self.assertEqual(ws.de_tipo("error"), [])
            ws.terminar()
            await tarea
            self.assertFalse(enlace.conectado())

        asyncio.run(caso())

    def test_hello_con_role_incorrecto_se_rechaza(self):
        async def caso():
            hello = json.dumps({"type": "hello", "role": "navegador", "version": "1.0"})
            ws = WebSocketFalso((hello,))
            enlace = EnlaceWebSocket(intervalo_ping_s=10, timeout_pong_s=10)
            tarea = asyncio.create_task(enlace.manejar(ws))
            await asyncio.sleep(0.05)
            self.assertFalse(enlace.conectado())
            self.assertEqual(ws.de_tipo("error"), [{"type": "error", "reason": "invalid_role"}])
            ws.terminar()
            await tarea

        asyncio.run(caso())

    def test_json_invalido_responde_error_y_sigue_vivo(self):
        async def caso():
            ws = WebSocketFalso(("{no es json", HELLO))
            enlace = EnlaceWebSocket(intervalo_ping_s=10, timeout_pong_s=10)
            tarea = asyncio.create_task(enlace.manejar(ws))
            await asyncio.sleep(0.05)
            self.assertTrue(enlace.conectado())
            self.assertEqual(ws.de_tipo("error"), [{"type": "error", "reason": "invalid_json"}])
            ws.terminar()
            await tarea

        asyncio.run(caso())

    def test_letter_cumple_el_contrato(self):
        async def caso():
            ws = WebSocketFalso((HELLO,))
            enlace = EnlaceWebSocket(intervalo_ping_s=10, timeout_pong_s=10)
            tarea = asyncio.create_task(enlace.manejar(ws))
            await asyncio.sleep(0.05)
            await enlace.enviar_letra("B", 0.95, 1234)
            self.assertEqual(
                ws.de_tipo("letter"),
                [{"type": "letter", "letter": "B", "confidence": 0.95, "ts": 1234}],
            )
            ws.terminar()
            await tarea

        asyncio.run(caso())

    def test_sin_hello_no_envia_letras(self):
        async def caso():
            ws = WebSocketFalso()
            enlace = EnlaceWebSocket(intervalo_ping_s=10, timeout_pong_s=10)
            tarea = asyncio.create_task(enlace.manejar(ws))
            await asyncio.sleep(0.05)
            await enlace.enviar_letra("B", 0.95, 1)
            self.assertEqual(ws.de_tipo("letter"), [])
            ws.terminar()
            await tarea

        asyncio.run(caso())

    def test_pong_mantiene_el_enlace_y_se_envian_pings(self):
        async def caso():
            ws = WebSocketFalso((HELLO,))
            enlace = EnlaceWebSocket(intervalo_ping_s=0.02, timeout_pong_s=0.1)
            tarea = asyncio.create_task(enlace.manejar(ws))

            async def auto_pong():
                vistos = 0
                while True:
                    while vistos < len(ws.enviados):
                        mensaje = ws.enviados[vistos]
                        vistos += 1
                        if mensaje.get("type") == "ping":
                            ws.entrantes.put_nowait(json.dumps({"type": "pong", "ts": mensaje["ts"]}))
                    await asyncio.sleep(0.005)

            pong = asyncio.create_task(auto_pong())
            await asyncio.sleep(0.2)
            pong.cancel()
            self.assertTrue(enlace.conectado())
            self.assertFalse(ws.cerrado)
            self.assertGreaterEqual(len(ws.de_tipo("ping")), 2)
            ws.terminar()
            await tarea

        asyncio.run(caso())

    def test_sin_pong_se_cierra_el_enlace(self):
        async def caso():
            ws = WebSocketFalso((HELLO,))
            enlace = EnlaceWebSocket(intervalo_ping_s=0.01, timeout_pong_s=0.02)
            tarea = asyncio.create_task(enlace.manejar(ws))
            await asyncio.sleep(0.2)
            self.assertFalse(enlace.conectado())
            self.assertTrue(ws.cerrado)
            ws.terminar()
            await tarea

        asyncio.run(caso())

    def test_nueva_conexion_reemplaza_a_la_anterior(self):
        async def caso():
            primera = WebSocketFalso((HELLO,))
            segunda = WebSocketFalso((HELLO,))
            enlace = EnlaceWebSocket(intervalo_ping_s=10, timeout_pong_s=10)
            tarea_primera = asyncio.create_task(enlace.manejar(primera))
            await asyncio.sleep(0.05)
            tarea_segunda = asyncio.create_task(enlace.manejar(segunda))
            await asyncio.sleep(0.05)
            self.assertTrue(primera.cerrado)
            self.assertTrue(enlace.conectado())
            await enlace.enviar_letra("C", 0.9, 2)
            self.assertEqual(segunda.de_tipo("letter")[0]["letter"], "C")
            self.assertEqual(primera.de_tipo("letter"), [])
            primera.terminar()
            segunda.terminar()
            await asyncio.gather(tarea_primera, tarea_segunda)

        asyncio.run(caso())


if __name__ == "__main__":
    unittest.main()
