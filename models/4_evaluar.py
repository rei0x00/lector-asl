"""
4_evaluar.py - Registra predicciones del modelo contra la letra REAL que haces.

Uso:
    python 4_evaluar.py --persona mau --condicion dia
    python 4_evaluar.py --persona fernando --condicion luz_baja --mano izquierda

Teclas dentro de la ventana:
    b c d f i k l o w y -> eliges la letra que estás haciendo (la "verdad")
    espacio              -> pausa (no guarda nada, para descansar o cambiar de letra)
    q                    -> terminar y mostrar el resumen
"""
import argparse
import csv
import time
from datetime import datetime
from pathlib import Path

import cv2
import mediapipe as mp
import pandas as pd

from reconocedor_asl import ReconocedorASL, LETRAS_MVP

RUTA_MODELO = Path("models") / "hand_landmarker.task"
CARPETA_SALIDA = Path("resultados")
MUESTRAS_META = 30           # meta por letra y persona (PR-04)
MUESTRAS_POR_SEGUNDO = 4     # límite para no guardar 30 filas casi idénticas por segundo
CONEXIONES = [(0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),(13,17),(17,18),(18,19),(19,20),(0,17)]


def dibujar_mano(frame, landmarks):
    alto, ancho = frame.shape[:2]
    puntos = [(int(p.x * ancho), int(p.y * alto)) for p in landmarks]
    for a, b in CONEXIONES:
        cv2.line(frame, puntos[a], puntos[b], (0, 255, 0), 2)
    for x, y in puntos:
        cv2.circle(frame, (x, y), 4, (0, 0, 255), -1)


def resumen(ruta_csv):
    """Imprime accuracy por letra y la matriz de confusión del CSV recién guardado."""
    df = pd.read_csv(ruta_csv)
    if df.empty:
        print("No se guardaron muestras.")
        return
    df["acierto"] = df["letra_real"] == df["letra_pred"]
    print("\n=== Accuracy por letra ===")
    print((df.groupby("letra_real")["acierto"].mean() * 100).round(1).astype(str) + " %")
    print(f"\nAccuracy global: {df['acierto'].mean() * 100:.1f} %  ({len(df)} muestras)")
    print("\n=== Matriz de confusión (filas = real, columnas = predicha) ===")
    print(pd.crosstab(df["letra_real"], df["letra_pred"]))
    print(f"\nCSV guardado en: {ruta_csv}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--persona", required=True, help="nombre de quien hace las señas")
    parser.add_argument("--condicion", default="normal", help="ej. dia, luz_baja, fondo_claro")
    parser.add_argument("--mano", default="derecha", choices=["derecha", "izquierda"],
                        help="mano con la que haces las señas (la izquierda se voltea)")
    args = parser.parse_args()

    CARPETA_SALIDA.mkdir(exist_ok=True)
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    ruta_csv = CARPETA_SALIDA / f"{args.persona}_{args.condicion}_{args.mano}_{marca}.csv"

    reconocedor = ReconocedorASL()

    # Encabezado: datos de la sesión + letra real/predicha + 63 valores crudos (x0,y0,z0,...)
    columnas = ["persona", "condicion", "mano", "timestamp", "letra_real", "letra_pred", "confianza"]
    columnas += [f"{eje}{i}" for i in range(21) for eje in ("x", "y", "z")]

    opciones = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(RUTA_MODELO)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO, num_hands=1)

    camara = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    inicio = time.monotonic()
    ultimo_guardado = 0.0
    letra_real = None                        # None = en pausa
    conteo = {l: 0 for l in LETRAS_MVP}
    teclas_validas = {l.lower(): l for l in LETRAS_MVP}

    with open(ruta_csv, "w", newline="", encoding="utf-8") as archivo, \
         mp.tasks.vision.HandLandmarker.create_from_options(opciones) as detector:
        escritor = csv.writer(archivo)
        escritor.writerow(columnas)

        while True:
            ok, frame = camara.read()
            if not ok:
                break

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            ahora = time.monotonic()
            resultado = detector.detect_for_video(
                mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb),
                int((ahora - inicio) * 1000))

            if resultado.hand_landmarks:
                landmarks = resultado.hand_landmarks[0]
                dibujar_mano(frame, landmarks)
                puntos = [(p.x, p.y, p.z) for p in landmarks]
                letra_pred, confianza = reconocedor.predecir(puntos, args.mano)

                cv2.putText(frame, f"Pred: {letra_pred} ({confianza * 100:.0f}%)", (20, 90),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)

                # Guardar solo si hay letra elegida, no se llegó a la meta y pasó el intervalo
                if (letra_real is not None
                        and conteo[letra_real] < MUESTRAS_META
                        and ahora - ultimo_guardado >= 1 / MUESTRAS_POR_SEGUNDO):
                    fila = [args.persona, args.condicion, args.mano, round(ahora - inicio, 3),
                            letra_real, letra_pred, round(confianza, 4)]
                    fila += [round(v, 6) for punto in puntos for v in punto]
                    escritor.writerow(fila)
                    archivo.flush()          # así no pierdes datos si se cierra raro
                    conteo[letra_real] += 1
                    ultimo_guardado = ahora

            # Información en pantalla
            estado = f"Haciendo: {letra_real} ({conteo[letra_real]}/{MUESTRAS_META})" \
                if letra_real else "PAUSA - elige una letra"
            cv2.putText(frame, estado, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1,
                        (0, 255, 0) if letra_real else (0, 165, 255), 2)
            pendientes = " ".join(f"{l}:{conteo[l]}" for l in LETRAS_MVP)
            cv2.putText(frame, pendientes, (20, frame.shape[0] - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

            cv2.imshow("Evaluacion (q = salir, espacio = pausa)", frame)
            tecla = cv2.waitKey(1) & 0xFF
            if tecla == ord("q"):
                break
            elif tecla == ord(" "):
                letra_real = None
            elif tecla != 255 and chr(tecla) in teclas_validas:
                letra_real = teclas_validas[chr(tecla)]

    camara.release()
    cv2.destroyAllWindows()
    resumen(ruta_csv)


if __name__ == "__main__":
    main()