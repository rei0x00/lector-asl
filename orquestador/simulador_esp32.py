"""Simulador del ESP32-S3 (P4) para probar el orquestador sin hardware.

Se conecta a la ruta WebSocket del orquestador (``/ws``), envía el ``hello``
del contrato v1.0, responde los ``pong`` y muestra por consola cada letra.
Sustituye al ESP32-S3 hasta que la placa esté disponible (R1 de
``docs/06_gestion_riesgos.md`` y componente «Simulador ESP32» de
``docs/03_arquitectura.md``).

Uso (con el orquestador ya en marcha):

    python orquestador/simulador_esp32.py
    python orquestador/simulador_esp32.py --host 192.168.1.50 --duracion 60

Mientras está conectado, cualquier letra estable que produzca la web llega
aquí igual que llegaría al ESP32 real.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from typing import Any

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

VERSION_CONTRATO = "1.0"
RUTA_DEFECTO = "/ws"


def ahora_ms() -> int:
    return int(time.time() * 1000)


async def simular(host: str, port: int, ruta: str, duracion: float, verboso: bool) -> None:
    uri = f"ws://{host}:{port}{ruta}"
    print(f"ESP32 simulado -> {uri}")
    letras = pings = 0
    try:
        async with connect(uri) as websocket:
            await websocket.send(json.dumps({"type": "hello", "role": "esp32", "version": VERSION_CONTRATO}))
            print("hello enviado; esperando letras del orquestador (Ctrl+C para salir)")
            limite = time.monotonic() + duracion if duracion > 0 else None
            while True:
                try:
                    if limite is None:
                        texto = await websocket.recv()
                    else:
                        restante = limite - time.monotonic()
                        if restante <= 0:
                            break
                        texto = await asyncio.wait_for(websocket.recv(), timeout=restante)
                except asyncio.TimeoutError:
                    break
                except ConnectionClosed:
                    print("el orquestador cerró el enlace")
                    break

                if not isinstance(texto, str):
                    continue
                try:
                    mensaje: Any = json.loads(texto)
                except json.JSONDecodeError:
                    print(f"mensaje no JSON: {texto[:120]}")
                    continue
                if not isinstance(mensaje, dict):
                    continue

                tipo = mensaje.get("type")
                if tipo == "ping":
                    pings += 1
                    await websocket.send(json.dumps({"type": "pong", "ts": mensaje.get("ts")}))
                    if verboso:
                        print(f"[{ahora_ms()}] ping ts={mensaje.get('ts')} -> pong")
                elif tipo == "letter":
                    letras += 1
                    print(
                        f"[{ahora_ms()}] letter={mensaje.get('letter')} "
                        f"confidence={mensaje.get('confidence')} ts={mensaje.get('ts')}"
                    )
                elif tipo == "error":
                    print(f"[{ahora_ms()}] error del orquestador: {mensaje.get('reason')}")
                elif verboso:
                    print(f"[{ahora_ms()}] mensaje: {mensaje}")
    finally:
        print(f"Fin: {letras} letras y {pings} pings.")


def parsear_argumentos() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Simulador del ESP32-S3 para el orquestador ASL.")
    parser.add_argument("--host", default="127.0.0.1", help="Host del orquestador (por defecto 127.0.0.1).")
    parser.add_argument("--port", type=int, default=8000, help="Puerto del orquestador (por defecto 8000).")
    parser.add_argument("--ruta", default=RUTA_DEFECTO, help="Ruta WebSocket (por defecto /ws).")
    parser.add_argument(
        "--duracion", type=float, default=0, help="Segundos que permanece conectado (0 = hasta Ctrl+C)."
    )
    parser.add_argument("--verbose", action="store_true", help="Muestra también los ping/pong.")
    return parser.parse_args()


def main() -> None:
    argumentos = parsear_argumentos()
    try:
        asyncio.run(
            simular(
                argumentos.host,
                argumentos.port,
                argumentos.ruta,
                argumentos.duracion,
                argumentos.verbose,
            )
        )
    except KeyboardInterrupt:
        print("\nInterrumpido por el usuario.")
    except OSError as error:
        print(f"No se pudo conectar con {argumentos.host}:{argumentos.port}: {error}")


if __name__ == "__main__":
    main()
