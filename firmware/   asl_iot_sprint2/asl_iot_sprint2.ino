/*
  ASL IoT - Sprint 2
  Base: asl_iot_sprint1 (OLED + comandos por Serial + cola de audio)
  Nuevo: audio real por I2S con MAX98357A (ESP32-S3)

  Requisitos: esp32 by Espressif 3.x (ESP_I2S), Adafruit SSD1306 y GFX

  Conexion MAX98357A -> ESP32-S3:
    VIN -> 5V | GND -> GND | BCLK -> GPIO 5 | LRC -> GPIO 6 | DIN -> GPIO 7
    SD y GAIN sin conectar. Bocina solo en la bornera (+ y -).
*/

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <ESP_I2S.h>
#include <math.h>

// ---------- OLED (igual que Sprint 1) ----------
#define SDA_PIN 8
#define SCL_PIN 9
#define OLED_ADDR 0x3C
#define ANCHO 128
#define ALTO 64

// ---------- I2S / MAX98357A ----------
#define I2S_BCLK 5
#define I2S_LRC  6
#define I2S_DIN  7
const int SAMPLE_RATE = 16000;
const int16_t AMPLITUD = 5000;   // volumen: sube poco a poco (max 32767)

Adafruit_SSD1306 oled(ANCHO, ALTO, &Wire, -1);
I2SClass i2s;
QueueHandle_t colaAudio;
bool oledOk = false;
bool audioOk = false;

void mostrarLetra(char letra) {
  if (!oledOk) return;
  oled.clearDisplay();
  oled.setTextSize(6);
  oled.setTextColor(SSD1306_WHITE);
  oled.setCursor(48, 8);
  oled.print(letra);
  oled.display();
}

// ---------- Audio ----------
void tono(float frecuencia, int duracion_ms) {
  const int total = (SAMPLE_RATE * duracion_ms) / 1000;
  const int bloque = 256;
  int16_t buf[bloque * 2];  // estereo
  const float paso = 2.0f * PI * frecuencia / SAMPLE_RATE;
  const int rampa = SAMPLE_RATE / 100;  // 10 ms, evita clicks
  float fase = 0;
  int hecho = 0;

  while (hecho < total) {
    int n = min(bloque, total - hecho);
    for (int i = 0; i < n; i++) {
      int pos = hecho + i;
      float env = 1.0f;
      if (pos < rampa) env = (float)pos / rampa;
      if (total - pos < rampa) env = (float)(total - pos) / rampa;
      int16_t s = (int16_t)(sinf(fase) * AMPLITUD * env);
      buf[i * 2] = s;
      buf[i * 2 + 1] = s;
      fase += paso;
      if (fase > 2.0f * PI) fase -= 2.0f * PI;
    }
    i2s.write((uint8_t*)buf, n * 2 * sizeof(int16_t));
    hecho += n;
  }
}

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

// Marcador de posicion: cada letra suena con un tono distinto.
// Luego se cambia por el clip de voz real de cada letra.
void reproducirLetra(char letra) {
  float f = 400.0f + (letra - 'A') * 50.0f;  // A=400 Hz ... Z=1650 Hz
  tono(f, 350);
  silencio(100);
}

void tareaAudio(void *param) {
  char letra;
  for (;;) {
    if (xQueueReceive(colaAudio, &letra, portMAX_DELAY) == pdTRUE) {
      Serial.printf("[AUDIO] Reproduciendo: %c\n", letra);
      if (audioOk) {
        reproducirLetra(letra);
      } else {
        vTaskDelay(pdMS_TO_TICKS(500));  // sin audio: solo simula
      }
    }
  }
}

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
  Serial.println("[ERROR] Comando invalido. Usa L:A ... L:Z");
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("ASL IoT - Sprint 2");

  // OLED
  Wire.begin(SDA_PIN, SCL_PIN);
  oledOk = oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR);
  Serial.println(oledOk ? "[OK] OLED" : "[ERROR] OLED no detectada");
  if (oledOk) { oled.clearDisplay(); oled.display(); }

  // I2S
  i2s.setPins(I2S_BCLK, I2S_LRC, I2S_DIN);
  audioOk = i2s.begin(I2S_MODE_STD, SAMPLE_RATE, I2S_DATA_BIT_WIDTH_16BIT,
                      I2S_SLOT_MODE_STEREO, I2S_STD_SLOT_BOTH);
  Serial.println(audioOk ? "[OK] Audio I2S" : "[ERROR] I2S no inicio");

  // Cola y tarea de audio
  colaAudio = xQueueCreate(10, sizeof(char));
  xTaskCreate(tareaAudio, "audio", 8192, NULL, 1, NULL);
}

void loop() {
  if (Serial.available()) {
    procesarComando(Serial.readStringUntil('\n'));
  }
}
