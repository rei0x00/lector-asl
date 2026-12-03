"""
Script previo de PlatformIO: traduce el .env a build_flags del firmware.

Se ejecuta antes de compilar (``extra_scripts = pre:cargar_env.py``). Busca el
.env de la raíz del repositorio y, después, el de firmware/esp32/. Las variables
ya presentes en el entorno del sistema tienen prioridad sobre ambos.

Así ``pio run`` funciona sin exportar WIFI_SSID, WIFI_PASS ni ORQUESTADOR_HOST
a mano. Ver firmware/esp32/.env.example y .env.example de la raíz.
"""

from pathlib import Path
import os

Import("env")  # noqa: F821 - proporcionado por PlatformIO/SCons

DIRECTORIO = Path(env["PROJECT_DIR"]).resolve()  # firmware/esp32
CANDIDATOS = (DIRECTORIO.parent.parent / ".env", DIRECTORIO / ".env")


def leer_env(ruta: Path) -> None:
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        clave, valor = clave.strip(), valor.strip().strip('"').strip("'")
        if clave and clave not in os.environ:
            os.environ[clave] = valor
    print(f"[ENV] Cargado {ruta}")


def agregar(flag: str) -> None:
    if flag not in env.get("BUILD_FLAGS", []):
        env.Append(BUILD_FLAGS=[flag])


def cadena(macro: str, variable: str) -> None:
    valor = os.environ.get(variable)
    if valor is None:
        return
    escapado = valor.replace("\\", "\\\\").replace('"', '\\"')
    agregar(f'-D{macro}=\\"{escapado}\\"')
    if macro == "WIFI_PASS":
        print(f"[ENV] {variable} configurado (valor oculto)")
    else:
        print(f"[ENV] {macro}={valor}")


def numero(macro: str, variable: str) -> None:
    valor = os.environ.get(variable)
    if valor is not None:
        agregar(f"-D{macro}={valor}")
        print(f"[ENV] {macro}={valor}")


for archivo in CANDIDATOS:
    leer_env(archivo)

cadena("WIFI_SSID", "WIFI_SSID")
cadena("WIFI_PASS", "WIFI_PASS")
cadena("ORQUESTADOR_HOST", "ORQUESTADOR_HOST")
numero("ORQUESTADOR_PUERTO", "ORQUESTADOR_PUERTO")
cadena("WS_RUTA", "RUTA_WS")
