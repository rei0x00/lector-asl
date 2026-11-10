"""Pruebas del contrato de mensajes del servidor de pruebas (P4).

Valida los cinco mensajes del contrato v1.0 y las reglas de robustez
(JSON invalido) sin necesitar el hardware. Usa un cliente WebSocket que simula
al ESP32 contra el servidor real levantado en un puerto efimero.

Ejecutar:
    pytest tests/
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import socket
import urllib.request
from pathlib import Path

import pytest
from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

MODULO = Path(__file__).resolve().parents[1] / "servidor_ws.py"
spec = importlib.util.spec_from_file_location("servidor_ws", MODULO)
assert spec and spec.loader
servidor_ws = importlib.util.module_from_spec(spec)
spec.loader.exec_module(servidor_ws)


def puerto_libre() -> int:
    """Reserva un puerto libre para la prueba."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture
async def servidor():
    """Levanta el servidor de pruebas en un puerto efimero."""
    puerto = puerto_libre()
    servidor_ws.ESTADO.__init__()
    async with serve(
        servidor_ws.manejar_cliente,
        "127.0.0.1",
        puerto,
        process_request=servidor_ws.normalizar_handshake,
    ):
        yield puerto


async def conectar(puerto: int):
    """Abre un cliente WebSocket y envia el hello del ESP32."""
    cliente = await connect(f"ws://127.0.0.1:{puerto}")
    await cliente.send(json.dumps({"type": "hello", "role": "esp32", "version": "1.0"}))
    return cliente


async def test_hello_marca_conectado(servidor: int) -> None:
    """El hello con role esp32 marca al cliente como conectado."""
    cliente = await conectar(servidor)
    await asyncio.sleep(0.1)
    assert servidor_ws.ESTADO.esp32_conectado is True
    await cliente.close()


async def test_letter_valida_del_mvp(servidor: int) -> None:
    """Una letra del MVP se envia y se registra como ultima letra."""
    cliente = await conectar(servidor)
    await asyncio.sleep(0.05)
    # Evita que un ping del servidor se cruce con la letra esperada.
    servidor_ws.ESTADO.esp32_conectado = False
    await servidor_ws.enviar_letra("B", 0.95)
    recibido = json.loads(await asyncio.wait_for(cliente.recv(), timeout=1))
    assert recibido["type"] == "letter"
    assert recibido["letter"] == "B"
    assert recibido["confidence"] == 0.95
    assert servidor_ws.ESTADO.ultima_letra == "B"
    await cliente.close()


async def test_letter_fuera_del_mvp_se_rechaza(servidor: int) -> None:
    """Una letra fuera del corpus del MVP no se envia."""
    cliente = await conectar(servidor)
    assert await servidor_ws.enviar_letra("A") is False
    await cliente.close()


async def test_ping_pong_registra_latencia(servidor: int) -> None:
    """El pong del cliente se empareja con un ping pendiente."""
    cliente = await conectar(servidor)
    ts = servidor_ws.ahora_ms()
    servidor_ws.ESTADO.pings_pendientes[ts] = __import__("time").monotonic()
    await cliente.send(json.dumps({"type": "pong", "ts": ts}))
    await asyncio.sleep(0.1)
    assert len(servidor_ws.ESTADO.latencias_ms) == 1
    await cliente.close()


async def test_json_invalido_responde_error(servidor: int) -> None:
    """Un mensaje malformado recibe error:invalid_json y el servidor sigue vivo."""
    cliente = await conectar(servidor)
    await cliente.send("{esto no es json")
    recibido = json.loads(await asyncio.wait_for(cliente.recv(), timeout=1))
    assert recibido == {"type": "error", "reason": "invalid_json"}
    assert servidor_ws.ESTADO.esp32_conectado is True
    await cliente.close()


async def test_hello_sin_role_esp32_se_rechaza(servidor: int) -> None:
    """Un hello con role distinto recibe error."""
    cliente = await connect(f"ws://127.0.0.1:{servidor}")
    await cliente.send(json.dumps({"type": "hello", "role": "web", "version": "1.0"}))
    recibido = json.loads(await asyncio.wait_for(cliente.recv(), timeout=1))
    assert recibido["type"] == "error"
    assert recibido["reason"] == "invalid_role"
    await cliente.close()


async def test_kill_cierra_conexion(servidor: int) -> None:
    """kill cierra la conexion y marca al ESP32 como desconectado (PR-12)."""
    cliente = await conectar(servidor)
    await asyncio.sleep(0.1)
    await servidor_ws.comando_kill()
    await asyncio.sleep(0.1)
    assert servidor_ws.ESTADO.esp32_conectado is False
    with pytest.raises(Exception):
        await asyncio.wait_for(cliente.recv(), timeout=1)


async def test_aleatorio_envia_letras_del_mvp(servidor: int) -> None:
    """El comando aleatorio envia N mensajes letter con letras del corpus MVP."""
    cliente = await conectar(servidor)
    await asyncio.sleep(0.05)
    await servidor_ws.comando_aleatorio(cantidad=5, intervalo_ms=0, continuo=False)
    for _ in range(5):
        recibido = json.loads(await asyncio.wait_for(cliente.recv(), timeout=1))
        assert recibido["type"] == "letter"
        assert recibido["letter"] in servidor_ws.LETRAS_MVP
        assert 0.0 <= recibido["confidence"] <= 1.0
        assert isinstance(recibido["ts"], int)
    await cliente.close()


async def test_aleatorio_sin_conexion_no_envia(servidor: int) -> None:
    """Sin ESP32 conectado el comando aleatorio no envia nada."""
    servidor_ws.ESTADO.esp32_conectado = False
    await servidor_ws.comando_aleatorio(cantidad=5, intervalo_ms=0, continuo=False)
    assert servidor_ws.ESTADO.letras_entregadas == 0


async def test_comando_aleatorio_desde_la_cli(servidor: int) -> None:
    """El comando `aleatorio 3` de la CLI envia tres letras y reporta."""
    cliente = await conectar(servidor)
    await asyncio.sleep(0.05)
    await servidor_ws.ejecutar_comando("aleatorio 3")
    for _ in range(3):
        recibido = json.loads(await asyncio.wait_for(cliente.recv(), timeout=1))
        assert recibido["type"] == "letter"
        assert recibido["letter"] in servidor_ws.LETRAS_MVP
    await cliente.close()


async def test_api_status_http(servidor: int) -> None:
    """GET /api/status responde el contrato HTTP (docs/03_arquitectura.md)."""

    def consultar() -> dict:
        with urllib.request.urlopen(f"http://127.0.0.1:{servidor}/api/status", timeout=2) as r:
            assert r.status == 200
            return json.loads(r.read())

    cuerpo = await asyncio.to_thread(consultar)
    assert cuerpo["esp32"] in {"connected", "disconnected"}
    assert "lastLetter" in cuerpo
    assert isinstance(cuerpo["ts"], int)
