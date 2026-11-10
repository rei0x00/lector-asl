"""Servidor WebSocket de pruebas (Sprint 1 — P4).

Sustituye al orquestador real durante el Sprint 1 para validar la comunicacion
con el ESP32-S3 (o su simulador) antes de que exista el orquestador.

Contrato de mensajes (JSON v1.0, `docs/03_arquitectura.md`), puerto 8000:
    hello  ESP32 -> servidor   {"type":"hello","role":"esp32","version":"1.0"}
    letter servidor -> ESP32   {"type":"letter","letter":"B","confidence":0.9,"ts":123}
    ping   servidor -> ESP32   {"type":"ping","ts":123}
    pong   ESP32 -> servidor   {"type":"pong","ts":123}
    error  servidor -> ESP32   {"type":"error","reason":"invalid_json"}

Comandos de CLI para enviar letras aleatorias del corpus MVP:
    aleatorio [N] [ms]        N letras (20 por defecto) cada ms (200 por defecto)
    aleatorio continuo [ms]   envio continuo hasta Ctrl+C o caida del cliente

Uso:
    python3 servidor_ws.py [--host 127.0.0.1] [--port 8000]

Pruebas asociadas: PR-06, PR-11, PR-12, PR-13.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import random
import socket
import time
from typing import Any

from websockets.asyncio.server import ServerConnection, serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Request, Response

# Letras del MVP (solo estaticas; J y Z quedan fuera).
LETRAS_MVP = ("B", "C", "D", "F", "I", "K", "L", "O", "W", "Y")

# Parametros de latido y deteccion de caidas (RNF04).
INTERVALO_PING_S = 2.0
TIMEOUT_PONG_S = 3.0

# Valores por defecto del comando `aleatorio`.
CANTIDAD_ALEATORIA_DEFECTO = 20
INTERVALO_ALEATORIO_DEFECTO_MS = 200

LOG = logging.getLogger("servidor_pruebas")


def normalizar_handshake(conexion: ServerConnection, solicitud: Request) -> Response | None:
    """Atiende ``GET /api/status`` y tolera los headers de arduinoWebSockets.

    * ``GET /api/status`` responde con el contrato HTTP de docs/03_arquitectura.md.
    * La libreria WebSockets para Arduino, al reconectar, abre primero una
      conexion HTTP normal (sin ``Upgrade``) y envia ``Connection: keep-alive``.
      El servidor de Python, estricto con RFC 6455, responde 426. Aqui se
      normaliza el header y se responde 200 a esas sondas.
    * El resto del handshake (clave, version) se valida como siempre.
    """
    if solicitud.path.split("?")[0] == "/api/status":
        cuerpo = json.dumps(
            {
                "esp32": "connected" if ESTADO.esp32_conectado else "disconnected",
                "lastLetter": ESTADO.ultima_letra,
                "ts": ahora_ms(),
            }
        ).encode()
        return Response(
            200,
            "OK",
            Headers({"Content-Type": "application/json", "Content-Length": str(len(cuerpo))}),
            cuerpo,
        )
    upgrade = solicitud.headers.get_all("Upgrade")
    if not any("websocket" in valor.lower() for valor in upgrade):
        return Response(200, "OK", Headers({"Content-Type": "text/plain"}), b"ASL\n")
    conn = solicitud.headers.get_all("Connection")
    if conn and not any("upgrade" in valor.lower() for valor in conn):
        solicitud.headers["Connection"] = "keep-alive, Upgrade"
    if conexion is not None:
        conexion.logger = logging.getLogger("websockets.silencioso")
    return None


def ahora_ms() -> int:
    """Devuelve el tiempo actual en milisegundos."""
    return int(time.time() * 1000)


def ip_local() -> str:
    """Averigua la IP de la LAN a la que debe apuntar el ESP32."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        try:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
        except OSError:
            return "127.0.0.1"


def log_evento(evento: str, **detalle: Any) -> None:
    """Escribe un evento con timestamp en la bitacora."""
    sufijo = " ".join(f"{clave}={valor}" for clave, valor in detalle.items())
    LOG.info("[%d] %s %s", ahora_ms(), evento, sufijo)


class EstadoServidor:
    """Estado compartido: cliente conectado, ultima letra y latidos."""

    def __init__(self) -> None:
        self.conexion: ServerConnection | None = None
        self.esp32_conectado = False
        self.ultima_letra: str | None = None
        self.pings_pendientes: dict[int, float] = {}
        self.latencias_ms: list[float] = []
        self.letras_entregadas = 0
        self.letras_enviadas = 0


ESTADO = EstadoServidor()


