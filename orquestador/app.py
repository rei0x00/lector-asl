"""Orquestador v1.1 (P2): servidor en el puerto 8000 con la librería de P1 integrada.

Rutas:
    POST /api/landmarks  recibe los 21 puntos, invoca la librería de P1,
                         aplica el filtro de estabilidad y responde según
                         el contrato v1.0. También acepta el mensaje de
                         «sin mano» propuesto para v1.1.
    GET  /api/status     estado del ESP32 y última letra estable.
    GET  /api/config     configuración pública de la web (JSON, con CORS opcional).
    WS   /ws             enlace con el ESP32 (hello/letter/ping/pong).
    GET  /config.js      configuración pública de la web (desde .env).
    /                    sirve la aplicación web (mismo origen, sin CORS).

La configuración se lee del .env de la raíz del repositorio (ver .env.example).
Requiere Python 3.10 o superior (probado con 3.11, 3.13 y 3.14).
Ejecutar desde la carpeta orquestador/:
    pip install -r requirements.txt
    python app.py
y abrir http://localhost:8000
"""

from __future__ import annotations

import asyncio
import importlib
import json
import logging
import os
import time
from pathlib import Path
from typing import Callable

from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Mount, Route, WebSocketRoute
from starlette.staticfiles import StaticFiles

from contrato import ErrorContrato, respuesta_estado, respuesta_puntos, validar_solicitud_puntos
from enlace_esp32 import INTERVALO_PING_S, TIMEOUT_PONG_S, Enlace, EnlaceWebSocket
from estabilidad_provisional import FiltroEstabilidad

RAIZ = Path(__file__).resolve().parent.parent
# Un único .env en la raíz configura los tres componentes. El .env local del
# orquestador, si existe, se carga después sin sobrescribir el anterior.
load_dotenv(RAIZ / ".env")
load_dotenv(Path(__file__).resolve().parent / ".env")

registro = logging.getLogger("orquestador")


def variable_entera(nombre: str, defecto: int) -> int:
    try:
        return int(os.environ.get(nombre, defecto))
    except ValueError:
        registro.warning("%s no es un entero; se usa %d", nombre, defecto)
        return defecto


def variable_flotante(nombre: str, defecto: float) -> float:
    try:
        return float(os.environ.get(nombre, defecto))
    except ValueError:
        registro.warning("%s no es un número; se usa %s", nombre, defecto)
        return defecto


def configuracion_web() -> dict:
    """Variables públicas que la web recibe en `GET /config.js`."""
    base = os.environ.get("WEB_API_BASE", "").strip().rstrip("/")
    return {
        "apiBase": base,
        "urlPuntos": f"{base}/api/landmarks" if base else "/api/landmarks",
        "urlEstado": f"{base}/api/status" if base else "/api/status",
        "intervaloEstadoMs": variable_entera("WEB_INTERVALO_ESTADO_MS", 1000),
        "limiteEnvioMs": variable_entera("WEB_LIMITE_ENVIO_MS", 1000),
    }


PUERTO = variable_entera("ORQUESTADOR_PUERTO", 8000)
LIMITE_ENVIO_ESP32_S = 0.3
CARPETA_WEB = RAIZ / "web"

Reconocedor = Callable[[list[tuple[float, float, float]], str], tuple[str | None, float]]


def ahora_ms() -> int:
    return int(time.time() * 1000)


def cargar_modulo_reconocimiento():
    """Elige la librería de reconocimiento.

    - Si existe la variable RECONOCEDOR, se usa ese módulo tal cual.
    - Si no, se intenta el módulo de P1 (adaptador_p1, que lo busca en models/).
    - Si el módulo de P1 no está o faltan numpy/onnxruntime, se usa el stub y se
      avisa en la consola, para que la web y las pruebas sigan funcionando.

    El módulo debe exponer `reconocer(puntos, mano)` y puede exponer una clase
    `FiltroEstabilidad`; si no la trae, se usa el filtro provisional.
    """
    nombre = os.environ.get("RECONOCEDOR")
    if nombre:
        modulo = importlib.import_module(nombre)
    else:
        try:
            modulo = importlib.import_module("adaptador_p1")
            nombre = "adaptador_p1"
        except Exception as error:  # módulo, archivos o modelo de P1 no disponibles
            registro.warning(
                "No se pudo cargar el módulo de P1 (%s). Se usa el stub: no se reconocerán letras.", error
            )
            modulo = importlib.import_module("reconocimiento_stub")
            nombre = "reconocimiento_stub"
    registro.info("Librería de reconocimiento: %s", nombre)
    return modulo, nombre


