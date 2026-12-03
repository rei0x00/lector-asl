# Firmware ESP32-S3

Cliente del orquestador del lector de dactilología ASL. Recibe letras, las
muestra en una OLED SSD1306 y las reproduce en una bocina mediante I2S y un
MAX98357A (RF07, RF08, PR-07, PR-13).

El transporte por defecto es **serial por el conector UART** del devkit, con el
puente `orquestador/puente_serial.py`; así no depende de Wi-Fi. El enlace
Wi-Fi + WebSocket sigue disponible como entorno aparte.

## Transporte serial (por defecto)

```text
ESP32-S3 ──conector UART (CP2102)──▶ puente_serial.py ──WS local──▶ orquestador
```

- Cable USB al conector **UART** de la placa, no al **OTG**.
- 115200 baudios, 8N1, una línea JSON del contrato v1.0 por mensaje.
- Los mensajes de diagnóstico (`[APP]`, `[POST]`, `[TRANSPORTE]`…) comparten el
  puerto: el firmware solo procesa las líneas que empiezan por `{` y el puente
  ignora el resto.
- No hay reconexiones: el puerto se abre una vez. El enlace se considera activo
  mientras llegue algún JSON en los últimos 5 s (`SERIAL_VENTANA_MS`); el puente
  manda un `ping` cada segundo.
- Al arrancar, el firmware espera el primer mensaje del puente y entonces envía
  su `hello`, igual que en el enlace WebSocket.

El puente se arranca desde la raíz del repositorio:

```bash
./arrancar_demo.sh
# o, por separado:
cd orquestador && python app.py
python puente_serial.py --puerto /dev/cu.usbserial-0001
```

El monitor serial de PlatformIO ocupa el mismo puerto: ciérralo antes de
arrancar el puente.

## Conexiones

| Dispositivo | Pin del módulo | ESP32-S3 |
| --- | --- | --- |
| OLED SSD1306 | SDA | GPIO 41 |
| OLED SSD1306 | SCL | GPIO 42 |
| OLED SSD1306 | VCC | 3V3 |
| OLED SSD1306 | GND | GND |
| MAX98357A | VIN | 5V |
| MAX98357A | GND | GND |
| MAX98357A | BCLK | GPIO 47 |
| MAX98357A | LRC | GPIO 21 |
| MAX98357A | DIN | GPIO 14 |

`GAIN` del MAX98357A se deja sin conectar (ganancia por defecto, 9 dB).
`SD_MODE` **no debe quedar flotante**: define el encendido del amplificador y el
canal que reproduce. Conecta `SD_MODE` a VDD para sumar izquierda y derecha
(L+R)/2, o usa una resistencia de 100 kΩ a GND para el modo 1+1 (estéreo). Si
`SD_MODE` queda al aire el módulo puede quedar en *shutdown* y no sonar nada
aunque el ESP32 escriba correctamente en el I2S. La bocina se conecta solo en
la bornera `+`/`-`. La OLED se configura en la dirección I2C `0x3C`, 128×64.

Los pines viven en `lib/configuracion/configuracion.h`; si cambia el cableado,
edita solo ese archivo.

### Canal de salida de audio

El firmware envía el sonido por un solo canal del MAX98357A. El canal activo
se configura en `lib/configuracion/configuracion.h`:

```cpp
constexpr CanalAudio CANAL_AUDIO = CanalAudio::IZQUIERDO; // IZQUIERDO, DERECHO o ESTEREO
```

| Valor | Salida |
| --- | --- |
| `CanalAudio::IZQUIERDO` | Solo por la bornera izquierda (`+L` / `-L`); la derecha queda en silencio. |
| `CanalAudio::DERECHO` | Solo por la bornera derecha (`+R` / `-R`); la izquierda queda en silencio. |
| `CanalAudio::ESTEREO` | La misma señal por las dos borneras. |

El canal elegido por el firmware solo se oye en una bocina si el MAX98357A
trabaja en modo 1+1 (estéreo), que se obtiene con `SD_MODE` y una resistencia
de 100 kΩ a GND. Si `SD_MODE` está conectado a VDD, el módulo suma los dos
canales (L+R) y ambas bocinas suenan lo mismo. Los pitidos de autodiagnóstico
se envían siempre por los dos canales, así que suenan en cualquiera de los dos
modos; la reproducción de letras sí respeta `CANAL_AUDIO`.

