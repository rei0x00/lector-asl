"""
reconocedor_asl.py
Librería de reconocimiento: 21 puntos de MediaPipe -> (letra, confianza).

Usa el modelo ONNX preentrenado nocontextdoruk/asl-landmark-mlp
(licencia CC BY-NC 4.0; citar en el reporte).
"""
import json
import numpy as np
import onnxruntime as ort

# Umbral de la regla geométrica para la D (ver predecir). Medido con UNA sola persona:
# D tuvo distancia pulgar-dedo medio de 0.10 a 0.38; L de 0.41 a 1.05. Hay que revalidarlo con más gente.
UMBRAL_D = 0.40

# Letras del MVP. El modelo conoce 36 clases (0-9 y A-Z); nos quedamos solo con estas.
LETRAS_MVP = ["B", "C", "D", "F", "I", "K", "L", "O", "W", "Y"]


class ReconocedorASL:
    def __init__(self, ruta_onnx="mlp_asl.onnx", ruta_clases="mlp_classes.json",
                 letras_permitidas=LETRAS_MVP):
        # 1) Cargar el modelo. CPUExecutionProvider = correr en el procesador.
        self.sesion = ort.InferenceSession(ruta_onnx, providers=["CPUExecutionProvider"])
        self.nombre_entrada = self.sesion.get_inputs()[0].name  # la model card dice "input"

        # 2) Cargar el diccionario índice -> letra.
        #    Puede venir como lista o como diccionario {"0": "0", ...}; soportamos ambos.
        with open(ruta_clases, encoding="utf-8") as f:
            crudo = json.load(f)
        if isinstance(crudo, dict):
            self.clases = [crudo[str(i)] for i in range(len(crudo))]
        else:
            self.clases = list(crudo)

        # 3) Índices de las clases que sí nos interesan.
        self.indices = [self.clases.index(l) for l in letras_permitidas]
        self.letras = list(letras_permitidas)

    @staticmethod
    def _normalizar(puntos, mano="derecha"):
        """Misma normalización con la que se entrenó el modelo (NO cambiarla):
        - restar la muñeca (punto 0) -> la mano queda centrada
        - dividir entre la distancia del punto 0 al 9 -> no importa qué tan cerca esté la mano
        """
        pts = np.asarray(puntos, dtype=np.float32).reshape(21, 3)
        pts = pts - pts[0]
        escala = np.linalg.norm(pts[9])
        if escala == 0:
            escala = 1.0
        pts = pts / escala
        # El modelo se comporta como si estuviera entrenado con mano DERECHA.
        # Para la izquierda se voltea horizontalmente (x -> -x) antes de clasificar.
        if mano == "izquierda":
            pts[:, 0] = -pts[:, 0]
        return pts, pts.reshape(1, 63).astype(np.float32)

    def predecir(self, puntos, mano="derecha"):
        """puntos: 21 filas de (x, y, z) crudas de MediaPipe.
        mano: "derecha" (por defecto) o "izquierda". Opcional, no rompe llamadas anteriores.
        Devuelve (letra, confianza) con confianza entre 0 y 1."""
        pts, entrada = self._normalizar(puntos, mano)
        logits = self.sesion.run(None, {self.nombre_entrada: entrada})[0][0]

        # Solo las letras del MVP, y softmax SOBRE ellas (así la confianza suma 1 entre las 10).
        l = logits[self.indices]
        e = np.exp(l - l.max())
        probs = e / e.sum()

        i = int(probs.argmax())
        letra, confianza = self.letras[i], float(probs[i])

        # Regla geométrica para la D: el modelo la confunde con L. En la D el pulgar toca la
        # punta del dedo medio (punto 4 cerca del 12); en la L no. Solo se aplica si dijo "L".
        if letra == "L" and "D" in self.letras:
            if np.linalg.norm(pts[4] - pts[12]) < UMBRAL_D:
                letra = "D"
        return letra, confianza


if __name__ == "__main__":
    # Prueba mínima: puntos aleatorios, solo para verificar que carga y devuelve algo.
    r = ReconocedorASL()
    print(r.predecir(np.random.rand(21, 3)))