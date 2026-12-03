# Audios de las letras

Este directorio se sube a LittleFS con:

```bash
pio run -e esp32-s3-devkitc-1 -t uploadfs
```

Reinicia el ESP32 después de cargar el sistema de archivos.

Los archivos deben llamarse exactamente:

```text
/B.wav
/C.wav
/D.wav
/F.wav
/I.wav
/K.wav
/L.wav
/O.wav
/W.wav
/Y.wav
```

## Formato obligatorio

- Contenedor WAV (`RIFF`/`WAVE`).
- PCM sin compresión.
- Un solo canal (mono).
- 16 bits por muestra.
- 16 000 Hz.

Si un archivo falta o no cumple el formato, el firmware reproduce un tono de
respaldo distinto por letra. Esto permite validar la OLED y el enlace aunque
todavía no estén cargadas las grabaciones.

## Conversión de una grabación

Con `ffmpeg`:

```bash
ffmpeg -i entrada.wav -ac 1 -ar 16000 -c:a pcm_s16le B.wav
```

En macOS, a partir de un AIFF:

```bash
afconvert -f WAVE -d LEI16@16000 -c 1 entrada.aiff B.wav
```

Repite el proceso para cada letra del MVP: B, C, D, F, I, K, L, O, W, Y.
