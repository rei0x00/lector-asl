/*
  ASL IoT - Sprint 3 (audios embebidos)
  OLED + comandos por Serial + cola de audio + VOZ REAL por I2S (MAX98357A)

  Letras del MVP: B, C, D, F, I, K, L, O, W, Y
  Los audios van DENTRO del codigo (archivo audio_data.h generado con
  generar_header.py). No necesita LittleFS ni plugins.
  Si falta el audio de una letra, suena un tono como respaldo.

  Requisitos: esp32 by Espressif 3.x, Adafruit SSD1306 y GFX
  audio_data.h debe estar en la MISMA carpeta que este .ino

  Conexion MAX98357A -> ESP32-S3:
    VIN -> 5V | GND -> GND | BCLK -> GPIO 5 | LRC -> GPIO 6 | DIN -> GPIO 7
    SD y GAIN sin conectar. Bocina solo en la bornera (+ y -).
*/

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ESP_I2S.h>
#include <math.h>
#include "audio_data.h"

// ---------- OLED ----------
#define SDA_PIN   41
#define SCL_PIN 42
#define OLED_ADDR 0x3C
#define ANCHO 128
#define ALTO 64

// ---------- I2S / MAX98357A ----------
#define I2S_BCLK 45
#define I2S_LRC  21
#define I2S_DIN  14
const int SAMPLE_RATE = 16000;
const float VOLUMEN = 1.0f;        // 0.0 a 1.0 (baja a 0.5 si suena muy fuerte)
const int16_t AMPLITUD_TONO = 5000;

Adafruit_SSD1306 oled(ANCHO, ALTO, &Wire, -1);
I2SClass i2s;
QueueHandle_t colaAudio;
bool oledOk = false;
bool audioOk = false;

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

// ---------- Voz embebida ----------
bool reproducirClip(char letra) {
  for (size_t c = 0; c < NUM_CLIPS; c++) {
    if (CLIPS[c].letra != letra) continue;

    const int16_t* d = CLIPS[c].datos;
    uint32_t restante = CLIPS[c].muestras;
    int16_t estereo[512];

    while (restante > 0) {
      int n = (restante > 256) ? 256 : (int)restante;
      for (int i = 0; i < n; i++) {
        int32_t v = (int32_t)(d[i] * VOLUMEN);
        if (v > 32767) v = 32767;
        if (v < -32768) v = -32768;
        estereo[i * 2] = (int16_t)v;
        estereo[i * 2 + 1] = (int16_t)v;
      }
      i2s.write((uint8_t*)estereo, n * 2 * sizeof(int16_t));
      d += n;
      restante -= n;
    }
    silencio(150);
    return true;
  }
  Serial.printf("[AUDIO] No hay clip para %c\n", letra);
  return false;
}

void reproducirLetra(char letra) {
  if (!reproducirClip(letra)) {
    float f = 400.0f + (letra - 'A') * 50.0f;  // respaldo: tono por letra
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
    for (size_t c = 0; c < NUM_CLIPS; c++) {
      Serial.printf("  %c: %lu muestras\n", CLIPS[c].letra, (unsigned long)CLIPS[c].muestras);
    }
    return;
  }
  Serial.println("[ERROR] Comando invalido. Usa L:A ... L:Z (o LISTA)");
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("ASL IoT - Sprint 3 (audios embebidos)");

  Wire.begin(SDA_PIN, SCL_PIN);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  Serial.println(oledOk ? "[OK] OLED" : "[ERROR] OLED no detectada");
  if (oledOk) { oled.clearDisplay(); oled.display(); }

  Serial.printf("[OK] %u audios embebidos\n", (unsigned)NUM_CLIPS);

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
