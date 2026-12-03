"""Pruebas del puente serial ↔ WebSocket, sin ESP32 ni red externa.

Usan un puerto serial falso (cola en memoria) y un servidor WebSocket real en
``127.0.0.1``. Ejecutar desde ``orquestador/``:

    python -m unittest test_puente_serial -v
"""

from __future__ import annotations

import asyncio
import json
import queue
import sys
import threading
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import websockets  # noqa: E402

from puente_serial import PuenteSerial, elegir_puerto  # noqa: E402

HELLO = json.dumps({"type": "hello", "role": "esp32", "version": "1.0"})


def tipo(mensaje: str) -> str | None:
    try:
        datos = json.loads(mensaje)
    except (json.JSONDecodeError, TypeError):
        return None
    return datos.get("type") if isinstance(datos, dict) else None


class SerialFalso:
    """Doble de ``serial.Serial`` con una cola de líneas de entrada."""

    def __init__(self) -> None:
        self.entrada: queue.Queue[bytes] = queue.Queue()
        self.escrito: list[str] = []
        self.cerrado = False
        self._candado = threading.Lock()

    def readline(self) -> bytes:
        try:
            return self.entrada.get(timeout=0.05)
        except queue.Empty:
            return b""

    def write(self, datos: bytes) -> int:
        with self._candado:
            self.escrito.append(datos.decode("utf-8"))
        return len(datos)

    def flush(self) -> None:
        return None

    def close(self) -> None:
        self.cerrado = True

    def enviar(self, texto: str) -> None:
        self.entrada.put((texto + "\n").encode("utf-8"))

    def lineas(self) -> list[str]:
        with self._candado:
            return list(self.escrito)


class ServidorWS:
    """Servidor WebSocket de prueba que registra todo lo que recibe."""

    def __init__(self) -> None:
        self.recibidos: list[str] = []
        self.conexiones = 0
        self.puerto = 0
        self._servidor = None
        self._ws = None

    async def __aenter__(self) -> "ServidorWS":
        self._servidor = await websockets.serve(self._manejar, "127.0.0.1", 0)
        self.puerto = self._servidor.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *_excepcion) -> None:
        if self._ws is not None:
            await self._ws.close()
        self._servidor.close()
        await self._servidor.wait_closed()

    async def _manejar(self, ws, *_argumentos) -> None:
        self.conexiones += 1
        self._ws = ws
        try:
            async for texto in ws:
                self.recibidos.append(texto)
        except websockets.ConnectionClosed:
            pass
        finally:
            if self._ws is ws:
                self._ws = None

    async def esperar(self, predicado, timeout: float = 3.0) -> str:
        limite = time.monotonic() + timeout
        while time.monotonic() < limite:
            for mensaje in list(self.recibidos):
                if predicado(mensaje):
                    return mensaje
            await asyncio.sleep(0.02)
        raise AssertionError(f"No llegó el mensaje esperado; recibidos={self.recibidos}")

    async def enviar(self, texto: str) -> None:
        limite = time.monotonic() + 3.0
        while self._ws is None:
            if time.monotonic() > limite:
                raise AssertionError("El puente no se conectó al servidor")
            await asyncio.sleep(0.02)
        await self._ws.send(texto)

    async def cerrar_conexion(self) -> None:
        if self._ws is not None:
            await self._ws.close()


async def _esperar_escrito(serial_falso: SerialFalso, predicado, timeout: float = 3.0) -> dict:
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        for linea in serial_falso.lineas():
            try:
                datos = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if isinstance(datos, dict) and predicado(datos):
                return datos
        await asyncio.sleep(0.02)
    raise AssertionError(f"No llegó al serial; escrito={serial_falso.lineas()}")


