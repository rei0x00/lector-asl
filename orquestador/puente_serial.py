"""Puente serial ↔ WebSocket entre el ESP32-S3 y el orquestador (P2/P4).

El ESP32-S3 se conecta por el conector **UART** del devkit (cable USB al
CP2102) a este proceso; el puente mantiene un WebSocket local con el
orquestador. Para el orquestador el ESP32 sigue siendo un cliente de ``/ws``;
para el firmware el enlace es un puerto serial. Así la demostración no depende
de la red Wi-Fi de la universidad.

    ESP32-S3 ──UART/USB──▶ puente_serial.py ──WS 127.0.0.1──▶ orquestador :8000

Uso (desde la raíz del repositorio o desde ``orquestador/``):

    python puente_serial.py                          # autodetecta el puerto
    python puente_serial.py --puerto /dev/cu.usbserial-0001 --verbose
    python puente_serial.py --baud 460800 --ws ws://127.0.0.1:8000/ws

Diseño estable (sin reconexiones en operación normal):

- El puerto serial se abre una sola vez y se mantiene abierto.
- El WebSocket local se mantiene abierto; si el orquestador se reinicia, el
  puente se reconecta y **reenvía el último ``hello``**, así el ESP32 no se
  entera y el orquestador vuelve a verlo conectado.
- Se ignoran las líneas de diagnóstico del firmware (``[APP]``, ``[POST]``…):
  solo se reenvían las que empiezan por ``{``. El firmware hace lo mismo.
- El puente manda un ``ping`` cada segundo para que el firmware sepa que hay
  enlace y para comprobar que el serial sigue vivo. Si el ESP32 no responde,
  las letras se guardan en una cola corta y se envían al recuperar el enlace.
- Si el cable se desconecta, el puerto se reabre solo; nunca se reinicia el
  ESP32 por software.
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import json
import logging
import os
import signal
import sys
import threading
import time
from typing import Any, Callable, Iterable, Protocol

try:
    import serial
    from serial.tools import list_ports
except ImportError as error:  # pragma: no cover - depende del entorno
    raise SystemExit(
        "Falta pyserial. Instala las dependencias del orquestador:\n"
        "    pip install -r orquestador/requirements.txt"
    ) from error

import websockets

registro = logging.getLogger("puente_serial")

BAUDIOS = 115200
INTERVALO_PING_S = 1.0
TIMEOUT_PONG_S = 2.0
CAPACIDAD_COLA = 8
VIDA_LETRA_S = 2.0
ESPERA_WS_S = 0.25
ESPERA_SERIAL_S = 1.0
URL_WS = "ws://127.0.0.1:8000/ws"

#: Palabras que identifican un adaptador USB-UART en la descripción del puerto.
PREFERENCIAS = (
    "cp210",
    "silicon labs",
    "usb to uart",
    "ch340",
    "ch910",
    "ftdi",
    "usb serial",
    "uart",
)


def ahora_ms() -> int:
    """Marca de tiempo en milisegundos, igual que el contrato v1.0."""
    return int(time.time() * 1000)


def variable_flotante(nombre: str, defecto: float) -> float:
    try:
        return float(os.environ.get(nombre, defecto))
    except ValueError:
        registro.warning("%s no es un número; se usa %s", nombre, defecto)
        return defecto


def variable_entera(nombre: str, defecto: int) -> int:
    try:
        return int(os.environ.get(nombre, defecto))
    except ValueError:
        registro.warning("%s no es un entero; se usa %d", nombre, defecto)
        return defecto


class PuertoSerial(Protocol):
    """Operaciones que el puente necesita de un puerto serial."""

    def readline(self) -> bytes: ...

    def write(self, datos: bytes) -> int: ...

    def flush(self) -> None: ...

    def close(self) -> None: ...


def elegir_puerto(
    dispositivos: Iterable[tuple[str, str, str]], plataforma: str = sys.platform
) -> str | None:
    """Elige el puerto USB-UART más probable.

    ``dispositivos`` son tuplas ``(device, description, hwid)`` como las que
    entrega ``serial.tools.list_ports``. En macOS se descartan los ``tty.*``
    porque bloquean la apertura esperando DCD; se usa siempre ``cu.*``.
    """
    candidatos: list[tuple[int, str]] = []
    for dispositivo, descripcion, hwid in dispositivos:
        if plataforma == "darwin" and not dispositivo.startswith("/dev/cu."):
            continue
        texto = f"{descripcion} {hwid}".lower()
        puntaje = sum(1 for palabra in PREFERENCIAS if palabra in texto)
        candidatos.append((puntaje, dispositivo))
    if not candidatos:
        return None
    # A igual puntaje se prefiere el nombre más bajo, para que la elección sea
    # determinista entre ejecuciones.
    candidatos.sort(key=lambda candidato: (-candidato[0], candidato[1]))
    return candidatos[0][1]


def detectar_puerto() -> str | None:
    """Busca el adaptador USB-UART conectado."""
    dispositivos = [
        (info.device, info.description or "", info.hwid or "")
        for info in list_ports.comports()
    ]
    puerto = elegir_puerto(dispositivos)
    if puerto is None and dispositivos:
        registro.warning(
            "No se reconoció un adaptador USB-UART entre: %s",
            ", ".join(dispositivo for dispositivo, _, _ in dispositivos),
        )
    return puerto


def abrir_serial(puerto: str, baudios: int) -> Any:
    """Abre el puerto en modo exclusivo y sin señales de control.

    ``dsrdtr``/``rtscts`` se desactivan para no alterar EN/GPIO0 del devkit.
    Aun así, el sistema operativo puede pulsar DTR al abrir: el ESP32 se
    reinicia una vez y el puente espera su ``hello``, que es el arranque
    limpio que se busca en la demostración.
    """
    return serial.Serial(
        puerto,
        baudios,
        timeout=0.1,
        write_timeout=1.0,
        exclusive=True,
        dsrdtr=False,
        rtscts=False,
        xonxoff=False,
    )


class PuenteSerial:
    """Reenvía líneas JSON entre un puerto serial y el WebSocket del orquestador."""

    def __init__(
        self,
        puerto: str | None,
        url_ws: str = URL_WS,
        *,
        baudios: int = BAUDIOS,
        intervalo_ping_s: float = INTERVALO_PING_S,
        timeout_pong_s: float = TIMEOUT_PONG_S,
        capacidad_cola: int = CAPACIDAD_COLA,
        vida_letra_s: float = VIDA_LETRA_S,
        espera_ws_s: float = ESPERA_WS_S,
        espera_serial_s: float = ESPERA_SERIAL_S,
        abrir: Callable[[str, int], Any] = abrir_serial,
        conectar: Callable[[str], Any] | None = None,
    ) -> None:
        self._puerto = puerto
        self._url_ws = url_ws
        self._baudios = baudios
        self._intervalo_ping_s = intervalo_ping_s
        self._timeout_pong_s = timeout_pong_s
        self._capacidad_cola = capacidad_cola
        self._vida_letra_s = vida_letra_s
        self._espera_ws_s = espera_ws_s
        self._espera_serial_s = espera_serial_s
        self._abrir = abrir
        self._conectar = conectar or self._conectar_websocket

        self._serial: PuertoSerial | None = None
        self._ws: Any | None = None
        self._hello: str | None = None
        self._hello_listo = asyncio.Event()
        self._parar = asyncio.Event()
        self._parar_hilo = threading.Event()
        self._hilo: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._cola_ws: asyncio.Queue[str] | None = None
        self._escritura = threading.Lock()
        self._cola_letras: collections.deque[tuple[float, str]] = collections.deque()
        self._ts_ping = 0
        self._pong = asyncio.Event()
        self._serial_sano = False
        self._fallos_ws = 0

    # ------------------------------------------------------------------ API
    async def ejecutar(self) -> None:
        """Mantiene el enlace hasta que se llame a :meth:`detener`."""
        self._loop = asyncio.get_running_loop()
        self._cola_ws = asyncio.Queue(maxsize=max(1, self._capacidad_cola))
        self._parar.clear()
        self._instalar_sigterm()
        tareas = [
            asyncio.create_task(self._bucle_serial(), name="serial"),
            asyncio.create_task(self._bucle_ws(), name="ws"),
            asyncio.create_task(self._latir_serial(), name="latido"),
        ]
        try:
            await self._parar.wait()
        finally:
            for tarea in tareas:
                tarea.cancel()
            await asyncio.gather(*tareas, return_exceptions=True)
            self._cerrar()

    def detener(self) -> None:
        """Pide un cierre ordenado del puente."""
        self._parar.set()

    # ------------------------------------------------------------ WebSocket
    def _conectar_websocket(self, url: str) -> Any:
        # ``websockets.connect`` ya es un gestor de contexto asíncrono.
        return websockets.connect(url, open_timeout=5)

    async def _bucle_ws(self) -> None:
        while not self._parar.is_set():
            if self._hello is None:
                try:
                    await asyncio.wait_for(self._hello_listo.wait(), timeout=1.0)
                except asyncio.TimeoutError:
                    continue
                continue
            try:
                async with self._conectar(self._url_ws) as ws:
                    self._ws = ws
                    hello = self._hello
                    await ws.send(hello)
                    self._fallos_ws = 0
                    registro.info("Orquestador conectado; hello reenviado")
                    envio = asyncio.create_task(self._enviar_a_ws(ws))
                    try:
                        async for texto in ws:
                            await self._desde_ws(texto)
                    finally:
                        envio.cancel()
                        try:
                            await envio
                        except asyncio.CancelledError:
                            pass
            except asyncio.CancelledError:
                raise
            except Exception as error:  # servidor caído, red local, etc.
                self._fallos_ws += 1
                # Sin saturar la consola si el orquestador tarda en arrancar.
                if self._fallos_ws == 1 or self._fallos_ws % 10 == 0:
                    registro.warning(
                        "WebSocket con el orquestador caído (%s); reintento %d",
                        error,
                        self._fallos_ws,
                    )
            finally:
                self._ws = None
            if not self._parar.is_set():
                await asyncio.sleep(self._espera_ws_s)

    async def _enviar_a_ws(self, ws: Any) -> None:
        cola = self._cola_ws
        if cola is None:
            return
        while True:
            texto = await cola.get()
            await ws.send(texto)

    async def _desde_ws(self, texto: str) -> None:
        """Reenvía al ESP32 un mensaje del orquestador."""
        tipo = None
        try:
            datos = json.loads(texto)
            if isinstance(datos, dict):
                tipo = datos.get("type")
        except (json.JSONDecodeError, UnicodeDecodeError):
            registro.debug("Mensaje no JSON del orquestador: %.80s", texto)
            return

        # Una letra no se pierde si el ESP32 está arrancando o el cable falla:
        # queda en una cola corta y se entrega al recuperar el enlace.
        if tipo == "letter" and not self._serial_sano:
            self._encolar_letra(texto)
            return
        if tipo == "letter":
            registro.info("Letra %s → ESP32", datos.get("letter"))
        try:
            self._escribir_serial(texto)
        except Exception as error:
            if tipo == "letter":
                self._encolar_letra(texto)
            self._soltar_serial(self._serial, error)

    # ---------------------------------------------------------------- Serial
    async def _bucle_serial(self) -> None:
        while not self._parar.is_set():
            if self._serial is None:
                try:
                    puerto = self._puerto or detectar_puerto()
                    if not puerto:
                        raise RuntimeError("no se encontró un puerto USB-UART")
                    self._serial = await asyncio.to_thread(self._abrir, puerto, self._baudios)
                    self._puerto = puerto
                    self._serial_sano = False
                    self._parar_hilo.clear()
                    self._hilo = threading.Thread(
                        target=self._leer_serial, args=(self._serial,), daemon=True
                    )
                    self._hilo.start()
                    registro.info("Puerto serial abierto: %s (%d baudios)", puerto, self._baudios)
                except Exception as error:
                    registro.warning(
                        "Serial no disponible (%s); reintento en %.1f s",
                        error,
                        self._espera_serial_s,
                    )
                    await asyncio.sleep(self._espera_serial_s)
                    continue
            await asyncio.sleep(0.2)

    def _leer_serial(self, puerto: PuertoSerial) -> None:
        """Hilo lector: entrega cada línea al bucle de asyncio."""
        while not self._parar_hilo.is_set() and self._serial is puerto:
            try:
                datos = puerto.readline()
            except Exception as error:
                self._soltar_serial_desde_hilo(puerto, error)
                return
            if not datos:
                continue
            texto = datos.decode("utf-8", "ignore").strip()
            if not texto:
                continue
            try:
                assert self._loop is not None
                self._loop.call_soon_threadsafe(self._recibir_serial, texto)
            except RuntimeError:
                return

    def _soltar_serial_desde_hilo(self, puerto: PuertoSerial, error: Exception) -> None:
        try:
            assert self._loop is not None
            self._loop.call_soon_threadsafe(self._soltar_serial, puerto, error)
        except RuntimeError:
            pass

    def _soltar_serial(self, puerto: PuertoSerial | None, error: Exception | None = None) -> None:
        if puerto is None or self._serial is not puerto:
            return
        registro.warning("Se perdió el puerto serial (%s)", error)
        self._serial = None
        self._serial_sano = False
        self._parar_hilo.set()
        try:
            puerto.close()
        except Exception:
            pass

    def _escribir_serial(self, texto: str) -> None:
        puerto = self._serial
        if puerto is None:
            raise RuntimeError("el puerto serial está cerrado")
        datos = (texto + "\n").encode("utf-8")
        with self._escritura:
            puerto.write(datos)
            puerto.flush()

    def _recibir_serial(self, texto: str) -> None:
        """Procesa una línea del ESP32 (ya sin ``\\n``)."""
        if not texto.startswith("{"):
            registro.debug("Diagnóstico del ESP32: %.80s", texto)
            return
        try:
            datos = json.loads(texto)
        except (json.JSONDecodeError, UnicodeDecodeError):
            registro.warning("JSON inválido del ESP32: %.80s", texto)
            return
        if not isinstance(datos, dict):
            return

        tipo = datos.get("type")
        if tipo == "hello":
            if self._hello != texto:
                registro.info("hello del ESP32 (versión %s)", datos.get("version"))
            self._hello = texto
            self._hello_listo.set()
            # Si el WebSocket ya está abierto (el ESP32 se reinició), se
            # reenvía; si no, el hello cacheado se manda al conectar y así no
            # se duplica en el orquestador.
            if self._ws is not None:
                self._encolar_ws(texto)
            return
        if tipo == "pong" and datos.get("ts") == self._ts_ping:
            self._serial_sano = True
            self._pong.set()
            self._vaciar_letras()
        self._encolar_ws(texto)

    async def _latir_serial(self) -> None:
        """Ping periódico al ESP32 para mantener y comprobar el enlace."""
        while not self._parar.is_set():
            await asyncio.sleep(self._intervalo_ping_s)
            if self._serial is None:
                continue
            self._ts_ping = ahora_ms()
            self._pong.clear()
            try:
                self._escribir_serial(json.dumps({"type": "ping", "ts": self._ts_ping}))
            except Exception as error:
                self._soltar_serial(self._serial, error)
                continue
            try:
                await asyncio.wait_for(self._pong.wait(), timeout=self._timeout_pong_s)
            except asyncio.TimeoutError:
                if self._serial_sano:
                    registro.warning(
                        "El ESP32 no respondió al ping en %.1f s", self._timeout_pong_s
                    )
                self._serial_sano = False

    # ------------------------------------------------------------ Cola letras
    def _encolar_letra(self, texto: str) -> None:
        ahora = time.monotonic()
        self._limpiar_letras(ahora)
        if len(self._cola_letras) >= self._capacidad_cola:
            self._cola_letras.popleft()
        self._cola_letras.append((ahora + self._vida_letra_s, texto))
        registro.debug("Letra en espera (%d)", len(self._cola_letras))

    def _limpiar_letras(self, ahora: float) -> None:
        while self._cola_letras and self._cola_letras[0][0] < ahora:
            self._cola_letras.popleft()

    def _vaciar_letras(self) -> None:
        ahora = time.monotonic()
        self._limpiar_letras(ahora)
        while self._cola_letras:
            _, texto = self._cola_letras.popleft()
            try:
                self._escribir_serial(texto)
            except Exception as error:
                self._encolar_letra(texto)
                self._soltar_serial(self._serial, error)
                return

    def _encolar_ws(self, texto: str) -> None:
        cola = self._cola_ws
        if cola is None:
            return
        try:
            cola.put_nowait(texto)
        except asyncio.QueueFull:
            # Ante una ráfaga, se descarta el mensaje más viejo: el estado se
            # recupera con el siguiente hello/pong y no se bloquea el serial.
            try:
                cola.get_nowait()
            except asyncio.QueueEmpty:
                pass
            try:
                cola.put_nowait(texto)
            except asyncio.QueueFull:
                pass

    # --------------------------------------------------------------- Cierre
    def _instalar_sigterm(self) -> None:
        try:
            assert self._loop is not None
            self._loop.add_signal_handler(signal.SIGTERM, self.detener)
        except (NotImplementedError, RuntimeError, ValueError):
            # Windows o un bucle que no admite señales: Ctrl+C sigue funcionando.
            pass

    def _cerrar(self) -> None:
        self._parar_hilo.set()
        puerto = self._serial
        self._serial = None
        self._serial_sano = False
        if puerto is not None:
            try:
                puerto.close()
            except Exception:
                pass
        if self._hilo is not None and self._hilo.is_alive():
            self._hilo.join(timeout=0.5)


def _argumentos(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Puente entre el ESP32-S3 por serial y el WebSocket del orquestador."
    )
    parser.add_argument(
        "--puerto",
        help="Puerto serial del ESP32 (p. ej. /dev/cu.usbserial-0001). "
        "Vacío: autodetección; también PUENTE_SERIAL_PUERTO.",
    )
    parser.add_argument(
        "--baud", type=int, help="Baudios del enlace serial (por defecto 115200)."
    )
    parser.add_argument(
        "--ws",
        help="URL WebSocket del orquestador (por defecto ws://127.0.0.1:<ORQUESTADOR_PUERTO>/ws).",
    )
    parser.add_argument("--verbose", action="store_true", help="Muestra el detalle de cada línea.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _argumentos(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    puerto_orquestador = os.environ.get("ORQUESTADOR_PUERTO", "8000")
    url_ws = (
        args.ws
        or os.environ.get("PUENTE_WS_URL")
        or f"ws://127.0.0.1:{puerto_orquestador}/ws"
    )
    puente = PuenteSerial(
        args.puerto or os.environ.get("PUENTE_SERIAL_PUERTO") or None,
        url_ws,
        baudios=args.baud or variable_entera("PUENTE_SERIAL_BAUD", BAUDIOS),
        intervalo_ping_s=variable_flotante("PUENTE_INTERVALO_PING_S", INTERVALO_PING_S),
        timeout_pong_s=variable_flotante("PUENTE_TIMEOUT_PONG_S", TIMEOUT_PONG_S),
        capacidad_cola=variable_entera("PUENTE_COLA_LETRAS", CAPACIDAD_COLA),
        vida_letra_s=variable_flotante("PUENTE_VIDA_LETRA_S", VIDA_LETRA_S),
    )
    try:
        asyncio.run(puente.ejecutar())
    except KeyboardInterrupt:
        pass
    finally:
        registro.info("Puente detenido")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
