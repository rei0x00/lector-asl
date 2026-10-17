import time
from pathlib import Path
import cv2
import mediapipe as mp
from reconocedor_asl import ReconocedorASL  # CAMBIO: antes era joblib + modelo_mvp.pkl
from filtroEstabilidad import FiltroEstabilidad

RUTA_MODELO = Path("models") / "hand_landmarker.task"
CONEXIONES = [(0,1),(1,2),(2,3),(3,4),(0,5),(5,6),(6,7),(7,8),(5,9),(9,10),(10,11),(11,12),(9,13),(13,14),(14,15),(15,16),(13,17),(17,18),(18,19),(19,20),(0,17)]

# CAMBIO: se eliminó normalizar_landmarks(). Ahora la normalización vive dentro
# de ReconocedorASL y se aplica a los puntos crudos.

def dibujar_mano(frame, landmarks):
    alto, ancho = frame.shape[:2]
    puntos = [(int(p.x * ancho), int(p.y * alto)) for p in landmarks]
    for a, b in CONEXIONES:
        cv2.line(frame, puntos[a], puntos[b], (0, 255, 0), 2)
    for x, y in puntos:
        cv2.circle(frame, (x, y), 4, (0, 0, 255), -1)

def main():
    print("Cargando modelo de IA...")
    # CAMBIO: se carga el ONNX (busca mlp_asl.onnx y mlp_classes.json en esta carpeta)
    reconocedor = ReconocedorASL()

    opciones = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(RUTA_MODELO)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO, num_hands=1)

    mano = "derecha"   # se cambia con la tecla m
    camara = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    inicio = time.monotonic()

    filtro = FiltroEstabilidad(segundos_min=1.0, umbral_confianza=0.8)
    aceptada_txt = ""

    with mp.tasks.vision.HandLandmarker.create_from_options(opciones) as detector:
        while True:
            ok, frame = camara.read()
            if not ok: break

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            resultado = detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int((time.monotonic() - inicio) * 1000))

            if resultado.hand_landmarks:
                landmarks = resultado.hand_landmarks[0]
                dibujar_mano(frame, landmarks)

                # 1. Puntos CRUDOS (x, y, z) de los 21 landmarks, sin normalizar
                puntos = [(p.x, p.y, p.z) for p in landmarks]

                # 2. Predecir (la clase normaliza por dentro y devuelve confianza de 0 a 1)
                letra_predicha, confianza = reconocedor.predecir(puntos, mano)
                aceptada = filtro.actualizar(letra_predicha, confianza)  # aquí confianza es 0-1
                barra = int(200 * filtro.progreso())
                cv2.rectangle(frame, (20, 120), (220, 140), (255, 255, 255), 2)
                cv2.rectangle(frame, (20, 120), (20 + barra, 140), (0, 255, 0), -1)
                if aceptada:
                    aceptada_txt += aceptada
                    print("ACEPTADA:", aceptada)
                confianza *= 100  # solo para mostrar en pantalla
                

                # 3. Mostrar
                color = (0, 255, 0) if confianza > 80 else (0, 0, 255) # Verde si >80%, Rojo si no
                cv2.putText(frame, f"{letra_predicha} ({confianza:.1f}%)", (20, 50),
                            cv2.FONT_HERSHEY_SIMPLEX, 1.5, color, 3)
                cv2.putText(frame, aceptada_txt[-15:], (20, 100), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
            else:
                 filtro.actualizar(None)

            cv2.putText(frame, f"Mano: {mano} (m para cambiar)", (20, frame.shape[0] - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            cv2.imshow("Prueba MVP (q para salir)", frame)
            tecla = cv2.waitKey(1) & 0xFF
            if tecla == ord("q"): break
            if tecla == ord("m"): mano = "izquierda" if mano == "derecha" else "derecha"

    camara.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    main()