async def _auto_pong(serial_falso: SerialFalso) -> None:
    """Responde los ping que el puente (o el orquestador) escriben al serial."""
    vistos = 0
    while True:
        for linea in serial_falso.lineas()[vistos:]:
            vistos += 1
            try:
                datos = json.loads(linea)
            except json.JSONDecodeError:
                continue
            if datos.get("type") == "ping":
                serial_falso.enviar(json.dumps({"type": "pong", "ts": datos["ts"]}))
        await asyncio.sleep(0.01)


class PruebasDeteccionPuerto(unittest.TestCase):
    def test_prefiere_el_adaptador_usb_uart(self):
        dispositivos = [
            ("/dev/cu.Bluetooth-Incoming-Port", "Bluetooth", "n/a"),
            ("/dev/cu.usbserial-0001", "CP2102 USB to UART Bridge", "USB VID:PID=10C4:EA60"),
        ]
        self.assertEqual(elegir_puerto(dispositivos, "darwin"), "/dev/cu.usbserial-0001")

    def test_macos_descarta_los_tty(self):
        dispositivos = [
            ("/dev/tty.usbserial-0001", "CP2102 USB to UART Bridge", ""),
            ("/dev/cu.usbserial-0001", "CP2102 USB to UART Bridge", ""),
        ]
        self.assertEqual(elegir_puerto(dispositivos, "darwin"), "/dev/cu.usbserial-0001")

    def test_sin_puertos_devuelve_none(self):
        self.assertIsNone(elegir_puerto([], "darwin"))

    def test_elige_el_de_mayor_puntaje(self):
        dispositivos = [
            ("/dev/cu.serial1", "USB Serial", ""),
            ("/dev/cu.serial2", "Silicon Labs CP210x USB to UART", "CP2105"),
        ]
        self.assertEqual(elegir_puerto(dispositivos, "darwin"), "/dev/cu.serial2")


class PruebasLineas(unittest.TestCase):
    def _puente(self, **extra) -> PuenteSerial:
        return PuenteSerial("/dev/falso", "ws://127.0.0.1:1/ws", **extra)

    def test_ignora_el_diagnostico_del_firmware(self):
        async def caso():
            puente = self._puente()
            puente._cola_ws = asyncio.Queue()
            puente._recibir_serial("[APP] ASL IoT - firmware 1.0")
            puente._recibir_serial("[TRANSPORTE] WebSocket conectado")
            self.assertTrue(puente._cola_ws.empty())

        asyncio.run(caso())

    def test_hello_se_cachea_para_reenviarlo(self):
        async def caso():
            puente = self._puente()
            puente._cola_ws = asyncio.Queue()
            puente._recibir_serial(HELLO)
            self.assertEqual(puente._hello, HELLO)
            self.assertTrue(puente._hello_listo.is_set())
            # Sin WebSocket abierto no se encola: se manda al conectar.
            self.assertTrue(puente._cola_ws.empty())

        asyncio.run(caso())

    def test_json_invalido_no_rompe(self):
        async def caso():
            puente = self._puente()
            puente._cola_ws = asyncio.Queue()
            puente._recibir_serial("{esto no es json")
            self.assertTrue(puente._cola_ws.empty())
            puente._recibir_serial("[APP] diagnóstico")
            self.assertTrue(puente._cola_ws.empty())

        asyncio.run(caso())

    def test_cola_de_letras_acotada(self):
        puente = self._puente(capacidad_cola=2, vida_letra_s=10)
        puente._encolar_letra('{"type":"letter","letter":"B"}')
        puente._encolar_letra('{"type":"letter","letter":"C"}')
        puente._encolar_letra('{"type":"letter","letter":"D"}')
        self.assertEqual(len(puente._cola_letras), 2)
        self.assertIn('"D"', puente._cola_letras[-1][1])


