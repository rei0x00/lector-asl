# Firmware ESP32-S3

Cliente WebSocket del lector de dactilologia ASL. Recibe letras del orquestador
por el puerto 8000, las muestra en una OLED SSD1306 y las reproduce en una
bocina mediante I2S y un MAX98357A (RF07, RF08, PR-07, PR-13).

## Conexiones

| Dispositivo | Pin del módulo | ESP32-S3 |
| --- | --- | --- |
| OLED SSD1306 | SDA | GPIO 8 |
| OLED SSD1306 | SCL | GPIO 9 |
| OLED SSD1306 | VCC | 3V3 |
| OLED SSD1306 | GND | GND |
| MAX98357A | VIN | 5V |
| MAX98357A | GND | GND |
| MAX98357A | BCLK | GPIO 5 |
| MAX98357A | LRC | GPIO 6 |
| MAX98357A | DIN | GPIO 7 |

`SD` y `GAIN` del MAX98357A se dejan sin conectar. La bocina se conecta solo en
la bornera `+`/`-`. La OLED se configura en la dirección I2C `0x3C`, 128×64.

## Compilación

```bash
cd firmware/esp32

# Produccion: sin comandos seriales de desarrollo
pio run -e esp32-s3-devkitc-1

# Desarrollo: habilita L:X y LISTA por Serial
pio run -e esp32-s3-devkitc-1-dev
```

Las credenciales se pasan por variables de entorno o con
`platformio_override.ini`:

```bash
export WIFI_SSID="mi-red"
export WIFI_PASS="mi-clave"
export ORQUESTADOR_HOST="192.168.1.50"
```

## Carga en el ESP32-S3

```bash
pio run -e esp32-s3-devkitc-1 -t upload
pio run -e esp32-s3-devkitc-1 -t uploadfs
pio device monitor
```

`uploadfs` sube el contenido de `data/` a LittleFS. Consulta `data/LEEME.md`
para el formato de los WAV.

## Comandos de desarrollo

Solo existen en el entorno `esp32-s3-devkitc-1-dev`:

| Comando | Efecto |
| --- | --- |
| `L:B` | Muestra la letra B en la OLED y la encola para audio. |
| `LISTA` | Enumera los archivos cargados en LittleFS. |

En producción el Serial se usa únicamente para diagnóstico, conforme a RF07.

## Verificación manual

### PR-07: salida física

1. Carga el firmware y el sistema de archivos.
2. Arranca el servidor de pruebas desde la raíz del repositorio:

   ```bash
   cd firmware/servidor_pruebas
   python3 servidor_ws.py
   ```

3. En el monitor serial verifica `[APP] hello enviado`.
4. En el servidor escribe `letter B`.
5. Resultado esperado:
   - La OLED muestra `B`.
   - Suena `/B.wav` o, si no está cargado, un tono de respaldo.
   - El monitor registra `[APP] Letra B` y `[AUDIO] Reproduciendo: B`.

### PR-13: JSON inválido

1. Con el enlace activo, haz que el servidor de pruebas envíe una línea que no
   sea JSON válido (por ejemplo, `esto no es json`) al ESP32. El servidor
   incluido valida el JSON que recibe del ESP32; para esta prueba se puede usar
   un servidor mínimo o el simulador.
2. Resultado esperado:
   - El monitor registra `[APP] mensaje descartado`.
   - El equipo sigue respondiendo a `ping` y puede recibir una letra nueva.
3. La cobertura automatizada del parser está en `test/test_protocolo` y se
   ejecuta con `pio test`.

> El comando `error` del servidor de pruebas envía un mensaje de error válido
> del contrato; no sustituye la prueba de JSON malformado.

### Pruebas automatizadas

Con la placa conectada:

```bash
pio test -e esp32-s3-devkitc-1
```

Incluyen el contrato JSON y la validación de cabeceras WAV.

## Estructura

- `lib/app/`: orquestación de aplicación.
- `lib/configuracion/`: pines y parámetros compartidos.
- `lib/protocolo/`: validación del contrato JSON.
- `lib/transporte/`: adaptador Wi-Fi + WebSocket.
- `lib/puertos/`: interfaces de salida.
- `lib/pantalla/`: adaptador OLED.
- `lib/audio/`: adaptador I2S y cola de reproducción.
- `lib/wav/`: dominio de validación de WAV.
- `lib/comandos_serial/`: entrada serial solo para desarrollo.
- `src/main.cpp`: composition root.
- `test/`: pruebas Unity del contrato y del parser WAV.
