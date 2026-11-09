"""
Genera las voces de las 10 letras del MVP en espanol y las convierte a
WAV mono, 16 kHz, 16 bits, listas para la carpeta data/ del ESP32.

Requisitos (en tu computadora):
  1) Python 3
  2) pip install gTTS
  3) ffmpeg instalado y accesible desde la terminal (ffmpeg -version)

Uso:
  python generar_voces.py

Resultado: carpeta data/ con B.wav, C.wav, D.wav, F.wav, I.wav, K.wav,
L.wav, O.wav, W.wav, Y.wav
"""
import os
import subprocess
from gtts import gTTS

# Como se dice cada letra en espanol (se escribe como se pronuncia)
LETRAS = {
    "B": "be",
    "C": "ce",
    "D": "de",
    "F": "efe",
    "I": "i",
    "K": "ka",
    "L": "ele",
    "O": "o",
    "W": "uve doble",
    "Y": "i griega",
}

os.makedirs("data", exist_ok=True)
os.makedirs("tmp", exist_ok=True)

for letra, texto in LETRAS.items():
    mp3 = os.path.join("tmp", f"{letra}.mp3")
    wav = os.path.join("data", f"{letra}.wav")

    print(f"Generando {letra} ({texto})...")
    gTTS(text=texto, lang="es", tld="com.mx").save(mp3)

    # Recorta silencios, normaliza volumen y convierte a 16 kHz mono 16 bits
    filtro = (
        "silenceremove=start_periods=1:start_threshold=-45dB,"
        "areverse,"
        "silenceremove=start_periods=1:start_threshold=-45dB,"
        "areverse,"
        "loudnorm"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", mp3,
            "-af", filtro,
            "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            "-map_metadata", "-1",
            wav,
        ],
        check=True,
    )

print("Listo. Revisa la carpeta data/ y escucha cada WAV antes de subirlos.")