Al arrancar, el monitor serial informa del canal activo:

```text
[AUDIO] I2S iniciado (canal IZQUIERDO)
```

## Compilación

```bash
cd firmware/esp32

# Producción: enlace serial por el conector UART (recomendado)
pio run -e esp32-s3-devkitc-1

# Alternativo: Wi-Fi + WebSocket
pio run -e esp32-s3-devkitc-1-ws

# Wi-Fi + comandos seriales de desarrollo (L:X y LISTA)
pio run -e esp32-s3-devkitc-1-ws-dev
```

Las credenciales Wi-Fi solo se usan en los entornos `-ws`. El transporte serial
no las lee.

El `.env` de la raíz del repositorio (o de `firmware/esp32/`) lo traduce
`cargar_env.py` antes de compilar:

```bash
cp .env.example .env             # desde la raíz
# editar WIFI_SSID, WIFI_PASS y ORQUESTADOR_HOST
pio run -e esp32-s3-devkitc-1
```

También se pueden exportar variables en la shell; tienen prioridad sobre el
`.env`. Si se prefiere, se sigue admitiendo `platformio_override.ini` (ver
`platformio_override.ini.example`).

## Carga en el ESP32-S3

```bash
pio run -e esp32-s3-devkitc-1 -t upload
pio run -e esp32-s3-devkitc-1 -t uploadfs
pio device monitor
```

`uploadfs` sube el contenido de `data/` a LittleFS. Consulta `data/LEEME.md`
para el formato de los WAV.

## Comandos de desarrollo

Solo existen en el entorno `esp32-s3-devkitc-1-ws-dev`. Con el transporte serial
el UART es el enlace de datos y los comandos se desactivan para no robar bytes
del protocolo.

| Comando | Efecto |
| --- | --- |
| `L:B` | Muestra la letra B en la OLED y la encola para audio. |
| `LISTA` | Enumera los archivos cargados en LittleFS. |

En el resto de entornos el Serial se usa para diagnóstico y, en el transporte
serial, también para el contrato con el puente.

## Autodiagnóstico al arrancar

Cada vez que se enciende o se reinicia el ESP32, el firmware comprueba que los
componentes estén conectados y funcionen. El resultado se informa en el monitor
serial con el prefijo `[POST]` y se muestra en la OLED.

| Componente | Comprobación | Salida esperada |
| --- | --- | --- |
| OLED SSD1306 | Escaneo I2C en `0x3C` e inicialización del controlador. | `[OLED] I2C 0x3C: OK` |
| Audio MAX98357A | Configuración de I2S y secuencia de 3 pitidos ascendentes (880 → 1100 → 1320 Hz) por los dos canales. | `[AUDIO] Autoprueba: 3 pitidos de arranque` |
| LittleFS | Montaje y validación de las 10 cabeceras WAV del MVP. | `FS 10/10 WAV validos` |
| Wi-Fi | Asociación a la red local (solo entorno `-ws`). | `[POST] WiFi OK (192.168.1.50)` |
| Transporte | Enlace con el puente serial o WebSocket con el orquestador. | `[POST] SERIAL OK` / `[POST] WiFi OK (...)` |
| Enlace | `hello` aceptado y enlace activo. | `[POST] ENLACE OK` |

Resumen en el monitor serial (transporte serial):

```text
[POST] Autodiagnostico de hardware iniciado
[POST] OLED  OK
[POST] AUDIO AVISO
[POST] FS 10/10 WAV validos
[POST] FS    OK
[POST] AUTOTEST hardware 2/3 (AUDIO sin retorno)
[POST] SERIAL OK
[POST] ENLACE OK
```

En la OLED queda un resumen con una línea por componente:

```text
AUTODIAG
OLED  OK
AUDIO AVISO
FS    10/10
SERIAL OK
ENLACE OK
```

El audio aparece como `AVISO` y no como `OK` porque el MAX98357A no tiene
línea de retorno: el firmware solo puede confirmar que el periférico I2S
arrancó y aceptó las muestras, no que la bocina suene. Un `OK` real solo lo
puede dar el oído en la prueba de arranque; si no se oyen los pitidos, revisa
`SD_MODE`, la alimentación del módulo y la bocina.