class PruebasEnlace(unittest.IsolatedAsyncioTestCase):
    async def _arrancar(self, servidor: ServidorWS, serial_falso: SerialFalso, **extra):
        puente = PuenteSerial(
            "/dev/falso",
            f"ws://127.0.0.1:{servidor.puerto}/ws",
            intervalo_ping_s=0.05,
            timeout_pong_s=0.15,
            espera_ws_s=0.05,
            abrir=lambda _puerto, _baudios: serial_falso,
            **extra,
        )
        tarea = asyncio.create_task(puente.ejecutar())
        await asyncio.sleep(0.1)
        return puente, tarea

    async def _detener(self, puente: PuenteSerial, tarea) -> None:
        puente.detener()
        await asyncio.wait_for(tarea, timeout=2)

    async def test_hello_y_diagnostico(self):
        serial_falso = SerialFalso()
        async with ServidorWS() as servidor:
            puente, tarea = await self._arrancar(servidor, serial_falso)
            try:
                serial_falso.enviar("[APP] arranque")
                serial_falso.enviar(HELLO)
                recibido = await servidor.esperar(lambda m: tipo(m) == "hello")
                self.assertEqual(json.loads(recibido)["role"], "esp32")
                self.assertFalse(any("arranque" in m for m in servidor.recibidos))
            finally:
                await self._detener(puente, tarea)

    async def test_letra_y_ping_bidireccionales(self):
        serial_falso = SerialFalso()
        async with ServidorWS() as servidor:
            puente, tarea = await self._arrancar(servidor, serial_falso)
            pong = asyncio.create_task(_auto_pong(serial_falso))
            try:
                serial_falso.enviar(HELLO)
                await servidor.esperar(lambda m: tipo(m) == "hello")

                letra = '{"type":"letter","letter":"B","confidence":0.9,"ts":1}'
                await servidor.enviar(letra)
                datos = await _esperar_escrito(serial_falso, lambda d: d.get("type") == "letter")
                self.assertEqual(datos["letter"], "B")

                await servidor.enviar('{"type":"ping","ts":777}')
                pong_orquestador = await servidor.esperar(
                    lambda m: tipo(m) == "pong" and json.loads(m).get("ts") == 777
                )
                self.assertIn("777", pong_orquestador)
            finally:
                pong.cancel()
                await self._detener(puente, tarea)

    async def test_hello_se_reenvia_al_reconectar(self):
        serial_falso = SerialFalso()
        async with ServidorWS() as servidor:
            puente, tarea = await self._arrancar(servidor, serial_falso)
            try:
                serial_falso.enviar(HELLO)
                await servidor.esperar(lambda m: tipo(m) == "hello")

                await servidor.cerrar_conexion()
                limite = time.monotonic() + 3
                while servidor.conexiones < 2 and time.monotonic() < limite:
                    await asyncio.sleep(0.02)
                self.assertGreaterEqual(servidor.conexiones, 2)
                self.assertGreaterEqual(
                    sum(1 for m in servidor.recibidos if tipo(m) == "hello"), 2
                )
            finally:
                await self._detener(puente, tarea)

    async def test_letra_en_espera_hasta_recuperar_el_enlace(self):
        serial_falso = SerialFalso()
        async with ServidorWS() as servidor:
            puente, tarea = await self._arrancar(servidor, serial_falso)
            try:
                serial_falso.enviar(HELLO)
                await servidor.esperar(lambda m: tipo(m) == "hello")

                # Sin pong, el serial no se considera sano: la letra se guarda.
                await servidor.enviar('{"type":"letter","letter":"C","confidence":0.8,"ts":2}')
                await asyncio.sleep(0.2)
                self.assertFalse(any(tipo(linea) == "letter" for linea in serial_falso.lineas()))

                pong = asyncio.create_task(_auto_pong(serial_falso))
                try:
                    datos = await _esperar_escrito(
                        serial_falso, lambda d: d.get("type") == "letter"
                    )
                    self.assertEqual(datos["letter"], "C")
                finally:
                    pong.cancel()
            finally:
                await self._detener(puente, tarea)


if __name__ == "__main__":
    unittest.main()