class Orquestador:
    def __init__(
        self, reconocer: Reconocedor, filtro: FiltroEstabilidad, enlace: Enlace, libreria: str = "personalizada"
    ) -> None:
        self.libreria = libreria
        self._reconocer = reconocer
        self._filtro = filtro
        self._enlace = enlace
        self.ultima_letra: str | None = None

    def _invocar_reconocedor(self, puntos, mano) -> tuple[str | None, float]:
        # Una falla de la librería no debe tumbar el servidor: se registra y se
        # trata como "sin letra" en este fotograma.
        try:
            letra, confianza = self._reconocer(list(puntos), mano)
        except Exception:
            registro.exception("La librería de reconocimiento falló")
            return None, 0.0
        if letra is not None and not (isinstance(letra, str) and len(letra) == 1 and letra.isupper()):
            registro.warning("Letra inválida de la librería: %r", letra)
            return None, 0.0
        try:
            confianza = float(confianza)
        except (TypeError, ValueError):
            return None, 0.0
        return letra, confianza

    async def procesar(self, solicitud) -> dict:
        if solicitud.sin_mano:
            self._filtro.reiniciar()
            return respuesta_puntos(None, 0.0, False, self._enlace.conectado())
        letra, confianza = self._invocar_reconocedor(solicitud.puntos, solicitud.mano)
        try:
            resultado = self._filtro.actualizar(letra, confianza, solicitud.ts)
        except Exception:
            # Igual que con el reconocedor: una falla del filtro no debe dar 500.
            registro.exception("El filtro de estabilidad falló")
            return respuesta_puntos(None, 0.0, False, self._enlace.conectado())
        if resultado.nueva:
            self.ultima_letra = resultado.letra
            await self._enviar_al_esp32(resultado.letra, confianza)
        return respuesta_puntos(resultado.letra, confianza, resultado.estable, self._enlace.conectado())

    async def _enviar_al_esp32(self, letra: str, confianza: float) -> None:
        # Con límite de tiempo: un ESP32 lento no debe retrasar la respuesta a la
        # web (que cancela el fetch a 1 s). Pendiente de acordar el valor con P4.
        try:
            await asyncio.wait_for(
                self._enlace.enviar_letra(letra, confianza, ahora_ms()), timeout=LIMITE_ENVIO_ESP32_S
            )
        except asyncio.TimeoutError:
            registro.warning("El envío de %r al ESP32 pasó de %.1f s", letra, LIMITE_ENVIO_ESP32_S)
        except Exception:
            registro.exception("No se pudo enviar la letra al ESP32")

    def estado(self) -> dict:
        return respuesta_estado(self._enlace.conectado(), self.ultima_letra, ahora_ms(), self.libreria)


def crear_app(
    reconocer: Reconocedor | None = None,
    filtro: FiltroEstabilidad | None = None,
    enlace: Enlace | None = None,
    carpeta_web: Path = CARPETA_WEB,
) -> Starlette:
    libreria = "personalizada"
    if reconocer is None:
        modulo, libreria = cargar_modulo_reconocimiento()
        reconocer = modulo.reconocer
        if filtro is None and hasattr(modulo, "FiltroEstabilidad"):
            filtro = modulo.FiltroEstabilidad()
            registro.info("Se usa el filtro de estabilidad de la librería")
    enlace = enlace or EnlaceWebSocket(
        intervalo_ping_s=variable_flotante("ESP32_INTERVALO_PING_S", INTERVALO_PING_S),
        timeout_pong_s=variable_flotante("ESP32_TIMEOUT_PONG_S", TIMEOUT_PONG_S),
    )
    orquestador = Orquestador(reconocer, filtro or FiltroEstabilidad(), enlace, libreria)

    async def recibir_puntos(request: Request) -> JSONResponse:
        try:
            datos = json.loads(await request.body())
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JSONResponse({"error": "JSON inválido"}, status_code=400)
        try:
            solicitud = validar_solicitud_puntos(datos)
        except ErrorContrato as error:
            return JSONResponse({"error": str(error)}, status_code=422)
        return JSONResponse(await orquestador.procesar(solicitud))

    async def consultar_estado(request: Request) -> JSONResponse:
        return JSONResponse(orquestador.estado())

    async def configuracion_json(request: Request) -> JSONResponse:
        # Igual que /config.js, pero en JSON para la web servida en otro origen.
        return JSONResponse(configuracion_web())

    async def sonda_ws(request: Request) -> PlainTextResponse:
        # arduinoWebSockets abre una sonda HTTP sin Upgrade antes del handshake
        # (y al reconectar). Se responde 200 para que el firmware no aborte.
        return PlainTextResponse("ASL\n")

    async def configuracion_js(request: Request) -> Response:
        # La web es estática: el orquestador le inyecta aquí su configuración.
        texto = f"window.ASL_CONFIG = {json.dumps(configuracion_web())};\n"
        return Response(texto, media_type="application/javascript")

    # La API va en su propio Mount para que /api/* nunca caiga en los archivos web.
    rutas = [
        Mount(
            "/api",
            routes=[
                Route("/landmarks", recibir_puntos, methods=["POST"]),
                Route("/status", consultar_estado, methods=["GET"]),
                Route("/config", configuracion_json, methods=["GET"]),
            ],
        ),
        Route("/ws", sonda_ws),
        Route("/config.js", configuracion_js),
    ]
    # Los enlaces personalizados de las pruebas no tienen por qué servir la ruta.
    if hasattr(enlace, "manejar"):
        rutas.append(WebSocketRoute("/ws", enlace.manejar))
    if carpeta_web.is_dir():
        rutas.append(Mount("/", app=StaticFiles(directory=carpeta_web, html=True), name="web"))

    app = Starlette(routes=rutas)
    origenes = [origen.strip() for origen in os.environ.get("WEB_ORIGINES", "").split(",") if origen.strip()]
    # Sin WEB_ORIGINES se permite cualquier origen: así funciona la web servida
    # con npx serve/Live Server en cualquier puerto. Si se define la variable,
    # se restringe exactamente a esa lista.
    if not origenes:
        origenes = ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origenes,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type"],
    )
    app.state.orquestador = orquestador
    app.state.enlace = enlace
    return app


if __name__ == "__main__":
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # ORQUESTADOR_BIND=0.0.0.0 por defecto para que el ESP32 alcance el puerto
    # desde la red local. Ambos valores se leen del .env. Sin access_log: la web
    # consulta /api/status cada segundo y llenaría la consola de la demo.
    uvicorn.run(
        crear_app(),
        host=os.environ.get("ORQUESTADOR_BIND", "0.0.0.0"),
        port=PUERTO,
        access_log=False,
    )
