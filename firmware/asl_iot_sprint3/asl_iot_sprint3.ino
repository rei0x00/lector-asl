/*
  ASL IoT - Sprint 3
  OLED + comandos por Serial + cola de audio + VOZ REAL por I2S (MAX98357A)

  Letras del MVP: B, C, D, F, I, K, L, O, W, Y
  Los audios son archivos WAV (mono, 16 kHz, 16 bits) en la memoria
  interna del ESP32 (LittleFS): /B.wav, /C.wav ... /Y.wav
  Si falta el archivo de una letra, suena un tono como respaldo.

  Requisitos: esp32 by Espressif 3.x, Adafruit SSD1306 y GFX

  Conexion MAX98357A -> ESP32-S3:
    VIN -> 5V | GND -> GND | BCLK -> GPIO 5 | LRC -> GPIO 6 | DIN -> GPIO 7
    SD y GAIN sin conectar. Bocina solo en la bornera (+ y -).
*/

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ESP_I2S.h>
#include <LittleFS.h>
#include <math.h>

// ---------- OLED ----------
#define SDA_PIN 8
#define SCL_PIN 9
#define OLED_ADDR 0x3C
#define ANCHO 128
#define ALTO 64

// ---------- I2S / MAX98357A ----------
#define I2S_BCLK 5
#define I2S_LRC  6
#define I2S_DIN  7
const int SAMPLE_RATE = 16000;     // los WAV deben estar a 16000 Hz
const float VOLUMEN = 1.0f;        // 0.0 a 1.0 (baja a 0.5 si suena muy fuerte)
const int16_t AMPLITUD_TONO = 5000;

Adafruit_SSD1306 oled(ANCHO, ALTO, &Wire, -1);
I2SClass i2s;
QueueHandle_t colaAudio;
bool oledOk = false;
bool audioOk = false;
bool fsOk = false;

// ---------- OLED ----------
void mostrarLetra(char letra) {
  if (!oledOk) return;
  oled.clearDisplay();
  oled.setTextSize(6);
  oled.setTextColor(SSD1306_WHITE);
  oled.setCursor(48, 8);
  oled.print(letra);
  oled.display();
}

// ---------- Audio basico ----------
void silencio(int ms) {
  const int total = (SAMPLE_RATE * ms) / 1000;
  int16_t buf[256 * 2] = {0};
  int hecho = 0;
  while (hecho < total) {
    int n = min(256, total - hecho);
    i2s.write((uint8_t*)buf, n * 2 * sizeof(int16_t));
    hecho += n;
  }
}

void tono(float frecuencia, int duracion_ms) {
  const int total = (SAMPLE_RATE * duracion_ms) / 1000;
  const int bloque = 256;
  int16_t buf[bloque * 2];
  const float paso = 2.0f * PI * frecuencia / SAMPLE_RATE;
  const int rampa = SAMPLE_RATE / 100;
  float fase = 0;
  int hecho = 0;
  while (hecho < total) {
    int n = min(bloque, total - hecho);
    for (int i = 0; i < n; i++) {
      int pos = hecho + i;
      float env = 1.0f;
      if (pos < rampa) env = (float)pos / rampa;
      if (total - pos < rampa) env = (float)(total - pos) / rampa;
      int16_t s = (int16_t)(sinf(fase) * AMPLITUD_TONO * env);
      buf[i * 2] = s;
      buf[i * 2 + 1] = s;
      fase += paso;
      if (fase > 2.0f * PI) fase -= 2.0f * PI;
    }
    i2s.write((uint8_t*)buf, n * 2 * sizeof(int16_t));
    hecho += n;
  }
}

// ---------- Lectura de WAV ----------
// Recorre los bloques del archivo hasta "data". Devuelve true si el formato
// es mono, 16 bits y 16000 Hz. dataLen = bytes de audio.
bool prepararWav(File &f, uint32_t &dataLen) {
  uint8_t h[12];
  if (f.read(h, 12) != 12 || memcmp(h, "RIFF", 4) || memcmp(h + 8, "WAVE", 4)) {
    Serial.println("[WAV] No es un WAV valido");
    return false;
  }
  uint16_t canales = 0, bits = 0;
  uint32_t sr = 0;
  while (f.available()) {
    char id[4];
    uint32_t sz;
    if (f.read((uint8_t*)id, 4) != 4) return false;
    if (f.read((uint8_t*)&sz, 4) != 4) return false;
    if (!memcmp(id, "fmt ", 4)) {
      uint8_t fmt[16];
      if (f.read(fmt, 16) != 16) return false;
      canales = fmt[2] | (fmt[3] << 8);
      sr = fmt[4] | (fmt[5] << 8) | (fmt[6] << 16) | ((uint32_t)fmt[7] << 24);
      bits = fmt[14] | (fmt[15] << 8);
      if (sz > 16) f.seek(f.position() + (sz - 16));
    } else if (!memcmp(id, "data", 4)) {
      dataLen = sz;
      if (canales != 1 || bits != 16 || sr != (uint32_t)SAMPLE_RATE) {
        Serial.printf("[WAV] Formato incorrecto: %u canales, %u bits, %lu Hz (se necesita 1, 16, 16000)\n",
                      canales, bits, (unsigned long)sr);
        return false;
      }
      return true;
    } else {
      f.seek(f.position() + sz + (sz & 1));
    }
  }
  return false;
}

