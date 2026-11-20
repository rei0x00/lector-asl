import cv2
import mediapipe as mp
import csv
from pathlib import Path
import urllib.request
import time

URL_MODELO = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task"
RUTA_MODELO = Path("models") / "hand_landmarker.task"

# Las 10 letras exactas de tu Producto Mínimo Viable
LETRAS_MVP = ['b', 'c', 'd', 'f', 'i', 'k', 'l', 'o', 'w', 'y']

def normalizar_landmarks(landmarks):
    """Responsabilidad de P1: Normalización para ser inmune a la posición en pantalla."""
    puntos_normalizados = []
    base_x, base_y, base_z = landmarks[0].x, landmarks[0].y, landmarks[0].z
    
    for p in landmarks:
        puntos_normalizados.extend([p.x - base_x, p.y - base_y, p.z - base_z])
    return puntos_normalizados

def configurar_csv():
    with open('dataset_mvp.csv', mode='w', newline='') as f:
        writer = csv.writer(f)
        encabezados = ['letra'] + [f'coord_{i}' for i in range(63)]
        writer.writerow(encabezados)

def guardar_muestra(letra, landmarks):
    puntos = normalizar_landmarks(landmarks)
    with open('dataset_mvp.csv', mode='a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([letra.upper()] + puntos)
        print(f"✅ Guardada: {letra.upper()}")

def main():
    if not RUTA_MODELO.exists():
        RUTA_MODELO.parent.mkdir(exist_ok=True)
        urllib.request.urlretrieve(URL_MODELO, RUTA_MODELO)

    configurar_csv()
    opciones = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(RUTA_MODELO)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO, num_hands=1)

    camara = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    inicio = time.monotonic()

    print("Haz una seña del MVP y presiona su tecla (b, c, d, f, i, k, l, o, w, y). Presiona 'q' para salir.")

    with mp.tasks.vision.HandLandmarker.create_from_options(opciones) as detector:
        while True:
            ok, frame = camara.read()
            if not ok: break

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            resultado = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int((time.monotonic() - inicio) * 1000))

            cv2.putText(frame, "Capturando Dataset MVP (Presiona letra o 'q')", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            if resultado.hand_landmarks:
                # Dibujar la mano para que sepas que te está viendo
                for p in resultado.hand_landmarks[0]:
                    cv2.circle(frame, (int(p.x * frame.shape[1]), int(p.y * frame.shape[0])), 4, (0, 255, 0), -1)

            cv2.imshow("Captura", frame)
            
            tecla = cv2.waitKey(1) & 0xFF
            if tecla == ord('q'): break
            elif chr(tecla) in LETRAS_MVP and resultado.hand_landmarks:
                guardar_muestra(chr(tecla), resultado.hand_landmarks[0])

    camara.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()