El resumen permanece en pantalla hasta que llega la primera letra, momento en
el que la OLED muestra la letra y el equipo sigue su flujo normal.

Si un componente no responde, el arranque **no se detiene**: se registra el
error y el equipo opera con los componentes que sí están disponibles. Los
pitidos se sintetizan en memoria, así que **no dependen de LittleFS** ni de que
los WAV estén cargados; suenan aunque el sistema de archivos no monte. El
MAX98357A no tiene línea de retorno hacia el ESP32, por eso el resultado del
audio nunca se reporta como `OK`.

## Verificación manual

### PR-07: salida física

**Con el transporte serial (por defecto):**

1. Carga el firmware y el sistema de archivos.
2. Desde la raíz del repositorio arranca la demo:

   ```bash
   ./arrancar_demo.sh
   ```

3. Comprueba en la consola que aparecen `hello del ESP32` y
   `Orquestador conectado`; en http://localhost:8000/api/status debe verse
   `"esp32":"connected"`.
4. Abre http://localhost:8000 y haz la seña `B` frente a la cámara.
5. Resultado esperado:
   - La consola del puente muestra `Letra B → ESP32`.
   - La OLED muestra `B`.
   - Suena `/B.wav` o, si no está cargado, un tono de respaldo.
   - El monitor serial registra `[APP] Letra B` y `[AUDIO] Reproduciendo: B`.

**Con el entorno Wi-Fi (`-ws`):** usa el servidor de pruebas aislado:

1. Carga el firmware y el sistema de archivos.
2. Arranca el servidor de pruebas desde la raíz del repositorio:

   ```bash
   cd firmware/servidor_pruebas
   python3 servidor_ws.py
   ```

3. En el monitor serial verifica `[APP] hello enviado`.
4. En el servidor escribe `letter B`.
5. Resultado esperado: igual que en el caso serial (OLED, audio y monitor).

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

### Autodiagnóstico de hardware

1. Carga el firmware y el sistema de archivos.
2. Reinicia el ESP32 y observa el monitor serial.
3. Resultado esperado:
   - El monitor registra `[POST] Autodiagnostico de hardware iniciado` seguido
     del estado de la OLED, del audio y del sistema de archivos.
   - La OLED muestra el patrón `TEST` durante un instante y después el
     resumen `AUTODIAG`, con el audio en `AVISO`.
   - Se escuchan 3 pitidos ascendentes (880 → 1100 → 1320 Hz), generados por
     software, por los dos canales y sin necesidad de archivos WAV.
4. Para comprobar la detección de fallos, desconecta la OLED (o el cable SDA) y
   reinicia:
   - El monitor registra `[POST] OLED  ERROR`.
   - El firmware continúa operando y muestra `OLED  ERROR` en la pantalla.
5. Si no se oyen los pitidos, revisa el hardware: `SD_MODE` no debe estar
   flotante, el módulo debe recibir 5 V y la bocina debe estar en la bornera
   `+`/`-`. El firmware no puede detectar esos fallos por software.

### Pruebas automatizadas

Con la placa conectada:

```bash
pio test -e esp32-s3-devkitc-1
```

Incluyen el contrato JSON, la validación de cabeceras WAV y la lógica del
resumen del autodiagnóstico.

## Estructura

- `lib/app/`: orquestación de aplicación.
- `lib/configuracion/`: pines y parámetros compartidos.
- `lib/protocolo/`: validación del contrato JSON.
- `lib/transporte/`: adaptador Wi-Fi + WebSocket.
- `lib/puertos/`: interfaces de salida.
- `lib/pantalla/`: adaptador OLED.
- `lib/audio/`: adaptador I2S y cola de reproducción.
- `lib/wav/`: dominio de validación de WAV.
- `lib/autodiagnostico/`: autodiagnóstico de hardware del arranque.
- `lib/comandos_serial/`: entrada serial solo para desarrollo.
- `src/main.cpp`: composition root.
- `test/`: pruebas Unity del contrato, del parser WAV, del autodiagnóstico y
  del reparto de canales de audio.
