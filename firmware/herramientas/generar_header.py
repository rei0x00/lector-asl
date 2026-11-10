"""
Convierte los WAV de data/ (mono, 16 kHz, 16 bits) en audio_data.h para el
sketch asl_iot_sprint3_embebido. Solo usa la libreria estandar de Python.

Uso:
  python generar_header.py
      lee  firmware/asl_iot_sprint3/data/*.wav
      escribe firmware/asl_iot_sprint3_embebido/audio_data.h
  python generar_header.py <carpeta_wav> <salida.h>

Vuelve a ejecutarlo cada vez que cambien los WAV (p. ej. tras generar_voces.py).
"""
import array
import os
import sys
import wave

LETRAS = "BCDFIKLOWY"
SAMPLE_RATE = 16000

FIRMWARE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
carpeta = sys.argv[1] if len(sys.argv) > 1 else os.path.join(FIRMWARE, "asl_iot_sprint3", "data")
salida = sys.argv[2] if len(sys.argv) > 2 else os.path.join(FIRMWARE, "asl_iot_sprint3_embebido", "audio_data.h")

lineas = [
    "// Generado por generar_header.py. NO editar a mano.",
    "#pragma once",
    "#include <stdint.h>",
    "#include <stddef.h>",
    "",
    "struct Clip {",
    "  char letra;",
    "  const int16_t* datos;",
    "  uint32_t muestras;",
    "};",
    "",
]
clips = []

for letra in LETRAS:
    ruta = os.path.join(carpeta, f"{letra}.wav")
    if not os.path.exists(ruta):
        print(f"[AVISO] Falta {ruta}; esa letra usara el tono de respaldo")
        continue
    with wave.open(ruta, "rb") as w:
        if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, SAMPLE_RATE):
            sys.exit(f"[ERROR] {ruta}: debe ser mono, 16 bits, {SAMPLE_RATE} Hz")
        muestras = array.array("h", w.readframes(w.getnframes()))
    if sys.byteorder == "big":
        muestras.byteswap()

    nombre = f"AUDIO_{letra}"
    lineas.append(f"static const int16_t {nombre}[{len(muestras)}] = {{")
    for i in range(0, len(muestras), 16):
        lineas.append("  " + ", ".join(str(s) for s in muestras[i:i + 16]) + ",")
    lineas.append("};")
    lineas.append("")
    clips.append((letra, nombre, len(muestras)))
    print(f"{letra}: {len(muestras)} muestras ({len(muestras) / SAMPLE_RATE:.2f} s)")

lineas.append("static const Clip CLIPS[] = {")
for letra, nombre, n in clips:
    lineas.append(f"  {{'{letra}', {nombre}, {n}u}},")
lineas.append("};")
lineas.append("static const size_t NUM_CLIPS = sizeof(CLIPS) / sizeof(CLIPS[0]);")
lineas.append("")

with open(salida, "w", encoding="ascii", newline="\n") as f:
    f.write("\n".join(lineas))
print(f"Listo: {salida} con {len(clips)} clips")