async def enviar(payload: dict[str, Any]) -> bool:
    """Envia un mensaje JSON al ESP32. Retorna False si no hay conexion."""
    if ESTADO.conexion is None:
        log_evento("envio_descartado", motivo="sin_conexion", tipo=payload["type"])
        return False
    try:
        await ESTADO.conexion.send(json.dumps(payload))
        return True
    except ConnectionClosed:
        marcar_caida(motivo="connection_closed")
        return False


def marcar_caida(motivo: str) -> None:
    """Marca al ESP32 como desconectado (deteccion de caidas)."""
    if ESTADO.esp32_conectado:
        ESTADO.esp32_conectado = False
        log_evento("esp32_desconectado", motivo=motivo)
    ESTADO.conexion = None
    ESTADO.pings_pendientes.clear()


async def enviar_letra(letra: str, confianza: float | None = None) -> bool:
    """Envia una letra del MVP al ESP32."""
    letra = letra.upper()
    if letra not in LETRAS_MVP:
        log_evento("letra_rechazada", letra=letra, motivo="fuera_del_mvp")
        return False
    if confianza is None:
        confianza = round(random.uniform(0.80, 0.99), 2)
    ESTADO.letras_enviadas += 1
    ok = await enviar(
        {"type": "letter", "letter": letra, "confidence": confianza, "ts": ahora_ms()}
    )
    if ok:
        ESTADO.letras_entregadas += 1
        ESTADO.ultima_letra = letra
        log_evento("letter_enviada", letra=letra, confianza=confianza)
    return ok


async def enviar_error(reason: str = "invalid_json") -> bool:
    """Envia un mensaje de error de prueba (PR-13)."""
    log_evento("error_enviado", reason=reason)
    return await enviar({"type": "error", "reason": reason})


async def bucle_latido() -> None:
    """Envia ping cada INTERVALO_PING_S y detecta caidas por falta de pong."""
    while True:
        await asyncio.sleep(INTERVALO_PING_S)
        if not ESTADO.esp32_conectado:
            continue
        ts = ahora_ms()
        ESTADO.pings_pendientes[ts] = time.monotonic()
        if not await enviar({"type": "ping", "ts": ts}):
            continue
        await asyncio.sleep(TIMEOUT_PONG_S)
        if ts in ESTADO.pings_pendientes:
            marcar_caida(motivo="timeout_pong")


async def manejar_cliente(conexion: ServerConnection) -> None:
    """Atiende a un cliente WebSocket (el ESP32 o su simulador)."""
    peer = conexion.remote_address
    log_evento("cliente_conectado", peer=peer)
    try:
        async for mensaje in conexion:
            await procesar_mensaje(conexion, mensaje)
    except ConnectionClosed:
        pass
    finally:
        if ESTADO.conexion is conexion:
            marcar_caida(motivo="desconexion")
        log_evento("cliente_desconectado", peer=peer)


async def procesar_mensaje(conexion: ServerConnection, crudo: str | bytes) -> None:
    """Valida y despacha un mensaje entrante segun el contrato v1.0."""
    try:
        payload = json.loads(crudo)
        if not isinstance(payload, dict) or "type" not in payload:
            raise ValueError("estructura invalida")
    except (json.JSONDecodeError, ValueError, UnicodeDecodeError):
        log_evento("json_invalido", contenido=str(crudo)[:120])
        ESTADO.conexion = conexion
        await enviar_error("invalid_json")
        return

    tipo = payload.get("type")
    if tipo == "hello":
        if payload.get("role") != "esp32":
            log_evento("hello_rechazado", role=payload.get("role"))
            ESTADO.conexion = conexion
            await enviar_error("invalid_role")
            return
        ESTADO.conexion = conexion
        ESTADO.esp32_conectado = True
        log_evento("hello", version=payload.get("version"))
    elif tipo == "pong":
        ts = payload.get("ts")
        inicio = ESTADO.pings_pendientes.pop(ts, None)
        if inicio is not None:
            latencia = (time.monotonic() - inicio) * 1000
            ESTADO.latencias_ms.append(latencia)
            log_evento("pong", ts=ts, latencia_ms=round(latencia, 1))
        else:
            log_evento("pong_no_solicitado", ts=ts)
    else:
        log_evento("mensaje_desconocido", tipo=tipo)


# --- CLI interactiva -------------------------------------------------------