bool reproducirWav(char letra) {
  if (!fsOk) return false;
  String ruta = String("/") + letra + ".wav";
  File f = LittleFS.open(ruta, "r");
  if (!f) {
    Serial.println("[AUDIO] No existe " + ruta);
    return false;
  }
  uint32_t restante = 0;
  if (!prepararWav(f, restante)) {
    f.close();
    return false;
  }

  int16_t mono[256];
  int16_t estereo[512];
  while (restante > 0 && f.available()) {
    size_t pedir = min((uint32_t)sizeof(mono), restante);
    int leidos = f.read((uint8_t*)mono, pedir);
    if (leidos <= 0) break;
    restante -= leidos;
    int n = leidos / 2;
    for (int i = 0; i < n; i++) {
      int32_t v = (int32_t)(mono[i] * VOLUMEN);
      if (v > 32767) v = 32767;
      if (v < -32768) v = -32768;
      estereo[i * 2] = (int16_t)v;
      estereo[i * 2 + 1] = (int16_t)v;
    }
    i2s.write((uint8_t*)estereo, n * 2 * sizeof(int16_t));
  }
  f.close();
  silencio(150);
  return true;
}

void reproducirLetra(char letra) {
  if (!reproducirWav(letra)) {
    // respaldo: tono distinto por letra
    float f = 400.0f + (letra - 'A') * 50.0f;
    tono(f, 350);
    silencio(100);
  }
}

void tareaAudio(void *param) {
  char letra;
  for (;;) {
    if (xQueueReceive(colaAudio, &letra, portMAX_DELAY) == pdTRUE) {
      Serial.printf("[AUDIO] Reproduciendo: %c\n", letra);
      if (audioOk) {
        reproducirLetra(letra);
      } else {
        vTaskDelay(pdMS_TO_TICKS(500));
      }
    }
  }
}

// ---------- Comandos por Serial ----------
void procesarComando(String cmd) {
  cmd.trim();
  if (cmd.startsWith("L:") && cmd.length() >= 3) {
    char letra = toupper(cmd.charAt(2));
    if (letra >= 'A' && letra <= 'Z') {
      mostrarLetra(letra);
      xQueueSend(colaAudio, &letra, 0);
      Serial.printf("[OK] Letra %c\n", letra);
      return;
    }
  }
  if (cmd == "LISTA") {
    File root = LittleFS.open("/");
    File f = root.openNextFile();
    while (f) {
      Serial.printf("  %s (%u bytes)\n", f.name(), (unsigned)f.size());
      f = root.openNextFile();
    }
    return;
  }
  Serial.println("[ERROR] Comando invalido. Usa L:A ... L:Z (o LISTA)");
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("ASL IoT - Sprint 3");

  // OLED
  Wire.begin(SDA_PIN, SCL_PIN);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  Serial.println(oledOk ? "[OK] OLED" : "[ERROR] OLED no detectada");
  if (oledOk) { oled.clearDisplay(); oled.display(); }

  // Memoria de archivos (audios)
  fsOk = LittleFS.begin(false);
  Serial.println(fsOk ? "[OK] LittleFS" : "[ERROR] LittleFS no monto (subir los audios / revisar particion)");

  // I2S
  i2s.setPins(I2S_BCLK, I2S_LRC, I2S_DIN);
  audioOk = i2s.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_16BIT,
                      I2S_SLOT_MODE_STEREO, I2S_STD_SLOT_BOTH);
  Serial.println(audioOk ? "[OK] Audio I2S" : "[ERROR] I2S no inicio");

  colaAudio = xQueueCreate(10, sizeof(char));
  xTaskCreate(tareaAudio, "audio", 8192, NULL, 1, NULL);
}

void loop() {
  if (Serial.available()) {
    procesarComando(Serial.readStringUntil('\n'));
  }
}
