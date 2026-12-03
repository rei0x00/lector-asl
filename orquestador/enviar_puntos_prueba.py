"""Envía puntos sintéticos a POST /api/landmarks sin necesidad de cámara.

Sirve para probar PR-02 (el orquestador recibe en tiempo real) y para una
medición preliminar del tiempo de ida y vuelta HTTP. Solo usa la biblioteca
estándar de Python.

Uso (con el orquestador corriendo):
    python herramientas/enviar_puntos_prueba.py --envios 300 --fps 30
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
import urllib.request


def puntos_sinteticos() -> list[dict]:
    return [{"x": 0.3 + i * 0.01, "y": 0.6 - i * 0.015, "z": -0.02} for i in range(21)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://localhost:8000/api/landmarks")
    parser.add_argument("--envios", type=int, default=300)
    parser.add_argument("--fps", type=float, default=30.0)
    args = parser.parse_args()

    tiempos_ms: list[float] = []
    errores = 0
    periodo = 1.0 / args.fps
    inicio_total = time.perf_counter()

    for _ in range(args.envios):
        cuerpo = json.dumps(
            {"ts": int(time.time() * 1000), "handedness": "Right", "points": puntos_sinteticos()}
        ).encode()
        solicitud = urllib.request.Request(
            args.url, data=cuerpo, headers={"Content-Type": "application/json"}, method="POST"
        )
        inicio = time.perf_counter()
        try:
            with urllib.request.urlopen(solicitud, timeout=2) as respuesta:
                json.loads(respuesta.read())
            tiempos_ms.append((time.perf_counter() - inicio) * 1000)
        except Exception as error:  # noqa: BLE001 - se cuenta cualquier falla
            errores += 1
            print("Error:", error)
        restante = periodo - (time.perf_counter() - inicio)
        if restante > 0:
            time.sleep(restante)

    duracion = time.perf_counter() - inicio_total
    print(f"Envíos: {args.envios}  correctos: {len(tiempos_ms)}  errores: {errores}")
    print(f"Tasa lograda: {len(tiempos_ms) / duracion:.1f} solicitudes/s")
    if tiempos_ms:
        ordenados = sorted(tiempos_ms)
        p95 = ordenados[int(0.95 * (len(ordenados) - 1))]
        print(f"Ida y vuelta: mediana {statistics.median(ordenados):.1f} ms, p95 {p95:.1f} ms")


if __name__ == "__main__":
    main()