async def comando_auto(letras: int, intervalo_ms: int) -> None:
    """Envio automatizado de N letras con reporte de entrega (PR-11).

    Solo cuenta las letras que realmente se enviaron por un WebSocket activo;
    las que se descartan por falta de conexion se reportan aparte.
    """
    if not ESTADO.esp32_conectado:
        log_evento("auto_omitido", motivo="esp32_desconectado")
        return
    ESTADO.letras_enviadas = 0
    ESTADO.letras_entregadas = 0
    descartadas = 0
    for _ in range(letras):
        if not await enviar_letra(random.choice(LETRAS_MVP)):
            descartadas += 1
        await asyncio.sleep(intervalo_ms / 1000)
    enviadas = ESTADO.letras_entregadas
    tasa = 100 * ESTADO.letras_entregadas / letras if letras else 0
    log_evento(
        "reporte_auto",
        objetivo=letras,
        enviadas=enviadas,
        descartadas=descartadas,
        tasa=f"{tasa:.1f}%",
    )


async def comando_aleatorio(cantidad: int, intervalo_ms: int, continuo: bool) -> None:
    """Envia letras aleatorias del corpus MVP al ESP32 (apoyo a PR-07/PR-11).

    Reutiliza `enviar_letra`, que ya valida el corpus del MVP, asigna una
    confianza aleatoria y registra la ultima letra. En modo continuo repite
    el envio hasta que se interrumpa la CLI o el cliente caiga.
    """
    if not ESTADO.esp32_conectado:
        log_evento("aleatorio_omitido", motivo="esp32_desconectado")
        return

    if continuo:
        log_evento("aleatorio_iniciado", modo="continuo", intervalo_ms=intervalo_ms)
        while ESTADO.esp32_conectado:
            await enviar_letra(random.choice(LETRAS_MVP))
            await asyncio.sleep(intervalo_ms / 1000)
        log_evento("aleatorio_detenido", motivo="esp32_desconectado")
        return

    log_evento("aleatorio_iniciado", modo="finito", cantidad=cantidad, intervalo_ms=intervalo_ms)
    ESTADO.letras_enviadas = 0
    ESTADO.letras_entregadas = 0
    descartadas = 0
    letras_vistas: set[str] = set()
    for _ in range(cantidad):
        letra = random.choice(LETRAS_MVP)
        if not await enviar_letra(letra):
            descartadas += 1
        else:
            letras_vistas.add(letra)
        await asyncio.sleep(intervalo_ms / 1000)
    enviadas = ESTADO.letras_entregadas
    tasa = 100 * ESTADO.letras_entregadas / cantidad if cantidad else 0
    log_evento(
        "reporte_aleatorio",
        objetivo=cantidad,
        enviadas=enviadas,
        descartadas=descartadas,
        tasa=f"{tasa:.1f}%",
        letras_vistas="".join(sorted(letras_vistas)) or "-",
    )


async def comando_latencia(muestras: int) -> None:
    """Mide ida y vuelta letra -> pong (base de PR-10)."""
    ESTADO.latencias_ms.clear()
    for _ in range(muestras):
        await enviar_letra(random.choice(LETRAS_MVP))
        await asyncio.sleep(INTERVALO_PING_S + TIMEOUT_PONG_S)
    if ESTADO.latencias_ms:
        valores = ESTADO.latencias_ms
        log_evento(
            "reporte_latencia",
            muestras=len(valores),
            min_ms=round(min(valores), 1),
            max_ms=round(max(valores), 1),
            media_ms=round(sum(valores) / len(valores), 1),
        )
    else:
        log_evento("reporte_latencia", muestras=0)


async def comando_kill() -> None:
    """Corta la conexion para forzar reconexion (PR-12)."""
    if ESTADO.conexion is None:
        log_evento("kill_omitido", motivo="sin_conexion")
        return
    log_evento("kill", motivo="forzar_reconexion")
    await ESTADO.conexion.close()
    marcar_caida(motivo="kill")


async def _ejecutar_aleatorio(args: list[str]) -> None:
    """Interpreta los argumentos de ``aleatorio [N] [ms] | aleatorio continuo [ms]``.

    Los argumentos no numericos o fuera de rango se descartan con un aviso y
    se usa el valor por defecto, sin abortar el servidor.
    """
    continuo = False
    numericos: list[int] = []
    for arg in args:
        if arg.lower() == "continuo":
            continuo = True
            continue
        try:
            valor = int(arg)
        except ValueError:
            print(f"Argumento no valido: {arg}. Se usa el valor por defecto.")
            continue
        numericos.append(max(0, valor))

    cantidad = numericos[0] if numericos else CANTIDAD_ALEATORIA_DEFECTO
    intervalo_ms = numericos[1] if len(numericos) > 1 else INTERVALO_ALEATORIO_DEFECTO_MS
    if not continuo and cantidad <= 0:
        print("La cantidad debe ser mayor que cero. Se usa el valor por defecto.")
        cantidad = CANTIDAD_ALEATORIA_DEFECTO

    await comando_aleatorio(cantidad=cantidad, intervalo_ms=intervalo_ms, continuo=continuo)


