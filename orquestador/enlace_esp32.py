"""Enlace WebSocket del orquestador con el ESP32-S3 (P4).

El ESP32-S3 se conecta como cliente a la ruta ``/ws`` del mismo servidor
Starlette del puerto 8000 (``docs/03_arquitectura.md``). El orquestador solo
necesita dos operaciones de la interfaz ``Enlace``:

    conectado() -> bool
    async enviar_letra(letra, confianza, ts) -> None

``EnlaceWebSocket`` implementa además el resto del contrato v1.0:

    hello  ESP32 -> orquestador  {"type":"hello","role":"esp32","version":"1.0"}
    letter orquestador -> ESP32  {"type":"letter","letter":"B","confidence":..,"ts":..}
    ping   orquestador -> ESP32  {"type":"ping","ts":..}
    pong   ESP32 -> orquestador  {"type":"pong","ts":..}
    error  orquestador -> ESP32  {"type":"error","reason":"invalid_json"}

Reglas:
- Solo se considera «conectado» después de un ``hello`` con ``role == "esp32"``.
- Un JSON inválido no cierra el enlace: se responde ``error`` y se continúa (PR-13).
- Se envía ``ping`` cada ``intervalo_ping_s``; si no llega el ``pong`` en
  ``timeout_pong_s`` se cierra el socket para que el firmware reconecte dentro
  del límite de 5 s (RNF04).
- Solo hay un ESP32 activo: una conexión nueva reemplaza a la anterior.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Protocol

from starlette.websockets import WebSocketDisconnect

registro = logging.getLogger("orquestador.enlace")

INTERVALO_PING_S = 2.0
TIMEOUT_PONG_S = 3.0


def ahora_ms() -> int:
    return int(time.time() * 1000)


class Enlace(Protocol):
    def conectado(self) -> bool: ...

    async def enviar_letra(self, letra: str, confianza: float, ts: int) -> None: ...


class EnlaceNulo:
    """Enlace sin ESP32, para pruebas y para arrancar sin hardware."""

    def conectado(self) -> bool:
        return False

    async def enviar_letra(self, letra: str, confianza: float, ts: int) -> None:
        return None


class EnlaceWebSocket:
    """Un único cliente ESP32 conectado a la ruta WebSocket del orquestador."""

    def __init__(self, intervalo_ping_s: float = INTERVALO_PING_S, timeout_pong_s: float = TIMEOUT_PONG_S) -> None:
        self._intervalo_ping_s = intervalo_ping_s
        self._timeout_pong_s = timeout_pong_s
        self._websocket: Any | None = None
        self._conectado = False
        self._envio = asyncio.Lock()
        self._ts_ping: int | None = None
        self._pong_recibido = asyncio.Event()

    def conectado(self) -> bool:
        return self._conectado and self._websocket is not None

    async def manejar(self, websocket: Any) -> None:
        """Atiende la conexión WebSocket del ESP32 hasta que se cierre."""
        await websocket.accept()
        if self._websocket is not None and self._websocket is not websocket:
            await self._cerrar(motivo="nueva_conexion")

        self._websocket = websocket
        self._conectado = False
        self._ts_ping = None
        self._pong_recibido = asyncio.Event()
        latido = asyncio.create_task(self._latir(websocket))
        try:
            async for texto in websocket.iter_text():
                await self._procesar(websocket, texto)
        except WebSocketDisconnect:
            pass
        except Exception:
            registro.exception("Fallo atendiendo al ESP32")
        finally:
            latido.cancel()
            try:
                await latido
            except asyncio.CancelledError:
                pass
            if self._websocket is websocket:
                self._websocket = None
                self._conectado = False
                self._ts_ping = None
                registro.info("ESP32 desconectado")

    async def _procesar(self, websocket: Any, texto: str) -> None:
        try:
            datos = json.loads(texto)
            if not isinstance(datos, dict):
                raise ValueError("el mensaje debe ser un objeto JSON")
        except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
            registro.warning("JSON inválido del ESP32: %.120s", texto)
            await self._responder(websocket, {"type": "error", "reason": "invalid_json"})
            return

        tipo = datos.get("type")
        if tipo == "hello":
            if datos.get("role") != "esp32":
                registro.warning("hello rechazado: role=%r", datos.get("role"))
                await self._responder(websocket, {"type": "error", "reason": "invalid_role"})
                return
            self._conectado = True
            registro.info("ESP32 conectado (version %s)", datos.get("version"))
        elif tipo == "pong":
            if datos.get("ts") == self._ts_ping:
                self._pong_recibido.set()
        else:
            registro.debug("Mensaje del ESP32 sin acción: %r", tipo)

    async def _responder(self, websocket: Any, payload: dict) -> None:
        try:
            async with self._envio:
                await websocket.send_json(payload)
        except Exception:
            registro.exception("No se pudo responder al ESP32")

    async def enviar_letra(self, letra: str, confianza: float, ts: int) -> None:
        """Envía ``letter`` al ESP32 si hay un enlace establecido."""
        websocket = self._websocket
        if websocket is None or not self._conectado:
            return
        confianza = round(min(max(float(confianza), 0.0), 1.0), 3)
        try:
            async with self._envio:
                if self._websocket is not websocket:
                    return
                await websocket.send_json(
                    {"type": "letter", "letter": letra, "confidence": confianza, "ts": int(ts)}
                )
        except Exception:
            # El bucle de recepción detectará el cierre; aquí solo se evita que
            # una conexión rota tumbe la respuesta HTTP a la web.
            if self._websocket is websocket:
                self._conectado = False
            raise

    async def _latir(self, websocket: Any) -> None:
        """Envía un ping periódico y cierra el enlace si falta el pong."""
        try:
            while self._websocket is websocket:
                await asyncio.sleep(self._intervalo_ping_s)
                if self._websocket is not websocket or not self._conectado:
                    continue
                self._pong_recibido.clear()
                self._ts_ping = ahora_ms()
                await self._responder(websocket, {"type": "ping", "ts": self._ts_ping})
                try:
                    await asyncio.wait_for(self._pong_recibido.wait(), timeout=self._timeout_pong_s)
                except asyncio.TimeoutError:
                    registro.warning("Sin pong del ESP32 en %.1f s; se cierra el enlace", self._timeout_pong_s)
                    await self._cerrar(motivo="timeout_pong")
                    return
        except asyncio.CancelledError:
            raise
        except Exception:
            registro.exception("Fallo en el latido del ESP32")

    async def _cerrar(self, motivo: str) -> None:
        websocket = self._websocket
        self._websocket = None
        self._conectado = False
        self._ts_ping = None
        if websocket is not None:
            try:
                await websocket.close()
            except Exception:
                pass
        registro.info("Enlace con el ESP32 cerrado (%s)", motivo)
