import time
from pathlib import Path
import cv2
import mediapipe as mp
import joblib

RUTA_MODELO = Path("models") / "hand_landmarker.task"
CONEXIONES = [(0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),(13,17),(17,18),(18,19),(19,20),(0,17)]

def normalizar_landmarks(landmarks):
    """Debe ser exactamente igual a la del script de captura."""
    puntos_normalizados = []
    base_x, base_y, base_z = landmarks[0].x, landmarks[0].y, landmarks[0].z
    for p in landmarks:
        puntos_normalizados.extend([p.x - base_x, p.y - base_y, p.z - base_z])
    return puntos_normalizados

def dibujar_mano(frame, landmarks):
    alto, ancho = frame.shape[:2]
    puntos = [(int(p.x * ancho), int(p.y * alto)) for p in landmarks]
    for a, b in CONEXIONES:
        cv2.line(frame, puntos[a], puntos[b], (0, 255, 0), 2)
    for x, y in puntos:
        cv2.circle(frame, (x, y), 4, (0, 0, 255), -1)

def main():
    print("Cargando modelo de IA...")
    modelo_ia = joblib.load('modelo_mvp.pkl')

    opciones = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(RUTA_MODELO)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO, num_hands=1)

    camara = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    inicio = time.monotonic()

    with mp.tasks.vision.HandLandmarker.create_from_options(opciones) as detector:
        while True:
            ok, frame = camara.read()
            if not ok: break

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            resultado = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int((time.monotonic() - inicio) * 1000))

            if resultado.hand_landmarks:
                dibujar_mano(frame, resultado.hand_landmarks[0])

                # 1. Normalizar los puntos en vivo
                coordenadas = normalizar_landmarks(resultado.hand_landmarks[0])
                
                # 2. Predecir
                letra_predicha = modelo_ia.predict([coordenadas])[0]
                probabilidades = modelo_ia.predict_proba([coordenadas])[0]
                confianza = max(probabilidades) * 100

                # 3. Mostrar
                color = (0, 255, 0) if confianza > 80 else (0, 0, 255) # Verde si >80%, Rojo si no
                cv2.putText(frame, f"{letra_predicha} ({confianza:.1f}%)", (20, 50), 
                            cv2.FONT_HERSHEY_SIMPLEX, 1.5, color, 3)

            cv2.imshow("Prueba MVP (q para salir)", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"): break

    camara.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()