async def ejecutar_comando(linea: str) -> bool:
    """Ejecuta un comando de CLI. Devuelve False si hay que salir."""
    partes = linea.strip().split()
    if not partes:
        return True
    comando, args = partes[0].lower(), partes[1:]
    try:
        if comando in {"salir", "exit", "quit"}:
            log_evento("salida")
            return False
        elif comando == "letter" and args:
            await enviar_letra(args[0])
        elif comando == "error":
            await enviar_error()
        elif comando == "kill":
            await comando_kill()
        elif comando == "status":
            log_evento(
                "status",
                esp32="connected" if ESTADO.esp32_conectado else "disconnected",
                ultima_letra=ESTADO.ultima_letra,
            )
        elif comando == "ip":
            print(f"ESP32 debe apuntar a ORQUESTADOR_HOST={ip_local()} (puerto 8000)")
        elif comando == "aleatorio":
            await _ejecutar_aleatorio(args)
        elif comando == "auto":
            await comando_auto(letras=100, intervalo_ms=200)
        elif comando == "latencia":
            await comando_latencia(muestras=5)
        elif comando == "help":
            print(
                "Comandos: letter <X> | aleatorio [N] [ms] | aleatorio continuo [ms] | "
                "auto | latencia | error | kill | status | ip | salir"
            )
        else:
            print("Comando no reconocido. Usa 'help'.")
    except Exception as error:  # pragma: no cover - salvaguarda de CLI
        log_evento("error_cli", comando=comando, detalle=str(error))
    return True


async def bucle_cli(comandos: list[str] | None = None) -> None:
    """Lee comandos de stdin (interactivo) o ejecuta una lista no interactiva."""
    if comandos is not None:
        for linea in comandos:
            espera, texto = _separar_espera(linea)
            if espera > 0:
                await asyncio.sleep(espera)
            if not await ejecutar_comando(texto):
                return
        return
    bucle = asyncio.get_running_loop()
    while True:
        try:
            linea = await bucle.run_in_executor(None, input, "> ")
        except EOFError:
            # Sin terminal interactiva: el servidor sigue vivo sirviendo al ESP32.
            await asyncio.Future()
        if not await ejecutar_comando(linea):
            return


def _separar_espera(linea: str) -> tuple[float, str]:
    """Permite comandos con prefijo de espera: ``+10 status`` espera 10 s."""
    if linea.startswith("+"):
        numero, _, resto = linea[1:].partition(" ")
        try:
            return float(numero), resto
        except ValueError:
            return 0.0, linea
    return 0.0, linea


async def main(host: str, port: int, comandos: list[str] | None = None, duracion: float = 0) -> None:
    """Arranca el servidor WebSocket y la CLI."""
    log_evento("servidor_iniciado", host=host, port=port)
    print(f"ESP32 -> ORQUESTADOR_HOST={ip_local()} puerto {port}")
    latido = asyncio.create_task(bucle_latido())
    tarea_cli = asyncio.create_task(bucle_cli(comandos))
    try:
        print(
            "Comandos: letter <X> | aleatorio [N] [ms] | aleatorio continuo [ms] | "
            "auto | latencia | error | kill | status | ip | salir"
        )
        async with serve(
            manejar_cliente, host, port, process_request=normalizar_handshake
        ):
            if duracion > 0:
                await asyncio.sleep(duracion)
            else:
                await tarea_cli
    finally:
        latido.cancel()
        tarea_cli.cancel()


def parsear_argumentos() -> argparse.Namespace:
    """Define los flags de linea de comandos."""
    parser = argparse.ArgumentParser(description="Servidor WebSocket de pruebas (P4).")
    parser.add_argument("--host", default="0.0.0.0", help="Interfaz de escucha.")
    parser.add_argument(
        "--port", type=int, default=8000, help="Puerto de escucha (fijo: 8000)."
    )
    parser.add_argument(
        "--comando",
        action="append",
        default=None,
        help="Ejecuta un comando de CLI y sigue (repetible). Modo no interactivo.",
    )
    parser.add_argument(
        "--duracion",
        type=float,
        default=0,
        help="Segundos que el servidor permanece vivo antes de cerrar (0 = hasta salir).",
    )
    return parser.parse_args()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    # Silencia el ruido de la libreria (sondas HTTP del cliente y cierres).
    logging.getLogger("websockets.server").setLevel(logging.CRITICAL)
    logging.getLogger("websockets.asyncio.server").setLevel(logging.CRITICAL)
    argumentos = parsear_argumentos()
    try:
        asyncio.run(
            main(
                argumentos.host,
                argumentos.port,
                comandos=argumentos.comando,
                duracion=argumentos.duracion,
            )
        )
    except KeyboardInterrupt:
        log_evento("interrupcion")
